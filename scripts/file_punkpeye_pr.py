import json, os, re, subprocess, io

TEMP = os.environ.get("TEMP", "/tmp")
UP = "punkpeye/awesome-mcp-servers"
REPO = "https://github.com/shadow1x88/doc2schema"
GLAMA = "https://glama.ai/mcp/servers/shadow1x88/doc2schema"
TITLE = "Add doc2schema: MCP server for schema-valid JSON extraction with source citations"
BODY = """Adds **doc2schema** — an MCP server that extracts schema-valid JSON from messy documents and cites the source line for every value.

- Keys come from your JSON Schema, not the model
- Absent fields return `null` and are listed explicitly (no invented values)
- Type coercion (`"$1,234.50"` -> `1234.5`)
- Every value carries its source line + a confidence score
- Three tools: `extract_schema`, `infer_schema`, `validate_schema`

Python standard library only, no dependencies. Runs fully offline with a built-in heuristic extractor, so there is no API key required.

https://github.com/shadow1x88/doc2schema"""

ENTRY = (f"- [shadow1x88/doc2schema]({REPO}) "
         f"[![shadow1x88/doc2schema MCP server]({GLAMA}/badges/score.svg)]({GLAMA}) "
         f"\U0001F40D \U0001F3E0 \U0001F34E \U0001FA9F \U0001F427 - "
         f"Extract schema-valid JSON from messy documents with per-field confidence and source "
         f"citations; absent fields return null instead of being invented.")


def gh(a):
    r = subprocess.run(["gh"] + a, capture_output=True, text=True)
    try:
        v = json.loads(r.stdout)
        return v if isinstance(v, dict) else {"_v": v}
    except Exception:
        return {"_rc": r.returncode, "_err": r.stderr[:300], "_out": r.stdout[:300]}


def sh(c, cwd=None):
    return subprocess.run(c, cwd=cwd, capture_output=True, text=True)


# fork
full = None
for attempt in range(6):
    name = "awesome-mcp-servers" if attempt == 0 else f"awesome-mcp-servers-{attempt+1}"
    j = gh(["api", "-X", "POST", f"repos/{UP}/forks", "-f", f"name={name}"])
    if j.get("full_name"):
        full = j["full_name"]
        break
if not full:
    # maybe already forked
    for f in (gh(["api", f"repos/{UP}/forks?per_page=100"]).get("_v") or []):
        if f.get("owner", {}).get("login") == "shadow1x88":
            full = f["full_name"]
            break
print("fork:", full)
if not full:
    raise SystemExit("could not fork")

work = os.path.join(TEMP, "fork-punkpeye")
if os.path.isdir(work):
    sh(["git", "-C", work, "fetch", "--all", "--prune"])
else:
    r = sh(["git", "clone", "--depth", "1", f"https://github.com/{full}.git", work])
    if r.returncode != 0:
        raise SystemExit("clone failed: " + r.stderr[:200])

branch = "add/doc2schema"
sh(["git", "-C", work, "checkout", "-B", branch])
path = os.path.join(work, "README.md")
lines = io.open(path, encoding="utf-8", errors="replace").read().split("\n")
if "shadow1x88/doc2schema" in "\n".join(lines):
    print("already present")
else:
    # locate the "Search & Data Extraction" section
    start = None
    for i, l in enumerate(lines):
        if l.startswith("###") and ("data extraction" in l.lower() or "search" in l.lower() and "extraction" in l.lower()):
            start = i
            break
    if start is None:
        for i, l in enumerate(lines):
            if l.startswith("###") and "extraction" in l.lower():
                start = i
                break
    print("section:", lines[start] if start is not None else "NOT FOUND")
    if start is None:
        raise SystemExit("no suitable section")
    rx = re.compile(r"^- \[([^\]]+)\]")
    target = None
    for i in range(start + 1, len(lines)):
        l = lines[i]
        if l.startswith("###") or l.startswith("## "):
            break
        m = rx.match(l)
        if m:
            nm = m.group(1).lower()
            if nm > "shadow1x88/doc2schema":
                target = i
                break
    if target is None:
        target = next((i for i in range(start + 1, len(lines)) if lines[i].startswith("###")), len(lines))
    lines.insert(target, ENTRY)
    io.open(path, "w", encoding="utf-8", newline="\n").write("\n".join(lines))
    print("inserted at line", target)

sh(["git", "-C", work, "add", "README.md"])
sh(["git", "-C", work, "-c", "user.name=Veritas Inc", "-c", "user.email=medusasplumbing@gmail.com",
    "commit", "-m", "Add doc2schema to the awesome MCP servers list"])
p = sh(["git", "-C", work, "push", "origin", branch])
print("push rc:", p.returncode, (p.stderr or "")[:200])

owner = full.split("/")[0]
pr = gh(["api", "-X", "POST", f"repos/{UP}/pulls",
         "-f", f"title={TITLE}", "-f", f"head={owner}:{branch}", "-f", "base=main", "-f", f"body={BODY}"])
if pr.get("html_url"):
    print("PR CREATED:", pr["html_url"])
else:
    print("PR error:", json.dumps(pr)[:400])
