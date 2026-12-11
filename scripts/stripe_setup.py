#!/usr/bin/env python3
"""
Create the doc2schema Stripe products, prices and Payment Links, then wire the
links into web/index.html.

Usage:
    python scripts/stripe_setup.py sk_live_xxx            # create everything
    python scripts/stripe_setup.py sk_live_xxx --dry      # print plan only

Stripe account requirements:
  - a verified Stripe account (no extra onboarding for this product)
  - business type: individual is fine
  - this product is a software/SaaS download -> normal business, no restricted category
"""
import json
import os
import sys
import urllib.request
import urllib.error

API = "https://api.stripe.com/v1"
PAGE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "web", "index.html")

PRODUCT = {
    "name": "doc2schema Pro",
    "description": (
        "Model-powered document extraction with per-field confidence and source "
        "citations. MCP server + CLI + n8n node. Self-host or use the hosted endpoint."
    ),
    "metadata[product_line]": "doc2schema",
}

PRICES = [
    {"key": "PRO", "unit_amount": 1200, "recurring": {"interval": "month"},
     "label": "Pro monthly", "nickname": "doc2schema-pro-monthly"},
    {"key": "LIFE", "unit_amount": 7900, "recurring": None,
     "label": "Lifetime license", "nickname": "doc2schema-life"},
]


def post(key, path, payload):
    body = urllib.urlencode(payload, doseq=True).encode()
    req = urllib.request.Request(
        f"{API}{path}", data=body,
        headers={"Authorization": "Bearer " + key, "Content-Type": "application/x-www-form-urlencoded"},
    )
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as e:
        detail = e.read().decode()
        try:
            msg = json.loads(detail).get("error", {}).get("message", detail)
        except Exception:
            msg = detail
        raise SystemExit(f"STRIPE ERROR on {path}: {msg}")


def get(key, path):
    req = urllib.request.Request(f"{API}{path}", headers={"Authorization": "Bearer " + key})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read())


def main():
    key = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("STRIPE_SECRET_KEY", "")
    dry = "--dry" in sys.argv
    if not key:
        print(__doc__)
        raise SystemExit("no stripe key supplied")

    try:
        acct = get(key, "/v1/account")
        print(f"stripe account : {acct.get('id')} ({acct.get('business_profile',{}).get('name') or acct.get('email')})")
        print(f"country        : {acct.get('country')}  charges_enabled={acct.get('charges_enabled')}")
    except SystemExit:
        raise
    except Exception as e:
        raise SystemExit(f"could not reach stripe: {e}")

    if dry:
        print("\nDRY RUN — would create:")
        print("  product :", PRODUCT["name"])
        for p in PRICES:
            kind = f"{p['unit_amount']/100:.2f}/{p['recurring']['interval']}" if p["recurring"] else f"{p['unit_amount']/100:.2f} one-time"
            print(f"  price   : {p['label']:<18} {kind}  nickname={p['nickname']}")
        print("  links   : one per price, injected into web/index.html")
        return

    prod = post(key, "/v1/products", PRODUCT)
    print(f"created product : {prod['id']}")

    links = {}
    for p in PRICES:
        payload = {
            "product": prod["id"],
            "currency": "usd",
            "unit_amount": str(p["unit_amount"]),
            "nickname": p["nickname"],
            "metadata[price_key]": p["key"],
        }
        if p["recurring"]:
            payload["recurring[interval]"] = p["recurring"]["interval"]
        price = post(key, "/v1/prices", payload)
        link = post(key, "/v1/payment_links", {
            "line_items[0][price]": price["id"],
            "line_items[0][quantity]": "1",
            "payment_method_types[0]": "card",
            "billing_address_collection": "auto",
            "metadata[price_key]": p["key"],
        })
        links[p["key"]] = link["url"]
        print(f"created price    : {price['id']}  ({p['label']})")
        print(f"created link     : {link['url']}")

    with open(PAGE, "r", encoding="utf-8") as f:
        html = f.read()
    html = html.replace("__STRIPE_PRO__", links.get("PRO", ""))
    html = html.replace("__STRIPE_LIFE__", links.get("LIFE", ""))
    with open(PAGE, "w", encoding="utf-8") as f:
        f.write(html)
    print(f"\nwired links into {PAGE}")
    print(json.dumps(links, indent=2))


if __name__ == "__main__":
    main()
