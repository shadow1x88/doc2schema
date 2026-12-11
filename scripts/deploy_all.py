import base64, json, os, subprocess, urllib.request, urllib.error

ROOT = r"C:\Users\JadaM\leadflow"
REPO = "shadow1x88/doc2schema"
API = "https://api.github.com"
WEB = os.path.join(ROOT, "web")

TOKEN = subprocess.run(["gh", "auth", "token"], capture_output=True, text=True).stdout.strip()


def api(method, path, payload=None):
    url = path if path.startswith("http") else API + path
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(url, data=data, method=method, headers={
        "Authorization": "Bearer " + TOKEN,
        "Accept": "application/vnd.github+json",
        "Content-Type": "application/json",
        "User-Agent": "doc2schema-deploy",
    })
    try:
        with urllib.request.urlopen(req, timeout=90) as r:
            raw = r.read()
            return json.loads(raw) if raw else {}
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", "replace")
        try:
            return {"_err": e.code, "_body": body[:600]}
        except Exception:
            return {"_err": e.code}
    except Exception as e:
        return {"_err": str(e)[:300]}


def blob(disk):
    data = open(disk, "rb").read()
    return api("POST", f"/repos/{REPO}/git/blobs",
               {"content": base64.b64encode(data).decode(), "encoding": "base64"})


def make_tree(files, base_tree=None):
    tree = []
    for path, disk in files:
        b = blob(disk)
        if "sha" not in b:
            print("   blob FAIL", path, json.dumps(b)[:160]); continue
        tree.append({"path": path, "mode": "100644", "type": "blob", "sha": b["sha"]})
        print("   blob", path, b["sha"][:8])
    payload = {"tree": tree}
    if base_tree:
        payload["base_tree"] = base_tree
    t = api("POST", f"/repos/{REPO}/git/trees", payload)
    return t.get("sha"), t


def commit_tree(tree_sha, message, parents):
    c = api("POST", f"/repos/{REPO}/git/commits",
            {"message": message, "tree": tree_sha, "parents": parents})
    return c.get("sha"), c


def set_ref(branch, sha):
    ex = api("GET", f"/repos/{REPO}/git/ref/heads/{branch}")
    if ex.get("object"):
        return api("PATCH", f"/repos/{REPO}/git/refs/heads/{branch}", {"sha": sha, "force": True})
    return api("POST", f"/repos/{REPO}/git/refs", {"ref": f"refs/heads/{branch}", "sha": sha})


def sh(c):
    return subprocess.run(c, cwd=ROOT, capture_output=True, text=True)


# ---------------------------------------------------------------- master branch
print("=== master branch ===")
ref = api("GET", f"/repos/{REPO}/git/ref/heads/master")
remote_sha = (ref.get("object") or {}).get("sha")
local_head = sh(["git", "rev-parse", "HEAD"]).stdout.strip()
print("remote:", (remote_sha or "?")[:8], "local:", local_head[:8])

if remote_sha and remote_sha != local_head:
    names = [f for f in sh(["git", "diff", "--name-only", remote_sha, local_head]).stdout.split("\n") if f.strip()]
    files = []
    for n in names:
        disk = os.path.join(ROOT, n.replace("/", os.sep))
        if os.path.exists(disk):
            files.append((n, disk))
    base_tree = api("GET", f"/repos/{REPO}/git/commits/{remote_sha}").get("tree", {}).get("sha")
    tsha, terr = make_tree(files, base_tree)
    if tsha:
        msg = sh(["git", "log", "-1", "--pretty=%s", local_head]).stdout.strip() or "Update"
        csha, cerr = commit_tree(tsha, msg, [remote_sha])
        if csha:
            set_ref("master", csha)
            print("  committed:", csha[:8], "|", msg[:70])
            sh(["git", "update-ref", "refs/heads/master", csha])
        else:
            print("  commit failed:", json.dumps(cerr)[:250])
    else:
        print("  tree failed:", json.dumps(terr)[:250])
else:
    print("  in sync")

# ---------------------------------------------------------------- gh-pages
print("\n=== gh-pages (static demo site) ===")
webfiles = [(fn, os.path.join(WEB, fn)) for fn in sorted(os.listdir(WEB))
            if os.path.isfile(os.path.join(WEB, fn)) and not fn.endswith(".pyc")]
tsha, terr = make_tree(webfiles)
if tsha:
    csha, cerr = commit_tree(tsha, "GitHub Pages: static demo (client-side extractor + Stripe links)", [])
    if csha:
        set_ref("gh-pages", csha)
        print("  gh-pages commit:", csha[:8])
    else:
        print("  commit failed:", json.dumps(cerr)[:250])
else:
    print("  tree failed:", json.dumps(terr)[:250])

print("\n=== enable Pages ===")
pg = api("POST", f"/repos/{REPO}/pages", {"source": {"branch": "gh-pages", "path": "/"}})
if pg.get("html_url"):
    print("  URL:", pg["html_url"])
else:
    st = api("GET", f"/repos/{REPO}/pages")
    if st.get("html_url"):
        print("  already enabled:", st["html_url"], "| status:", st.get("status"))
    else:
        print("  enable response:", json.dumps(pg)[:300])

for f in ["README.md", "web/index.html", "web/heuristic.js"]:
    c = api("GET", f"/repos/{REPO}/contents/{f}")
    print("  ", f, "->", c.get("size"), "bytes")
