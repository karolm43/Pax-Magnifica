---
id: T-0324
title: The first strategy pick waits for the start-of-strategy-phase reaction pause (Summit, Manipulate Investments)
status: done
owner: builder
scope: backend
created: 2026-12-11
---

## Goal

At the start of the strategy phase a player holding Summit or Manipulate Investments (or Council Patronage /
Scepter of Dominion) always gets the reaction pause before the speaker's first pick. The pause banner already
appears today, but the speaker can pick straight through it and the window is lost. After this ticket the pick is
refused until the pause closes, exactly like the agenda-phase start (T-0307).

## Context

- User decision 2026-12-11: fix the open follow-up `docs/rules/R54.md:47` ("strategy-phase start not gated").
- Rulings: `docs/rules_tirules/R_abilities.md:72` (`R_abilities/notes/8.3`: a window lasts until every player has
  consecutively declined); no ruling lets the first pick close it early. Cards:
  `assets/data/action_cards/action_cards.json:939-947` (Summit, base), `:1536-1544` (Manipulate Investments, pok);
  also start-of-strategy-phase: `assets/data/abilities/other.json:97-104` (Council Patronage, codex3),
  `assets/data/promissory_notes/promissory_notes.json:80-87` (Scepter of Dominion, pok). No PAX variant of either
  card exists (`assets/config/pax.json` replaces only `bsp_*`).
- Mechanism to copy (T-0307, `903b2a8f`): pause point `src/core/reaction_pause.py:61-63` `(PHASE, START)` (already
  covers the strategy phase - the pause opens with label "At the start of the strategy phase"); gate helper
  `src/core/timing.py:176` `require_no_reaction_pause`; wiring `src/core/agenda_phase.py:1345` in `reveal_agenda`.
- The only closer of the window: `src/core/strategy_phase.py:295` `pick_strategy_card` (choice written at `:390`;
  window provider `src/core/hooks/reactions_misc.py:88-102` closes when `any(state.strategy_choices.values())`).
  Callers: `src/api/routers/strategy.py:90-111` (422 on `ValueError`), bot `src/engine/actions.py:368-372`.
- Bot needs no change: `src/engine/legal.py:185-191` offers only reaction actions while `reaction_pause` is set.
  Frontend needs no change: `ReactionPauseBanner.tsx:35,93-101` renders the generic label.
- Audit: `src/audit/action_card_windows.py:239` `GATED_BY_PHASE = {("phase","start"): "agenda"}`, `_point_class`
  `:455`, strategy branch `:491-499` ("the first strategy pick" -> `rewind`). Test pins today's class:
  `tests/test_action_card_windows.py:229-244` (`investments`, `summit` = `REWIND`) - flips to `WAITS`.
- Tests to mirror: `tests/test_reaction_pause.py:201-221` (agenda start), `:252` (no holder -> no pause);
  `tests/test_action_card_windows.py:443`; `tests/factions/test_flows_action_cards.py:395`.
- Pause length and bluff auto-pass come from T-0310/T-0312 (10 s, user decision 2026-12-10) - inherit, do not
  re-implement.
- Rules text: `docs/rules/R54.md:47` (drop the "NOT gated yet" note, add the strategy start to the paused windows),
  `docs/rules/R53.md:253-254` (the closure "nobody has picked a card" is our convention, mark it as such with the
  pause; `R_abilities/notes/8.3`).

## Steps

1. `src/core/strategy_phase.py` - `pick_strategy_card` calls `timing.require_no_reaction_pause(state)` before
   `state.clone()` (state untouched on refusal).
2. `src/audit/action_card_windows.py` - `GATED_BY_PHASE` accepts the strategy phase for `("phase","start")`; the
   class follows the engine fact.
3. `tests/test_reaction_pause.py` - the speaker's first pick raises `match="react"` while the strategy-start pause
   is open for a Summit holder; passing does not shorten it; after release the pick succeeds; no holder -> no
   pause, pick allowed at once.
4. `tests/test_action_card_windows.py` - `investments` and `summit` are `WAITS`; add the strategy-start analogue of
   `:443`.
5. `tests/factions/test_flows_action_cards.py` - API flow: Summit is played in the strategy-start pause, the
   holder gains 2 command tokens, then the speaker picks.
6. `docs/audit/2026-12-09/ACTION_CARD_WINDOWS.md` and `docs/audit/2026-12-10/COMPONENT_WINDOWS.md` - regenerate
   with their `--write` commands (do not edit by hand).
