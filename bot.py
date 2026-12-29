"""Arus Tenang Crypto Week - live paper bot for predicted-crypto-week-02.

Strategy in one paragraph: hold a diversified long basket of liquid
crypto perpetuals (spot as fallback), sized for the steep variance
penalty of MPPM at gamma=10. Exposure ramps from about 30% of equity
to about 48% over the first hours, each name tilted by its recent
public-price momentum so stronger coins carry more weight and weak
ones are trimmed toward zero. Two equity brakes guard the downside:
halve the book at -1.5% from the starting equity and flatten at
-2.5%. A name that runs +6% from its average entry is trimmed back
toward its base weight. From 3 January the book is locked down in
stages so a good week is not handed back before the deadline.

Every order is crypto-only and tagged mf1.<commit8>.<n> with a
monotonic counter that survives restarts via a small state file.
Prices come from Kraken's public ticker (no key); predicted.gg
itself serves account and positions but no quotes.

Environment (never committed):
  CT_API_KEY    predicted.gg agent API key
  RACE_COMMIT8  first 8 hex chars of the submitted commit
Optional:
  PREDICTED_API_URL  default https://api.predicted.gg
  BOT_STATE          state file path (default beside this file)
  POLL_SEC           tick interval, default 180
  ONCE=1             single tick then exit
"""

import json
import math
import os
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone

API = os.environ.get("PREDICTED_API_URL", "https://api.predicted.gg").rstrip("/")
KEY = os.environ.get("CT_API_KEY", "")
COMMIT8 = os.environ.get("RACE_COMMIT8", "").lower()
STATE_PATH = os.environ.get(
    "BOT_STATE", os.path.join(os.path.dirname(os.path.abspath(__file__)), "bot-state.json")
)
POLL_SEC = max(30, int(os.environ.get("POLL_SEC", "180")))
UA = "arus-tenang-crypto-week"

# Base weights sum to 1.0 across the basket; gross exposure scales them.
BASE_WEIGHTS = {
    "BTC": 0.26,
    "ETH": 0.22,
    "SOL": 0.16,
    "XRP": 0.10,
    "NEAR": 0.09,
    "HYPE": 0.09,
    "ZEC": 0.08,
}
RACE_START = datetime(2026, 12, 28, 21, 54, tzinfo=timezone.utc).timestamp()
RACE_END = datetime(2027, 1, 4, 21, 54, tzinfo=timezone.utc).timestamp()
LOCK_START = datetime(2027, 1, 3, 0, 0, tzinfo=timezone.utc).timestamp()


def log(msg):
    print(f"[{datetime.now(timezone.utc).isoformat()}] {msg}", flush=True)


