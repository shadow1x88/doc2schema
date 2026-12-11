import json, subprocess

BODY = """Adds **doc2schema** — an MCP server that extracts schema-valid JSON from messy documents and cites the source line for every value.

- Keys come from your JSON Schema, not the model
- Absent fields return `null` and are listed explicitly (no invented values)
- Type coercion (`"$1,234.50"` -> `1234.5`)
- Every value carries its source line + a confidence score

Python standard library only, no dependencies. Runs fully offline with a built-in heuristic extractor, so there is no API key required.

https://github.com/shadow1x88/doc2schema"""

TITLE = "Add doc2schema: MCP server for schema-valid JSON extraction with source citations"


def gh(a):
    r = subprocess.run(["gh"] + a, capture_output=True, text=True)
    try:
        v = json.loads(r.stdout)
        return v if isinstance(v, dict) else {"_v": v}
    except Exception:
        return {"_rc": r.returncode, "_err": r.stderr[:300], "_out": r.stdout[:300]}


PAIRS = [
    ("wong2/awesome-mcp-servers", "shadow1x88/awesome-mcp-servers"),
    ("appcypher/awesome-mcp-servers", "shadow1x88/awesome-mcp-servers-1"),
]

for upstream, fork in PAIRS:
    base = gh(["api", "repos/" + upstream]).get("default_branch", "main")
    print(f"=== {upstream}  head={fork}:add/doc2schema  base={base}")
    pr = gh(["api", "-X", "POST", "repos/" + upstream + "/pulls",
             "-f", f"title={TITLE}",
             "-f", f"head={fork}:add/doc2schema",
             "-f", f"base={base}",
             "-f", f"body={BODY}"])
    if pr.get("html_url"):
        print("   PR:", pr["html_url"])
        print("   state:", pr.get("state"), "mergeable:", pr.get("mergeable_state"))
    else:
        print("   ERR:", json.dumps(pr)[:300])