7. `docs/rules/R54.md:47`, `docs/rules/R53.md:253-254` - as in Context.

## Done when

- The first strategy pick is refused (HTTP 422 through the API) while the pause is open, and allowed after it.
- Summit and Manipulate Investments are `waits` in the regenerated report; no new `slips`.
- Anti-vacuity: removing the gate line fails the new `test_reaction_pause.py` case and flips the audit test.
- `tests/test_flow_coverage.py`, `tests/test_activity.py`, the fuzz smoke stay green.

## QA

```bash
uv run python -m src.audit.action_card_windows --write
uv run python -m src.audit.component_windows --write
uv run pytest -q tests/test_reaction_pause.py tests/test_action_card_windows.py tests/test_component_windows.py tests/factions/test_flows_action_cards.py tests/factions/test_flow_coverage.py tests/test_strategy_phase.py tests/test_activity.py
uv run pytest -q tests/engine/test_fuzz_games.py tests/engine/test_legal_windows.py
uv run ruff check src/core/strategy_phase.py src/audit/action_card_windows.py tests/test_reaction_pause.py tests/test_action_card_windows.py tests/factions/test_flows_action_cards.py
uv run mypy src/core/strategy_phase.py src/audit/action_card_windows.py tests/test_reaction_pause.py tests/test_action_card_windows.py tests/factions/test_flows_action_cards.py
```

## Out of scope

- `src/core/reaction_pause.py` (the pause point already exists), the engine and the frontend (generic already),
  the trade-good timing (T-0323), Summit with 0 command tokens in reinforcements (open question to the user).

## Result

Changed files:

- `src/core/strategy_phase.py` — `pick_strategy_card` calls `timing.require_no_reaction_pause(state)`
  first (before `clone()`; state untouched on refusal), mirroring `agenda_phase.reveal_agenda` (T-0307).
- `src/audit/action_card_windows.py` — `GATED_BY_PHASE[("phase","start")]` is now
  `frozenset({"agenda", "strategy"})`; `pause_gated` checks membership.
- `tests/test_reaction_pause.py` — `_strategy_start` helper + `test_pauza_startu_strategii_blokuje_pierwszy_wybor`
  (Summit holder: pause opens with label "At the start of the strategy phase", pick raises `match="react"`,
  a pass does not shorten it, after release the pick succeeds, no second pause) and
  `test_bez_summit_start_strategii_bez_pauzy` (no holder -> no pause, pick allowed at once).
- `tests/test_action_card_windows.py` — `investments`/`summit` are `WAITS`; `test_pause_points_come_from_reaction_pause`
  asserts both phases gated; new API analogue `test_strategy_start_card_waits_for_the_start_pause`
  (Investments playable in the pause, first pick refused 422, TG placed, then pick succeeds).
- `tests/factions/test_flows_action_cards.py` — `@covers("action_cards:summit")`
  `test_summit_plays_in_the_strategy_start_pause`: pick refused 422 while the pause is open, Summit
  played in the pause (+2 fleet command tokens, −2 reinforcements), then the speaker picks.
- `tests/test_component_windows.py` (immediate neighbour, in the ticket QA list: its pins described
  the same fact) — `GATED_BY_PHASE` read as a set; `test_phase_start_pause_is_agenda_and_strategy`;
  `promissory_notes:scepter` is now `WAITS`.
- `docs/audit/2026-12-09/ACTION_CARD_WINDOWS.md`, `docs/audit/2026-12-10/COMPONENT_WINDOWS.md` —
  regenerated with the `--write` commands (not hand-edited). ACTION: waits 57→59 official / 55→57 PAX,
  rewind 21→19 / 23→21, slips stay 0; `investments` and `summit` move rewind→waits. COMPONENT:
  `promissory_notes:scepter` slips→waits in both sets.
- `docs/rules/R54.md` (54.10) — the "NOT gated yet" note dropped; the start of the strategy phase
  added to the paused windows (Summit, Manipulate Investments, Council Patronage, Scepter of Dominion;
  gated by `strategy_phase.pick_strategy_card`; T-0324).
- `docs/rules/R53.md` (53.5.e) — "nobody has picked a card" marked as our convention together with
  the protective pause (`R_abilities/notes/8.3`, T-0324) on `investments`; `summit` points to the same.

### Anti-vacuity

