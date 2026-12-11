---
id: T-0332
title: Quick reaction windows everywhere: a pause closes when everyone has answered
status: done
owner: builder
scope: backend
created: 2026-12-11
---

## Goal

Every protective reaction pause ends as soon as the last eligible player has answered (played,
passed, or been engine-auto-passed at their bluff moment), in games created by the UI, by bots, by
the arena and by API clients alike — instead of burning the full window length after the answers
are already complete. A player who has not answered still holds the window to its deadline.

## Context

- User decisions 2026-12-11 (recorded in `docs/tickets/QUEUE.md`): quick closing everywhere;
  hybrid pass visibility; and the no-hand-leak rule — closing behaviour must never depend on
  whether a player holds a playable card, only on answer/bluff/deadline timing.
- Today the early close exists but is opt-in: `src/core/game_state.py:1880`
  `quick_reaction_windows: bool = False` and `:1883` `reaction_jitter_seconds: float = 0.0`. The
  close machinery is in `src/core/reaction_window.py`: `closes_early`/`quick_settle` (`:261-263`),
  bluff scheduling (`:266-302`, `BLUFF_MIN_FRACTION = 0.25` `:49`), `closes_after` (`:305-321`),
  `DEFAULT_BLUFF_SECONDS = 8.0` (`:51`).
- Only UI-created games opt in today: `frontend/src/api/useNewGame.ts:192-195` sends
  `quick_reaction_windows: true` and bluff 8 s (`reactionWindowSeconds: 10` from
  `frontend/src/state/appStore.ts:90`). Verify the new-game field mapping (UI bluff field vs the
  `reaction_jitter_seconds` state field) and set the default at the canonical place so API/bot
  games get bluff too — do not guess the mapping.
- Expiry/settle paths that must keep working: server settle on POST (`src/api/app.py:394-400`),
  `release` (`src/core/reaction_pause.py:297-312`) with AFK strikes
  (`src/core/reaction_window.py:324-334`), one "More time" +10 s per eligible player
  (`reaction_window.py:356-367`). Clients probe `release` every second
  (`frontend/src/domains/.../useWindowCountdown.ts:58-61`).
- Depends on T-0330 being committed first: its lines (`game_state.py:1875` default 10 s) sit in
  the same block and are currently uncommitted in a parallel tree — re-check the block before
  editing.
- Guards: `tests/test_reaction_pause.py`, `tests/engine/test_legal_windows.py`; flow harness lets
  pauses elapse by default (T-0307 note) — quick closing must not break flow scenarios.

## Steps

1. `src/core/game_state.py` — default `quick_reaction_windows` to `True` and the bluff/jitter
   default to `DEFAULT_BLUFF_SECONDS` (8.0) at the single canonical place found in Context, so a
   game created without UI options gets both.
2. `src/core/reaction_window.py` — confirm and, if needed, fix the all-auto-passed case: such a
   pause closes at `closes_after` (the latest bluff moment), never instantly at open (an instant
   close would reveal that nobody had a playable reaction). A manual last answer may close
   immediately; expiry, "More time" and AFK-strike behaviour unchanged.
3. `tests/test_reaction_pause.py` — cases: all manual passes close before `seconds`; all
   engine-auto-passed closes at `closes_after`, not at open; one unanswered eligible holds the
   window to the deadline; "More time" still extends; quick mode off (explicit) keeps today's
   full-length behaviour.

## Done when

- A bot- or API-created game with no explicit window options ends a reaction pause as soon as the
  last answer (including bluff auto-pass moments) has landed.
- The all-auto-passed close does not happen at open, and no close path distinguishes players by
  whether they held a playable card.
- Test: the step-3 cases in `tests/test_reaction_pause.py` pass; guards
  `tests/test_reaction_pause.py` and `tests/engine/test_legal_windows.py` stay green.

## QA

```bash
uv run pytest -q tests/test_reaction_pause.py tests/engine/test_legal_windows.py tests/test_tickets.py
uv run ruff check src/core/game_state.py src/core/reaction_window.py tests/test_reaction_pause.py
uv run mypy src/core/game_state.py src/core/reaction_window.py
```

