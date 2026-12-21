# Gate row D re-run after the offer fix (T-0830, 2026-12-21)

Code under test: `2fde306f` (T-0829 offer multi-select picks `6675d03d`, T-0833 per-task globals).

## Archive moves

- Fixed old dumps -> `fuzz_reports/archive/fixed_2026-12-19/` (README names cause, ticket and commit):
  official `fuzz_mixed_seed65.json` (T-0268 `1cedbe0d`), PAX `fuzz_mixed_seed58.json` (T-0716 `b58f74ab`),
  PAX `fuzz_siege_seed83.json` (T-0750 `adcaef0f`, T-0755 `55d65395`). No replay (user decision 2026-12-20).
- The 2026-12-20 night report of the stalled match and its `failures/` -> `fuzz_reports/archive/greedy_2026-12-20/official/4p/`.
- `fuzz_reports/official/` and `fuzz_reports/pax/` hold no dumps from before 2026-12-20.

## Runs

Command (step 2):
`uv run python -m src.arena --bots "greedy;explorer=greedy:explore=0.3" --content official --players 4 --games 1 --seed 201 --vp 10 --max-rounds 12 --jobs 8 --save-games --out fuzz_reports/greedy/official/4p_rerun`

| Run | Matches | Valid / invalid | Ended | Rounds | Rejected generated offers | Factions | Winners |
|---|---|---|---|---|---|---|---|
| official 4p seed 201 re-run | 4 rotations | 4 / 0 | 4 by victory | 9 each (1328-1510 steps) | 0 (night: 6) | Bastion, L1Z1X, Mentak, Sardakk N'orr | explorer 4/4 (L1Z1X 2, Mentak 2) |

Report: `fuzz_reports/greedy/official/4p_rerun/arena_1g4p_seed201_20261221-120651.json`. No fallbacks, no errors.
The round-7 stall (N'orr Supremacy / Dame Briar offers under an open REACTION window) is gone.

Step 3 (wider sweep, `--players 3 --games 2 --seed 301` and `--players 4 --games 2 --seed 401`) was **not run**:
the user paused the session for a handoff. It is the next step of T-0830.

## Gate

`uv run python -m src.audit.gate --write` - row D **GREEN**: official 10 games, 0 failures; PAX 9 games, 0 failures.
No new failures, so no new director tickets.
