# Ticket Queue

Finished rows move to `QUEUE_HISTORY.md` when their block closes.

## Road to the base (user decision 2026-12-16) - READ FIRST

User: "do everything that is already ticketed, except the trailer and the animations; do not start new things,
record them; I want a base to build on." This list is the execution order; it overrides older block notes where
they differ. Rows of the table below stay the source of truth for `Owns (files)`.

**Freeze rule.** Until the last step below is done, no new feature, look or polish ticket enters the queue. A new
idea or review finding goes to `## Backlog` (one line, no ticket). Allowed new tickets: only a bug that breaks
something already built (stall, crash, wrong rule, 422 in a normal flow) - e.g. the gate row D failures found by
T-0257. T-0632 / T-0574 findings: blockers become tickets, everything else goes to the Backlog.

**Designer authority (user decision 2026-12-17).** The designer owns the look of the whole frontend: any CSS,
presentational markup, DS primitive, icon, motion or layout in `frontend/src`, and may fix visual defects outside
its ticket (listed in `## Result`). Limits: no behaviour / flow / request logic, no backend, the z-index order stays
as decided, and files another running ticket owns are off limits. `Owns (files)` of designer rows is a minimum.

**Excluded (parked):** T-0148..T-0152 animations; T-0250, T-0264, T-0278 trailer.
**Blocked on the user:** T-0619, T-0620 (the user writes the briefings from `docs/briefing/drafts/`).

Order (two lanes run in parallel; disjoint files per the table):

