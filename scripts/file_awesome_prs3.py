import json, os, re, subprocess, io

REPO_URL = "https://github.com/shadow1x88/doc2schema"
UID = "268001869"
TEMP = os.environ.get("TEMP", "/tmp")

def gh(args):
    r = subprocess.run(["gh"] + args, capture_output=True, text=True)
    return r.returncode, r.stdout, r.stderr

def ghj(args):
    rc, out, err = gh(args)
    try:
        v = json.loads(out)
        return v if isinstance(v, dict) else {"_v": v}
    except Exception:
        return {"_rc": rc, "_out": out[:300], "_err": err[:300]}

DESC = ("Extract schema-valid JSON from messy documents, with per-field confidence and source "
        "citations. Absent fields come back null instead of being invented. Python standard "
        "library only; runs fully offline with a built-in heuristic extractor.")
BODY = ("Adds **doc2schema** — an MCP server that extracts schema-valid JSON from messy "
        "documents and cites the source line for every value.\n\n"
        "- Keys come from your JSON Schema, not the model\n"
        "- Absent fields return `null` and are listed explicitly (no invented values)\n"
        "- Type coercion (`\"$1,234.50\"` -> `1234.5`)\n"
        "- Every value carries its source line + a confidence score\n\n"
        "Python standard library only, no dependencies. Runs fully offline with a built-in "
        "heuristic extractor, so there is no API key required.\n\n"
        "https://github.com/shadow1x88/doc2schema")


def shell(cmd, cwd=None):
    return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)


# ---------------------------------------------------------------- 1. cleanup bad fork
print("=== cleanup duplicate fork ===")
j = ghj(["api", "repos/shadow1x88/awesome-mcp-servers-appcypher"])
parent = (j.get("parent") or {}).get("full_name")
print("  current parent:", parent)
if parent == "wong2/awesome-mcp-servers":
    rc, out, err = gh(["repo", "delete", "shadow1x88/awesome-mcp-servers-appcypher", "--yes"])
    print("  delete rc=", rc, (out + err)[:160])
    if rc != 0:
        gh(["api", "-X", "PATCH", "repos/shadow1x88/awesome-mcp-servers-appcypher",
            "-f", "name=awesome-mcp-servers-tmp"])

# ---------------------------------------------------------------- 2. real appcypher fork
print("\n=== fork appcypher (named) ===")
j = ghj(["api", "-X", "POST", "repos/appcypher/awesome-mcp-servers/forks",
          "-f", "name=awesome-mcp-servers-appcypher"])
fork_full = j.get("full_name")
if not fork_full:
    # maybe it already exists
    j2 = ghj(["api", "repos/shadow1x88/awesome-mcp-servers-appcypher"])
    fork_full = j2.get("full_name") if (j2.get("parent") or {}).get("full_name") == "appcypher/awesome-mcp-servers" else None
    print("  REST fork:", json.dumps(j)[:250])
print("  fork:", fork_full, "parent:", (j.get("parent") or {}).get("full_name"))

# ---------------------------------------------------------------- helpers
def insert(path, mode):
    txt = io.open(path, encoding="utf-8", errors="replace").read()
    if "shadow1x88/doc2schema" in txt:
        print("  already present in file"); return False
    lines = txt.split("\n")
    if mode == "wong2":
        start = next((i for i, l in enumerate(lines) if l.strip() == "## Community Servers"), None)
        if start is None:
            print("  no Community Servers"); return False
        entry = f"- **[doc2schema]({REPO_URL})** - {DESC}"
        rx = re.compile(r"^- \*\*\[([^\]]+)\]")
        target = None
        for i in range(start + 1, len(lines)):
            l = lines[i]
            if l.startswith("## "):
                break
            m = rx.match(l)
            if m and re.sub(r"[^a-z0-9]", "", m.group(1).lower()) > "doc2schema":
                target = i; break
        if target is None:
            target = next((i for i in range(start + 1, len(lines)) if lines[i].startswith("## ")), len(lines))
        lines.insert(target, entry)
        where = target
    else:
        h = next((i for i, l in enumerate(lines)
                  if "document-processing" in l.lower() and l.lstrip().startswith("#")), None)
        if h is None:
            print("  no document-processing section"); return False
        entry = (f'- <img src="https://avatars.githubusercontent.com/u/{UID}?s=200&v=4" height="14"/> '
                 f'[doc2schema]({REPO_URL}) - {DESC}')
        ins = None
        for i in range(h + 1, len(lines)):
            l = lines[i]
            if l.startswith("## "):
                break
            if l.strip().startswith("- <img"):
                m = re.search(r"\[([^\]]+)\]", l)
                nm = (m.group(1) if m else "").lower()
                if nm > "doc2schema":
                    ins = i; break
                if ins is None:
                    ins = i + 1
        if ins is None:
            ins = h + 2
        lines.insert(ins, entry)
        where = ins
    io.open(path, "w", encoding="utf-8", newline="\n").write("\n".join(lines))
    print(f"  inserted at line {where}")
    return True


def do_pr(upstream, fork_full, mode, branch, workdir):
    print(f"\n=== {upstream}  (fork {fork_full}) ===")
    if os.path.isdir(workdir):
        shell(["git", "-C", workdir, "fetch", "--all", "--prune"])
    else:
        r = shell(["git", "clone", "--depth", "1", f"https://github.com/{fork_full}.git", workdir])
        if r.returncode != 0:
            print("  clone failed:", r.stderr[:200]); return
    shell(["git", "-C", workdir, "checkout", "-B", branch])
    if not insert(os.path.join(workdir, "README.md"), mode):
        return
    shell(["git", "-C", workdir, "add", "README.md"])
    shell(["git", "-C", workdir, "-c", "user.name=Veritas Inc",
           "-c", "user.email=medusasplumbing@gmail.com", "commit", "-m",
           "Add doc2schema to awesome MCP servers list"])
    p = shell(["git", "-C", workdir, "push", "origin", branch])
    if p.returncode != 0:
        print("  push failed:", p.stderr[:250]); return
    pr = ghj(["api", "-X", "POST", f"repos/{upstream}/pulls",
              "-f", "title=Add doc2schema: MCP server for schema-valid JSON extraction with source citations",
              "-f", f"head=shadow1x88:{branch}", "-f", "base=main", "-f", f"body={BODY}"])
    print("  PR:", pr.get("html_url") or json.dumps(pr)[:400])


do_pr("wong2/awesome-mcp-servers", "shadow1x88/awesome-mcp-servers", "wong2",
      "add/doc2schema", os.path.join(TEMP, "fork-wong2"))
if fork_full:
    do_pr("appcypher/awesome-mcp-servers", fork_full, "appcypher",
          "add/doc2schema", os.path.join(TEMP, "fork-appcypher2"))
