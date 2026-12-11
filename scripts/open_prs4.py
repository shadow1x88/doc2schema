import json, os, subprocess

TEMP = os.environ.get("TEMP", "/tmp")
TITLE = "Add doc2schema: MCP server for schema-valid JSON extraction with source citations"
BODY = """Adds **doc2schema** — an MCP server that extracts schema-valid JSON from messy documents and cites the source line for every value.

- Keys come from your JSON Schema, not the model
- Absent fields return `null` and are listed explicitly (no invented values)
- Type coercion (`"$1,234.50"` -> `1234.5`)
- Every value carries its source line + a confidence score
- Three tools: `extract_schema`, `infer_schema`, `validate_schema`

Python standard library only, no dependencies. Runs fully offline with a built-in heuristic extractor, so there is no API key required.

https://github.com/shadow1x88/doc2schema"""


def gh(a):
    r = subprocess.run(["gh"] + a, capture_output=True, text=True)
    try:
        v = json.loads(r.stdout)
        return v if isinstance(v, dict) else {"_v": v}
    except Exception:
        return {"_rc": r.returncode, "_err": r.stderr[:300], "_out": r.stdout[:300]}


def sh(c, cwd=None):
    return subprocess.run(c, cwd=cwd, capture_output=True, text=True)


JOBS = [
    ("YuzeHao2023/Awesome-MCP-Servers", os.path.join(TEMP, "fork-yuzehao"), "awesome-mcp-yuzehao"),
    ("TensorBlock/awesome-mcp-servers", os.path.join(TEMP, "fork-tensorblock"), "awesome-mcp-tensorblock"),
]

for upstream, work, forkname in JOBS:
    print(f"\n=== {upstream} ===")
    # which fork did we actually create?
    mine = gh(["api", f"repos/shadow1x88/{forkname}"])
    if not mine.get("full_name"):
        # find any fork of this upstream owned by us
        forks = gh(["api", f"repos/{upstream}/forks?per_page=100"])
        for f in (forks.get("_v") or []):
            if f.get("owner", {}).get("login") == "shadow1x88":
                mine = f
                break
    print("  fork:", mine.get("full_name"), "parent:", (mine.get("parent") or {}).get("full_name"))
    if not mine.get("full_name"):
        print("  no fork found"); continue
    full = mine["full_name"]
    owner, fname = full.split("/")
    # make sure the branch is on the fork
    br = gh(["api", f"repos/{full}/branches/add/doc2schema"])
    if not br.get("name"):
        print("  branch missing -> pushing")
        sh(["git", "-C", work, "remote", "set-url", "origin", f"https://github.com/{full}.git"])
        sh(["git", "-C", work, "checkout", "-B", "add/doc2schema"])
        p = sh(["git", "-C", work, "push", "origin", "add/doc2schema"])
        print("  push rc:", p.returncode, (p.stderr or "")[:150])
        br = gh(["api", f"repos/{full}/branches/add/doc2schema"])
    print("  branch on fork:", br.get("name", "MISSING"))
    base = gh(["api", f"repos/{upstream}"]).get("default_branch", "main")
    for head in [f"{owner}:add/doc2schema", f"{full}:add/doc2schema"]:
        pr = gh(["api", "-X", "POST", f"repos/{upstream}/pulls",
                 "-f", f"title={TITLE}", "-f", f"head={head}", "-f", f"base={base}", "-f", f"body={BODY}"])
        if pr.get("html_url"):
            print("  PR CREATED:", pr["html_url"], "| head form:", head)
            break
        msg = json.dumps(pr)[:220]
        print("  head form", head, "->", msg)
