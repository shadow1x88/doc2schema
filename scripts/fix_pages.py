import base64, json, os, subprocess, time, urllib.request, urllib.error

REPO = "shadow1x88/doc2schema"
API = "https://api.github.com"
TOKEN = subprocess.run(["gh", "auth", "token"], capture_output=True, text=True).stdout.strip()


def api(method, path, payload=None, tries=5):
    url = path if path.startswith("http") else API + path
    for a in range(tries):
        data = json.dumps(payload).encode() if payload is not None else None
        req = urllib.request.Request(url, data=data, method=method, headers={
            "Authorization": "Bearer " + TOKEN, "Accept": "application/vnd.github+json",
            "Content-Type": "application/json", "User-Agent": "d2s"})
        try:
            with urllib.request.urlopen(req, timeout=90) as r:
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


# .nojekyll so the raw files are served as-is
b = api("POST", f"/repos/{REPO}/git/blobs", {"content": "", "encoding": "utf-8"})
print("nojekyll blob:", b.get("sha", "?")[:8])
sha = b.get("sha")

ref = api("GET", f"/repos/{REPO}/git/ref/heads/gh-pages")
head_sha = (ref.get("object") or {}).get("sha")
base_tree = api("GET", f"/repos/{REPO}/git/commits/{head_sha}").get("tree", {}).get("sha")

t = api("POST", f"/repos/{REPO}/git/trees", {
    "base_tree": base_tree,
    "tree": [{"path": ".nojekyll", "mode": "100644", "type": "blob", "sha": sha}]})
print("tree:", t.get("sha", "?")[:8], json.dumps(t)[:120] if not t.get("sha") else "")

c = api("POST", f"/repos/{REPO}/git/commits",
        {"message": "Add .nojekyll so Pages serves the static site as-is",
         "tree": t["sha"], "parents": [head_sha]})
print("commit:", c.get("sha", "?")[:8])
api("PATCH", f"/repos/{REPO}/git/refs/heads/gh-pages", {"sha": c["sha"], "force": True})

# retrigger a build
api("POST", f"/repos/{REPO}/pages/builds")
print("build requested")
for i in range(10):
    time.sleep(8)
    st = api("GET", f"/repos/{REPO}/pages")
    print(f"  status={st.get('status')}")
    if st.get("status") == "built":
        break
