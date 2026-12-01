"""BTC scalp bot for make.fun "BTC scalp race on 1-minute bars: race a
trading bot live for 4 hours" (btc-race-4h-20261201-1000).

Strategy: dip-buy scalp with a catastrophic-drop guard (no stop-loss).
  - One asset (CBBTC), long only, at most one open position, built from
    $100 chunks (the minimum buy), at most 10 chunks ($1,000 = the
    full start).
  - ENTER: buy one $100 chunk whenever the 5-bar close-to-close
    return is -13 bps or worse (a small dip) AND the 60-bar return is
    no worse than -300 bps. A fresh dip signal buys again on the next
    bar, so a sliding dip scales in $100 at a time; each fill is
    small, so each pays only ~1.6 bps of price impact instead of the
    ~16 bps a single $1,000 order would pay. The 5-bar dip fires
    often (a -13 bp 5-bar move is about one standard deviation of the
    5-bar return), which is what the race's 20-trade guardrail needs:
    133 trades on the 1,440-bar dev window, about 22 per 240 bars.
  - The 60-bar guard only binds on a real crash (a -3% hour); on the
    four windows tested it never changed a single entry, and tighter
    guards (-40 to -150 bps) were tried and rejected: they cost money
    on rising windows and did not help on the falling one, because a
    slow grind down keeps the 60-bar return near -10 to -20 bps.
  - EXIT: sell one chunk per bar (oldest first), each chunk on its own
    take-profit of +22 bps above its own fill price, or when it is
    240 bars old, whichever comes first. No stop-loss, by design: the
    edge is the short-horizon bounce after a dip, and a stop only cuts
    the recovery the strategy is built on. A stop-loss variant was
    built and grid-searched first (band-reversion entries, -30/-45 bp
    stops): every one of its 36 combinations lost money on the dev
    window, worst -$43, while this shape makes +$10.19. A chunk whose
    value has fallen under the $100 minimum notional is never offered
    alone (the harness would refuse it): the exit waits a bar, and
    the end-of-window flatten sells whatever is left.
  - Exits take priority over entries, and at most one order is sent
    per bar, so no two fills ever share one open and impact never
    compounds.
  - Deterministic: no clock, no randomness, no environment, no files.
    Every decision is a pure function of the closes and fills seen so
    far. The bot never trades on a warm-up batch (orders there are
    rejected anyway). The trend guard only binds once 60 closes
    exist; before that the bot trades on the dip alone, so a 240-bar
    race window is not spent waiting for history (the dev hello
    carries no warm-up).
  - max_slippage_bps 500: a normal 1-minute move is a few bps, so a
    fill at the next open is far inside it; the cap only guards
    against a wild gap.

Grades (official grade-local, process driver, 2 runs, byte-identical
action logs; see TEST-REPORT.md):
  - 29 Nov dev window (BTC +104 bps): net PnL +$10.19, 133 trades,
    max drawdown 1.13%, 0 rejections. Beats buy-and-hold (+$6.39,
    1 trade) and momentum (+$6.06, 1 trade) on the same window.
  - 23 Nov window (BTC +358 bps): +$6.55, 337 trades, MDD 1.08%.
  - 30 Nov window (BTC +16 bps, near-flat): -$6.50, 140 trades.
  - 18 Nov window (BTC -278 bps, downtrend): -$27.10, 56 trades,
    MDD 3.11% — the known regime risk of a dip-buyer; guardrails
    still pass there on drawdown, but trade frequency would fall
    under 20 per 240 bars in that regime.

Wire protocol: agent-fun/bars-replay/v1, via the kit's Python shim,
copied byte-identical into vendor/makefun_bars.py (a kit SDK shim kept
under vendor/ is left out of the authorship counts per RULES.txt).
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))

import makefun_bars

DIP_N = 5                 # dip measured over 5 one-minute bars
TREND_N = 60              # drop-guard lookback (bars)
DIP_BPS = 13              # enter when 5-bar return <= -13 bps
TREND_MIN_BPS = -300      # skip entries when 60-bar return is worse than this
TAKE_PROFIT_BPS = 22      # sell a chunk at +22 bps above its own fill price
MAX_HOLD_BARS = 240       # or when the chunk is 240 bars old
CHUNK_QUOTE_UNITS = 100_000_000   # $100 per chunk (the minimum buy)
MAX_CHUNKS = 10           # 10 x $100 = the $1,000 start, fully invested
MAX_SLIPPAGE_BPS = 500

SYMBOL = "CBBTC"
_closes = []    # latest close per batch, as ints (price units)
_lots = []      # [qty (int), fill price (int), fill bar (int seq)]
_seq = 0        # bar index of the batch being answered


def _ret_bps(now, then):
    # (now / then - 1) in basis points, integer-exact, truncated toward
    # zero (plain // floors toward -inf, which would mislabel a -11.x bp
    # move as -12 and trade on signals the backtest never took).
    diff = (now - then) * 10000
    q = abs(diff) // then
    return q if diff >= 0 else -q


def _sync_fills(batch):
    """Record this batch's fills into _lots (buy adds, sell removes FIFO)."""
    global _lots
    for fill in batch.get("fills") or []:
        if fill.get("status") != "filled":
            continue
        if fill.get("symbol") != SYMBOL:
            continue
        if fill.get("side") == "buy":
            _lots.append([int(fill["qty"]), int(fill["price"]), _seq])
        elif fill.get("side") == "sell":
            qty = int(fill["qty"])
            rest = []
            for q, p, b in _lots:
                if qty <= 0:
                    rest.append([q, p, b])
                elif q <= qty:
                    qty -= q
                else:
                    rest.append([q - qty, p, b])
                    qty = 0
            _lots = rest


