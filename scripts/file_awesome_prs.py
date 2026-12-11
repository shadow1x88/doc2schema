import io, json, os, re, subprocess, sys, urllib.request

REPO_URL = "https://github.com/shadow1x88/doc2schema"
GH_UID = subprocess.run(["gh", "api", "users/shadow1x88", "--jq", ".id"],
                         capture_output=True, text=True).stdout.strip() or "0"

DESC = ("Extract schema-valid JSON from messy documents, with per-field confidence and "
        "source citations. Absent fields come back null instead of being invented. "
        "Python standard library only; runs fully offline with a built-in heuristic extractor.")
DESC_WONG = ("Extract schema-valid JSON from messy documents, with per-field confidence and "
              "source citations. Absent fields come back null instead of being invented. "
              "Python standard library only; runs fully offline with a built-in heuristic "
              "extractor, so there is no API key required.")


def run(cmd, cwd=None):
    return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)


def insert(path, mode):
    txt = io.open(path, encoding="utf-8", errors="replace").read()
    lines = txt.split("\n")
    if "doc2schema" in txt:
        print(f"  already present, skipping {path}")
        return False
    if mode == "wong2":
        # find '## Community Servers'
        try:
            start = next(i for i, l in enumerate(lines) if l.strip() == "## Community Servers")
        except StopIteration:
            print("  no Community Servers section"); return False
        entry = f"- **[doc2schema]({REPO_URL})** - {DESC_WONG}"
        name_rx = re.compile(r"^- \*\*\[([^\]]+)\]")
        # find first community entry that sorts after doc2schema
        target = None
        for i in range(start + 1, len(lines)):
            l = lines[i]
            if l.startswith("## "):
                break
            m = name_rx.match(l)
            if m:
                nm = re.sub(r"[^a-z0-9]", "", m.group(1).lower())
                if nm > "doc2schema":
                    target = i
                    break
        if target is None:
            # append at end of section
            target = next((i for i in range(start + 1, len(lines)) if lines[i].startswith("## ")), len(lines))
        lines.insert(target, entry)
    else:  # appcypher
        try:
            h = next(i for i, l in enumerate(lines) if "document-processing" in l and l.startswith("## "))
        except StopIteration:
            print("  no document-processing section"); return False
        entry = (f'- <img src="https://avatars.githubusercontent.com/u/{GH_UID}?s=200&v=4" height="14"/> '
                 f'[doc2schema]({REPO_URL}) - {DESC}')
        # insert after the first '- <img' entry line in the section, keeping alpha order
        ins = None
        for i in range(h + 1, len(lines)):
            l = lines[i]
            if l.startswith("## "):
                break
            if l.strip().startswith("- <img"):
                m = re.search(r"\[([^\]]+)\]", l)
                nm = (m.group(1) if m else "").lower()
                if nm > "doc2schema":
                    ins = i
                    break
                if ins is None:
                    ins = i + 1
        if ins is None:
            ins = h + 2
        lines.insert(ins, entry)
    io.open(path, "w", encoding="utf-8", newline="\n").write("\n".join(lines))
    print(f"  inserted into {os.path.basename(path)} at line {ins if mode=='appcypher' else target}")
    return True


TARGETS = [
    ("wong2/awesome-mcp-servers", "wong2", "wong2"),
    ("appcypher/awesome-mcp-servers", "appcypher", "appcypher"),
]

BODIES = {
    "wong2": "Adds **doc2schema** — an MCP server that extracts schema-valid JSON from messy documents and cites the source line for every value.\n\n"
             "- Keys come from your JSON Schema, not the model\n"
             "- Absent fields return `null` and are listed explicitly (no invented values)\n"
             "- Type coercion (`\"$1,234.50\"` -> `1234.5`)\n"
             "- Every value carries its source line + a confidence score\n\n"
             "Python standard library only, no dependencies. Runs fully offline with a built-in heuristic extractor, so there is no API key required.\n\n"
             "https://github.com/shadow1x88/doc2schema",
    "appcypher": "Adds **doc2schema** to Document Processing — an MCP server that extracts schema-valid JSON from messy documents and cites the source line for every value.\n\n"
             "- Keys come from your JSON Schema, not the model\n"
             "- Absent fields return `null` and are listed explicitly (no invented values)\n"
             "- Every value carries its source line + a confidence score\n\n"
             "Python standard library only, no dependencies, and it runs fully offline with a built-in heuristic extractor.\n\n"
             "https://github.com/shadow1x88/doc2schema",
}

for repo, mode, folder in TARGETS:
    print(f"\n=== {repo} ===")
    fork = run(["gh", "repo", "fork", repo, "--clone=false"])
    if fork.returncode != 0 and "already exists" not in (fork.stderr + fork.stdout):
        print("  fork failed:", (fork.stderr or fork.stdout)[:200]); continue
    owner, name = repo.split("/")
    workdir = os.path.join(os.environ.get("TEMP", "/tmp"), f"fork-{folder}")
    if os.path.isdir(workdir):
        run(["git", "-C", workdir, "fetch", "--all", "--prune"])
    else:
        r = run(["git", "clone", "--depth", "1", f"https://github.com/shadow1x88/{name}.git", workdir])
        if r.returncode != 0:
            print("  clone failed:", (r.stderr or "")[:200]); continue
    run(["git", "-C", workdir, "checkout", "-b", "add/doc2schema"])
    if not insert(os.path.join(workdir, "README.md"), mode):
        continue
    c = run(["git", "-C", workdir, "add", "README.md"])
    c = run(["git", "-C", workdir, "-c", "user.name=Veritas Inc",
             "-c", "user.email=medusasplumbing@gmail.com",
             "commit", "-m", f"Add doc2schema to awesome MCP servers list"])
    p = run(["git", "-C", workdir, "push", "-u", "origin", "add/doc2schema"])
    if p.returncode != 0:
        print("  push failed:", (p.stderr or "")[:250]); continue
    pr = run(["gh", "pr", "create", "--repo", repo, "--head", f"shadow1x88:add/doc2schema",
              "--title", "Add doc2schema: MCP server for schema-valid JSON extraction with source citations",
              "--body", BODIES[mode]])
    print("  PR:", (pr.stdout or pr.stderr).strip()[:400])
