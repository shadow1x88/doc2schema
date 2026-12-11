import urllib.request

UA = {"User-Agent": "Mozilla/5.0"}


def code(u):
    try:
        r = urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=45)
        return f"HTTP {r.status}"
    except Exception as e:
        return str(e)[:46]


CHECKS = [
    ("repo", "https://github.com/shadow1x88/doc2schema"),
    ("public demo", "https://shadow1x88.github.io/doc2schema/"),
    ("glama listing", "https://glama.ai/mcp/servers/shadow1x88/doc2schema"),
    ("glama badge", "https://glama.ai/mcp/servers/shadow1x88/doc2schema/badges/score.svg"),
    ("stripe Pro $12/mo", "https://buy.stripe.com/5kQ4gy3El78TdhE6eJfrW00"),
    ("stripe Lifetime $79", "https://buy.stripe.com/3cI6oGcaR8cXelIauZfrW01"),
    ("punkpeye PR (merged)", "https://github.com/punkpeye/awesome-mcp-servers/pull/22663"),
    ("YuzeHao PR", "https://github.com/YuzeHao2023/Awesome-MCP-Servers/pull/1308"),
    ("TensorBlock PR", "https://github.com/TensorBlock/awesome-mcp-servers/pull/9213"),
    ("official MCP registry", "https://registry.modelcontextprotocol.io/v0/servers?search=doc2schema"),
]

for label, u in CHECKS:
    print(f"  {label:<24} {code(u)}")
