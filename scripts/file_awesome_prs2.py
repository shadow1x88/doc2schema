import json, os, re, subprocess, sys, io

REPO_URL = "https://github.com/shadow1x88/doc2schema"

def gh(args, check=True):
    r = subprocess.run(["gh"] + args, capture_output=True, text=True)
    return r.returncode, r.stdout, r.stderr

def gh_json(args):
    rc, out, err = gh(args)
    try:
        v = json.loads(out)
        return v if isinstance(v, dict) else {"_value": v}
    except Exception:
        return {"_rc": rc, "_out": out[:400], "_err": err[:400]}

uid = gh_json(["api", "users/shadow1x88", "--jq", ".id"]).get("id") or "0"
print("github uid:", uid)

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


def make_fork(upstream, fork_name):
    rc, out, err = gh(["repo", "fork", upstream, "--clone=false"])
    blob = (out + err).lower()
    if rc != 0 and "already exists" not in blob:
        # try REST with a custom name
        j = gh_json(["api", "-X", "POST", f"repos/{upstream}/forks", "-f", f"name={fork_name}"])
        if j.get("full_name"):
            print(f"  forked via REST -> {j['full_name']}")
            return j["full_name"]
        print("  fork failed:", blob[:200]); return None
    # already forked (or just forked) -> ensure the name is right
    owner, name = upstream.split("/")
    base = f"shadow1x88/{name}"
    if fork_name and fork_name != name:
        j = gh_json(["api", "repos/" + base])
        if j.get("full_name"):
            j2 = gh_json(["api", "-X", "PATCH", f"repos/{base}", "-f", f"name={fork_name}"])
            if j2.get("full_name"):
                print(f"  renamed fork -> {j2['full_name']}")
                return j2["full_name"]
    print(f"  fork -> {base}")
    return base


def insert(path, mode):
    txt = io.open(path, encoding="utf-8", errors="replace").read()
    if "shadow1x88/doc2schema" in txt:
        print("  already present"); return False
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
            if m:
                nm = re.sub(r"[^a-z0-9]", "", m.group(1).lower())
                if nm > "doc2schema":
                    target = i; break
        if target is None:
            target = next((i for i in range(start + 1, len(lines)) if lines[i].startswith("## ")), len(lines))
        lines.insert(target, entry)
        print(f"  inserted wong2 at line {target}")
    else:
        h = next((i for i, l in enumerate(lines) if "document-processing" in l.lower() and l.startswith("##")), None)
        if h is None:
            print("  no document-processing section"); return False
        entry = (f'- <img src="https://avatars.githubusercontent.com/u/{uid}?s=200&v=4" height="14"/> '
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
        print(f"  inserted appcypher at line {ins}")
    io.open(path, "w", encoding="utf-8", newline="\n").write("\n".join(lines))
    return True


def do_pr(upstream, fork_name, mode, branch):
    print(f"\n=== {upstream} ===")
    full = make_fork(upstream, fork_name)
    if not full:
        return
    work = os.path.join(os.environ.get("TEMP", "/tmp"), f"fork-{mode}")
    if os.path.isdir(work):
        subprocess.run(["git", "-C", work, "fetch", "--all", "--prune"], capture_output=True)
    else:
        r = subprocess.run(["git", "clone", "--depth", "1", f"https://github.com/{full}.git", work],
                           capture_output=True, text=True)
        if r.returncode != 0:
            print("  clone failed:", r.stderr[:200]); return
    subprocess.run(["git", "-C", work, "checkout", "-B", branch], capture_output=True)
    if not insert(os.path.join(work, "README.md"), mode):
        return
    subprocess.run(["git", "-C", work, "add", "README.md"], capture_output=True)
    subprocess.run(["git", "-C", work, "-c", "user.name=Veritas Inc",
                    "-c", "user.email=medusasplumbing@gmail.com", "commit", "-m",
                    f"Add doc2schema to awesome MCP servers list"], capture_output=True)
    p = subprocess.run(["git", "-C", work, "push", "origin", branch], capture_output=True, text=True)
    if p.returncode != 0:
        print("  push failed:", p.stderr[:250]); return
    pr = gh_json(["api", "-X", "POST", f"repos/{upstream}/pulls",
                  "-f", "title=Add doc2schema: MCP server for schema-valid JSON extraction with source citations",
                  "-f", f"head=shadow1x88:{branch}", "-f", "base=main", "-f", f"body={BODY}"])
    if pr.get("html_url"):
        print("  PR:", pr["html_url"])
    else:
        print("  PR ERROR:", json.dumps(pr)[:400])


do_pr("wong2/awesome-mcp-servers", "awesome-mcp-servers", "wong2", "add/doc2schema")
do_pr("appcypher/awesome-mcp-servers", "awesome-mcp-servers-appcypher", "appcypher", "add/doc2schema")
