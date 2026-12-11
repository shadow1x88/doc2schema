import io, json, os, subprocess, time, urllib.request, urllib.error

ROOT = r"C:\Users\JadaM\leadflow"
REPO = "shadow1x88/doc2schema"
API = "https://api.github.com"
TOKEN = subprocess.run(["gh", "auth", "token"], capture_output=True, text=True).stdout.strip()

MOJI = ("â€", "â†", "’", "“", "â€\x9d", "·", "", "•")


def repair(text):
    """Undo a utf8->latin1->utf8 double encode."""
    for _ in range(3):
        try:
            fixed = text.encode("cp1252", errors="strict").decode("utf-8", errors="strict")
        except Exception:
            try:
                fixed = text.encode("latin-1", errors="strict").decode("utf-8", errors="strict")
            except Exception:
                return text, False
        if fixed == text:
            break
        text = fixed
    return text, True


print("=== scanning + repairing ===")
changed = []
for dirpath, dirnames, filenames in os.walk(ROOT):
    dirnames[:] = [d for d in dirnames if d not in (".git", "venv", "out", "tools", "node_modules", "__pycache__")]
    for fn in filenames:
        if not fn.endswith((".html", ".md", ".js", ".py", ".json", ".yml", ".txt")):
            continue
        p = os.path.join(dirpath, fn)
        try:
            raw = open(p, "rb").read()
            text = raw.decode("utf-8")
        except Exception:
            continue
        if not any(m in text for m in MOJI):
            continue
        fixed, _ = repair(text)
        if fixed != text:
            io.open(p, "w", encoding="utf-8", newline="").write(fixed)
            changed.append(os.path.relpath(p, ROOT))
            print("  repaired:", os.path.relpath(p, ROOT))
print("changed:", len(changed))

# sanity
for p in [os.path.join(ROOT, "web", "index.html"), os.path.join(ROOT, "README.md")]:
    t = io.open(p, encoding="utf-8").read()
    print(" ", os.path.basename(p), "| em-dash:", "\u2014" in t, "| arrow:", "\u2192" in t,
          "| mojibake left:", any(m in t for m in MOJI))


# ---------------------------------------------------------------- redeploy gh-pages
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


print("\n=== redeploying gh-pages ===")
WEB = os.path.join(ROOT, "web")
files = [f for f in sorted(os.listdir(WEB)) if os.path.isfile(os.path.join(WEB, f))]
tree = []
for fn in files:
    data = open(os.path.join(WEB, fn), "rb").read()
    b = api("POST", f"/repos/{REPO}/git/blobs",
            {"content": __import__("base64").b64encode(data).decode(), "encoding": "base64"})
    if "sha" not in b:
        print("  blob fail", fn); continue
    tree.append({"path": fn, "mode": "100644", "type": "blob", "sha": b["sha"]})
    print("  blob", fn, b["sha"][:8])

ref = api("GET", f"/repos/{REPO}/git/ref/heads/gh-pages")
head_sha = (ref.get("object") or {}).get("sha")
base_tree = api("GET", f"/repos/{REPO}/git/commits/{head_sha}").get("tree", {}).get("sha")
t = api("POST", f"/repos/{REPO}/git/trees", {"base_tree": base_tree, "tree": tree})
print("tree:", t.get("sha", "?")[:8])
c = api("POST", f"/repos/{REPO}/git/commits",
        {"message": "Fix character encoding on the demo page", "tree": t["sha"], "parents": [head_sha]})
print("commit:", c.get("sha", "?")[:8])
api("PATCH", f"/repos/{REPO}/git/refs/heads/gh-pages", {"sha": c["sha"], "force": True})
api("POST", f"/repos/{REPO}/pages/builds")
for i in range(12):
    time.sleep(8)
    st = api("GET", f"/repos/{REPO}/pages")
    if st.get("status") == "built":
        print("pages built ->", st.get("html_url")); break
else:
    print("pages status:", api("GET", f"/repos/{REPO}/pages").get("status"))

# also push the repaired master
import subprocess as sp
local = sp.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
print("\n(master branch sync handled by scripts/push_via_api.py)")
