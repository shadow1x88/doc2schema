import json, subprocess

CANDS = [
    "shadow1x88/doc2schema",                      # control (own repo)
    "punkpeye/awesome-mcp-servers",               # 99k - the prize
    "modelcontextprotocol/servers",
    "chatmcp/mcpso",
    "TensorBlock/awesome-mcp-servers",
    "YuzeHao2023/Awesome-MCP-Servers",
    "rohitg00/awesome-devops-mcp-servers",
    "wong2/awesome-mcp-servers",
    "appcypher/awesome-mcp-servers",
    "ivan-cheban/awesome-mcp-servers",
    "punkpeye/awesome-mcp-servers-2",
    "sdanmark/awesome-mcp-servers",
]


def gh(a):
    r = subprocess.run(["gh"] + a, capture_output=True, text=True)
    try:
        v = json.loads(r.stdout)
        return v if isinstance(v, dict) else {"_v": v}
    except Exception:
        return {"_rc": r.returncode, "_err": r.stderr[:200]}


def head(a):
    r = subprocess.run(["gh", "api", "-i"] + a, capture_output=True, text=True)
    return r.stdout


for repo in CANDS:
    stars = gh(["api", f"repos/{repo}"]).get("stargazers_count")
    if stars is None:
        print(f"  {repo:<46} MISSING")
        continue
    # GET /pulls -> 404 means PRs disabled (or no access); 200 means open
    r = subprocess.run(["gh", "api", f"repos/{repo}/pulls?state=open&per_page=1"],
                       capture_output=True, text=True)
    ok = r.returncode == 0
    print(f"  {repo:<46} stars={stars:<7} pulls_endpoint={'OPEN' if ok else '404 (PRs disabled/unavailable)'}")