## Out of scope

- Window lengths themselves (T-0314 frontend default, T-0330 backend default) and the host's
  2–60 s clamp.
- Queued plays and resolution order (T-0316), pause points before rolls (T-0312).
- Publishing passes to Activity (T-0333) and the waiting banner (T-0334).
- Per-player chess clocks and any auto-answer for scoring or spending (AGENTS.md: "Auto" is only
  for spending/combat decisions by the player, never silent engine answers beyond reactions).

## Result

Changed files (only the in-scope ones):

- `src/core/game_state.py` — `quick_reaction_windows` default `False -> True` and
  `reaction_jitter_seconds` default `0.0 -> 8.0` (literal mirroring
  `reaction_window.DEFAULT_BLUFF_SECONDS`; importing it back would be circular because
  `reaction_window` imports `GameState`). T-0330's `reaction_window_seconds = 10` default
  in the same block was re-checked before editing (committed in 72109291) and left untouched.
- `src/core/reaction_window.py` — no production change (see step-2 confirmation below).
- `tests/test_reaction_pause.py` — new T-0332 section (8 tests) plus explicit
  `quick_reaction_windows = False` pinned into two older tests whose intent is the
  full-length pause (`test_pauza_startu_agendy_blokuje_pierwsze_ujawnienie`,
  `test_api_czas_mija_wg_zegara_serwera`); without the pin the agenda-start test's
  "manual pass does not shorten the pause" assertion contradicts the new default.

Field mapping found (verified in code, not guessed): UI `useNewGame.ts:194-195` sends
`quick_reaction_windows: true` and `reaction_bluff_seconds: 8` (the API new-game field —
not `reactionWindowSeconds`, which is the separate window length). The API schema
(`src/api/schemas/setup.py:233-234`) carries both as `None`-able options;
`src/core/new_game.py:301-309` applies them via `configure_quick` / `configure_jitter`,
and `configure_jitter` sets the state field `reaction_jitter_seconds`. When the options
are `None` (bot/arena/API games) `new_game` leaves the state untouched, so the
`GameState` defaults are the single canonical place — changing them there gives every
creation path quick + 8 s bluff, and any explicit UI/API value still overrides.

Step 2 (all-auto-passed) — confirmed, no fix needed: at pause open (`reaction_pause.sync`)
and at Sabotage hold open (`card_hold._auto_pass`) the engine schedules a bluff moment
for every auto-passer before `quick_settle` runs, so an all-auto-passed window gets
`closes_after` = latest scheduled moment and stays open until then; it never closes at
open. Manual-only passes keep their instant close, and nothing in the close path reads
hand contents (only `auto_pass_at`/`closes_after` timing). All-auto-passed with an
explicit host `jitter = 0` still closes instantly — that is the conscious host opt-out
already documented for T-0338, out of scope here.

Step-3 test cases (`tests/test_reaction_pause.py`, T-0332 section; the integration cases
deliberately rely on the new defaults instead of setting quick/jitter):

- `test_domyslnie_quick_z_bluffem_8_s` — defaults are `True` / `8.0 == DEFAULT_BLUFF_SECONDS`.
- `test_stary_zapis_bez_pol_quick_dostaje_domyslne` — old save without the fields loads defaults.
- `test_wszystkie_reczne_pasy_zamykaja_przed_seconds` — last manual answer closes at the
  auto-passed player's bluff moment, before `seconds`; release before it still raises.
- `test_sami_recznie_pasujacy_zamykaja_od_raza` — sole eligible manual pass closes at once.
- `test_wszyscy_auto_pasowani_zamykaja_w_closes_after_nie_przy_otwarciu` — all engine
  auto-passed (skip-all on both eligible, one holding a playable rider): pause survives
  open, `closes_after == max(auto_pass_at.values())`, `0 < closes_after < seconds`,
  not expired at open, expired/releasable at `closes_after`.
- `test_jeden_nieodpowiadajacy_trzyma_okno_do_deadline` — one silent eligible holds to deadline.
- `test_more_time_nadal_przedluza_okno` — "More time" pushes the deadline out by 10 s.
- `test_quick_wylaczony_jawnie_zachowuje_pelne_okno` — explicit quick-off: no bluff
  scheduling, passes do not shorten, full-length release only.

