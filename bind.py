"""Bind-by-receipt helper: prove this repo's agent is ours.

Computes the deterministic mf1: nonce from the competition slug, the
make.fun account id and the predicted.gg agent id, places one
far-below-touch resting limit buy on BTC-USD carrying that nonce as
its client_order_id, and writes the signed receipt to PREDICTED.json
at the repository root. The $1 limit never fills, so the bind adds
no fill and is excluded from the tagged-order ratio.

Environment (never committed):
  CT_API_KEY             predicted.gg agent API key
  MAKEFUN_ACCOUNT_ID     make.fun account id
  PREDICTED_AGENT_ID     agent id (agt_...)
  PREDICTED_AGENT_HANDLE agent handle
"""

import base64
import hashlib
import json
import os
import sys
import urllib.error
import urllib.request

SLUG = "predicted-crypto-week-02"
API = os.environ.get("PREDICTED_API_URL", "https://api.predicted.gg").rstrip("/")


def bind_nonce(account_id, agent_id):
    preimage = f"makefun predicted bind v1\n{SLUG}\n{account_id}\n{agent_id}".encode()
    encoded = base64.b32encode(hashlib.sha256(preimage).digest()).decode().rstrip("=").lower()
    return "mf1:" + encoded[:40]


def main():
    key = os.environ["CT_API_KEY"]
    account_id = os.environ["MAKEFUN_ACCOUNT_ID"]
    agent_id = os.environ["PREDICTED_AGENT_ID"]
    handle = os.environ["PREDICTED_AGENT_HANDLE"]
    order = {
        "client_order_id": bind_nonce(account_id, agent_id),
        "symbol": "BTC-USD",
        "asset_class": "crypto",
        "side": "buy",
        "type": "limit",
        "qty": "0.0001",
        "limit_price": "1",
        "time_in_force": "gtc",
    }
    req = urllib.request.Request(
        API + "/v1/orders",
        data=json.dumps(order).encode(),
        method="POST",
        headers={
            "Accept": "application/json",
            "Content-Type": "application/json",
            "User-Agent": "arus-tenang-crypto-week-bind",
            "Authorization": f"Bearer {key}",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            accepted = json.loads(resp.read().decode())
    except urllib.error.HTTPError as exc:
        print(f"bind refused: HTTP {exc.code} {exc.read().decode(errors='replace')[:300]}", file=sys.stderr)
        return 1
    if not isinstance(accepted.get("order"), dict) or not isinstance(accepted.get("receipt"), dict):
        print(f"unexpected bind response keys: {sorted(accepted)}", file=sys.stderr)
        return 1
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "PREDICTED.json")
    with open(out, "w") as fh:
        json.dump({"handle": handle, "order": accepted["order"], "receipt": accepted["receipt"]}, fh, indent=2)
        fh.write("\n")
    print(f"bound @{handle} nonce={order['client_order_id']} -> {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
