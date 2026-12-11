import base64, json, os, subprocess, time, urllib.request, urllib.error

ROOT = r"C:\Users\JadaM\leadflow"
REPO = "shadow1x88/doc2schema"
API = "https://api.github.com"
WEB = os.path.join(ROOT, "web")
TOKEN = subprocess.run(["gh", "auth", "token"], capture_output=True, text=True).stdout.strip()


def api(method, path, payload=None, tries=5):
    url = path if path.startswith("http") else API + path
    for attempt in range(tries):
        data = json.dumps(payload).encode() if payload is not None else None
        req = urllib.request.Request(url, data=data, method=method, headers={
            "Authorization": "Bearer " + TOKEN, "Accept": "application/vnd.github+json",
            "Content-Type": "application/json", "User-Agent": "doc2schema-deploy"})
        try:
            with urllib.request.urlopen(req, timeout=90) as r:
                raw = r.read()
                return json.loads(raw) if raw else {}
        except urllib.error.HTTPError as e:
            body = e.read().decode("utf-8", "replace")
            if e.code in (502, 503, 504) and attempt < tries - 1:
                time.sleep(2 + attempt * 2); continue
            return {"_err": e.code, "_body": body[:500]}
        except Exception as e:
            if attempt < tries - 1:
                print(f"   retry {attempt+1} ({str(e)[:60]})"); time.sleep(2 + attempt * 2); continue
            return {"_err": str(e)[:300]}


webfiles = [(fn, os.path.join(WEB, fn)) for fn in sorted(os.listdir(WEB))
            if os.path.isfile(os.path.join(WEB, fn)) and not fn.endswith(".pyc")]

tree = []
for name, disk in webfiles:
    data = open(disk, "rb").read()
    b = api("POST", f"/repos/{REPO}/git/blobs",
            {"content": base64.b64encode(data).decode(), "encoding": "base64"})
    if "sha" not in b:
        print("blob fail", name, json.dumps(b)[:140]); continue
    tree.append({"path": name, "mode": "100644", "type": "blob", "sha": b["sha"]})
    print("blob", name, b["sha"][:8])

t = api("POST", f"/repos/{REPO}/git/trees", {"tree": tree})
if not t.get("sha"):
    raise SystemExit("tree failed: " + json.dumps(t)[:300])
print("tree", t["sha"][:8])

c = api("POST", f"/repos/{REPO}/git/commits",
        {"message": "GitHub Pages: static demo (client-side extractor + Stripe links)",
         "tree": t["sha"], "parents": []})
if not c.get("sha"):
    raise SystemExit("commit failed: " + json.dumps(c)[:300])
print("commit", c["sha"][:8])

ex = api("GET", f"/repos/{REPO}/git/ref/heads/gh-pages")
if ex.get("object"):
    r = api("PATCH", f"/repos/{REPO}/git/refs/heads/gh-pages", {"sha": c["sha"], "force": True})
else:
    r = api("POST", f"/repos/{REPO}/git/refs", {"ref": "refs/heads/gh-pages", "sha": c["sha"]})
print("ref:", json.dumps(r)[:160])

pg = api("POST", f"/repos/{REPO}/pages", {"source": {"branch": "gh-pages", "path": "/"}})
if pg.get("html_url"):
    print("PAGES URL:", pg["html_url"])
else:
    st = api("GET", f"/repos/{REPO}/pages")
    if st.get("html_url"):
        print("PAGES URL:", st["html_url"], "status:", st.get("status"))
    else:
        print("pages enable:", json.dumps(pg)[:300])
