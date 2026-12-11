import sqlite3, json, urllib.request, urllib.error, re, sys

DB = r"C:\Users\JadaM\.local\share\opencode\opencode.db"
c = sqlite3.connect(DB)
rows = list(c.execute("select integration_id, label, value, active from credential"))
key = None
for integration_id, label, value, active in rows:
    if integration_id == "opencode" and active == 1:
        try:
            d = json.loads(value)
        except Exception:
            d = {}
        for field in ("key", "apiKey", "api_key", "token", "access"):
            v = d.get(field)
            if isinstance(v, str) and len(v) > 20:
                key = v
                print(f"credential field '{field}' len={len(v)} prefix={v[:5]}")
                break
        if key:
            break

if not key:
    print("NO OPENCODE KEY FOUND")
    sys.exit(1)

# find base URLs for provider opencode-go in the cached models catalog
cands = set()
for (v,) in c.execute("select value from kv where key like 'models-dev%catalog%'"):
    try:
        blob = json.loads(v)
    except Exception:
        continue
    for m in re.finditer(r'"opencode-go"', json.dumps(blob)[:0] or ""):
        pass
    # crude scan for base url strings near opencode-go
    s = json.dumps(blob)
    for mm in re.finditer(r'"(?:api|url|baseURL|base_url)"\s*:\s*"(https?://[^"]+)"', s):
        u = mm.group(1)
        if "opencode" in u.lower() or "zen" in u.lower():
            cands.add(u.rstrip("/"))

cands.update([
    "https://opencode.ai/zen/v1",
    "https://opencode.ai/zen",
    "https://api.opencode.ai/v1",
])

print("candidate base urls:", sorted(cands))

def try_url(base, model):
    body = json.dumps({
        "model": model,
        "messages": [{"role": "user", "content": "Reply with exactly: PONG"}],
        "max_tokens": 8,
    }).encode()
    req = urllib.request.Request(
        base + "/chat/completions", data=body,
        headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=45) as r:
            j = json.loads(r.read())
        txt = j["choices"][0]["message"]["content"]
        return True, f"{base} OK -> {txt!r}"
    except urllib.error.HTTPError as e:
        return False, f"{base} HTTP {e.code} {e.read()[:120]}"
    except Exception as e:
        return False, f"{base} ERR {type(e).__name__}: {str(e)[:120]}"

for model in ["minimax-m3.1-flash", "opencode-go/minimax-m3.1-flash"]:
    for base in sorted(cands):
        ok, msg = try_url(base, model)
        print(("PASS " if ok else "fail ") + msg)
        if ok:
            print("WORKING_BASE=" + base)
            print("WORKING_MODEL=" + model)
            sys.exit(0)
print("NO WORKING ENDPOINT FOUND")
