"""Momentum Breakout bot for btc-race-24h-20261130-0200 (account 1).

Strategy: Momentum Breakout on 1-minute cbBTC bars.
- Trend trigger: EMA 9 crosses above EMA 21 (fast momentum turns up).
- Resistance: the close breaks above the high of the previous 30 bars.
- Confirmation: RSI(14) between 55 and 85 (real momentum, not yet overbought),
  and the breakout bar's range (high-low) is at least 2x the 60-bar median
  range (real activity behind the break; the bars carry no volume, so the
  bar's range is the activity proxy).
- Position: 100% of cash, one position at a time, long only.
- Exit (sell everything) when momentum weakens: EMA 9 crosses back below
  EMA 21, or RSI(14) falls under 50, or take profit +120 bps, or stop loss
  -40 bps (both measured on the position's value vs its cost).

Everything is a pure function of the bars seen so far: no clock, no network,
no randomness, no files. Two runs on the same data produce the same orders.
Standard library only, plus the vendored kit shim (vendor/makefun_bars.py).
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))

import makefun_bars

SYMBOL = "CBBTC"

# --- strategy parameters (tuned on the dev window + 5 held-out 24h windows) ---
EMA_FAST = 9
EMA_SLOW = 21
RSI_PERIOD = 14
RSI_MIN = 55
RSI_MAX = 85
RES_N = 30            # resistance: high of the previous RES_N bars
RANGE_MULT = 2.0      # breakout bar range >= RANGE_MULT x 60-bar median range
RANGE_MED_N = 60
RSI_EXIT = 50         # momentum faded: exit the fade earlier (RSI<50
                      # instead of 45) to lock gains before the reversal;
                      # sweep: dev +$11.53 -> +$12.36, 6-window total
                      # +$2.05 -> +$3.82, worst window unchanged -$6.66
TP_BPS = 120          # take profit, bps on position value vs cost
SL_BPS = 40           # stop loss, bps on position value vs cost
MIN_BARS = 30         # bars of history needed before trading
MAX_SLIPPAGE_BPS = 100


def ema_series(values, n):
    """EMA with alpha 2/(n+1), seeded on the first value."""
    k = 2.0 / (n + 1)
    out = []
    s = None
    for v in values:
        s = v if s is None else v * k + s * (1.0 - k)
        out.append(s)
    return out


def rsi_series(values, n=RSI_PERIOD):
    """Wilder's RSI: first value is the plain mean gain/loss over n bars,
    then exponential smoothing with alpha 1/n."""
    out = [None] * len(values)
    gains = [0.0] * len(values)
    losses = [0.0] * len(values)
    for i in range(1, len(values)):
        d = values[i] - values[i - 1]
        gains[i] = d if d > 0.0 else 0.0
        losses[i] = -d if d < 0.0 else 0.0
    avg_gain = None
    avg_loss = None
    for i in range(1, len(values)):
        if i < n:
            continue
        if i == n:
            avg_gain = sum(gains[1:n + 1]) / n
            avg_loss = sum(losses[1:n + 1]) / n
        else:
            avg_gain = (avg_gain * (n - 1) + gains[i]) / n
            avg_loss = (avg_loss * (n - 1) + losses[i]) / n
        if avg_loss == 0.0:
            out[i] = 100.0 if avg_gain > 0.0 else 50.0
        else:
            out[i] = 100.0 - 100.0 / (1.0 + avg_gain / avg_loss)
    return out


def median(values):
    s = sorted(values)
    m = len(s)
    if m == 0:
        return 0.0
    if m % 2:
        return s[m // 2]
    return (s[m // 2 - 1] + s[m // 2]) / 2.0


class MomentumBreakout:
    def __init__(self):
        self.closes = []   # close prices, USD (float)
        self.highs = []
        self.lows = []

    def on_batch(self, state, batch):
        # Find this batch's CBBTC bar, if any (a minute with no sample has none).
        bar = None
        for b in batch.get("bars", []):
            if b.get("symbol") == SYMBOL:
                bar = b
                break
        if bar is None or state.warming_up:
            return []
        self.closes.append(int(bar["c"]) / 100000.0)
        self.highs.append(int(bar["h"]) / 100000.0)
        self.lows.append(int(bar["l"]) / 100000.0)
        n = len(self.closes)
        if n < MIN_BARS:
            return []

        closes = self.closes
        e_fast = ema_series(closes, EMA_FAST)
        e_slow = ema_series(closes, EMA_SLOW)
        rsi = rsi_series(closes, RSI_PERIOD)
        i = n - 1

        holding = state.positions.get(SYMBOL)
        holding_qty = holding.qty if holding is not None else 0

        if holding_qty == 0:
            # ---- entry: momentum breakout ----
            cross_up = e_fast[i] > e_slow[i] and e_fast[i - 1] <= e_slow[i - 1]
            if not cross_up:
                return []
            # resistance: close above the high of the previous RES_N bars
            prev_high = max(self.highs[max(0, i - RES_N):i])
            if closes[i] <= prev_high:
                return []
            # RSI confirmation: momentum present, not overbought
            r = rsi[i]
            if r is None or r < RSI_MIN or r > RSI_MAX:
                return []
            # activity confirmation: breakout bar range vs 60-bar median range
            ranges = [(self.highs[j] - self.lows[j]) / closes[j] * 10000.0
                      for j in range(max(0, i - RANGE_MED_N), i + 1)]
            med_range = median(ranges)
            bar_range = (self.highs[i] - self.lows[i]) / closes[i] * 10000.0
            if bar_range < RANGE_MULT * max(med_range, 0.5):
                return []
            cash = state.cash
            if cash < 1000000:  # need at least 1 USDC
                return []
            return [{"side": "buy", "symbol": SYMBOL,
                     "notional_quote_units": cash,
                     "max_slippage_bps": MAX_SLIPPAGE_BPS}]

        # ---- holding: exit when momentum weakens ----
        cross_down = e_fast[i] < e_slow[i] and e_fast[i - 1] >= e_slow[i - 1]
        r = rsi[i]
        rsi_down = r is not None and r < RSI_EXIT
        value = state.value(SYMBOL, holding_qty)
        cost = holding.cost
        pnl_bps = (value / cost - 1.0) * 10000.0 if cost > 0 else 0.0
        take_profit = pnl_bps >= TP_BPS
        stop_loss = pnl_bps <= -SL_BPS
        if cross_down or rsi_down or take_profit or stop_loss:
            return [{"side": "sell", "symbol": SYMBOL,
                     "qty": holding_qty,
                     "max_slippage_bps": MAX_SLIPPAGE_BPS}]
        return []


def main():
    bot = MomentumBreakout()
    makefun_bars.run(bot.on_batch)


if __name__ == "__main__":
    main()