| # | Builder / scribe lane | Designer lane (one at a time, user reviews each) |
|---|---|---|
| **DS-0** | **done** - Discordant Stars factions in the Faction Codex (T-0676..T-0682), display only, PAX only; lore for every faction component. Details: QUEUE_HISTORY.md. | - |
| **LORE-1** | **CLOSED (user 2026-12-19).** Official-game lore = the older entries, DS lore = the rewrites (`7091eadd`). `cardLore.ts` and `paxLore.ts` stay user-curated: no ticket edits them without the user asking. Follow-up: T-0724. Details: QUEUE_HISTORY.md. | - |
| 0 | done; details: QUEUE_HISTORY.md | - |
| 1 | done; details: QUEUE_HISTORY.md | - |
| 2 | done; details: QUEUE_HISTORY.md | - |
| 3 | done; details: QUEUE_HISTORY.md | - |
| 4 | done; details: QUEUE_HISTORY.md | - |
| 5 | done; details: QUEUE_HISTORY.md | - |
| 6 | done; details: QUEUE_HISTORY.md | - |
| 7 | done; details: QUEUE_HISTORY.md | - |
| 8 | done; details: QUEUE_HISTORY.md | - |
| 9 | superseded by the 9b surface passes; details: QUEUE_HISTORY.md | - |
| 9a | PAX 1.1 block - done; details: QUEUE_HISTORY.md | - |
| 9b | UI regression block - done; details: QUEUE_HISTORY.md | - |
| 9c | UI scale block - done; details: QUEUE_HISTORY.md | - |
| 10 | T-0574 full window re-sweep, gate row E refreshed (CPU alone). **Its `npm run e2e:windows` waits for T-0703, T-0704, T-0705 committed**; the save regeneration (fuzz pax + flows) may run before | - |
| **10a** | **T-0574 FIX BLOCK - done** (T-0707..T-0720). Details: QUEUE_HISTORY.md. | Then **T-0721 run 3** (orchestrator, after all of 10a). |
| 11 | T-0257 night audit, gate row D refreshed; its failures become bug tickets and are fixed; gate row A leak - RESOLVED (director 2026-12-19: `find_leaks` minus `ALLOWED` = 0 at `7091eadd`, the "silence" key is gone after the user's lore merge; nothing to fix, the next `gate --write` shows it) | - |
| 12 | Human playtest of one full game (gate row F) by the user; blockers fixed | - |
| 13 | T-0248 online beta | - |

Base is reached when steps 0-12 are done and `docs/audit/GATE.md` rows A-E are green. **v1 = official content only
(user decision 2026-12-19):** since T-0742 only the official column decides a row; PAX 1.1 is v1.1, the PAX column
and its findings stay informational. Step 10 (window sweep) is retired: row E comes from T-0741 + T-0748 (T-0749).

## Backlog (not scheduled until the base is reached)

One line per idea: date - what - who asked. Promoted to a ticket only after the base.

- 2026-12-19 - "Start from a situation" dev menu (space combat vs faction X, agenda Y, card Z in hand) built on
  God-Mode, to test rare cards in 30 s - director proposal, after the first full game.
- 2026-12-19 - Player conveniences to verify then ticket: "your turn" notification (sound / tab title) in network
  games, bot takes a disconnected seat and gives it back, hotkeys (end turn, pass, hand), "why can't I play this"
  reason on a greyed card, one-click "resume last game" - director proposal, after the first full game.
- 2026-12-16 - T-0596 residuals (Winnu 1366 "More below" cue over tech text, empty band under ship chips at 1920,
  `VariantStageOneCard` variant-aware lookup, `.homeStatus` 2 lines) - director.
- 2026-12-17 - `tests/engine/test_route_coverage.py::test_every_actor_post_route_is_mapped_or_exempt` fails: `/relic/use` (route since 24749fe1) is neither in `bot_http.HTTP` nor exempt - map it or exempt it - orchestrator (T-0685 QA).
- 2026-12-17 - bot engine suite red BEFORE PAX 1.1 (the same 8 fail at cb212cb7; PAX 1.1 added none):
  `uv run pytest -n auto tests/engine` = 11 failed / 321 passed. (1) fuzz `JSON round-trip changes fields ['setup']`
  while p2 nekro / p6 cabal are still "choosing their setup" in STRATEGY round 1 (`test_fuzz_games` random seed 11,
  pax seed 1; random seeds 2/125 and pax seed 2 fail the same way only under xdist) - possible real save/load bug of
  mid-setup state, suspect the lobby/draft commits (T-0624 era); (2) `test_passive_games` bots_6p, bots_6p_agenda,
  humans_4p_agenda: the scenario never exercises `phase_next` / `reaction_pause_release`; (3)
  `test_greedy_takes_a_free_planet_next_to_home`: greedy returns an empty order; (4) `test_legal_choices` warfare
  seed 11: no `tactical_move` seen; (5) `/relic/use` unmapped (entry above). Director: split into fix tickets, (1)
  first - orchestrator.
- 2026-12-17 - `frontend/src/entities/data/systems.ts` is a hand-kept mirror, not generated: tile 110 says
  "Horizon/El'Nath/Luthien IV" while `assets/systems/110.json` and the planet say "Luthien VI"; generate the
  systems mirror from `assets/systems/` (like T-0405) and audit other stale names - orchestrator (T-0671 shots).
- 2026-12-17 - `tests/engine/fuzz.py:127` `FUZZ_NOT_YET_COVERED` lacks `phase_next` (T-0276), so `--coverage-gate`
  fails; `test_fuzzer_documented_gaps_are_known_here` checks one direction only; `_Probe` couples web-data
  frequency with the round-trip/projection `heavy` flag - orchestrator (T-0700 review).
- 2026-12-18 - `scripts/window_sheets.py` puts leftover PNGs from saves that failed to load in the current sweep on the
  contact sheets (14 stale Ember rows in T-0574 run 1); it should use only shots from loaded saves - orchestrator (T-0574).
- 2026-12-17 - `enigmaticdevice` (PoK fake relic) has no lore entry; the only relic left without lore after T-0691 -
  orchestrator (T-0691).
- 2026-12-17 - Discordant Stars factions playable in PAX (rules + hooks for the 34 factions, with the Blue Reverie DS
  reworks; DS action cards and relics decided then); the Codex block DS-0 only displays them - user.
- 2026-12-18 - T-0715 review nits: a same-event offer from a later nested fire joins the REACTION queue at the tail, not at its 54.2 position (`src/core/triggers.py:409-417`, untested); R54.7(b) citation omits `R_abilities rules-reference/18` (agenda/strategy clockwise); `_ANSWER_IN_FLIGHT` keyed by player id only (ContextVar would be cleaner) - orchestrator (T-0715).
- 2026-12-18 - replay auto-scroll (`frontend/src/hooks/useScrollToReplayHighlight.ts:36-40`) still centres in the full map width, under the Activity glass; reuse the T-0720 band helper - orchestrator (T-0720 review).
- 2026-12-19 - T-0716 review nits: `_finish_primary` parks the secondary only behind a REACTION window (any other pending window raises - unreachable today); step offers with `open_window=False` plus a payment reaction would resolve after the secondary; no test for an unpayable first responder after restore - orchestrator (T-0716).

## Active Queue

| Ticket | Owner | Depends on | Owns (files) | Status |
|---|---|---|---|---|
| T-0257 overnight: fuzz corpus ONCE (`--corpus --jobs 8`) + greedy full games to 10 VP (PAX, 3/4p, rotation) | orchestrator | T-0288, T-0289, T-0292, T-0293, T-0294 and its window-fix follow-ups committed (user decision 2026-12-09; corpus 31/31 OK already); then T-0447 (Custodia fix), T-0459 and T-0345; then the block 78 fixes T-0484..T-0502 committed (user decision 2026-12-13); then block 79 T-0503..T-0522 committed (director 2026-12-14); then T-0556 (R1) committed, ideally T-0557/T-0558 too; scope 3p + 4p only, no 6p (user decision 2026-12-14). Re-planned by the director 2026-12-14 (night plan in the ticket: old dumps -> corpus -> greedy 3p/4p -> fresh seeds, ~5 h); T-0558 done; now waits for T-0576 + T-0577 (replay bugs, user decision 2026-12-14) and runs after the block 84 night lanes + T-0574 (director 2026-12-14, see Block 84 notes); never together with T-0574 or another pytest/e2e run | runs only (`fuzz_reports/**`, `+docs/audit/2026-12-15/NIGHT_RUN.md`, `docs/audit/GATE.md`) | open |
| T-0721 window sweep run 3 + gate row E | orchestrator | T-0707..T-0720 all done; never with T-0257 | `+docs/audit/2026-12-18/WINDOWS_VERIFY.md`, `docs/audit/gate_manual.json`, `docs/audit/GATE.md`, `fuzz_reports/**` | done (cancelled by the user 2026-12-19, not executed) |
| T-0724 DS lore empty closers trimmed (user sample gate at Step 2) | builder (writer `claude-agent/opus#medium`, reviewer `opencode-go/subq-savant-1.4-free#high`) | T-0723; not while `e2e:windows` runs | `frontend/src/entities/lore/dsCardLore.ts`, `+docs/audit/2026-12-19/DS_CLOSERS.md` | done |
| T-0725 QUEUE.md slimmed, history archived | scribe | T-0723 (both edit `docs/tickets/README.md`); no other session editing `QUEUE.md` | `docs/tickets/QUEUE.md`, `+docs/tickets/QUEUE_HISTORY.md`, `docs/tickets/README.md` (Lifecycle line), `AGENTS.md` (read-first list) | done |
| T-0726 quick check: greedy plays PAX components, evaluation weights see them | builder | Step 1 done; Step 2 after T-0727 + T-0728 committed and the CPU is free (not with T-0721 or T-0257) | `+docs/audit/2026-12-19/GREEDY_PAX.md`, `fuzz_reports/greedy/pax_check/**` (runs only) | open |
| T-0727 greedy explore mode (bot as app tester) | builder | - (code + unit tests any time; Step 5 smoke run only when the CPU is free) | `src/engine/algorithms/greedy.py`, `tests/engine/test_greedy.py`, `assets/config/engine_config.json`, `docs/rules/R65.md`, `fuzz_reports/greedy/explore_smoke/**` | review - **REWORK before commit (director 2026-12-19):** `greedy.py:115` draws `context.rng.random()` on every decision (the `explore > 0.0 and` guard was lost after the anti-vacuity revert; the `# ANTI-VACUITY: guard removed temporarily` comment is still there). The regression test cannot see it: absent and `0.0` both draw, and `385` was counted on the buggy code. Restore the guard, drop the comment, the count must fall to 384 |
| T-0728 greedy evaluation: exhausted planets term, forge-positive fragment weight | builder | T-0727 (shares `engine_config.json`, `R65.md`) | `src/engine/evaluate.py`, `tests/test_engine_evaluate.py`, `assets/config/engine_config.json`, `docs/rules/R65.md` | done |
| T-0729 fuzz per-seat policies (greedy / random / catalog at one table, over HTTP) | builder | T-0727 committed | `tests/engine/driver.py`, `tests/engine/fuzz.py`, `+tests/engine/test_fuzz_seats.py`, `fuzz_reports/t0729/**` | done |
| T-0730 fuzz starts from saved mid/late-game snapshots | builder | T-0729 (same files) | `tests/engine/driver.py`, `tests/engine/fuzz.py`, `+tests/engine/test_fuzz_from_saves.py` | done |
| T-0731 fuzz oracles: web-data + save/load must survive a reload; heavy flags split; `phase_next` gap | builder | T-0730 (same files) | `tests/engine/fuzz.py`, `tests/engine/test_fuzz_probes.py` | done |
| T-0732 greedy novelty mode (prefer unseen move signatures) | builder | T-0728 (shares `greedy.py` / config / R65 via T-0727) | `+src/engine/signature.py`, `src/engine/algorithms/greedy.py`, `tests/engine/test_greedy.py`, `+tests/engine/test_signature.py`, `assets/config/engine_config.json`, `docs/rules/R65.md` | done |
| T-0733 novelty fed by fuzz + arena, `--seen-file`, stop when stale | builder | T-0731, T-0732 | `tests/engine/fuzz.py`, `src/arena/match.py`, `src/arena/config.py`, `src/arena/__main__.py`, `tests/engine/test_arena.py`, `+tests/engine/test_fuzz_novelty.py` | done |
| T-0734 API double-submit / concurrent submit tests (findings as strict xfail) | builder | - (any time; disjoint) | `+tests/test_api_double_submit.py` | done |
| T-0735 API schema fuzz (Schemathesis, new dev dependency) | builder | - (any time; disjoint); user may veto the dependency | `pyproject.toml`, `uv.lock`, `+scripts/api_schema_fuzz.py`, `+docs/audit/2026-12-19/API_SCHEMA_FUZZ.md`, `fuzz_reports/api_schema/**` | done |
| T-0736 UI monkey + "must see a control" watchdog with live bots; 5xx fails e2e | builder | T-0727 committed; never with T-0721, T-0257 or another e2e run | `scripts/e2e_server.py`, `frontend/e2e/fixtures.ts`, `+frontend/e2e/audit/monkey.playtest.ts`, `frontend/e2e/audit/playwright.playtest.config.ts`, `fuzz_reports/monkey/**` | done |
| T-0737 full bot test runner (`scripts/full_bot_test.py`, phases, caps, deduped SUMMARY.md) | builder | T-0733, T-0734, T-0735, T-0736 | `+scripts/full_bot_test.py`, `+tests/test_full_bot_test.py`, `fuzz_reports/full/**` | done |
| T-0738 window slots: one named slot per floating window, one position store, legacy keys dropped | builder | - | `+frontend/src/shared/layout/windowSlots.ts`, `+frontend/src/shared/layout/windowSlots.test.ts`, `frontend/src/hooks/useDraggablePanel.ts`, `+frontend/src/hooks/useDraggablePanel.test.ts`, `frontend/src/ds/overlays.tsx`, `frontend/src/ds/overlays.test.tsx`, `frontend/src/shared/ui/DraggablePill.tsx`, the 9 caller files of the ticket's table, `docs/UI_DECISIONS.md` | done |
| T-0739 Settings "Reset window positions" + `/dev/slots` board | builder | T-0738 | `frontend/src/domains/settings/components/SettingsModal.tsx`, `SettingsModal.test.tsx`, `+frontend/src/pages/DevSlotsPage.tsx`, `+frontend/src/pages/DevSlotsPage.test.tsx`, `frontend/src/main.tsx`, `frontend/src/pages/DevIndexPage.tsx`, `DevIndexPage.test.tsx` | done |
| T-0740 default places of the window slots (no overlap out of the box, 4 viewports) | designer | T-0738, T-0739 | window CSS of the slot windows, `+frontend/src/styles/windowSlots.css` (or the designer's one place), placement tests named in the ticket; designer authority for the rest of `frontend/src` except files of running tickets | done |
| T-0741 geometric e2e: slots never overlap / cover bar, banner, dock | builder | T-0740; never with T-0736, T-0257 or another e2e run | `+frontend/e2e/window-slots.e2e.ts`, `docs/UI_DECISIONS.md` | open |
| T-0742 gate counts official only (v1); PAX column informational | builder | - (any time) | `src/audit/gate.py`, `tests/test_gate.py`, `docs/audit/GATE.md`, `AGENTS.md` (gate bullet), `docs/tickets/README.md` (Release gate), `docs/tickets/QUEUE.md` (base line) | done |
| T-0743 PAX choice is one remembered setting, never flips back | builder | - | `frontend/src/domains/setup/**`, `frontend/src/domains/network/setupSync.ts` (+ tests), `frontend/src/pages/StartScreen.tsx`, `frontend/src/pages/MainMenu.tsx` (copy line only), `frontend/src/state/appStore.ts` | done |
| T-0744 main menu shows PAX 1.1 exists and its state above the fold | designer | T-0743; one designer at a time (after T-0740 or before it, not together) | `frontend/src/pages/MainMenu.*`, `frontend/src/shared/ui/PaxDlcTile.*` | done |
| T-0745 playtest mode: live invariants + stall -> auto bug report (server) | builder | - | `src/api/__main__.py`, `+src/api/playtest_watch.py`, `src/api/state_service.py`, `start.ps1`, `+tests/test_playtest_watch.py` | done |
| T-0746 client auto bug report on UI crash / 5xx + error boundary | builder | T-0738 committed (both touch `frontend/src/shared/ui`) | `+frontend/src/domains/bug-report/autoReport.ts` (+ test), `frontend/src/api/fetchJson.ts` (+ test), `+frontend/src/shared/ui/WindowErrorBoundary.tsx` (+ test), mount points in `frontend/src/main.tsx` / shell, toast call | done |
| T-0747 auto report -> strict-xfail regression test in one command | builder | T-0745 | `scripts/bug_case.py`, `tests/bug_cases/**`, `tests/test_bug_report_cases.py` | done |
| T-0748 visual approval baselines per official window kind (`e2e:visual`) | builder | never with T-0736, T-0257, T-0741 or another e2e run; user approves the baselines before commit | `+frontend/e2e/visual/**`, `frontend/package.json` (scripts), `fuzz_reports/visual/**` | open |
| T-0749 gate row E from T-0741 + T-0748 summaries | builder | T-0741, T-0742, T-0748 | `src/audit/gate.py`, `tests/test_gate.py`, `docs/audit/gate_manual.json`, `docs/audit/GATE.md`, `AGENTS.md` (gate bullet), `docs/tickets/QUEUE.md` | open |
| T-0750 neutral hit assign routes reject a bogus hit group (PAX fuzz seed 83) | builder | - (any time; fuzz replay only when the CPU is free) | `src/api/routers/invasion.py`, `src/api/routers/space_cannon.py`, `tests/rulings_general/test_rulings_fix_neutral.py`, `fuzz_reports/replay_t0750/**` | open |
| T-0751 trading table: one in-flight guard, no side edit on a stale/removed table (monkey 422) | builder | - (frontend unit tests only; no e2e) | `frontend/src/domains/game-shell/components/TurnControls/TransactionModal.tsx`, `TradingTable.tsx`, `+TransactionModal.test.tsx`, `frontend/src/api/useBoardEditor.ts` (four table calls only), `frontend/src/api/boardQueries.ts` (`useTransactionState`), `frontend/src/domains/strategy/cards/Trade.tsx`, `tests/test_transaction.py` | done |

Block 90 notes (director, 2026-12-19; live steps 10-11):
- T-0721 window sweep run 3 never runs with T-0257 or another pytest/e2e run; no write to `frontend/src/**`
  while `npm run e2e:windows` runs.
- T-0257 night audit runs after T-0721.
- Greedy as app tester (user decision 2026-12-19, overrides the freeze for T-0727/T-0728): "the bot should test
  the app - hangs, errors - and play everything; it does not need to be balanced". Order T-0727 -> T-0728 ->
  T-0726 Step 2. When T-0257 runs its greedy games after these are committed, it uses an
  `explorer=greedy:explore=0.3` contestant (the orchestrator records the exact command in T-0257's Result).

Block 91 notes (director, 2026-12-19) - full bot test:
- User decision 2026-12-19 (Polish): "mi zależy głównie na porządnym sprawdzeniu ale nie chcę robić bezsensownych
  przejść, bo one trwają bardzo długo, dłużej niż mówisz ... chcę żeby ten pełny test botów miał wszystkie
  mechanizmy". Overrides the freeze for T-0729..T-0737. The user also counts this as approval of the Schemathesis
  dev dependency (T-0735); if they withdraw it, T-0735 goes `blocked`.
- Lanes (disjoint files): fuzz lane T-0729 -> T-0730 -> T-0731; greedy lane T-0727 rework -> T-0728 -> T-0732;
  both join at T-0733. T-0734 and T-0735 any time. T-0736 alone on the CPU (e2e). T-0737 last.
- Smoke runs inside these tickets are short by design (1-2 rounds). No long run until T-0737 is done.
- T-0257 (night audit) is re-planned to run `scripts/full_bot_test.py` after T-0737 instead of its
  phases 1-4; the orchestrator records the command and per-phase caps in T-0257's Result.
- Not ticketed on purpose: Hypothesis state machine and a delta-debugging minimizer (fuzz bundles already give
  one-step reproducers); revisit if multi-step findings (state drift) appear.

Block 92 notes (director, 2026-12-19) - window slots:
- User decision 2026-12-19 (Polish): fixed default window places, the player drags them afterwards, one "reset window
  positions" button; stop re-checking the layout by screenshots. Overrides the freeze for T-0738..T-0741. The slot
  remembers the drag (all decision windows share the `decision` slot).
- Two decision windows at once: unchanged - the existing floating stack shows only the newest, older ones wait as
  pills (`AppModal.tsx:73-120`). The user did not ask to change it.
- Order: T-0738 -> T-0739 -> T-0740 (designer, user reviews) -> T-0741. Frontend lane only; disjoint from the bot
  lanes (T-0729..T-0737), but T-0741's e2e never runs with T-0736 or T-0257.
- User decision 2026-12-19 (orchestrator session): T-0741's geometric test replaces the screenshot sweep in gate
  row E. Director: write the gate follow-up (`src/audit/gate.py` row E, `gate_manual.json`, GATE.md) after T-0741.

Block 93 notes (director, 2026-12-19) - release scope and self-testing:
- User decisions 2026-12-19 (Polish): (1) v1 ships official content only, PAX 1.1 is v1.1 and an optional DLC
  switch, plus "nobody sees the PAX bar in the menu, show that it can be enabled, and it must not uncheck itself";
  (2) ticket the director's testing ideas 1-4 (live invariants, auto reports, report -> test, visual approval);
  ideas 5 and the conveniences wait in the Backlog until after the first full game; (3) the geometric test and the
  approved baselines replace the screenshot sweep in gate row E. Overrides the freeze for T-0742..T-0749.
- Priority: T-0742 and T-0745 first (they turn every game into a test before the user's playtest, step 12);
  T-0743 -> T-0744; T-0746 after T-0738; T-0747 after T-0745; T-0748 then T-0749 last.
- T-0257 night audit scope: official content first (PAX runs are informational for v1).
- File overlaps: T-0742 and T-0749 both edit `gate.py` (T-0749 after T-0742); T-0742/T-0749 edit `QUEUE.md` and
  `AGENTS.md` - one at a time, and not while another session edits `QUEUE.md`.

## Parked (user decision 2026-12-11)

Not part of the "tested, cards match their text, playable" goal. Do NOT pick these up until the user un-parks them;
their ticket status stays as it is (`open` / `review`) so no history is lost.

| Ticket | Why parked |
|---|---|
| T-0148, T-0149, T-0150, T-0151, T-0152 animations | polish, after the release gate is green |
| T-0250, T-0264, T-0278 trailer | trailer stopped by the user 2026-12-10 |
| T-0248 online beta (Cloudflare Tunnel, Supabase) | after the release gate is green |

Not parked: T-0087 (player-facing error messages) - runs before the user's manual playtest (gate row F).

