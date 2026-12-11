import json, os, re, subprocess, io, time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEMP = os.environ.get("TEMP", "/tmp")
REPO = "https://github.com/shadow1x88/doc2schema"
UID = "268001869"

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


def fork_and_clone(upstream, tag):
    """Fork upstream (unique name), clone, return (workdir, branch) or None."""
    name = f"awesome-mcp-{tag}"
    j = gh(["api", "-X", "POST", f"repos/{upstream}/forks", "-f", f"name={name}"])
    full = j.get("full_name")
    if not full:
        # name taken -> derive another
        n = 2
        while not full and n < 8:
            j = gh(["api", "-X", "POST", f"repos/{upstream}/forks", "-f", f"name={name}-{n}"])
            full = j.get("full_name")
            if not full:
                n += 1
    if not full:
        print("  fork failed:", json.dumps(j)[:200]); return None, None
    work = os.path.join(TEMP, f"fork-{tag}")
    if os.path.isdir(work):
        sh(["git", "-C", work, "fetch", "--all", "--prune"])
    else:
        r = sh(["git", "clone", "--depth", "1", f"https://github.com/{full}.git", work])
        if r.returncode != 0:
            print("  clone failed:", r.stderr[:200]); return None, None
    branch = "add/doc2schema"
    sh(["git", "-C", work, "checkout", "-B", branch])
    return work, (full, branch)


def commit_push(work, branch, msg):
    sh(["git", "-C", work, "add", "-A"])
    sh(["git", "-C", work, "-c", "user.name=Veritas Inc",
        "-c", "user.email=medusasplumbing@gmail.com", "commit", "-m", msg])
    p = sh(["git", "-C", work, "push", "origin", branch])
    if p.returncode != 0:
        print("  push failed:", p.stderr[:250]); return False
    return True


def open_pr(upstream, head, base="main"):
    pr = gh(["api", "-X", "POST", f"repos/{upstream}/pulls",
              "-f", f"title={TITLE}", "-f", f"head={head}", "-f", f"base={base}", "-f", f"body={BODY}"])
    if pr.get("html_url"):
        print("  PR:", pr["html_url"])
        return True
    print("  PR error:", json.dumps(pr)[:300])
    return False


# --------------------------------------------------------------- YuzeHao
def do_yuzehao():
    print("\n=== YuzeHao2023/Awesome-MCP-Servers ===")
    work, info = fork_and_clone("YuzeHao2023/Awesome-MCP-Servers", "yuzehao")
    if not work:
        return
    full, branch = info
    path = os.path.join(work, "README.md")
    lines = io.open(path, encoding="utf-8", errors="replace").read().split("\n")
    if "shadow1x88/doc2schema" in "\n".join(lines):
        print("  already present")
    else:
        try:
            start = next(i for i, l in enumerate(lines) if l.strip() == "# Community Servers")
        except StopIteration:
            print("  no Community Servers section"); return
        entry = f"- doc2schema — {REPO}"
        rx = re.compile(r"^- ([A-Za-z0-9])")
        target = None
        for i in range(start + 1, len(lines)):
            l = lines[i]
            if l.startswith("# "):
                break
            m = rx.match(l)
            if m and m.group(1).lower() > "d":
                target = i; break
        if target is None:
            target = next((i for i in range(start + 1, len(lines)) if lines[i].startswith("# ")), len(lines))
        lines.insert(target, entry)
        io.open(path, "w", encoding="utf-8", newline="\n").write("\n".join(lines))
        print("  inserted at line", target)
    if commit_push(work, branch, "Add doc2schema to Community Servers"):
        open_pr("YuzeHao2023/Awesome-MCP-Servers", f"{full}:{branch}")


# --------------------------------------------------------------- TensorBlock
def do_tensorblock():
    print("\n=== TensorBlock/awesome-mcp-servers ===")
    work, info = fork_and_clone("TensorBlock/awesome-mcp-servers", "tensorblock")
    if not work:
        return
    full, branch = info
    # find a docs/ category page that fits
    ls = sh(["git", "-C", work, "ls-tree", "-r", "--name-only", "HEAD"]).stdout.split("\n")
    docs = [p for p in ls if p.startswith("docs/") and p.endswith(".md")]
    print("  docs pages:", len(docs))
    prefer = [p for p in docs if any(k in p.lower() for k in ("document", "data", "extract", "knowledge", "productiv"))]
    cand = (prefer or [p for p in docs if "readme" not in p.lower()] or docs)
    target = cand[0] if cand else None
    print("  target page:", target)
    if not target:
        return
    path = os.path.join(work, target.replace("/", os.sep))
    txt = io.open(path, encoding="utf-8", errors="replace").read()
    if "shadow1x88/doc2schema" in txt:
        print("  already present")
    else:
        lines = txt.split("\n")
        entry = (f"- [doc2schema]({REPO}): Extract schema-valid JSON from messy documents with per-field "
                 f"confidence and source citations. Absent fields return null instead of being invented. "
                 f"Python stdlib only, runs offline. Install: `pip install doc2schema`.")
        # insert after the first bullet in the page, else at top after first heading
        idx = next((i for i, l in enumerate(lines) if l.strip().startswith("- [")), None)
        if idx is None:
            idx = next((i for i, l in enumerate(lines) if l.startswith("#")), 0) + 1
            lines.insert(idx, "")
            lines.insert(idx + 1, entry)
        else:
            lines.insert(idx + 1, entry)
        io.open(path, "w", encoding="utf-8", newline="\n").write("\n".join(lines))
        print("  inserted into", target)
    if commit_push(work, branch, "Add doc2schema to the MCP servers index"):
        open_pr("TensorBlock/awesome-mcp-servers", f"{full}:{branch}")


do_yuzehao()
do_tensorblock()