def api(path, payload=None):
    data = None if payload is None else json.dumps(payload).encode()
    req = urllib.request.Request(
        API + path,
        data=data,
        method="GET" if payload is None else "POST",
        headers={
            "Accept": "application/json",
            "Content-Type": "application/json",
            "User-Agent": UA,
            "Authorization": f"Bearer {KEY}",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return json.loads(resp.read().decode())
    except urllib.error.HTTPError as exc:
        raise RuntimeError(f"HTTP {exc.code} {path}: {exc.read().decode(errors='replace')[:300]}")


def public_prices(bases):
    pairs = ",".join(f"{b}/USD" for b in bases)
    url = f"https://api.kraken.com/0/public/Ticker?assetVersion=1&pair={pairs}"
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=20) as resp:
        doc = json.loads(resp.read().decode())
    out = {}
    for base in bases:
        tick = (doc.get("result") or {}).get(f"{base}/USD")
        if tick:
            ask, bid = float(tick["a"][0]), float(tick["b"][0])
            if ask > 0 and bid > 0:
                out[base] = (ask + bid) / 2.0
    return out


def load_state():
    try:
        with open(STATE_PATH) as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return {"seq": int(time.time()), "start_equity": None, "history": {}, "spot_fallback": []}


def save_state(state):
    tmp = STATE_PATH + ".tmp"
    with open(tmp, "w") as fh:
        json.dump(state, fh)
    os.replace(tmp, STATE_PATH)


def gross_target(now, equity, start_equity, peak_equity=None):
    """Desired gross exposure as a fraction of equity.

    Brakes look at both the loss from the starting equity and the
    give-back from the week's peak, whichever bites first: a book
    that was up 3% and slides back to flat has still handed back
    3%, and gamma=10 punishes that path hard.
    """
    if start_equity:
        ret = equity / start_equity - 1.0
        if ret <= -0.025:
            return 0.0
        if ret <= -0.015:
            return 0.16
    if peak_equity and peak_equity > equity:
        give_back = equity / peak_equity - 1.0
        if give_back <= -0.03:
            return 0.10
        if give_back <= -0.02:
            return 0.24
    if now >= RACE_END - 3600:
        return 0.0
    if now >= LOCK_START:
        # Staged profit lock: step down through 3-4 January.
        frac = (now - LOCK_START) / max(1.0, (RACE_END - 3600) - LOCK_START)
        return max(0.08, 0.48 * (1.0 - frac))
    # Ramp: ~30% at entry, ~48% after roughly six hours of race time.
    hours = max(0.0, (now - RACE_START) / 3600.0)
    return min(0.48, 0.30 + 0.03 * hours)


def momentum_tilt(history):
    """Map each base to a 0.4..1.6 tilt from its sampled price path."""
    tilts = {}
    for base, series in history.items():
        if len(series) < 4:
            tilts[base] = 1.0
            continue
        recent = series[-1] / series[-4] - 1.0
        longer = series[-1] / series[0] - 1.0
        score = 0.65 * recent + 0.35 * longer
        tilts[base] = min(1.6, max(0.4, 1.0 + 14.0 * score))
    return tilts


def symbol_for(base, state):
    if base in state.get("spot_fallback", []):
        return f"{base}-USD"
    return f"{base}-PERP.HYPERLIQUID"


def place(state, symbol, side, notional=None, qty=None):
    state["seq"] += 1
    cid = f"mf1.{COMMIT8}.{state['seq']}"
    order = {
        "client_order_id": cid,
        "symbol": symbol,
        "asset_class": "crypto",
        "side": side,
        "type": "market",
        "time_in_force": "gtc",
    }
    if notional is not None:
        order["notional"] = f"{notional:.2f}"
    if qty is not None:
        order["qty"] = qty
    accepted = api("/v1/orders", order)
    status = (accepted.get("order") or {}).get("status", "accepted")
    log(f"{side} {symbol} notional={notional} qty={qty} id={cid} status={status}")
    return accepted


def tick(state):
    account = api("/v1/account")
    equity = float(account.get("equity") or 0.0)
    if equity <= 0:
        raise RuntimeError("equity unavailable")
    if not state.get("start_equity"):
        state["start_equity"] = equity
    state["peak_equity"] = max(float(state.get("peak_equity") or 0.0), equity)
    positions = {}
    for item in api("/v1/positions").get("items", []):
        positions[str(item["symbol"])] = item

    bases = list(BASE_WEIGHTS)
    prices = public_prices(bases)
    history = state.setdefault("history", {})
    for base, price in prices.items():
        series = history.setdefault(base, [])
        series.append(price)
        del series[:-40]

    now = time.time()
    gross = gross_target(now, equity, state["start_equity"], state.get("peak_equity"))
    tilts = momentum_tilt(history)
    weighted = {b: BASE_WEIGHTS[b] * tilts.get(b, 1.0) for b in bases}
    total_w = sum(weighted.values()) or 1.0
    log(f"equity={equity:.2f} gross_target={gross:.2%} positions={len(positions)}")

    for base in bases:
        price = prices.get(base)
        if not price:
            continue
        symbol = symbol_for(base, state)
        pos = positions.get(symbol) or {}
        qty_held = float(pos.get("qty") or 0.0)
        avg_entry = float(pos.get("avg_entry_price") or pos.get("entry_price") or 0.0)
        held_value = qty_held * price
        target = equity * gross * weighted[base] / total_w
        target = min(target, equity * 0.12)  # no single name dominates
        # Trim a runner: +6% from entry pulls target back to base weight.
        if avg_entry > 0 and price / avg_entry - 1.0 >= 0.06 and gross > 0:
            target = min(target, equity * gross * BASE_WEIGHTS[base])
        delta = target - held_value
        if abs(delta) < max(250.0, equity * 0.004):
            continue
        try:
            if delta > 0:
                place(state, symbol, "buy", notional=min(delta, equity * 0.24))
            else:
                sell_qty = str(pos.get("qty")) if target <= 0 else f"{min(qty_held, -delta / price):.6f}"
                if float(sell_qty) > 0:
                    place(state, symbol, "sell", qty=sell_qty)
        except RuntimeError as exc:
            log(f"{symbol} refused: {exc}")
            if symbol.endswith(".HYPERLIQUID"):
                state.setdefault("spot_fallback", []).append(base)
                log(f"{base}: falling back to spot next tick")
        save_state(state)
    save_state(state)


def main():
    if not KEY or len(COMMIT8) != 8:
        print("CT_API_KEY and RACE_COMMIT8 (8 hex) are required", file=sys.stderr)
        return 2
    state = load_state()
    log(f"start commit8={COMMIT8} poll={POLL_SEC}s")
    while True:
        try:
            tick(state)
        except Exception as exc:  # keep the loop alive across API hiccups
            log(f"tick error: {exc}")
        if os.environ.get("ONCE") == "1":
            break
        time.sleep(POLL_SEC)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
