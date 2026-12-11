#!/usr/bin/env python3
"""
doc2schema — turn messy documents into schema-valid JSON with per-field
confidence and source citations.

Two interfaces:
  * MCP server over stdio (default)  -> tools for any MCP client
  * HTTP mode (--http)              -> /extract API + a static demo page

Model backends, tried in order:
  1. LEADFLOW_BASE_URL + LEADFLOW_API_KEY + LEADFLOW_MODEL (any OpenAI-compatible endpoint)
  2. LEADFLOW_BACKEND=opencode      -> shells out to `opencode run --format json`
  3. built-in heuristic extractor    -> always works, no key, no network

Stdlib only. No install required:  python doc2schema.py
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import urllib.request
import urllib.error

VERSION = "0.1.0"
SERVER_NAME = "doc2schema"

TOOLS = [
    {
        "name": "extract_schema",
        "description": (
            "Extract structured JSON from a messy document using a JSON Schema. "
            "Returns field values plus a per-field confidence score and the source "
            "snippet/line each value was found on."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "document": {"type": "string", "description": "Raw document text."},
                "schema": {"type": "object", "description": "JSON Schema describing the output."},
                "instructions": {"type": "string", "description": "Extra extraction rules."},
            },
            "required": ["document", "schema"],
        },
    },
    {
        "name": "infer_schema",
        "description": (
            "Propose a JSON Schema for a document, based on the keys actually present "
            "in the text. Useful before calling extract_schema."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "document": {"type": "string"},
                "max_fields": {"type": "integer", "default": 12},
            },
            "required": ["document"],
        },
    },
    {
        "name": "validate_schema",
        "description": "Validate a data object against a JSON Schema. No model calls.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "data": {"type": "object"},
                "schema": {"type": "object"},
            },
            "required": ["data", "schema"],
        },
    },
]


# --------------------------------------------------------------------------- helpers
def _camel(s: str) -> str:
    parts = re.split(r"[^0-9A-Za-z]+", s.strip())
    parts = [p for p in parts if p]
    if not parts:
        return "field"
    return parts[0].lower() + "".join(p[:1].upper() + p[1:] for p in parts[1:])


def _norm_key(s: str) -> str:
    return re.sub(r"[^a-z0-9]", "", s.lower())


def _alias_lookup(text: str, aliases):
    """Find a schema alias in the document and return (value, line_no, line_text).

    Handles three common layouts:
      Label: value      Label = value      Label<tab>value
      Label      value   (aligned columns)
      Label value        (single space, e.g. "Currency USD")
    """
    lines = text.splitlines()
    best = None  # (alias_len, value, line_no, line_text)
    for alias in aliases or []:
        if not alias or len(alias) < 2:
            continue
        a = re.escape(alias.strip())
        pats = [
            rf"(?i)^\s*{a}\s*[:=\t]\s*(.+?)\s*$",
            rf"(?i)^\s*{a}\s{{2,}}(\S.*?)\s*$",
            rf"(?i)^\s*{a}\s+(?=[A-Z0-9$€£¥])(\S[^\n]*?)\s*$",
        ]
        for pat in pats:
            rx = re.compile(pat)
            for i, ln in enumerate(lines):
                m = rx.match(ln)
                if not m:
                    continue
                val = m.group(1).strip().strip(",;|")
                if not val or len(val) > 200:
                    continue
                # a longer alias is a more specific match -> prefer it
                if best is None or len(alias) > best[0]:
                    best = (len(alias), val, i + 1, ln.strip())
                break
    if best:
        return best[1], best[2], best[3]
    return None, None, None


def _line_index(text: str):
    lines = text.splitlines()
    return lines


def _find_source(text: str, value: str, alias: str = ""):
    """Locate the line where a value (or its alias) appears. Returns (line_no, snippet, confidence)."""
    if not text:
        return None, None, 0.0
    lines = _line_index(text)
    needle_v = (value or "").strip().lower()
    needle_a = _norm_key(alias)
    for i, ln in enumerate(lines):
        low = ln.lower()
        hit = False
        if needle_v and needle_v in low:
            hit = True
        elif needle_a and len(needle_a) > 3 and needle_a in _norm_key(ln):
            hit = True
        if hit:
            snippet = ln.strip()[:240]
            conf = 0.92 if (needle_v and needle_v in low) else 0.74
            if len(snippet) < 4:
                conf = 0.5
            return i + 1, snippet, conf
    return None, None, 0.0


# --------------------------------------------------------------------------- heuristic
KEYLINE = re.compile(
    r"^\s*[\"'\[]?\s*([A-Za-z][A-Za-z0-9 _\-\./#]{0,60}?)\s*[\"'\]]?\s*[:=\t]\s*(.+?)\s*$"
)


def heuristic_extract(document: str, schema: dict):
    """Offline extractor: key/value lines, tables and 'Label ... Value' pairs."""
    out, cites, missing = {}, {}, []
    props = (schema or {}).get("properties") or {}
    lines = document.splitlines()

    kv: dict[str, tuple[int, str, str]] = {}
    for i, ln in enumerate(lines):
        if not ln.strip():
            continue
        m = KEYLINE.match(ln)
        if m:
            k, v = m.group(1).strip(), m.group(2).strip()
            if v and len(v) < 400:
                kv.setdefault(_norm_key(k), (i + 1, k, v))
        else:
            m2 = re.match(r"^\s*([A-Za-z][A-Za-z0-9 _\-]{0,50}?)\s{2,}([^\s].*?)\s*$", ln)
            if m2:
                k, v = m2.group(1).strip(), m2.group(2).strip()
                if v and len(v) < 400:
                    kv.setdefault(_norm_key(k), (i + 1, k, v))

    for pname, pspec in props.items():
        ptype = (pspec or {}).get("type", "string")
        aliases = [pname] + list((pspec or {}).get("x-aliases", []))
        # 1) targeted alias lookup against the schema's own field names
        aval, aline, aline_txt = _alias_lookup(document, aliases)
        # 2) generic key/value fallback
        found = None
        if aval is not None:
            found = ("alias", aval, aline, aline_txt)
        else:
            for a in aliases:
                hit = kv.get(_norm_key(a))
                if hit:
                    found = (a, hit[2], hit[0], lines[hit[0] - 1])
                    break
        if found:
            _src, v, ln, ltxt = found
            val = v
            if ptype == "number":
                num = re.sub(r"[^0-9.\-]", "", v.replace(",", ""))
                try:
                    val = float(num)
                    if val.is_integer():
                        val = int(val)
                except Exception:
                    val = None
            elif ptype == "boolean":
                val = bool(re.search(r"\b(yes|true|y|1)\b", v.lower()))
            elif ptype == "array":
                val = [x.strip() for x in re.split(r"\s*[;,]\s*|\s{2,}", v) if x.strip()][:50]
            out[pname] = val
            cites[pname] = {"line": ln, "source": (ltxt or "")[:240], "confidence": 0.9 if _src == "alias" else 0.8}
        else:
            missing.append(pname)

    return out, cites, missing


def _coerce(value, ptype):
    if ptype == "number":
        if isinstance(value, (int, float)):
            return value
        m = re.search(r"-?\d[\d,]*\.?\d*", str(value))
        if not m:
            return None
        s = m.group(0).replace(",", "")
        try:
            f = float(s)
            return int(f) if f.is_integer() else f
        except Exception:
            return None
    if ptype == "integer":
        try:
            return int(float(str(value).replace(",", "")))
        except Exception:
            return None
    if ptype == "boolean":
        if isinstance(value, bool):
            return value
        return bool(re.search(r"\b(yes|true|y|1)\b", str(value).lower()))
    if ptype == "array":
        if isinstance(value, list):
            return value
        return [x.strip() for x in re.split(r"\s*[;,]\s*", str(value)) if x.strip()]
    if ptype == "object":
        if isinstance(value, dict):
            return value
        try:
            return json.loads(value)
        except Exception:
            return None
    return value


def validate(data: dict, schema: dict):
    errors = []
    props = (schema or {}).get("properties") or {}
    required = (schema or {}).get("required") or []
    for r in required:
        if r not in (data or {}):
            errors.append({"field": r, "error": "missing required field"})
    for pname, pspec in props.items():
        if pname not in (data or {}):
            continue
        ptype = (pspec or {}).get("type", "string")
        coerced = _coerce(data[pname], ptype)
        if coerced is None and ptype != "string":
            errors.append({"field": pname, "error": f"could not coerce to {ptype}"})
        else:
            data[pname] = coerced
        enum = (pspec or {}).get("enum")
        if enum and data[pname] not in enum:
            errors.append({"field": pname, "error": f"value not in enum {enum}"})
    return data, errors


# --------------------------------------------------------------------------- model
def _model_call(prompt: str, system: str = "") -> str:
    base = os.environ.get("LEADFLOW_BASE_URL", "").rstrip("/")
    key = os.environ.get("LEADFLOW_API_KEY", "")
    model = os.environ.get("LEADFLOW_MODEL", "gpt-4o-mini")
    if base and key:
        body = json.dumps({
            "model": model,
            "messages": (
                ([{"role": "system", "content": system}] if system else [])
                + [{"role": "user", "content": prompt}]
            ),
            "temperature": 0,
            "max_tokens": 2000,
        }).encode()
        req = urllib.request.Request(
            base + "/chat/completions", data=body,
            headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"},
        )
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                j = json.loads(r.read())
            return j["choices"][0]["message"]["content"]
        except Exception as e:
            sys.stderr.write(f"[doc2schema] model backend failed: {e}\n")

    if os.environ.get("LEADFLOW_BACKEND", "").lower() == "opencode":
        import subprocess
        m = os.environ.get("LEADFLOW_MODEL", "opencode-go/minimax-m3.1-flash")
        try:
            out = subprocess.run(
                ["opencode", "run", "--model", m, "--format", "json", "--archived", prompt],
                capture_output=True, text=True, timeout=600,
            ).stdout
            chunks = []
            for line in out.splitlines():
                try:
                    ev = json.loads(line)
                except Exception:
                    continue
                if ev.get("type") == "text":
                    t = ev.get("text") or ev.get("part", {}).get("text") or ""
                    if t:
                        chunks.append(t)
            if chunks:
                return "".join(chunks)
        except Exception as e:
            sys.stderr.write(f"[doc2schema] opencode backend failed: {e}\n")
    return ""


def _json_from(text: str):
    if not text:
        return None
    t = text.strip()
    t = re.sub(r"^```(?:json)?|```$", "", t, flags=re.MULTILINE).strip()
    for opener, closer in (("{", "}"), ("[", "]")):
        i, j = t.find(opener), t.rfind(closer)
        if i != -1 and j > i:
            try:
                return json.loads(t[i:j + 1])
            except Exception:
                continue
    return None


def extract(document: str, schema: dict, instructions: str = "") -> dict:
    props = (schema or {}).get("properties") or {}
    schema_hint = {
        pname: {
            "type": (pspec or {}).get("type", "string"),
            **({"aliases": (pspec or {}).get("x-aliases", [])} if (pspec or {}).get("x-aliases") else {}),
        }
        for pname, pspec in props.items()
    }
    prompt = (
        "Extract structured data from the DOCUMENT per the SCHEMA.\n"
        "Return ONLY a JSON object mapping each schema property to its value.\n"
        "Use null when a field is not present in the document. Never invent values.\n\n"
        f"SCHEMA:\n{json.dumps(schema_hint, indent=2)}\n\n"
        f"DOCUMENT:\n{document[:12000]}\n"
    )
    if instructions:
        prompt += f"\nEXTRA RULES:\n{instructions}\n"

    parsed = _json_from(_model_call(prompt, "You are a precise data extraction engine. Output raw JSON only."))
    source = "model"
    if not isinstance(parsed, dict):
        parsed, _, _ = heuristic_extract(document, schema)
        source = "heuristic"

    data, errors = validate(parsed or {}, schema)

    cites, missing = {}, []
    for pname in props:
        if pname in (data or {}) and data[pname] is not None:
            ln, snip, conf = _find_source(document, str(data[pname]), pname)
            cites[pname] = {
                "line": ln,
                "source": snip,
                "confidence": round(conf, 3) if ln else 0.35,
            }
        else:
            missing.append(pname)
    return {
        "data": data,
        "citations": cites,
        "missing": missing,
        "errors": errors,
        "extractor": source,
        "schema_version": VERSION,
    }


def infer_schema(document: str, max_fields: int = 12) -> dict:
    prompt = (
        "Read the DOCUMENT and propose a JSON Schema describing its main structured fields.\n"
        f"At most {max_fields} properties. Infer sensible types and add 'x-aliases' listing "
        "alternative header spellings that appear in the document.\n"
        "Return ONLY the JSON Schema object.\n\n"
        f"DOCUMENT:\n{document[:8000]}\n"
    )
    got = _json_from(_model_call(prompt, "You output raw JSON Schema only."))
    if not isinstance(got, dict) or "properties" not in got:
        props = {}
        for ln in document.splitlines()[:400]:
            m = KEYLINE.match(ln)
            if m:
                k = _camel(m.group(1))
                if k not in props:
                    props[k] = {"type": "string", "x-aliases": [m.group(1).strip()]}
            if len(props) >= max_fields:
                break
        got = {"type": "object", "properties": props}
        return {"schema": got, "extractor": "heuristic"}
    return {"schema": got, "extractor": "model"}


# --------------------------------------------------------------------------- MCP
def _rpc_result(req_id, result):
    return {"jsonrpc": "2.0", "id": req_id, "result": result}


def _rpc_error(req_id, code, message):
    return {"jsonrpc": "2.0", "id": req_id, "error": {"code": code, "message": message}}


def handle_rpc(req: dict) -> dict | None:
    method = req.get("method")
    req_id = req.get("id")
    params = req.get("params") or {}

    if method == "initialize":
        return _rpc_result(req_id, {
            "protocolVersion": params.get("protocolVersion", "2024-11-05"),
            "capabilities": {"tools": {}},
            "serverInfo": {"name": SERVER_NAME, "version": VERSION},
        })
    if method in ("notifications/initialized", "notifications/cancelled"):
        return None
    if method == "ping":
        return _rpc_result(req_id, {})
    if method == "tools/list":
        return _rpc_result(req_id, {"tools": TOOLS})
    if method == "tools/call":
        name = params.get("name")
        args = params.get("arguments") or {}
        try:
            if name == "extract_schema":
                out = extract(args.get("document", ""), args.get("schema", {}), args.get("instructions", ""))
                text = json.dumps(out, indent=2)
                is_err = bool(out.get("errors"))
            elif name == "infer_schema":
                out = infer_schema(args.get("document", ""), int(args.get("max_fields", 12)))
                text = json.dumps(out, indent=2)
                is_err = False
            elif name == "validate_schema":
                data, errors = validate(args.get("data", {}), args.get("schema", {}))
                out = {"data": data, "errors": errors}
                text = json.dumps(out, indent=2)
                is_err = False
            else:
                return _rpc_error(req_id, -32601, f"unknown tool: {name}")
        except Exception as e:
            return _rpc_result(req_id, {
                "content": [{"type": "text", "text": f"error: {e}"}],
                "isError": True,
            })
        return _rpc_result(req_id, {
            "content": [{"type": "text", "text": text}],
            "isError": is_err,
        })
    if req_id is None:
        return None
    return _rpc_error(req_id, -32601, f"unknown method: {method}")


def serve_stdio():
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
        except Exception:
            continue
        resp = handle_rpc(req)
        if resp is not None:
            sys.stdout.write(json.dumps(resp) + "\n")
            sys.stdout.flush()


# --------------------------------------------------------------------------- HTTP
def serve_http(port: int):
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

    PAGE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "web", "index.html")

    class H(BaseHTTPRequestHandler):
        def _send(self, code, body, ctype="application/json"):
            b = body.encode() if isinstance(body, str) else body
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(b)))
            self.send_header("Access-Control-Allow-Origin", "*")
            self.end_headers()
            self.wfile.write(b)

        def do_OPTIONS(self):
            self._send(204, "")

        def do_GET(self):
            if self.path.startswith("/health"):
                return self._send(200, json.dumps({"ok": True, "version": VERSION}))
            if self.path in ("/", "/index.html"):
                try:
                    with open(PAGE, "rb") as f:
                        return self._send(200, f.read(), "text/html; charset=utf-8")
                except Exception:
                    return self._send(404, "demo page missing")
            if self.path.startswith("/schema"):
                return self._send(200, json.dumps({
                    "type": "object",
                    "properties": {
                        "invoice_number": {"type": "string", "x-aliases": ["Invoice #", "Invoice No", "Inv"]},
                        "invoice_date": {"type": "string", "x-aliases": ["Date", "Issue Date", "Invoice Date"]},
                        "total_amount": {"type": "number", "x-aliases": ["Total", "Amount Due", "Balance Due", "Total Due"]},
                        "currency": {"type": "string", "x-aliases": ["Currency", "Curr"]},
                        "due_date": {"type": "string", "x-aliases": ["Due Date", "Payment Due", "Due"]},
                        "vendor_name": {"type": "string", "x-aliases": ["Vendor", "Seller", "From", "Supplier", "Remit To"]},
                    },
                    "required": ["invoice_number", "total_amount"],
                }))
            return self._send(404, "not found")

        def do_POST(self):
            if self.path != "/extract":
                return self._send(404, "not found")
            try:
                n = int(self.headers.get("Content-Length", 0))
                body = json.loads(self.rfile.read(n) or b"{}")
            except Exception as e:
                return self._send(400, json.dumps({"error": str(e)}))
            doc = body.get("document", "")
            schema = body.get("schema")
            if not schema:
                try:
                    with urllib.request.urlopen("http://127.0.0.1:%d/schema" % port, timeout=5) as r:
                        schema = json.loads(r.read())
                except Exception:
                    schema = {"type": "object", "properties": {}}
            return self._send(200, json.dumps(extract(doc, schema, body.get("instructions", ""))))

        def log_message(self, *a):
            pass

    print(f"doc2schema http on http://127.0.0.1:{port}", flush=True)
    ThreadingHTTPServer(("127.0.0.1", port), H).serve_forever()


def main():
    ap = argparse.ArgumentParser(description="doc2schema MCP server")
    ap.add_argument("--http", action="store_true")
    ap.add_argument("--port", type=int, default=8787)
    a = ap.parse_args()
    if a.http:
        serve_http(a.port)
    else:
        serve_stdio()


if __name__ == "__main__":
    main()