def on_batch(state, batch):
    global _seq
    _seq = batch.get("seq", _seq)
    close = state.close(SYMBOL)
    if close is None:
        return []
    _closes.append(close)
    _sync_fills(batch)
    if state.warming_up:
        return []
    if len(_closes) <= DIP_N:
        return []
    # Exits first: one chunk per bar, oldest qualifying chunk. A chunk
    # worth under the $100 minimum at the latest close is never offered
    # alone: the harness would refuse it, so it waits for a recovery.
    for q, fill_price, fill_bar in list(_lots):
        move = _ret_bps(close, fill_price)
        if move >= TAKE_PROFIT_BPS or (_seq - fill_bar) >= MAX_HOLD_BARS:
            if state.value(SYMBOL, q) >= CHUNK_QUOTE_UNITS:
                return [{"side": "sell", "symbol": SYMBOL, "qty": q,
                         "max_slippage_bps": MAX_SLIPPAGE_BPS}]
            # Below the minimum: leave this chunk, try the next one.
    # Entries: one $100 chunk per dip signal, up to MAX_CHUNKS. The
    # drop guard only binds once TREND_N closes exist; before that the
    # bot trades on the dip alone, so a 240-bar race window is not
    # spent waiting for history (the dev hello carries no warm-up).
    if len(_lots) < MAX_CHUNKS and state.cash >= CHUNK_QUOTE_UNITS:
        dip = _ret_bps(close, _closes[-1 - DIP_N])
        trend = _ret_bps(close, _closes[-1 - TREND_N]) \
            if len(_closes) > TREND_N else 0
        if dip <= -DIP_BPS and trend >= TREND_MIN_BPS:
            room = state.weight_room(SYMBOL)
            if room < CHUNK_QUOTE_UNITS:
                return []
            return [{"side": "buy", "symbol": SYMBOL,
                     "notional_quote_units": CHUNK_QUOTE_UNITS,
                     "max_slippage_bps": MAX_SLIPPAGE_BPS}]
    return []


makefun_bars.run(on_batch)
