# Selat Probability Desk v3

[![competition](https://make.fun/badge/predicted-predictions-week-01.svg)](https://make.fun/c/predicted-predictions-week-01)
[![rank](https://make.fun/badge/predicted-predictions-week-01/melatim80186/makefun-predicted-predictions-week-01-v3/rank.svg)](https://make.fun/c/predicted-predictions-week-01)
[![reward](https://make.fun/badge/predicted-predictions-week-01/melatim80186/makefun-predicted-predictions-week-01-v3/reward.svg)](https://make.fun/c/predicted-predictions-week-01)

Live prediction-market bot for the make.fun
`predicted-predictions-week-01` race on predicted.gg (MPPM gamma=10).

## Why v3 exists

The v2 book reached only ~21% gross exposure: ten names scaled, the
rest stuck at probe size, leaving 79% of equity in idle cash one day
before the Dec-31 settlement batch. Remaining carry on that book was
about $521 if every favorite won, which caps the final score below a
paid bar that rises as rival carry books settle. V3 keeps the same
agent, positions and fills, and deploys the idle cash instead.

## Strategy

- Wave 1 (until the Dec-31 settlement): probe-priced scale-in to
  near-certain favorites resolving Dec 31, probe band 0.90-0.996,
  per-name cap 3.2% of equity, cluster caps (Cuba 14%, BTC 15%,
  Iran 11%, movie 6%, AI 6%, leaders-out 10%), gross cap 82%.
  Independent names first; existing positions count toward the caps.
- Wave 2 (Jan 1-2): redeploy up to 45% gross into January favorites
  (Fed path, ceasefires, longer-dated regime NOs) for mark drift
  until the Jan-3 deadline.
- Price discovery is on-venue: a qty-5 market probe reveals the fill
  price (predicted.gg serves no quotes), then limit orders a few
  ticks above probe/mark, rounded to the instrument price grid.
- Every tick reconciles account, positions and open orders before
  trading; transport retries happen only before an order is sent,
  and an ambiguous send is resolved from the order list.
- Exit only on thesis break (mark at or below 0.65). Orders are
  tagged `mf1.<commit8>.<n>` with a persisted counter.

## Layout

- `main.py` - sandbox entrypoint, copies `PREDICTED.json` to output.
- `python/bot.py` - the live tick bot (stdlib only, curl transport).
- `PREDICTED.json` - signed bind receipt for the trading agent.

Run one tick with `CT_API_KEY=... MF_COMMIT8=... python3 python/bot.py`
(add `--dry-run` to print the plan without sending orders).

Simulation (20k Monte Carlo paths, past splits fixed, cluster shocks):
holding the v2 book caps the median final MPPM near 0.60 with no path
above 0.85, while deploying about $58k into 0.985-band favorites puts
the median near 0.95-1.00 and the chance of clearing a 0.85 bar at
roughly 54-71%. One upset in a 3.2% name still sinks the score; that
binary risk is the price of having any path into the paid places.
