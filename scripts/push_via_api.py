import base64, json, os, subprocess

ROOT = r"C:\Users\JadaM\leadflow"
REPO = "shadow1x88/doc2schema"


def gh(a):
    r = subprocess.run(["gh"] + a, capture_output=True, text=True)
    try:
        v = json.loads(r.stdout)
        return v if isinstance(v, dict) else {"_v": v}
    except Exception:
        return {"_rc": r.returncode, "_err": r.stderr[:400], "_out": r.stdout[:400]}


def sh(c):
    return subprocess.run(c, cwd=ROOT, capture_output=True, text=True)


# remote HEAD
ref = gh(["api", f"repos/{REPO}/git/ref/heads/master"])
remote_sha = (ref.get("object") or {}).get("sha")
if not remote_sha:
    raise SystemExit("cannot read remote master: " + json.dumps(ref)[:200])
local_head = sh(["git", "rev-parse", "HEAD"]).stdout.strip()
print("remote HEAD:", remote_sha[:8], " local HEAD:", local_head[:8])

if remote_sha == local_head:
    print("already in sync"); raise SystemExit(0)

files = [f for f in sh(["git", "diff", "--name-only", remote_sha, local_head]).stdout.split("\n") if f.strip()]
print("files to push:", files)

base_tree = gh(["api", f"repos/{REPO}/git/commits/{remote_sha}", "--jq", ".tree.sha"]).get("_out", "").strip()
if not base_tree:
    raise SystemExit("no base tree")
print("base tree:", base_tree[:8])

entries = []
for f in files:
    disk = os.path.join(ROOT, f.replace("/", os.sep))
    if not os.path.exists(disk):
        print("  (deleted)", f); continue
    data = open(disk, "rb").read()
    b = gh(["api", "-X", "POST", f"repos/{REPO}/git/blobs",
            "-f", f"content={base64.b64encode(data).decode()}", "-f", "encoding=base64"])
    if not b.get("sha"):
        print("  blob FAILED:", f, json.dumps(b)[:200]); continue
    entries.append({"path": f, "mode": "100644", "type": "blob", "sha": b["sha"]})
    print("  blob ok:", f, b["sha"][:8])

if not entries:
    raise SystemExit("nothing to push")

# tree: use gh's indexed form params (a JSON string in -f is rejected by the API)
tree_args = ["api", "-X", "POST", f"repos/{REPO}/git/trees", "-f", f"base_tree={base_tree}"]
for i, e in enumerate(entries):
    tree_args += [f"-f", f"tree[{i}][path]={e['path']}",
                  "-f", f"tree[{i}][mode]={e['mode']}",
                  "-f", f"tree[{i}][type]={e['type']}",
                  "-f", f"tree[{i}][sha]={e['sha']}"]
tree = gh(tree_args)
if not tree.get("sha"):
    raise SystemExit("tree failed: " + json.dumps(tree)[:300])
print("new tree:", tree["sha"][:8])

msg = sh(["git", "log", "-1", "--pretty=%s", local_head]).stdout.strip() or "Update"
commit = gh(["api", "-X", "POST", f"repos/{REPO}/git/commits",
             "-f", f"message={msg}", "-f", f"tree={tree['sha']}", "-f", f"parents={remote_sha}"])
if not commit.get("sha"):
    raise SystemExit("commit failed: " + json.dumps(commit)[:300])
print("commit:", commit["sha"][:8], "|", msg[:70])

up = gh(["api", "-X", "PATCH", f"repos/{REPO}/git/refs/heads/master", "-f", f"sha={commit['sha']}"])
print("ref:", json.dumps(up)[:160])

for f in ["README.md", "web/index.html", "web/heuristic.js"]:
    c = gh(["api", f"repos/{REPO}/contents/{f}"])
    print("  ", f, "->", c.get("size"), "bytes")

# keep local git in sync with what the API created
sh(["git", "update-ref", "refs/heads/master", commit["sha"]])
print("local master now:", sh(["git", "rev-parse", "--short", "HEAD"]).stdout.strip())
