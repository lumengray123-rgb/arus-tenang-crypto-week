# AGENT.md

Entry for make.fun predicted-crypto-week-02 (live crypto paper race
on predicted.gg, MPPM gamma=10, eight UTC-day splits, beat cash par).

- `main.py` runs in the offline sandbox and only copies
  `PREDICTED.json` to `/output/PREDICTED.json`.
- `bot.py` is the live loop: liquid crypto perp basket (spot
  fallback), gross ramp 30% to 48%, momentum tilt, -1.5% halve /
  -2.5% flatten brakes, +6% runner trim, staged profit lock from
  3 January, flat before the deadline.
- Every race order is crypto-only and tagged `mf1.<commit8>.<n>`;
  at least 10 fills and at least 80% tagged are hard gates.
- `bind.py` writes the bind-by-receipt `PREDICTED.json`.
- No secrets in the repo: keys come from the environment.
