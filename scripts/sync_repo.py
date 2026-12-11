import base64, json, os, subprocess, time, urllib.request, urllib.error

ROOT = r"C:\Users\JadaM\leadflow"
REPO = "shadow1x88/doc2schema"
API = "https://api.github.com"
TOKEN = subprocess.run(["gh", "auth", "token"], capture_output=True, text=True).stdout.strip()
SKIP_DIRS = {".git", "venv", "out", "tools", "node_modules", "__pycache__", ".github_work"}
SKIP_EXT = (".pyc", ".log", ".tgz", ".exe", ".png", ".jpg", ".db", ".db-shm", ".db-wal")


def api(method, path, payload=None, tries=6):
    url = path if path.startswith("http") else API + path
    for a in range(tries):
        data = json.dumps(payload).encode() if payload is not None else None
        req = urllib.request.Request(url, data=data, method=method, headers={
            "Authorization": "Bearer " + TOKEN, "Accept": "application/vnd.github+json",
            "Content-Type": "application/json", "User-Agent": "d2s"})
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                raw = r.read()
                return json.loads(raw) if raw else {}
        except urllib.error.HTTPError as e:
            body = e.read().decode("utf-8", "replace")
            if e.code in (502, 503, 504) and a < tries - 1:
                time.sleep(2 + a * 2); continue
            return {"_err": e.code, "_body": body[:400]}
        except Exception as e:
            if a < tries - 1:
                time.sleep(2 + a * 2); continue
            return {"_err": str(e)[:250]}


def all_files():
    out = []
    for dp, dn, fn in os.walk(ROOT):
        dn[:] = [d for d in dn if d not in SKIP_DIRS]
        for f in fn:
            if f.endswith(SKIP_EXT) or f.startswith("."):
                continue
            p = os.path.join(dp, f)
            rel = os.path.relpath(p, ROOT).replace(os.sep, "/")
            if rel.startswith("out/") or rel.startswith("tools/"):
                continue
            out.append((rel, p))
    return sorted(out)


def push_branch(branch, files, msg, base_tree=None):
    tree = []
    for rel, disk in files:
        data = open(disk, "rb").read()
        b = api("POST", f"/repos/{REPO}/git/blobs",
                {"content": base64.b64encode(data).decode(), "encoding": "base64"})
        if "sha" not in b:
            print("   blob FAIL", rel, json.dumps(b)[:120]); continue
        tree.append({"path": rel, "mode": "100644", "type": "blob", "sha": b["sha"]})
    payload = {"tree": tree}
    if base_tree:
        payload["base_tree"] = base_tree
    t = api("POST", f"/repos/{REPO}/git/trees", payload)
    if not t.get("sha"):
        print("   tree FAIL", json.dumps(t)[:200]); return None
    ref = api("GET", f"/repos/{REPO}/git/ref/heads/{branch}")
    head = (ref.get("object") or {}).get("sha")
    parents = [head] if head else []
    c = api("POST", f"/repos/{REPO}/git/commits", {"message": msg, "tree": t["sha"], "parents": parents})
    if not c.get("sha"):
        print("   commit FAIL", json.dumps(c)[:200]); return None
    if head:
        api("PATCH", f"/repos/{REPO}/git/refs/heads/{branch}", {"sha": c["sha"], "force": True})
    else:
        api("POST", f"/repos/{REPO}/git/refs", {"ref": f"refs/heads/{branch}", "sha": c["sha"]})
    print(f"   {branch}: {len(tree)} files -> tree {t['sha'][:8]} commit {c['sha'][:8]}")
    return c["sha"]


print("=== master ===")
remote = api("GET", f"/repos/{REPO}/git/ref/heads/master")
rsha = (remote.get("object") or {}).get("sha")
rtree = api("GET", f"/repos/{REPO}/git/commits/{rsha}").get("tree", {}).get("sha") if rsha else None
files = all_files()
print("   files on disk:", len(files), "| remote tree:", (rtree or "?")[:8])
push_branch("master", files, "Sync: encoding fixes + deploy scripts", rtree)

print("\n=== gh-pages ===")
WEB = os.path.join(ROOT, "web")
web = [(f, os.path.join(WEB, f)) for f in sorted(os.listdir(WEB))
       if os.path.isfile(os.path.join(WEB, f)) and not f.endswith(SKIP_EXT)]
pref = api("GET", f"/repos/{REPO}/git/ref/heads/gh-pages")
psha = (pref.get("object") or {}).get("sha")
ptree = api("GET", f"/repos/{REPO}/git/commits/{psha}").get("tree", {}).get("sha") if psha else None
push_branch("gh-pages", web, "Rebuild static demo site", ptree)
api("POST", f"/repos/{REPO}/pages/builds")
for i in range(12):
    time.sleep(8)
    st = api("GET", f"/repos/{REPO}/pages")
    if st.get("status") == "built":
        print("   pages built ->", st.get("html_url")); break
else:
    print("   pages status:", api("GET", f"/repos/{REPO}/pages").get("status"))

print("\n=== verify remote bytes ===")
import urllib.request as u2
for path in ["web/index.html", "README.md"]:
    req = u2.Request(f"https://raw.githubusercontent.com/shadow1x88/doc2schema/master/{path}",
                      headers={"User-Agent": "x"})
    d = u2.urlopen(req, timeout=60).read()
    print(f"   {path}: em-dash={d.count(bytes([0xe2,0x80,0x94]))} arrow={d.count(bytes([0xe2,0x86,0x92]))} mojibake={d.count(bytes([0xc3,0xa2,0xe2,0x82,0xac]))}")
