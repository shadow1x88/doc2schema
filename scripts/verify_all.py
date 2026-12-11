import json, re, urllib.request

UA = {"User-Agent": "Mozilla/5.0"}


def get(u, raw=False):
    r = urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=60)
    b = r.read()
    return (b if raw else b.decode("utf-8", "replace")), r.status


print("=== GLAMA LISTING ===")
try:
    h, s = get("https://glama.ai/mcp/servers/shadow1x88/doc2schema")
    print("  HTTP", s, "len", len(h))
    for pat in ["doc2schema", "extract_schema", "infer_schema", "validate_schema",
                "confidence", "citation", "Python", "stdio", "License"]:
        print(f"    contains {pat:<18}: {pat.lower() in h.lower()}")
    m = re.findall(r"doc2schema[^<\"]{0,70}", h)[:5]
    print("    samples:", m)
except Exception as e:
    print("  err", str(e)[:140])

print("\n=== GLAMA BADGE ===")
try:
    b, s = get("https://glama.ai/mcp/servers/shadow1x88/doc2schema/badges/score.svg", raw=True)
    print("  HTTP", s, "bytes", len(b))
    txt = b.decode("utf-8", "replace")
    score = re.findall(r">([^<>]{1,12})</text>", txt)
    print("  badge text values:", score[:12])
except Exception as e:
    print("  err", str(e)[:140])

print("\n=== OFFICIAL MCP REGISTRY ===")
for u in [
    "https://registry.modelcontextprotocol.io/v0/servers/io.github.shadow1x88/doc2schema",
    "https://registry.modelcontextprotocol.io/v0/servers?search=doc2schema",
]:
    try:
        h, s = get(u)
        print(f"  {u}\n    -> HTTP {s} len {len(h)} found={('doc2schema' in h)}")
        if "doc2schema" in h:
            try:
                j = json.loads(h)
                srv = j.get("servers") or [j]
                for x in srv[:3]:
                    if isinstance(x, dict):
                        print("       ", x.get("name"), x.get("version"), x.get("status"))
            except Exception:
                pass
    except Exception as e:
        print(f"  {u} -> {str(e)[:110]}")

print("\n=== PR LIST (via web) ===")
for u in [
    "https://github.com/punkpeye/awesome-mcp-servers/pull/22663",
    "https://github.com/YuzeHao2023/Awesome-MCP-Servers/pull/1308",
    "https://github.com/TensorBlock/awesome-mcp-servers/pull/9213",
]:
    try:
        h, s = get(u)
        print(f"  {u.split('/pull/')[0].split('/')[-1]:<28} HTTP {s} len {len(h)} "
              f"glama_badge={'glama.ai/mcp/servers/shadow1x88/doc2schema' in h}")
    except Exception as e:
        print("  err", str(e)[:100])
