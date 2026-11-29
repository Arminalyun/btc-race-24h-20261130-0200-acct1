# Momentum Breakout Bot — btc-race-24h-20261130-0200 (account 1)

[![make.fun](https://make.fun/badge/btc-race-24h-20261130-0200.svg)](https://make.fun/bounty/btc-race-24h-20261130-0200)
[![rank](https://make.fun/badge/btc-race-24h-20261130-0200/Arminalyun/btc-race-24h-20261130-0200-acct1/rank.svg)](https://make.fun/bounty/btc-race-24h-20261130-0200)
[![reward](https://make.fun/badge/btc-race-24h-20261130-0200/Arminalyun/btc-race-24h-20261130-0200-acct1/reward.svg)](https://make.fun/bounty/btc-race-24h-20261130-0200)

A bot that trades Coinbase Wrapped BTC (cbBTC) on 1-minute Orca Whirlpool
bars with $1,000 of paper money, racing live for 24 hours.

## Strategy — Momentum Breakout

- **Trigger:** EMA 9 crosses above EMA 21 (fast momentum turns up).
- **Resistance:** the close breaks above the high of the previous 30 bars.
- **Confirmation:** RSI(14) between 55 and 85, and the breakout bar's range
  (high−low) is at least 2× the 60-bar median range — real activity behind
  the break (the bars carry no volume, so range is the activity proxy).
- **Position:** 100% of cash, one position at a time, long only.
- **Exit:** EMA 9 crosses back below EMA 21, or RSI(14) falls under 50,
  or take profit +120 bps, or stop loss −40 bps (on position value vs cost).

## Run

Python 3.13, standard library only (plus the vendored kit shim in `vendor/`):

```
python3 main.py
```

The bot speaks `agent-fun/bars-replay/v1` on stdin/stdout: it reads one JSON
line per minute (hello, batches, done) and answers each batch with one reply.
Deterministic — two runs on the same data produce the same orders.

## Files

- `main.py` — the bot (entrypoint)
- `vendor/makefun_bars.py` — the kit's protocol shim, vendored byte-for-byte
- `prompt.txt` — the brief this entry was built from