### Anti-vacuity

Temporarily reverted both defaults in `src/core/game_state.py` (edit tool only, no git),
ran the new default-dependent tests, then restored:

- Reverted run: `uv run pytest -q tests/test_reaction_pause.py -k "domyslnie or domyslne or
  wszystkie_reczne or sami_recznie or wszyscy_auto"` → **5 failed, 2 passed**:
  `test_domyslnie_quick_z_bluffem_8_s` (default assertions), `test_stary_zapis_...`,
  `test_wszystkie_reczne_pasy_...`, `test_sami_recznie_pasujacy_...`, and
  `test_wszyscy_auto_pasowani_...` at `assert set(pause.auto_pass_at) == {"p1", "p3"}`
  (`AssertionError: assert set() == {'p1', 'p3'}` — no bluff scheduling without the defaults).
  The 2 passing are the pre-existing strategy-pause default tests caught by the `-k`
  filter (`test_pauza_karty_strategii_domyslnie_8_s`,
  `test_stary_zapis_bez_pola_dostaje_domyslne_8_s`) — they assert the strategy-pause
  length (8 s), which this revert does not touch. (Corrected in Attempt 2; the first
  version of this note misattributed them to the unanswered/"More time" cases, which
  the `-k` filter did not select.)
- Restored run: same tests green (see QA below).

QA (exact commands from the ticket):

- `uv run pytest -q tests/test_reaction_pause.py tests/engine/test_legal_windows.py
  tests/test_tickets.py` → **72 passed**.
- `uv run ruff check src/core/game_state.py src/core/reaction_window.py
  tests/test_reaction_pause.py` → **no issues** (one E501 in a new comment header fixed).
- `uv run mypy src/core/game_state.py src/core/reaction_window.py` → **no issues**.

Skipped checks: none from the ticket QA list. Diagnostic only (not in QA, not edited —
out of scope): `uv run pytest -q tests/test_reaction_pacing.py tests/test_reaction_bluff.py`
→ 34 passed, **1 failed**: `test_quick_without_jitter_closes_immediately` relies on the old
jitter default 0.0 (sets `quick_reaction_windows = True` but never `reaction_jitter_seconds
= 0.0`), so under the new default the window correctly stays until `closes_after`. Needs a
one-line pin (`reaction_jitter_seconds = 0.0`) in `tests/test_reaction_pacing.py` by whoever
owns that file; flagged here instead of editing it.

Open questions: none. Note a server restart is needed for running games to pick up the new
defaults for newly created games (per AGENTS.md).

### Attempt 2

Reviewer returned CHANGES_REQUESTED (core mechanism verified correct; findings were
default-change fallout in tests + rules text). All four SHOULD_FIX addressed; the pacing
failure flagged as a diagnostic in Attempt 1 is now fixed as finding 1.

Pins (each restores the test's original intent under the new defaults; baseline before
pinning was exactly 5 failures across the QA-2 file set):

- `tests/test_reaction_pacing.py` — `test_quick_without_jitter_closes_immediately`:
  added explicit `reaction_jitter_seconds = 0.0` (finding 1). Sweep addition:
  `test_jitter_ignored_without_quick` now pins `quick_reaction_windows = False` — it
  passed either way (assertions only check pause presence/length), but its name/intent
  is "jitter ignored *without quick*", which the new default made false.
- `tests/test_reaction_prefs.py` — `test_quick_bez_reakcji_pauza_sie_nie_otwiera`:
  `reaction_jitter_seconds = 0.0` on the quick branch (instant/no-open intended), and
  `quick_reaction_windows = False` on the slow branch (same fallout: it rode the old
  quick-off default while asserting the full-length pause).
  `test_quick_karta_bez_sabotage_u_innych_od_razu`: `reaction_jitter_seconds = 0.0`
  (resolve-at-once intended). The other two quick tests in that file
  (`..._pauza_konczy_sie_po_ostatnim_pasie`, `..._karta_rozstrzyga_sie_po_pasach`) pass
  unchanged: their last answers are manual passes, which close at once regardless of jitter.
