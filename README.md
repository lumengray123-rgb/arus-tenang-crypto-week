# Arus Tenang Crypto Week

[![make.fun](https://make.fun/badge/predicted-crypto-week-02.svg)](https://make.fun/c/predicted-crypto-week-02)
[![rank](https://make.fun/badge/predicted-crypto-week-02/lumengray123-rgb/arus-tenang-crypto-week/rank.svg)](https://make.fun/c/predicted-crypto-week-02)
[![reward](https://make.fun/badge/predicted-crypto-week-02/lumengray123-rgb/arus-tenang-crypto-week/reward.svg)](https://make.fun/c/predicted-crypto-week-02)

A calm, diversified long basket for the make.fun
[predicted-crypto-week-02](https://make.fun/c/predicted-crypto-week-02)
race on predicted.gg paper markets. The scoring measure is MPPM at
gamma = 10, which punishes variance steeply, so the bot favours
steady exposure over lottery swings.

## How it trades

- Basket: BTC, ETH, SOL, XRP, NEAR, HYPE and ZEC perpetuals
  (spot fallback per name), crypto-only, every order tagged
  `mf1.<commit8>.<n>`.
- Gross exposure ramps from about 30% of equity toward 48% over
  the first hours, tilted by each coin's recent public-price
  momentum, capped at 12% of equity per name.
- Brakes: halve toward 16% gross at -1.5% equity, flatten at
  -2.5%, with an extra give-back brake from the week's peak.
- Runners up +6% from entry are trimmed back to base weight.
- From 3 January exposure steps down in stages (profit lock)
  and the book is flat before the 4 January deadline.

## Layout

- `main.py` - sandbox entrypoint; copies `PREDICTED.json` to
  `/output/PREDICTED.json`.
- `bot.py` - the live trading loop (stdlib only, Kraken public
  prices, predicted.gg account/positions/orders).
- `bind.py` - bind-by-receipt helper that writes `PREDICTED.json`.
- `PREDICTED.json` - signed bind receipt for the race agent.

Keys are read from the environment and never committed.
