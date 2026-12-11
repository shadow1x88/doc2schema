#!/usr/bin/env python3
"""
Publish doc2schema to the official MCP registry.

  1. read the PAT from out/pat.txt (never printed)
  2. exchange it for a registry token  (POST /v0.1/auth/github-at)
  3. publish server.json               (POST /v0.1/publish)
  4. verify it shows up in search

Usage:  python scripts/publish_registry.py
"""
import json, os, sys, urllib.request, urllib.error

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAT_FILE = os.path.join(ROOT, "out", "pat.txt")
SERVER_JSON = os.path.join(ROOT, "server.json")
API = "https://registry.modelcontextprotocol.io/v0.1"


def post(path, payload, token=None):
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = "Bearer " + token
    body = json.dumps(payload).encode()
    req = urllib.request.Request(API + path, data=body, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=90) as r:
            return True, json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        raw = e.read().decode("utf-8", "replace")
        try:
            msg = json.loads(raw)
        except Exception:
            msg = raw
        return False, msg
    except Exception as e:
        return False, f"{type(e).__name__}: {e}"


def main():
    if not os.path.exists(PAT_FILE):
        print("no pat.txt yet - create the PAT and paste it into out/pat.txt")
        return 1
    raw = open(PAT_FILE, encoding="utf-8", errors="replace").read().strip()
    pat = ""
    for line in raw.splitlines():
        line = line.strip()
        if line.startswith("ghp_") or line.startswith("github_pat_"):
            pat = line
            break
    if not pat:
        print("pat.txt does not contain a ghp_/github_pat_ token yet")
        return 1
    print(f"PAT found: {pat[:7]}...{pat[-4:]} (len {len(pat)}) - not printing it")

    ok, res = post("/auth/github-at", {"github_token": pat})
    if not ok:
        print("TOKEN EXCHANGE FAILED:", json.dumps(res)[:400] if not isinstance(res, str) else res[:400])
        return 2
    token = res.get("token") or res.get("access_token") or res.get("registry_token")
    if not token:
        print("exchange ok but no token field:", list(res.keys()))
        return 2
    print("registry token acquired")

    server = json.load(open(SERVER_JSON, encoding="utf-8"))
    ok, pub = post("/publish", server, token=token)
    if not ok:
        print("PUBLISH FAILED:", json.dumps(pub)[:500] if not isinstance(pub, str) else pub[:500])
        return 3
    print("PUBLISH OK")
    print(json.dumps(pub, indent=2)[:1200])

    # verify
    try:
        with urllib.request.urlopen(
            "https://registry.modelcontextprotocol.io/v0/servers?search=doc2schema&limit=10", timeout=60
        ) as r:
            j = json.loads(r.read())
        print("search count:", j.get("metadata", {}).get("count"))
        for s in (j.get("servers") or []):
            print("  -", s.get("name"), s.get("version"), s.get("status"))
    except Exception as e:
        print("verify failed:", e)
    return 0


if __name__ == "__main__":
    sys.exit(main())
