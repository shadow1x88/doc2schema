import io, json, os, re, subprocess, time, urllib.request, urllib.error, base64

ROOT = r"C:\Users\JadaM\leadflow"
REPO = "shadow1x88/doc2schema"
API = "https://api.github.com"
TOKEN = subprocess.run(["gh", "auth", "token"], capture_output=True, text=True).stdout.strip()

# runs of chars that only appear in mojibake
RUN = re.compile(r"[\u00a0-\u00ff\u2010-\u2044\u20a0-\u20bf\u2100-\u214f\u2190-\u21ff\u0152\u0153\u017d\u017e\u0160\u0161]+")


def fix(text):
    out, n = [], 0
    pos = 0
    for m in RUN.finditer(text):
        out.append(text[pos:m.start()])
        chunk = m.group(0)
        fixed = None
        for enc in ("cp1252", "latin-1"):
            try:
                cand = chunk.encode(enc, errors="strict").decode("utf-8", errors="strict")
                fixed = cand
                break
            except Exception:
                continue
        if fixed and fixed != chunk:
            n += 1
            out.append(fixed)
        else:
            out.append(chunk)
        pos = m.end()
    out.append(text[pos:])
    return "".join(out), n


print("=== repairing ===")
changed = []
for dirpath, dirnames, filenames in os.walk(ROOT):
    dirnames[:] = [d for d in dirnames if d not in (".git", "venv", "out", "tools", "node_modules", "__pycache__")]
    for fn in filenames:
        if not fn.endswith((".html", ".md", ".js", ".py", ".json", ".yml", ".txt")):
            continue
        p = os.path.join(dirpath, fn)
        try:
            text = open(p, "rb").read().decode("utf-8")
        except Exception:
            continue
        fixed, n = fix(text)
        if n and fixed != text:
            io.open(p, "w", encoding="utf-8", newline="").write(fixed)
            changed.append((os.path.relpath(p, ROOT), n))
            print(f"  {os.path.relpath(p, ROOT)}  ({n} sequences)")
print("files changed:", len(changed))

for p in [os.path.join(ROOT, "web", "index.html"), os.path.join(ROOT, "README.md")]:
    t = io.open(p, encoding="utf-8").read()
    print(" ", os.path.basename(p), "| em-dash:", "\u2014" in t, "| arrow:", "\u2192" in t,
          "| mid-dot:", "\u00b7" in t, "| residual-mojibake:", bool(RUN.search(t)))


# ---------------------------------------------------------------- redeploy pages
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


def deploy(branch, files, msg, with_base=True):
    tree = []
    for name, disk in files:
        data = open(disk, "rb").read()
        b = api("POST", f"/repos/{REPO}/git/blobs",
                {"content": base64.b64encode(data).decode(), "encoding": "base64"})
        if "sha" not in b:
            print("  blob fail", name); continue
        tree.append({"path": name, "mode": "100644", "type": "blob", "sha": b["sha"]})
    payload = {"tree": tree}
    ref = api("GET", f"/repos/{REPO}/git/ref/heads/{branch}")
    head_sha = (ref.get("object") or {}).get("sha")
    if with_base and head_sha:
        payload["base_tree"] = api("GET", f"/repos/{REPO}/git/commits/{head_sha}").get("tree", {}).get("sha")
    t = api("POST", f"/repos/{REPO}/git/trees", payload)
    if not t.get("sha"):
        print("  tree fail", json.dumps(t)[:200]); return
    c = api("POST", f"/repos/{REPO}/git/commits",
            {"message": msg, "tree": t["sha"], "parents": [head_sha] if head_sha else []})
    if not c.get("sha"):
        print("  commit fail", json.dumps(c)[:200]); return
    api("PATCH", f"/repos/{REPO}/git/refs/heads/{branch}", {"sha": c["sha"], "force": True})
    print(f"  {branch}: tree {t['sha'][:8]} commit {c['sha'][:8]}")


print("\n=== redeploy gh-pages ===")
WEB = os.path.join(ROOT, "web")
webfiles = [(f, os.path.join(WEB, f)) for f in sorted(os.listdir(WEB))
            if os.path.isfile(os.path.join(WEB, f))]
deploy("gh-pages", webfiles, "Fix character encoding on the demo page")
api("POST", f"/repos/{REPO}/pages/builds")
for i in range(12):
    time.sleep(8)
    st = api("GET", f"/repos/{REPO}/pages")
    if st.get("status") == "built":
        print("pages built ->", st.get("html_url")); break
else:
    print("pages status:", api("GET", f"/repos/{REPO}/pages").get("status"))

print("\n=== sync master ===")
remote = api("GET", f"/repos/{REPO}/git/ref/heads/master").get("object", {}).get("sha")
local = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
print("  remote:", (remote or "?")[:8], "local:", local[:8], "(master sync via push_via_api.py)")