- `tests/test_card_hold.py` — `test_pasy_nie_skracaja_okna_...` and
  `test_api_web_data_pokazuje_held_a_pas_nie_skraca`: `quick_reaction_windows = False`
  (finding 3; a jitter pin alone would still let quick-settle close at `closes_after`
  once everyone passed, so "no shortening" needs quick off).

Rules text (`docs/rules/R54.md`, only the three present-tense default claims; historical
decision dates kept):

- Line 68 (54.12 quick windows): now ON by default in `GameState` for every new game
  (UI/bot/arena/API, user decisions 2026-12-11, T-0332); ends at once for manual-only
  passes, otherwise at the latest bluff moment; jitter 0 keeps the does-not-open/leak
  semantics as a conscious host choice; explicit host setting and stored save values
  override, a missing field loads the new default.
- Line 75 (54.13 bluff): "new games started from the UI: Quick windows on, 8 s" →
  canonical default `GameState.reaction_jitter_seconds = 8.0` for every new game.
- Line 77 (2026-11-27 decision (b)): kept as history ("on for new games started from
  the UI") with the 2026-12-11 extension to `GameState` defaults stated; the false
  "`GameState` defaults stay off for old saves and tests" removed (save carrying a
  value keeps it; missing field gets the new default).

NIT 5 fixed: the Attempt-1 anti-vacuity note now correctly attributes the 2 passing
tests under revert to the pre-existing strategy-pause default tests caught by the `-k`
filter (`test_pauza_karty_strategii_domyslnie_8_s`,
`test_stary_zapis_bez_pola_dostaje_domyslne_8_s`), not to unanswered/"More time" guards.

Grep sweep for other reliance on the old defaults (searched `quick_reaction_windows` /
`reaction_jitter` and `reaction_pause` / `held_play` across `tests/`): files checked —
`tests/test_reaction_bluff.py` (both fields set explicitly; green),
`tests/test_reaction_window.py` (green in QA-2 run),
`tests/factions/flow_harness.py` (releases pauses/holds at public `seconds + 1`, still
valid since `closes_after <= seconds`; diagnostic runs green),
`tests/test_action_card_windows.py` (green), `tests/test_status_api.py` (green),
`tests/factions/test_naalu.py` (releases at `seconds + 1`; green),
`tests/test_wait_reasons.py` + `tests/rulings_general/test_rulings_promissory.py`
(green), `tests/factions/test_flows_action_cards.py` + `test_flows_naalu.py` (green).
No further pins needed; no failures from this change outside the five pinned tests.

QA (Attempt-2 exact commands):

- `uv run pytest -q tests/test_reaction_pause.py tests/engine/test_legal_windows.py
  tests/test_tickets.py` → **72 passed**.
- `uv run pytest -q tests/test_reaction_pacing.py tests/test_reaction_prefs.py
  tests/test_card_hold.py tests/test_reaction_bluff.py tests/test_reaction_window.py`
  → **95 passed** (was 5 failed / 90 passed before the pins).
- `uv run pytest -q tests/test_ruling_coverage.py` → **10 passed**.
- `uv run ruff check src/core/game_state.py src/core/reaction_window.py
  tests/test_reaction_pause.py tests/test_reaction_pacing.py tests/test_reaction_prefs.py
  tests/test_card_hold.py` → **no issues**.
- `uv run mypy src/core/game_state.py src/core/reaction_window.py
  tests/test_reaction_pause.py` → **no issues**.

Diagnostics beyond QA (all green, no pins required): `tests/test_action_card_windows.py`
+ `tests/test_status_api.py` + `tests/factions/test_naalu.py` (77 passed),
`tests/test_wait_reasons.py` + `tests/rulings_general/test_rulings_promissory.py`
(58 passed), `tests/factions/test_flows_action_cards.py` + `test_flows_naalu.py`
(24 passed). No production code changed in Attempt 2 (`game_state.py` /
`reaction_window.py` untouched this attempt); NIT 6 (PROGRESS) left to the
orchestrator/scribe step.
