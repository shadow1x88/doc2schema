import base64, json, os, subprocess

ROOT = r"C:\Users\JadaM\leadflow"


def gh(a):
    r = subprocess.run(["gh"] + a, capture_output=True, text=True)
    try:
        v = json.loads(r.stdout)
        return v if isinstance(v, dict) else {"_v": v}
    except Exception:
        return {"_rc": r.returncode, "_err": r.stderr[:400], "_out": r.stdout[:400]}


def sh(c):
    return subprocess.run(c, cwd=ROOT, capture_output=True, text=True)


# revert remote to https (gh auth setup-git provides the credential)
sh(["git", "remote", "set-url", "origin", "https://github.com/shadow1x88/doc2schema.git"])

repo = "shadow1x88/doc2schema"
head = sh(["git", "rev-parse", "HEAD"]).stdout.strip()
base = sh(["git", "rev-parse", "HEAD~1"]).stdout.strip()
print("base commit:", base)

# what's in the new commit?
files = sh(["git", "diff", "--name-only", base, head]).stdout.split()
print("changed files:", files)

base_tree = gh(["api", f"repos/{repo}/git/commits/{base}", "--jq", ".tree.sha"]).get("_out", "").strip()
if not base_tree:
    raise SystemExit("could not resolve base tree")
print("base tree:", base_tree)

entries = []
for f in files:
    if not f:
        continue
    disk = os.path.join(ROOT, f.replace("/", os.sep))
    if not os.path.exists(disk):
        print("  skip (deleted):", f)
        continue
    data = open(disk, "rb").read()
    b = gh(["api", "-X", "POST", f"repos/{repo}/git/blobs",
            "-f", f"content={base64.b64encode(data).decode()}", "-f", "encoding=base64"])
    if not b.get("sha"):
        print("  blob failed:", f, json.dumps(b)[:200])
        continue
    entries.append({"path": f, "mode": "100644", "type": "blob", "sha": b["sha"]})
    print("  blob:", f, b["sha"][:8])

if not entries:
    raise SystemExit("nothing to push")

tree = gh(["api", "-X", "POST", f"repos/{repo}/git/trees",
           "-f", f"base_tree={base_tree}", "-f", f"tree={json.dumps(entries)}"])
if not tree.get("sha"):
    raise SystemExit("tree failed: " + json.dumps(tree)[:400])
print("new tree:", tree["sha"][:8])

commit = gh(["api", "-X", "POST", f"repos/{repo}/git/commits",
             "-f", f"message=README: distribution links, free-tier section; add registry publish + PR scripts",
             "-f", f"tree={tree['sha']}", "-f", f"parents={base}"])
if not commit.get("sha"):
    raise SystemExit("commit failed: " + json.dumps(commit)[:400])
print("commit:", commit["sha"][:8])

ref = gh(["api", "-X", "PATCH", f"repos/{repo}/git/refs/heads/master", "-f", f"sha={commit['sha']}", "-f", "force=false"])
print("ref update:", json.dumps(ref)[:200])

# verify
chk = gh(["api", f"repos/{repo}/contents/README.md"])
print("README now:", chk.get("sha", "?")[:8], chk.get("size"), "bytes")
