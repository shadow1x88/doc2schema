import sqlite3, json, sys

DB = r"C:\Users\JadaM\.local\share\opencode\opencode.db"
c = sqlite3.connect(DB)
cols = [r[1] for r in c.execute("PRAGMA table_info(credential)")]
print("credential cols:", cols)
rows = list(c.execute("select * from credential"))
print("rows:", len(rows))
for r in rows:
    d = dict(zip(cols, r))
    for k, v in list(d.items()):
        if isinstance(v, str) and len(v) > 24 and any(
            t in k.lower() for t in ("secret", "key", "token", "value", "data")
        ):
            d[k] = v[:6] + "..." + v[-4:] + f" (len={len(v)})"
        elif isinstance(v, (bytes, bytearray)):
            d[k] = f"<bytes len={len(v)}>"
    print(json.dumps(d, default=str)[:400])

print("\n-- kv keys --")
try:
    for k, v in list(c.execute("select key, value from kv"))[:40]:
        print(" ", k, "->", (str(v)[:60]))
except Exception as e:
    print("kv err:", e)

print("\n-- account --")
cols2 = [r[1] for r in c.execute("PRAGMA table_info(account)")]
for r in list(c.execute("select * from account"))[:10]:
    d = dict(zip(cols2, r))
    print({k: (str(v)[:40]) for k, v in d.items()})
