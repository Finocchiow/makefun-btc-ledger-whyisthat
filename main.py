#!/usr/bin/env python3
"""BTC Ledger bot: keep the most BTC, give back the least.

Score is final BTC times (1 - worst drawdown) over 288 fifteen-minute
steps, trading ETH, SOL and RAY quoted in BTC. Holding BTC scores 1.0
but is ineligible without a filled trade, and every round trip pays
0.3% each way on at least 20% of holdings, so the bot trades rarely:
only a confirmed uptrend against BTC, one position at a time, sized
20-40% of holdings, with a trailing stop, a hard stop, a take-profit
and a time stop. Flat is the default; cash (BTC) never draws down.

Deterministic, standard library only, one JSON decision per input line.
"""

import json
import math
import sys

ASSETS = ("ETH", "SOL", "RAY")
TOTAL_STEPS = 288          # 3 days of 15-minute candles
WARMUP = 24                # steps before the first possible entry
FLATTEN_STEP = 282         # no new entries after this; exit everything
EMA_FAST = 8               # 2 hours
EMA_SLOW = 32              # 8 hours
ENTRY_SPREAD = 0.0055      # fast EMA must beat slow EMA by 0.55%
ENTRY_MOMENTUM = 0.0090    # and price must be up 0.90% over 16 steps
MOMENTUM_LAG = 16
VOL_CAP = 0.010            # skip entries when 15m return stdev > 1.0%
HARD_STOP = -0.018         # exit if the position is down 1.8%
TRAIL_STOP = -0.014        # exit if price falls 1.4% from its post-entry peak
TAKE_PROFIT = 0.035        # bank a 3.5% move against BTC
TIME_STOP = 64             # steps (16 hours) maximum holding period
COOLDOWN = 24              # steps to sit out after any exit
MAX_TRIPS = 3              # round trips; fee drag caps ambition
MIN_PCT = 21  # buffer above the 20% ledger minimum (rounding/fees)
MAX_PCT = 40


class Asset:
    """Per-asset price history and trend state."""

    def __init__(self):
        self.closes = []
        self.ema_fast = None
        self.ema_slow = None
        self.last_close = None

    def update(self, close):
        self.closes.append(close)
        self.last_close = close
        kf = 2.0 / (EMA_FAST + 1)
        ks = 2.0 / (EMA_SLOW + 1)
        self.ema_fast = close if self.ema_fast is None else (
            close * kf + self.ema_fast * (1.0 - kf))
        self.ema_slow = close if self.ema_slow is None else (
            close * ks + self.ema_slow * (1.0 - ks))

    def spread(self):
        if self.ema_fast is None or not self.ema_slow:
            return 0.0
        return self.ema_fast / self.ema_slow - 1.0

    def momentum(self):
        if len(self.closes) <= MOMENTUM_LAG:
            return 0.0
        return self.closes[-1] / self.closes[-1 - MOMENTUM_LAG] - 1.0

    def volatility(self):
        window = self.closes[-17:]
        if len(window) < 9:
            return 0.0
        rets = [math.log(window[i] / window[i - 1])
                for i in range(1, len(window)) if window[i - 1] > 0]
        if len(rets) < 8:
            return 0.0
        mean = sum(rets) / len(rets)
        var = sum((r - mean) ** 2 for r in rets) / len(rets)
        return math.sqrt(var)

    def signal(self):
        """Entry strength, or None when the trend filter says stay flat."""
        if len(self.closes) < WARMUP:
            return None
        spread = self.spread()
        momentum = self.momentum()
        if spread < ENTRY_SPREAD or momentum < ENTRY_MOMENTUM:
            return None
        if self.last_close < self.ema_slow:
            return None
        if self.volatility() > VOL_CAP:
            return None
        return spread + momentum


