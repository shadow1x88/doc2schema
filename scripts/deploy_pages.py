import base64, json, os, subprocess

ROOT = r"C:\Users\JadaM\leadflow"
REPO = "shadow1x88/doc2schema"
WEB = os.path.join(ROOT, "web")


def gh(a):
    r = subprocess.run(["gh"] + a, capture_output=True, text=True)
    try:
        v = json.loads(r.stdout)
        return v if isinstance(v, dict) else {"_v": v}
    except Exception:
        return {"_rc": r.returncode, "_err": r.stderr[:400], "_out": r.stdout[:400]}


# 1) build a gh-pages branch containing the static site
print("=== building gh-pages branch ===")
entries = []
for fn in sorted(os.listdir(WEB)):
    disk = os.path.join(WEB, fn)
    if not os.path.isfile(disk):
        continue
    if fn.endswith((".pyc",)) or fn == ".DS_Store":
        continue
    data = open(disk, "rb").read()
    b = gh(["api", "-X", "POST", f"repos/{REPO}/git/blobs",
            "-f", f"content={base64.b64encode(data).decode()}", "-f", "encoding=base64"])
    if not b.get("sha"):
        print("  blob failed:", fn, json.dumps(b)[:160]); continue
    entries.append({"path": fn, "mode": "100644", "type": "blob", "sha": b["sha"]})
    print("  blob:", fn, b["sha"][:8])

args = ["api", "-X", "POST", f"repos/{REPO}/git/trees", "-f", "base_tree="]
# empty base tree -> use empty string
args = ["api", "-X", "POST", f"repos/{REPO}/git/trees"]
for i, e in enumerate(entries):
    args += ["-f", f"tree[{i}][path]={e['path']}",
             "-f", f"tree[{i}][mode]={e['mode']}",
             "-f", f"tree[{i}][type]={e['type']}",
             "-f", f"tree[{i}][sha]={e['sha']}"]
tree = gh(args)
if not tree.get("sha"):
    raise SystemExit("tree failed: " + json.dumps(tree)[:300])
print("tree:", tree["sha"][:8])

commit = gh(["api", "-X", "POST", f"repos/{REPO}/git/commits",
             "-f", "message=GitHub Pages: static demo (client-side extractor + Stripe links)",
             "-f", f"tree={tree['sha']}", "-f", "parents="])
if not commit.get("sha"):
    raise SystemExit("commit failed: " + json.dumps(commit)[:300])
print("commit:", commit["sha"][:8])

# create or update the gh-pages ref
existing = gh(["api", f"repos/{REPO}/git/ref/heads/gh-pages"])
if existing.get("object"):
    up = gh(["api", "-X", "PATCH", f"repos/{REPO}/git/refs/heads/gh-pages",
             "-f", f"sha={commit['sha']}", "-f", "force=true"])
    print("ref updated:", json.dumps(up)[:160])
else:
    cr = gh(["api", "-X", "POST", f"repos/{REPO}/git/refs", "-f", "ref=refs/heads/gh-pages", "-f", f"sha={commit['sha']}"])
    print("ref created:", json.dumps(cr)[:160])

# 2) enable Pages
pg = gh(["api", "-X", "POST", f"repos/{REPO}/pages", "-f", "source[branch]=gh-pages", "-f", "source[path]=/"])
print("pages enable:", json.dumps(pg)[:300])
if pg.get("html_url"):
    print("  PUBLIC URL:", pg["html_url"])
else:
    # maybe already enabled -> just report
    st = gh(["api", f"repos/{REPO}/pages"])
    print("  pages status:", json.dumps(st)[:300])
