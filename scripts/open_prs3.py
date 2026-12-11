import json, os, subprocess

TEMP = os.environ.get("TEMP", "/tmp")
TITLE = "Add doc2schema: MCP server for schema-valid JSON extraction with source citations"
BODY = """Adds **doc2schema** â€” an MCP server that extracts schema-valid JSON from messy documents and cites the source line for every value.

- Keys come from your JSON Schema, not the model
- Absent fields return `null` and are listed explicitly (no invented values)
- Type coercion (`"$1,234.50"` -> `1234.5`)
- Every value carries its source line + a confidence score

Python standard library only, no dependencies. Runs fully offline with a built-in heuristic extractor, so there is no API key required.

https://github.com/shadow1x88/doc2schema"""

PAIRS = [
    ("wong2/awesome-mcp-servers", "shadow1x88/awesome-mcp-servers-wong2-dup", os.path.join(TEMP, "fork-wong2")),
    ("appcypher/awesome-mcp-servers", "shadow1x88/awesome-mcp-servers-1", os.path.join(TEMP, "fork-appcypher2")),
]


def gh(a):
    r = subprocess.run(["gh"] + a, capture_output=True, text=True)
    try:
        v = json.loads(r.stdout)
        return v if isinstance(v, dict) else {"_v": v}
    except Exception:
        return {"_rc": r.returncode, "_err": r.stderr[:300], "_out": r.stdout[:300]}


def sh(c, cwd=None):
    return subprocess.run(c, cwd=cwd, capture_output=True, text=True)


for upstream, fork, work in PAIRS:
    print(f"\n=== {upstream}  <- {fork} ===")
    # make sure the branch exists on the right fork
    br = gh(["api", f"repos/{fork}/branches/add/doc2schema"])
    if not br.get("name"):
        print("  branch missing locally -> pushing")
        if os.path.isdir(work):
            sh(["git", "-C", work, "remote", "set-url", "origin", f"https://github.com/{fork}.git"])
            sh(["git", "-C", work, "checkout", "-B", "add/doc2schema"])
            sh(["git", "-C", work, "push", "origin", "add/doc2schema"])
            br = gh(["api", f"repos/{fork}/branches/add/doc2schema"])
        print("  branch now:", br.get("name", "STILL MISSING"))
    else:
        print("  branch present on fork âœ…")
    base = gh(["api", "repos/" + upstream]).get("default_branch", "main")
    pr = gh(["api", "-X", "POST", f"repos/{upstream}/pulls",
             "-f", f"title={TITLE}",
             "-f", f"head={fork}:add/doc2schema",
             "-f", f"base={base}",
             "-f", f"body={BODY}"])
    if pr.get("html_url"):
        print("  PR CREATED:", pr["html_url"])
        print("  state:", pr.get("state"), "| mergeable:", pr.get("mergeable_state"), "| commits:", pr.get("commits"))
    else:
        print("  ERR:", json.dumps(pr)[:300])

