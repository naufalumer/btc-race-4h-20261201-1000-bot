# TEST-REPORT — BTC scalp bot (btc-race-4h-20261201-1000)

All grades are the kit's official `grade-local` (process driver; this VM
has no Docker and no Python 3.13, so grading ran with a local
`python3.13` shim pointing at the system Python 3.12.3 — the bot uses
only standard-library features present in both; the grader runs the
pinned Python 3.13 image). Each grade runs the bot twice; the two
action logs must match byte for byte.

Kit reused: the bars-replay/v1 kit of the 29 Nov 4h race
(`btc-race-4h-20261129-1500-kit`). No kit URL is published in this
race's requirements JSON, so per the build brief the closest
bars-replay kit was reused. Consequence: local practice scores run on
that kit's dev window (24h ending 2026-11-29T15:00:00Z, BTC +104 bps),
NOT on this race's dev window (24h ending 2026-12-01T10:00:00Z). The
server grades the dev gate on the real window; the numbers below are
the best available proxy, plus three other windows for robustness.

## Final bot (DIP 13, TP 22, HOLD 240, guard -300 bps, 10 x $100)

| Window | BTC move | Net PnL | Trades | Max DD | Rej. | Fees | Reproduced |
|---|---|---|---|---|---|---|---|
| 29 Nov dev (home) | +104 bps | **+$10.19** | 133 | 1.13% | 0 | $5.61 | yes |
| 30 Nov window | +16 bps | -$6.50 | 140 | 2.25% | 0 | — | yes |
| 23 Nov window | +358 bps | **+$6.55** | 337 | 1.08% | 1 | — | yes |
| 18 Nov window | -278 bps | -$27.10 | 56 | 3.11% | 0 | — | yes |

- Dev gate (home window): PASS, +$10.19 > $0.
- Race guardrail proxy: 133 trades / 1,440 bars ≈ 22 per 240 bars
  (needs ≥ 20; the bot starts trading from bar 6, since the drop
  guard only binds once 60 closes exist and the dev hello carries no
  warm-up). In a downtrend regime the proxy falls to ~9 per 240 bars
  for every variant tested — the guardrail would fail there
  regardless of parameters.
- Drawdown is 1.1–3.1% on all four windows, far under the 25% cap.

## Kit baselines on the home window (same grader)

| Bot | Net PnL | Trades | Max DD |
|---|---|---|---|
| buy-and-hold | +$6.39 | 1 | 2.27% |
| hold-cash | $0.00 | 0 | 0.00% |
| momentum | +$6.06 | 1 | 2.27% |
| ema-cross | -$91.37 | 55 | 9.25% |
| rsi-bollinger | -$41.12 | 20 | 5.23% |
| adx-momentum | -$43.26 | 31 | 5.96% |

The final bot beats buy-and-hold and momentum on PnL and beats every
baseline on trade frequency. (These numbers reproduce the 29 Nov
build's baseline grades to the cent.)

## What was tried and rejected

1. **Band-reversion + stop-loss (v1/v2, 48 + 36 combos).** Entries on
   price ≥ 8–35 bps below the 20-bar mean, exits per chunk or
   whole-position at +15–35 bps TP / -30–60 bps SL / 90–120 bar hold.
   Every combination lost money on the home window (best -$6.03,
   worst -$43.10). Two structural findings: (a) a take-profit under
   ~22 bps cannot cover the ~15 bp round-trip cost of a $100 chunk
   (4 bp fee + 2 bp slippage + ~1.6 bp impact, each side); (b) a
   stop-loss only cuts the recovery the dip edge is built on, and a
   single $100 chunk that has fallen 40 bps is worth $99.96 — under
   the $100 minimum notional, so its sell is refused (v1 logged 943
   rejections; the value guard in the final bot fixes this by never
   offering an under-minimum chunk alone).
2. **Tighter trend guards (v5, 6 combos).** 60-bar guard at -40/-60/
   -100 bps: home PnL fell to +$8.72–$9.97 (from +$11.29 at -300)
   and the 18 Nov downtrend PnL was IDENTICAL (-$27.43) — the guard
   never binds in a slow grind down, where the 60-bar return sits
   near -10 to -20 bps. Kept at -300 bps as a crash-only guard.
3. **DIP/TP frontier (v3/v4/v6).** DIP 10 → +$1.2–$2.5 (92 trades);
   DIP 12/TP 22 → +$9.44 (142 trades); DIP 13/TP 22 → +$10.19
   (133 trades, chosen); DIP 14/TP 22 → +$11.29 (121 trades);
   DIP 14/TP 30 → +$11.73 (95 trades — best PnL, but the race
   proxy is ~16 trades per 240 bars, under the 20-trade bar).
   HOLD 240 beat HOLD 120 on every combination (+$1–2).
   The chosen point is the best PnL among variants holding
   ≥ 130 trades on the home window.

## Determinism

`grade-local` runs every variant twice; all reported runs finished
with `reproduced: true` (byte-identical action logs). The bot reads
no clock, no environment, no files, no randomness: every decision is
a pure function of closes and fills. Final action-log sha256 prefix:
`ce88aaec933410f3` (grade-local, home window).