- Engine gate disabled (the `timing.require_no_reaction_pause(state)` line in `pick_strategy_card`
  commented out, by edit tool only): `test_pauza_startu_strategii_blokuje_pierwszy_wybor` FAILED —
  `Failed: DID NOT RAISE ValueError` at `tests/test_reaction_pause.py:280`; and
  `test_summit_plays_in_the_strategy_start_pause` FAILED — `assert (200 == 422)` at
  `tests/factions/test_flows_action_cards.py:630`. Restored -> both green (4 passed incl. the audit
  analogue and the no-holder case).
- Audit map reverted to `frozenset({"agenda"})` (by edit tool only):
  `test_scenario_cards_have_the_claimed_class`, `test_pause_points_come_from_reaction_pause` and
  `test_component_windows.py::test_phase_start_pause_is_agenda_and_strategy` FAILED —
  `assert 'slips' == 'waits'` at `tests/test_component_windows.py:132`. Restored and reports
  regenerated -> green.

### QA

- `uv run python -m src.audit.action_card_windows --write` and
  `uv run python -m src.audit.component_windows --write` — both wrote (see counts above).
- `uv run pytest -q tests/test_reaction_pause.py tests/test_action_card_windows.py
  tests/test_component_windows.py tests/factions/test_flows_action_cards.py
  tests/factions/test_flow_coverage.py tests/test_strategy_phase.py tests/test_activity.py` —
  first run: 283 passed, 1 failed (`scepter` still pinned `SLIPS` in `test_component_windows.py`,
  flipped to `WAITS` as the same fact); `tests/test_component_windows.py` rerun after the flip:
  25 passed. The remaining files were green in the full run; after lint-only test edits the four new
  tests were rerun green (4 passed).
- `uv run pytest -q tests/engine/test_fuzz_games.py tests/engine/test_legal_windows.py` — 72 passed.
- `uv run ruff check <ticket files + test_component_windows.py>` — no issues.
- `uv run mypy <same files>` — success, no issues (6 files).
- Extra check (caller audit): `uv run pytest -q tests/test_skip_flow.py` — 8 passed.
- Skipped: nothing from the ticket QA. No frontend change (out of scope).

Open question (not blocking, out of this ticket's files): God-Mode `skip_flow.skip_phase` auto-fills
strategy picks through `pick_strategy_card`, so a phase-skip during an open strategy-start pause now
raises the react refusal (422) until the pause is released; `tests/test_skip_flow.py` stays green
(its states have no pause open). If the director wants phase-skip to clear the pause first, that is a
one-line change in `skip_flow._clear_blockers` for a follow-up ticket.

### Attempt 2

Follow-up after the full-suite rerun at HEAD (`d9f63adc`): the commit did not include
`tests/test_component_windows.py`, so its three pinned expectations still described the pre-T-0324
engine, and two mypy errors remained. Fixed (values taken from the regenerated committed reports;
T-0398's flips in the same file — `hacancommander` waits, probe point `turn/end` — left untouched):

- `tests/test_component_windows.py` — `test_pause_points_come_from_reaction_pause` reads a phase out
  of the `GATED_BY_PHASE` set with an explicit `phase: str` annotation (the mypy arg-type fix at
  :120); `test_phase_start_pause_is_agenda_and_strategy` (renamed from `..._is_agenda_only`):
  strategy phase is now `WAITS`, matching the report; `promissory_notes:scepter` is `WAITS`
  ("protective pause (54.10)", `COMPONENT_WINDOWS.md` Waits table). One more stale pin in the same
  scenario test: `technologies:gr` closes with `"protective pause (54.10)"` while
  `agenda.votes_cast/when` is pause-covered (the report's Waits row), so the closes assertion follows
  the existing derived-coverage conditional.
- `tests/test_api.py:758` — `_patch_to_ready_status` returns `str(speaker)` (was `Any` from
  `.json()`; `no-any-return`).

Anti-vacuity (Attempt 2): `GATED_BY_PHASE` temporarily reverted to `frozenset({"agenda"})` (edit tool
only) -> `test_phase_start_pause_is_agenda_and_strategy` and
`test_scenario_components_have_the_claimed_class` FAILED (`assert 'slips' == 'waits'` at
`tests/test_component_windows.py:212` for scepter); restored -> green. The mypy fixes are vacuity-free
by construction (mypy itself reported both errors before).

QA (Attempt 2):

- `uv run pytest -q tests/test_component_windows.py tests/test_action_card_windows.py` — 48 passed.
- `uv run mypy tests/test_component_windows.py tests/test_api.py` — success, no issues.
- `uv run ruff check tests/test_component_windows.py tests/test_api.py` — no issues.
- Skipped: none of the follow-up QA.
