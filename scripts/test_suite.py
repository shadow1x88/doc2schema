import json, subprocess, sys, time, urllib.request, urllib.error

ROOT = r"C:\Users\JadaM\leadflow"
SERVER = ROOT + r"\doc2schema.py"
PORT = 8787

DOC = """INVOICE

Invoice #: INV-20482
Date: 2026-03-11
Due Date: 2026-04-10

From: Northline Supply Co.
Remit To: Northline Supply Co, 44 Harbor Rd, Tampa FL 33602

Subtotal                 302.60
Tax                        22.18
Amount Due               324.78
Currency USD
"""

SCHEMA = {
    "type": "object",
    "properties": {
        "invoice_number": {"type": "string", "x-aliases": ["Invoice #", "Invoice No"]},
        "invoice_date": {"type": "string", "x-aliases": ["Date", "Issue Date"]},
        "due_date": {"type": "string", "x-aliases": ["Due Date", "Payment Due"]},
        "vendor_name": {"type": "string", "x-aliases": ["From", "Vendor", "Remit To"]},
        "total_amount": {"type": "number", "x-aliases": ["Amount Due", "Total", "Balance Due"]},
        "currency": {"type": "string", "x-aliases": ["Currency"]},
        "not_present": {"type": "string", "x-aliases": ["Purchase Order"]},
    },
    "required": ["invoice_number", "total_amount"],
}

print("=" * 66)
print("TEST 1 — HTTP server boot + /health + /extract")
print("=" * 66)
proc = subprocess.Popen([sys.executable, SERVER, "--http", "--port", str(PORT)],
                        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
ok_boot = False
for _ in range(40):
    time.sleep(0.25)
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{PORT}/health", timeout=2) as r:
            print("  /health ->", r.read().decode())
            ok_boot = True
            break
    except Exception:
        if proc.poll() is not None:
            print("  server died:", proc.stdout.read()[:800])
            break
if not ok_boot:
    print("  FAILED to boot"); proc.terminate(); sys.exit(1)

req = urllib.request.Request(
    f"http://127.0.0.1:{PORT}/extract",
    data=json.dumps({"document": DOC, "schema": SCHEMA}).encode(),
    headers={"Content-Type": "application/json"})
with urllib.request.urlopen(req, timeout=60) as r:
    out = json.loads(r.read())
print("  extractor :", out["extractor"])
print("  data      :", json.dumps(out["data"]))
print("  missing   :", out["missing"])
print("  errors    :", out["errors"])
for k, v in out["citations"].items():
    print(f"  cite {k:<14} L{v['line']} conf={v['confidence']} :: {v['source'][:58]}")

expect = {
    "invoice_number": "INV-20482",
    "invoice_date": "2026-03-11",
    "due_date": "2026-04-10",
    "total_amount": 324.78,
    "currency": "USD",
}
print("\n  --- assertions ---")
for k, v in expect.items():
    got = out["data"].get(k)
    good = (str(got) == str(v))
    print(f"  {'PASS' if good else 'FAIL'}  {k} = {got!r} (want {v!r})")
assert out["data"].get("total_amount") == 324.78, "number coercion failed"
assert out["data"].get("invoice_number") == "INV-20482", "alias match failed"
assert "not_present" in out["missing"], "absent field not reported missing"
print("  PASS  absent field reported missing, not invented")

with urllib.request.urlopen(f"http://127.0.0.1:{PORT}/", timeout=5) as r:
    html = r.read().decode()
print(f"  demo page  -> {len(html)} bytes, has Stripe hooks: {'__STRIPE_PRO__' in html}")

proc.terminate()
try:
    proc.wait(timeout=5)
except Exception:
    proc.kill()

print()
print("=" * 66)
print("TEST 2 — MCP stdio: initialize / tools/list / tools/call")
print("=" * 66)
p = subprocess.Popen([sys.executable, SERVER], stdin=subprocess.PIPE,
                     stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, bufsize=1)

def rpc(obj):
    p.stdin.write(json.dumps(obj) + "\n")
    p.stdin.flush()
    return json.loads(p.stdout.readline())

r = rpc({"jsonrpc": "2.0", "id": 1, "method": "initialize",
         "params": {"protocolVersion": "2024-11-05", "capabilities": {}}})
print("  initialize  ->", json.dumps(r["result"]["serverInfo"]))
r = rpc({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
names = [t["name"] for t in r["result"]["tools"]]
print("  tools/list  ->", names)
r = rpc({"jsonrpc": "2.0", "id": 3, "method": "tools/call",
         "params": {"name": "extract_schema", "arguments": {"document": DOC, "schema": SCHEMA}}})
payload = json.loads(r["result"]["content"][0]["text"])
print("  tools/call extract_schema ->", json.dumps(payload["data"]))
print("  citations ->", json.dumps(payload["citations"].get("total_amount")))
r = rpc({"jsonrpc": "2.0", "id": 4, "method": "tools/call",
         "params": {"name": "infer_schema", "arguments": {"document": DOC}}})
inf = json.loads(r["result"]["content"][0]["text"])
print("  tools/call infer_schema  -> extractor:", inf["extractor"],
      "props:", list(inf["schema"].get("properties", {}))[:6])
r = rpc({"jsonrpc": "2.0", "id": 5, "method": "tools/call",
         "params": {"name": "validate_schema", "arguments": {
             "data": {"total_amount": "$1,234.50"}, "schema": SCHEMA}}})
val = json.loads(r["result"]["content"][0]["text"])
print("  tools/call validate_schema -> total_amount coerced to:", val["data"].get("total_amount"))

p.stdin.close()
try:
    p.wait(timeout=5)
except Exception:
    p.kill()
print("\nALL TESTS COMPLETE")
