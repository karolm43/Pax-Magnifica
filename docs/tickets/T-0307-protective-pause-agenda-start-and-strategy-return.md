---
id: T-0307
title: Ancient Burial Sites and Political Stability get a protective pause, so another player's click cannot skip them
status: open
owner: builder
scope: backend
created: 2026-12-10
---

## Goal

A player holding **Ancient Burial Sites** ("At the start of the agenda phase") or **Political Stability** ("When you
would return your strategy card(s) during the status phase") always gets the chance to play it. Today the speaker's
agenda reveal, or the automatic end of the status phase, closes the window in one step, and the Hold rewind cannot
bring it back (a deck draw / a round change is irreversible). After this ticket the game opens the same 10 s
protective pause it already uses for other key windows (banner with "Pass" / "More time"), and the agenda reveal and
the strategy-card return wait for it. User decision 2026-12-10: fix both slips.

## Context

- Audit: `docs/audit/2026-12-09/ACTION_CARD_WINDOWS.md:48-64` - both cards are `slips` in official and PAX.
- Card text: `assets/data/action_cards/action_cards.json:3-11` (`abs`), `:683-690` (`stability`). No PAX version of
  either (`assets/config/pax.json:26-40`, `:317-331`); the PAX content set uses the official cards.
- Rulings (checked by `rulings` 2026-12-10, all implemented and tested; this ticket changes only *when the game
  waits*):
  - `docs/rules_tirules/C_action_cards.md:6-8` `C_action_cards/ancient-burial-sites/1`: played **before the first
    agenda is revealed** (tests `tests/rulings_general/test_rulings_ac_eco_planets.py:64-72`).
  - `C_action_cards.md:387` `political-stability/4`: "Return Strategy Cards" is the last status step; all other steps
    first (`tests/rulings_general/test_rulings_ac_agenda_riders.py:937-942`). `:388` `/4.1`: drawn in the status
    phase -> playable in it.
  - `docs/rules_tirules/R_abilities.md:37` and `:72`: a timing window closes only after every player has had the
    chance to resolve or has consecutively declined. This is the rule the slip breaks.
- The protective pause (RULES 54.10, `docs/rules/R54.md:46`): `src/core/reaction_pause.py:46-57` `PAUSE_POINTS`
  (`Point = (GameEvent, Moment)`, `:43`); opened by `reaction_pause.sync` (`:174-230`) after every step
  (`src/core/step_settle.py:112`), only when some player is eligible (`:191-193`); players without a matching card
  are auto-passed (`:220-222`). Gate: `timing.require_no_reaction_pause` (`src/core/timing.py:176-187`). Template:
  `(PHASE, END)` for Gift of Prescience (`reaction_pause.py:55`, provider `src/core/hooks/reactions_misc.py:105-118`,
  gate `src/core/turn_flow.py:639-641`).
- The windows already exist, only the pause points and the gates are missing:
  - Agenda start: provider `src/core/hooks/reactions_agenda.py:142-149` opens `OpenWindow(GameEvent.PHASE,
    Moment.START, {"player": speaker, "phase": "agenda"})` while `agenda.step is REVEAL`, no card, agenda #1, no
    history. It closes on `agenda_phase.reveal_agenda` (`src/core/agenda_phase.py:1339`) -> `_open_top_agenda`
    (`:1374-1413`, draw at `:1391`). Callers: `src/api/routers/agenda.py:52`, bot `src/engine/actions.py:472`.
    No pause gate in `reveal_agenda` today (only `cast_vote` `:980`, `skip_agenda` `:1078`).
  - Strategy-card return: provider `src/core/hooks/reactions_stop.py:260-272` opens
    `OpenWindow(GameEvent.STRATEGY_CARDS_RETURNED, Moment.WHEN, {"player": pid})` at `StatusStep.COMPLETE`. It
    closes in `status_phase.finish_status` (`src/core/status_phase.py:606-649`: trigger `:631-632`, reset `:633`,
    next round `:637-638`). `finish_status` is reached by the automatic phase advance
    (`src/core/phase_flow.py:125-126`); `ready_to_auto_advance` already refuses while `reaction_pause` is open
    (`phase_flow.py:102-103`), and `step_settle._apply_rules` (which calls `sync`) runs **before** `_auto_advance`
    (`step_settle.py:82-84`, `:146-162`). So the pause opens first and the advance waits - verify this with a test.
- `(PHASE, START)` is a generic point: adding it also protects other start-of-phase windows (e.g. strategy phase
  start). That is intended (same rule, R_abilities 37/72). List every other provider that yields `PHASE/START` in
  `## Result` so the director sees which cards gain the pause.
- The pause label shown in `ReactionPauseBanner` comes from the pause (`reaction_pause.py:205-217`); make sure both
  new points produce a readable **English** label (e.g. "Start of the agenda phase", "Strategy cards are about to be
  returned"); the `EventInfo` text at `src/core/game_events.py:215-218` is Polish.
- Bots: `src/engine/legal.py:185-191` already handles any open pause (auto-pass / release / reaction cards). No bot
  change expected; `tests/engine/test_legal_windows.py` must stay green.
- Audit module: `src/audit/action_card_windows.py:224-230` `pause_coverage()` reads `PAUSE_POINTS`, and
  `_point_class` (`:429-483`) returns `WAITS` first for a covered point (`:438-439`), so both cards move to `waits`
  with no audit code change. Tests that assert the slip today: `tests/test_action_card_windows.py:32`
  (`SLIPS_CARD = "abs"`), `:209-218`, `:407-428`, `:431-447`.
- Activity feed: the pause is an existing mechanism with existing feed entries; no new event kind. If a new visible
  event appears, follow `core/activity.py` + `describeActivity.tsx` + `tests/test_activity.py`.
- Flow coverage: `tests/factions/test_flows_action_cards.py` holds the action-card API scenarios (T-0293);
  `tests/factions/test_flow_coverage.py` is the guard.
- Ordering: T-0301 owns `src/audit/action_card_windows.py`, `tests/test_action_card_windows.py` and
  `tests/factions/test_flows_action_cards.py`; T-0300 owns `docs/rules/R53.md`. Start only after both are committed.
- Out of this ticket, recorded by `rulings` (no decision yet): the Political Stability holder's initiative order in the
  next round (`src/core/initiative_zero.py:40-45` uses the lowest kept card; `R_initiative_order.md:13` says only
  cards chosen in the strategy phase count). Do not change it here.

## Steps

1. `src/core/reaction_pause.py:46-57` - add `(GameEvent.PHASE, Moment.START): ((GameEvent.PHASE, Moment.START),)` and
   `(GameEvent.STRATEGY_CARDS_RETURNED, Moment.WHEN): ((GameEvent.STRATEGY_CARDS_RETURNED, Moment.WHEN),)`; give both
   an English pause label.
2. `src/core/agenda_phase.py` `reveal_agenda` (`:1339`) - `timing.require_no_reaction_pause(state)` with the same
   `# protective pause (RULES.md 54.10)` comment as `:980`.
3. `src/core/status_phase.py` `finish_status` (`:606`) - `timing.require_no_reaction_pause(state)` before the return
   trigger (`:631`).
4. Tests in `tests/test_reaction_pause.py`: (a) agenda phase starts with a player holding `abs` -> pause open,
   `reveal_agenda` raises `ValueError`; after pass/release the reveal works; (b) status reaches `COMPLETE` with a
   player holding `stability` -> pause open, the automatic advance does not run, `finish_status` raises; after the
   pause the round advances; (c) nobody holds either card -> no pause, the flow is exactly as before.
5. `tests/test_action_card_windows.py` - `abs` and `stability` are now `waits`; rewrite the two slip scenarios
   (`:407-447`) to prove the engine waits (the reveal / round change is refused while the pause is open). Drop
   `SLIPS_CARD` or point it at nothing if no slip is left, and assert the slips count is 0.
6. `tests/factions/test_flows_action_cards.py` - two API scenarios with `@covers("action_cards:abs")` and
   `@covers("action_cards:stability")`: the holder sees the pause, plays the card through the API, the effect lands
   (cultural planets exhausted / strategy cards kept).
7. Regenerate the audit report: `uv run python -m src.audit.action_card_windows --write` (slips 0 / 0).
8. `docs/rules/R54.md:46` - list the two new pause points; `docs/rules/R53.md:191-192` and `:331` - one sentence each
   that the window is protected by the 54.10 pause.

## Done when

- A human holding Ancient Burial Sites sees the reaction banner at the start of the agenda phase and the speaker
  cannot reveal the first agenda until the pause is passed or over.
- A human holding Political Stability sees the banner at the last status step and the round does not change until the
  pause is passed or over.
- Without either card in any hand, no new pause appears (test (c)).
- `ACTION_CARD_WINDOWS.md` shows slips 0 / 0; `test_action_card_windows.py`, `test_flow_coverage.py`,
  `test_legal_windows.py` green.

## QA

```bash
uv run pytest -q tests/test_reaction_pause.py tests/test_action_card_windows.py tests/factions/test_flows_action_cards.py tests/factions/test_flow_coverage.py
uv run pytest -q tests/rulings_general/test_rulings_ac_eco_planets.py tests/rulings_general/test_rulings_ac_agenda_riders.py tests/test_reactions_agenda.py tests/test_hold_rewind.py tests/test_turn_flow.py tests/test_activity.py
uv run pytest -q tests/engine/test_legal_windows.py
uv run python -m src.audit.action_card_windows --write
uv run ruff check src/core/reaction_pause.py src/core/agenda_phase.py src/core/status_phase.py tests/test_reaction_pause.py tests/test_action_card_windows.py tests/factions/test_flows_action_cards.py
uv run mypy src/core/reaction_pause.py src/core/agenda_phase.py src/core/status_phase.py tests/test_reaction_pause.py tests/test_action_card_windows.py tests/factions/test_flows_action_cards.py
uv run python -m src.audit
uv run pytest -q tests/test_tickets.py
```

`tests/test_turn_flow.py:707-773` covers `phase_flow.ready_to_auto_advance` / the automatic advance.

## Out of scope

- The Political Stability holder's initiative order (open question, see `## Context`).
- Two copies of the same card in one window, and the disabled `project_pi` / `miltymod` variants of `abs`.
- Any frontend change: `ReactionPauseBanner` already renders every pause.
- The other `rewind`-class cards of the audit (combat windows blocked by a die roll).
- Trailer files (`frontend/trailer/**`, `docs/trailer/**`).