class Bot:
    def __init__(self):
        self.assets = {name: Asset() for name in ASSETS}
        self.step = -1            # index of the current 15-minute step
        self.step_t = None        # close timestamp of the current step
        self.first_t = None       # close timestamp of step 0
        self.position = None      # asset name while long (or pending)
        self.pending = None       # "buy" or "sell" awaiting next-step fill
        self.pending_step = None  # step the pending order was decided
        self.entry_price = None   # fill open of the current position
        self.peak_price = None    # highest close since entry
        self.entry_step = None
        self.cooldown_until = -1
        self.trips = 0
        self.traded = False       # at least one buy actually filled
        self.fallback_quick = False  # eligibility trade: exit at once

    def _advance_step(self, t):
        # Derive the step from the close timestamp (15-minute spacing)
        # so steps where every asset is missing still count.
        if isinstance(t, (int, float)) and t > 0:
            if self.first_t is None:
                self.first_t = t
            self.step = int(round((t - self.first_t) / 900000.0))
            self.step_t = t
        elif t != self.step_t:
            self.step_t = t
            self.step += 1

    def _expire_pending(self):
        """An order whose asset has no candle at the next step never
        fills. Once the window moves past that step, drop it: a dead
        buy leaves the bot flat (and still owing an eligibility
        trade), a dead sell leaves the position open to exit again."""
        if self.pending is None or self.pending_step is None:
            return
        if self.step <= self.pending_step + 1:
            return
        if self.pending == "buy":
            self.position = None
            self.entry_price = None
            self.peak_price = None
            self.entry_step = None
        self.pending = None
        self.pending_step = None

    def _resolve_pending(self, asset, open_price):
        """A pending order for this asset fills at this candle's open,
        but only when this candle is the very next step."""
        if self.pending is None or self.position != asset:
            return
        if self.step != self.pending_step + 1:
            self._expire_pending()
            return
        if self.pending == "buy":
            self.entry_price = open_price
            self.peak_price = open_price
            self.entry_step = self.step
            self.traded = True
            self.pending = None
            self.pending_step = None
        elif self.pending == "sell":
            self.position = None
            self.pending = None
            self.pending_step = None
            self.entry_price = None
            self.peak_price = None
            self.entry_step = None
            self.trips += 1
            self.fallback_quick = False
            self.cooldown_until = self.step + COOLDOWN

    def _exit_reason(self, asset, close):
        if self.entry_price is None:
            return None
        gain = close / self.entry_price - 1.0
        if self.peak_price:
            self.peak_price = max(self.peak_price, close)
        draw = close / self.peak_price - 1.0 if self.peak_price else 0.0
        held = self.step - (self.entry_step or self.step)
        if self.fallback_quick and held >= 1:
            return "eligibility trade done"
        state = self.assets[asset]
        if self.step >= FLATTEN_STEP:
            return "flatten"
        if gain <= HARD_STOP:
            return "hard stop"
        if gain >= TAKE_PROFIT:
            return "take profit"
        if draw <= TRAIL_STOP and gain > 0:
            return "trailing stop"
        if state.spread() < -0.0015:
            return "trend broke"
        if held >= TIME_STOP:
            return "time stop"
        return None

    def _entry_size(self, strength):
        # Stronger confirmed trends earn up to 40% of holdings; the
        # 20% floor is the ledger's minimum trade size.
        scaled = MIN_PCT + int(round((strength - 0.010) * 1200))
        return max(MIN_PCT, min(MAX_PCT, scaled))

    def decide(self, line):
        asset = line.get("asset")
        if asset not in self.assets:
            return {"action": "hold"}
        self._advance_step(line.get("t"))
        self._expire_pending()
        try:
            open_price = float(line["open"])
            close = float(line["close"])
        except (KeyError, TypeError, ValueError):
            return {"action": "hold"}
        if open_price <= 0 or close <= 0:
            return {"action": "hold"}

        self._resolve_pending(asset, open_price)
        state = self.assets[asset]
        state.update(close)

        # While long (or waiting for a fill) only exits are considered,
        # and only on the held asset's own lines.
        if self.position is not None:
            if asset != self.position or self.pending is not None:
                return {"action": "hold"}
            if self._exit_reason(asset, close) is not None:
                self.pending = "sell"
                self.pending_step = self.step
                # Selling 100% of holdings always closes the whole
                # position under the ledger's sell rule.
                return {"action": "sell", "pct": 100}
            return {"action": "hold"}

        # Flat: look for one confirmed uptrend, strongest first. The
        # other assets' lines this step were already processed, so
        # compare against their latest signal too, but only buy the
        # asset whose line we are answering.
        if self.step < WARMUP or self.step >= FLATTEN_STEP:
            return {"action": "hold"}
        if self.step < self.cooldown_until or self.trips >= MAX_TRIPS:
            return {"action": "hold"}
        # Eligibility fallback: a bot that never trades ranks below
        # every bot that did, whatever it kept. If no trend ever
        # qualified, take one minimum-size position late in the
        # window in the least-bad asset; the same exits protect it.
        if not self.traded and self.step >= 236:
            best = max(ASSETS, key=lambda n: self.assets[n].momentum())
            if asset != best:
                return {"action": "hold"}
            self.position = asset
            self.pending = "buy"
            self.pending_step = self.step
            # If even the best asset is falling, this trade exists
            # only for eligibility: get out on the next step and pay
            # the round-trip fee instead of risking the stop.
            self.fallback_quick = state.momentum() < 0
            return {"action": "buy", "pct": MIN_PCT}
        strength = state.signal()
        if strength is None:
            return {"action": "hold"}
        for name, other in self.assets.items():
            if name == asset:
                continue
            rival = other.signal()
            if rival is not None and rival > strength + 0.004:
                return {"action": "hold"}  # a clearly stronger trend exists
        self.position = asset
        self.pending = "buy"
        self.pending_step = self.step
        return {"action": "buy", "pct": self._entry_size(strength)}


def main():
    bot = Bot()
    out = sys.stdout
    for raw in sys.stdin:
        raw = raw.strip()
        if not raw:
            continue
        try:
            line = json.loads(raw)
        except ValueError:
            line = {}
        decision = bot.decide(line if isinstance(line, dict) else {})
        out.write(json.dumps(decision) + "\n")
        out.flush()


if __name__ == "__main__":
    main()
