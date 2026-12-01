"""cbBTC/USDC 1-minute trend-ride bot for make.fun's btc-race-24h-20261201-1800.

Strategy (written from the bounty spec, no baseline copied):
  * Long only, $1,000 paper, at most one open position, full equity per entry.
  * ENTRY: once at least 272 closes are seen, buy the whole cash balance when
    the close is above its 270-bar EMA and the 240-bar return is above +0.2%.
    The long lookbacks keep the bot out of 1-minute noise: a round trip costs
    roughly 26-40 bps in fee + slippage + price impact, so only multi-hour
    trends are worth trading. Fewer, longer trades beat whipsawing.
  * EXIT (sell everything): the close falls below its 300-bar EMA, or 1.2%
    below the highest close since entry (trailing stop), or 2.0% below the
    fill price (hard stop). A 10-bar cooldown follows every exit.
  * SAFETY TRADE: if 1,350 closes have passed with zero filled trades (a flat
    or steadily falling window where the trend filter never fires), buy a
    small $25 probe and sell it 10 bars later (or on a +/-0.5% move). This
    guarantees the race guardrail's "at least 1 trade" without risking the
    bankroll on a window the trend filter says to avoid.

Determinism: the bot's decisions are a pure function of the bars it has been
sent. No clock, no randomness, no network, no files outside the repo, no
environment reads. EMAs are updated incrementally from integer closes, so
the two graded executions produce byte-identical action logs.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))
import makefun_bars

SYMBOL = "CBBTC"

# --- strategy parameters (selected on the dev window, see README) ---
ENTRY_EMA = 270        # entry trend filter: close above this EMA
EXIT_EMA = 300         # exit trend filter: close below this EMA
MOM_BARS = 240         # momentum lookback (bars)
MOM_MIN_BPS = 20       # minimum 240-bar return to enter (+0.2%)
MIN_CLOSES = 272       # closes needed before the first entry is allowed
TRAIL_BPS = 120        # trailing stop below the peak close since entry (1.2%)
STOP_BPS = 200         # hard stop below the fill price (2.0%)
COOLDOWN_BARS = 10     # bars to wait after an exit before re-entering
MAX_SLIPPAGE_BPS = 150  # max slippage vs the latest close (1.5%)

# --- safety (guardrail) trade ---
SAFETY_BAR = 1350      # closes seen before the probe fires
SAFETY_USD = 25        # probe size in USDC
SAFETY_HOLD_BARS = 10  # bars to hold the probe
SAFETY_MOVE_BPS = 50   # exit the probe early on a +/-0.5% move

BPS = 10000


class Bot:
    def __init__(self):
        self.closes = []          # int closes, oldest first
        self.ema_entry = None     # float EMA(ENTRY_EMA) of closes
        self.ema_exit = None      # float EMA(EXIT_EMA) of closes
        self.filled_trades = 0    # filled own orders (flatten closes excluded)
        self.cooldown = 0         # bars left before re-entry is allowed
        self.entry_price = 0      # fill price of the open position (int)
        self.peak = 0             # highest close since entry (int)
        self.safety = False       # True while the probe position is open
        self.safety_bar = 0       # len(closes) when the probe buy was decided
        self.safety_close = 0     # close when the probe buy was decided
        self.safety_tries = 0     # probe attempts, so each gets a fresh id

    def _update_indicators(self, close):
        self.closes.append(close)
        if self.ema_entry is None:
            self.ema_entry = float(close)
            self.ema_exit = float(close)
        else:
            a_in = 2.0 / (ENTRY_EMA + 1)
            a_out = 2.0 / (EXIT_EMA + 1)
            self.ema_entry = a_in * close + (1.0 - a_in) * self.ema_entry
            self.ema_exit = a_out * close + (1.0 - a_out) * self.ema_exit

    def _note_fills(self, fills):
        for f in fills or []:
            if f.get("status") != "filled":
                continue
            cid = f.get("client_id", "")
            if cid.startswith("_"):
                continue  # the harness's own flatten close, not our trade
            self.filled_trades += 1
            if f.get("side") == "buy":
                self.entry_price = int(f["price"])
                self.peak = self.entry_price
                if cid.startswith("safety"):
                    self.safety = True
            elif f.get("side") == "sell":
                self.safety = False
                self.entry_price = 0
                self.peak = 0

    def on_batch(self, state, batch):
        # Only act on batches that carry a fresh bar for our symbol.
        bars = [b for b in batch.get("bars", []) if b.get("symbol") == SYMBOL]
        if not bars:
            return []
        close = int(bars[-1]["c"])
        self._note_fills(batch.get("fills", []))
        self._update_indicators(close)
        if self.cooldown > 0:
            self.cooldown -= 1
        # Warm-up bars only build history: any order decided on one is
        # rejected by the harness, so decide nothing until trading opens.
        if state.warming_up:
            return []

        holding = state.positions.get(SYMBOL)
        qty = holding.qty if holding is not None else 0
        n = len(self.closes)

        if qty > 0:
            if close > self.peak:
                self.peak = close
            if self.safety:
                held = n - self.safety_bar
                moved_bps = (close - self.safety_close) * BPS // self.safety_close
                if held >= SAFETY_HOLD_BARS or abs(moved_bps) >= SAFETY_MOVE_BPS:
                    return self._sell(state)
                return []
            exit_ema = n >= EXIT_EMA + 1
            if (exit_ema and close < self.ema_exit) \
                    or close * BPS < self.peak * (BPS - TRAIL_BPS) \
                    or close * BPS < self.entry_price * (BPS - STOP_BPS):
                self.cooldown = COOLDOWN_BARS
                return self._sell(state)
            return []

        # Flat: look for an entry.
        if n >= MIN_CLOSES and self.cooldown == 0 and close > self.ema_entry:
            mom = (close - self.closes[-1 - MOM_BARS]) * BPS // self.closes[-1 - MOM_BARS]
            if mom > MOM_MIN_BPS:
                return self._buy_full(state)
        # Guardrail probe: a flat/falling window where the trend filter
        # never fired. Small, time-boxed, and only once per window.
        if self.filled_trades == 0 and n >= SAFETY_BAR and state.cash >= SAFETY_USD * 1000000:
            self.safety_bar = n
            self.safety_close = close
            self.safety_tries += 1
            return [{
                "side": "buy",
                "client_id": "safety%d" % self.safety_tries,
                "symbol": SYMBOL,
                "notional_quote_units": SAFETY_USD * 1000000,
                "max_slippage_bps": MAX_SLIPPAGE_BPS,
            }]
        return []

    def _buy_full(self, state):
        cash = int(state.cash)
        if cash < 1000000:  # below the $1 minimum notional
            return []
        return [{
            "side": "buy",
            "symbol": SYMBOL,
            "notional_quote_units": cash,
            "max_slippage_bps": MAX_SLIPPAGE_BPS,
        }]

    def _sell(self, state):
        holding = state.positions.get(SYMBOL)
        if holding is None or holding.qty <= 0:
            return []
        return [{
            "side": "sell",
            "symbol": SYMBOL,
            "qty": holding.qty,
            "max_slippage_bps": MAX_SLIPPAGE_BPS,
        }]


def main():
    bot = Bot()
    makefun_bars.run(bot.on_batch)


if __name__ == "__main__":
    main()
