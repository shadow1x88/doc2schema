import io, os, re, subprocess

ROOT = r"C:\Users\JadaM\leadflow"
p = os.path.join(ROOT, "README.md")
txt = io.open(p, encoding="utf-8", errors="replace").read()

# --- 1) add a "Where to find it" / distribution block right after the badges line
LINKS = """
## Where to find it

| | |
|---|---|
| Repo | https://github.com/shadow1x88/doc2schema |
| MCP registry | `io.github.shadow1x88/doc2schema` — [registry listing](https://registry.modelcontextprotocol.io) (search `doc2schema`) |
| Glama | [glama.ai/mcp/servers/shadow1x88/doc2schema](https://glama.ai/mcp/servers/shadow1x88/doc2schema) |
| Awesome lists | [punkpeye (99k★)](https://github.com/punkpeye/awesome-mcp-servers/pull/22663) · [YuzeHao](https://github.com/YuzeHao2023/Awesome-MCP-Servers/pull/1308) · [TensorBlock](https://github.com/TensorBlock/awesome-mcp-servers/pull/9213) |
| n8n workflow | [`n8n/doc2schema-extract.json`](n8n/doc2schema-extract.json) — import into n8n, points at `doc2schema /extract` |
| Paid | Pro $12/mo · Lifetime $79 — hosted endpoint + n8n node + priority support |
"""

if "## Where to find it" not in txt:
    m = re.search(r"^.*badge\.svg.*\n", txt, re.M)
    pos = m.end() if m else txt.index("**Messy document in.")
    txt = txt[:pos] + LINKS + "\n" + txt[pos:]

# --- 2) note the offline / no-key behaviour more prominently
if "## Free tier" not in txt:
    FREE = """
## Free tier

```bash
git clone https://github.com/shadow1x88/doc2schema
cd doc2schema
python doc2schema.py --http --port 8787
```

No account, no API key, no network. The offline heuristic extractor handles
key/value lines, aligned columns, `Label value` pairs and schema-alias matching,
and returns the same schema-valid JSON with source lines and confidence scores.
Add any OpenAI-compatible endpoint when you want model-powered extraction.

"""
    m2 = re.search(r"^## Install\n", txt, re.M)
    if m2:
        txt = txt[:m2.start()] + FREE + txt[m2.start():]

io.open(p, "w", encoding="utf-8", newline="\n").write(txt)
print("README updated,", len(txt), "chars")

def sh(c):
    return subprocess.run(c, cwd=ROOT, capture_output=True, text=True)

sh(["git", "add", "-A"])
sh(["git", "-c", "user.name=Veritas Inc", "-c", "user.email=medusasplumbing@gmail.com",
    "commit", "-m", "README: distribution links, free-tier section; add registry publish + PR scripts"])
r = sh(["git", "push", "origin", "master"])
print("push rc:", r.returncode, (r.stderr or "")[:200])
print("head:", sh(["git", "rev-parse", "--short", "HEAD"]).stdout.strip())
