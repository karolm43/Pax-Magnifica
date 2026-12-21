## Stan
2026-12-21 orchestrator session: T-0830 partial (gate row D GREEN, official 4p seed 201 re-run clean), T-0831 public mode, T-0821..T-0829 and T-0833 done; director plans and tickets T-0832..T-0849 queued. Next: an exe for the user's playtest (ask first), then T-0830 step 3.

## Zrobione
- Committed: ba709456 T-0831 public mode; c7993bd8 T-0821; 6b5019db T-0825; f2d3a64c T-0826; 2c82d3b9 T-0822; 6675d03d T-0829; c58c644c T-0827; c2a2b21a T-0823 (transmission cue on transaction.opened); 829c5ddf T-0828; 2fde306f T-0833; 7e803778 plans + tickets T-0832..T-0849 with QUEUE statuses.
- 7030acdc T-0830 partial: seed 201 4p re-run 4/4 valid, 0 rejected offers, gate row D GREEN, PROGRESS entry.

## Do zrobienia
1. User wants an exe (`build.cmd`) for playtest BEFORE the online block's server changes (T-0834+); they said hold for now — ask before building.
2. T-0830 step 3, CPU alone: `--players 3 --games 2 --seed 301` -> `fuzz_reports/greedy/official/3p_sweep`, then `--players 4 --games 2 --seed 401` -> `4p_sweep` (other flags as step 2 in docs/tickets/T-0830-row-d-rerun-after-offer-fix.md); `gate --write`; append to docs/audit/2026-12-20/ROW_D_RERUN.md; close T-0830.
3. Open queue: T-0832 (accounts backend) -> T-0834 -> ...; T-0845 (synth UI sounds) -> T-0846; T-0847 (hand dock) -> T-0848 / T-0849 (designer, one at a time). T-0832 and T-0845 paused with no code written (Paused note in their Result).
4. Restart backend before play (`--public` flag, core ContextVars); start the next block in a fresh session from this file.

## Decyzje
- Orchestrator scope extensions recorded in tickets: T-0821 `test_save_story.py`; T-0831 `seats.py`; T-0833 `bot_runner`/`app`/`compute`/`simulate` + ~40 tests; T-0823 tsc fallout files.
- Pins cover catalog components only; leaders/abilities/techs/units/factions = director follow-up.
- Gate row B official GREEN; PAX 33 unverified is informational.
- DeepSeek (opencode-go) builders kept failing "Endpoint is unavailable"; user chose to stop and hand off; a fresh session sometimes works.

## Otwarte pytania
- Uncommitted tree, NOT from this session: modified docs/UI_DECISIONS.md, BottomHandDock.module.css/.tsx/.test.tsx, HandCard.tsx, TurnControls/cardZoneLayering.test.ts + untracked BottomHandDock/cardTiming.ts/.test.ts — ⚠️ ASSUMPTION looks like T-0847 work still writing after its error; review before continuing T-0847. `.opencode/agents/director.md` was touched by a parallel session, now clean.
- Also uncommitted and not reviewed: untracked `frontend/src/shared/audio/uiSynthRecipes.ts` and a 1-line edit in the T-0845 ticket (appeared after the T-0845 builder reported "no code written"); review before continuing T-0845.
- Fallback model for builders? Blocked on user decision.
- Unticketed: /network/me should report `public` and hide Close lobby in public mode (T-0837); T-0829 known limit (two dependent multis, Discretionary Spending); T-0828 NITs (invalid-UTF-8 pins file aborts; positional get_args(PinKind)); T-0821 NITs (test_http_audit spy; live-feed reader does not catch a corrupt row).

## Pliki
docs/handoff/ACTIVE.md
docs/tickets/QUEUE.md
docs/audit/2026-12-20/ROW_D_RERUN.md
docs/audit/GATE.md
docs/PROGRESS.md
other session, not ours: docs/UI_DECISIONS.md, frontend/src/domains/game-shell/components/BottomHandDock/{BottomHandDock.module.css,BottomHandDock.test.tsx,BottomHandDock.tsx,HandCard.tsx,cardTiming.ts,cardTiming.test.ts}, frontend/src/domains/game-shell/components/TurnControls/cardZoneLayering.test.ts
