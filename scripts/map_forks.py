import json, subprocess

def gh(a):
    r = subprocess.run(["gh"] + a, capture_output=True, text=True)
    try:
        v = json.loads(r.stdout)
        return v if isinstance(v, dict) else {"_v": v}
    except Exception:
        return {"_rc": r.returncode, "_err": r.stderr[:250], "_out": r.stdout[:250]}

print("=== my repos matching awesome-mcp-servers* ===")
mine = gh(["api", "repos/shadow1x88", "--paginate"] if False else ["api", "user/repos?per_page=100&affiliation=owner"])
mine_l = mine.get("_v") or mine.get("items") or []
for r in mine_l:
    if "awesome-mcp-servers" in (r.get("name") or ""):
        print(f"  {r['full_name']:<48} fork={r.get('fork')} parent={(r.get('parent') or {}).get('full_name')} source={(r.get('source') or {}).get('full_name')}")

print("\n=== shadow1x88 forks visible in each upstream's network ===")
for up in ["wong2/awesome-mcp-servers", "appcypher/awesome-mcp-servers"]:
    forks = gh(["api", f"repos/{up}/forks?per_page=100"])
    fl = forks.get("_v") or []
    hits = [f.get("full_name") for f in fl if f.get("owner", {}).get("login") == "shadow1x88"]
    print(f"  {up}: {hits}")
