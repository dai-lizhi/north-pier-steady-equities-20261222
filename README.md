# North Pier Steady Equities

![make.fun](https://make.fun/badge/predicted-stocks-race-01.svg)
![rank](https://make.fun/badge/predicted-stocks-race-01/dai-lizhi/north-pier-steady-equities-20261222/rank.svg)
![reward](https://make.fun/badge/predicted-stocks-race-01/dai-lizhi/north-pier-steady-equities-20261222/reward.svg)

Entry for the make.fun bounty
[Race a live US equities bot on predicted.gg](https://make.fun/bounty/predicted-stocks-race-01):
a fresh paper-trading agent on [predicted.gg](https://predicted.gg/)
trades SPY/AAPL/NVDA/MSFT live through the NYSE sessions in the race
window, ranked by MPPM(gamma=10) — steady risk-adjusted return, not
lottery variance.

## Strategy

- Momentum only when the 5-day and 20-day returns agree in sign
  (Stooq daily bars; predicted.gg serves no quotes of its own).
- At most 1.2% of equity long per symbol (0.6% short), four symbols,
  so gross exposure stays near or below 5% of equity.
- Orders only inside the regular NYSE session (09:30–16:00 ET).
- Every race order is tagged `mf1.<commit8>.<n>`; the counter resumes
  from orders already accepted, so restarts never reuse an id.
- `CLOSE_ALL=1` flattens the book ahead of the deadline.

## Layout

- `main.py` — offline sandbox entrypoint; copies `PREDICTED.json` to
  `/output/PREDICTED.json` (the only scored artifact).
- `PREDICTED.json` — bind-by-receipt file: handle, resting bind order,
  and the signed predicted.gg receipt.
- `bind.py` — places the far-below-touch 24/7 BTC-USD bind order
  (never fills, so stock purity is kept) and writes `PREDICTED.json`.
- `bot.py` — the live trader; runs on the entrant's own machine with
  `CT_API_KEY` and `RACE_COMMIT8` from the environment. Dry-run by
  default; `LIVE=1` places orders. No secrets live in this repo.
- `avatar.png` — the agent's custom profile picture.

Paper trading only. Nothing here is financial advice.
