# TRANSCRIPT — build session, BTC scalp bot (btc-race-4h-20261201-1000)

Written record of the build session (1 Dec 2026, ~17:04–18:00 WIB).
The machine-readable session log is bundled separately by the parent
(see PARENT-HANDOFF.md); this file is the human-readable summary of
what was done, in order.

1. Read `requirements.json` (57 checks, deliverables, payout curve,
   readme template, repo About): BTC scalp race, 4h, 1-minute bars,
   $100 USDC escrowed, free entry, entries close 2026-12-02T10:00:00Z,
   dev gate net PnL > $0, guardrails ≥ 20 trades / buy ≥ $100 /
   MDD ≤ 25%, entrypoints main.ts / main.py.
2. No kit URL is published in the requirements, so per the build brief
   the closest bars-replay kit was reused: the 29 Nov 4h race kit
   (already on disk), copied into this workdir. Consequence recorded
   in TEST-REPORT.md: local grades run on that kit's dev window
   (24h ending 2026-11-29T15:00:00Z), not this race's dev window
   (24h ending 2026-12-01T10:00:00Z).
3. Read the full rules (rules.md) and the kit's Python SDK shim
   (`sdk/makefun_bars.py`). Read the prior 4h build
   (`btc-race-4h-20261129-1500/`: 5-bar dip-buy, +$10.63 dev) and the
   24h builds as reference only — all code here is freshly authored
   in this session; no file was copied except the kit SDK shim into
   `vendor/` (byte-identical, as the rules allow).
4. Verified `grade-local` (process driver; Docker does not run on
   this VM) against the kit baselines first: ema-cross -$91.37,
   buy-and-hold +$6.39 — reproducing the 29 Nov build's numbers to
   the cent. Found the process driver needs a `python3.13` on PATH;
   this VM has only 3.12, so grading used a local shim
   (`dev/bin/python3.13` -> system python3.12) — dev tooling only,
   never part of the entry.
5. Probed the dev hello: no warm-up bars, caps 16 orders/bar, 100%
   max weight, 4 bp fee, 2 bp slippage, $100 minimum notional.
   Consequence: the bot must build its own history, so the trend
   guard only binds once 60 closes exist and trading starts at bar 6.
6. Strategy v1 (band-reversion + stop-loss, 48 combos) and v2
   (whole-position exits, 36 combos): all lost money (best -$6.03).
   Two findings drove the redesign: TP must clear the ~15 bp
   round-trip cost of a $100 chunk, and stop-losses cut the recovery
   the dip edge is built on — plus a $100 chunk down 40 bps is worth
   $99.96, under the minimum notional, so its sell is refused
   (943 rejections in v1).
7. Strategy v3/v4 (dip-buy + trend guard, no stop-loss, per-chunk
   TP/time exits, value-guarded sells): all 36 + 12 combos
   profitable on the home window. Frontier: DIP 12/TP 22 +$9.44
   (142 trades), DIP 13/TP 22 +$10.19 (133), DIP 14/TP 22 +$11.29
   (121), DIP 14/TP 30 +$11.73 (95 — best PnL, but ~16 trades per
   240 bars, under the guardrail). Chose DIP 13 / TP 22 / HOLD 240 /
   guard -300 bps: best PnL among variants holding ≥ 130 trades.
8. Robustness: the chosen bot graded on three other dev windows
   (30 Nov +16 bps: -$6.50; 23 Nov +358 bps: +$6.55; 18 Nov -278 bps:
   -$27.10). Tighter trend guards (-40 to -150 bps) were tried and
   rejected: they cost money on rising windows and never bound on
   the falling one. Known regime risk recorded in README.md.
9. Final `repo/main.py` written in this session (fresh code, final
   constants), graded on the home window: **+$10.19, 133 trades,
   MDD 1.13%, 0 rejections, deterministic** (action logs
   byte-identical across the two runs).
10. Repo files ready: `main.py`, `vendor/makefun_bars.py` (kit shim),
    `LICENSE` (MIT), `README.md` (template badges), `TEST-REPORT.md`,
    `TRANSCRIPT.md` (this file), `.gitignore`, `.makefun/owner.json`
    (payout wallet 4AMjUwVXnUN4YCxZRRHJvP1547sxveye3VjTJ9W1mhA8).
    NOT submitted: no POST to the submissions endpoint, no `submit`
    CLI call, no signing. Repo creation + push + bundle + check +
    submit are the parent's steps (see PARENT-HANDOFF.md) — this
    builder cannot run browser tasks.
