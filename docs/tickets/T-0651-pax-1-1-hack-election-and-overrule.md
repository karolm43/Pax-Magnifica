---
id: T-0651
title: PAX 1.1 action cards Hack Election (move one voter's votes) and Overrule (strategy card of the player you took a planet from)
status: open
owner: builder
scope: mixed
created: 2026-12-16
---

## Goal

In a PAX game Hack Election is played after another player casts votes and moves all of that player's votes on
this agenda to another outcome you choose. Overrule is played after you gain control of a planet that another
player controlled: you perform the secondary of one of that player's strategy cards without a command token, or
its primary if the planet is in that player's home system. Both pop up automatically in the reaction banner when
legal and are dragged from the hand.

## Context

- Rules: `docs/rules/R53.md:290-291` and `docs/rules_pax/C_action_cards.md` after T-0648 (P1, P2, U2).
- New texts (`assets/data/action_cards/black_spectrum.json`):
  - `bsp_hack_election` window "After another player casts votes", text "All votes that player has cast on this agenda are cast for another outcome of your choice instead."
  - `bsp_overrule` window "After you gain control of a planet that was controlled by another player", text "Choose 1 of that player's strategy cards, even if it is exhausted. Perform its secondary ability without spending a command token, or its primary ability if that planet is in that player's home system."
- Hack Election today: `src/core/hooks/reactions_agenda.py:1264-1332` (swap between 2 players, window
  `AGENDA_OUTCOME_RESOLVED`), helper `src/core/agenda_phase.py:2032` (`swap_votes`). The new window is the
  per-voter "votes cast" point already paused for Political Secret / Hacan commander (`AGENDA_VOTES_CAST/WHEN`,
  `docs/rules/R54.md:47`, gate `agenda_phase.cast_vote` / `abstain`); use the AFTER side of that point (add it to
  the pause if missing, `src/core/reaction_pause.py`).
- Overrule today: `src/core/hooks/action_cards_board.py:480-526` (`_OVERRULE_PAX_VP_MARGIN` 487 - delete),
  inputs `src/core/hooks/action_card_inputs_board.py:235-249`, primary via `src/core/strategic_action.py:735`;
  secondary without a token: reuse the path Archon's Gift uses (`src/core/hooks/factions/xxcha.py:935-951`,
  `src/core/rules_hooks.py:335-341`). Planet control change event: `GameEvent.PLANET_CONTROL_GAINED` fired by the
  central point `src/core/control.py:85-172` (the event carries the previous owner via the paired
  `PLANET_CONTROL_LOST`); AFTER handling in `src/core/triggers.py:874`.
- Playability: `src/core/action_cards.py:105` (`playability`; only legal cards can be picked up).
- Tests now: `tests/test_pax_action_cards.py:474-505,577-631,1084-1096,1464-1490,1843-1861,2461-2595`,
  `tests/factions/test_flows_absol.py:680`, `tests/factions/test_flows_action_cards.py:1246`.
- Guards: `tests/factions/test_flow_coverage.py` (API scenario per card), `tests/test_activity.py`,
  `tests/test_action_card_windows.py`, `tests/test_ruling_coverage.py`, `tests/test_actor_guard.py`.
- Depends on T-0648, T-0647 (same data file).
- T-0648 dropped `C_action_cards/hack-election/4`, `/1`, `/2` and `C_action_cards/overrule/1` in PAX 1.1; remove or rewrite their citations at `tests/test_pax_action_cards.py:1464,2461,2486,2530`.

## Steps

1. `assets/data/action_cards/black_spectrum.json` - the two windows/texts.
2. `src/core/hooks/reactions_agenda.py` - PAX Hack Election: condition = another player has just cast >=1 vote on
   the current agenda; input = outcome (any outcome other than theirs, P1); effect moves all their votes on this
   agenda to it (helper beside `swap_votes` in `src/core/agenda_phase.py`). Remove the PAX swap registration.
3. `src/core/hooks/action_cards_board.py`, `src/core/hooks/action_card_inputs_board.py` - PAX Overrule per P2:
   trigger after control of a planet passes from another player to you; inputs = which of that player's strategy
   cards (exhausted allowed) and, if the planet is in their home system, primary, otherwise secondary without a
   command token; delete the VP-margin gate.
4. Activity: both effects described (`src/core/activity.py`, `describeActivity.tsx`, `tests/test_activity.py`).
5. Tests - rewrite the PAX Hack Election / Overrule tests to the new texts (legal / illegal / effect), API flows in
   `tests/factions/test_flows_action_cards.py`, official versions untouched (`tests/test_action_cards_board.py:506-538`).
6. `tests/rulings_status.json`; `uv run python -m src.audit.pax_coverage --write`.

## Done when

- PAX: after a player votes, the reaction banner offers Hack Election to holders; playing it moves that player's
  votes to the chosen outcome and the tally shows it.
- PAX: invading a planet of another player offers Overrule; home-system planet -> primary; other planet ->
  secondary with no token spent; with the VP lead gone the card is playable at any score.
- Official Hack Election / Overrule unchanged.
- Guards listed in Context green.

## QA

```bash
uv run pytest -q tests/test_pax_action_cards.py tests/factions/test_flows_action_cards.py tests/factions/test_flows_absol.py tests/test_action_cards_board.py tests/test_reactions_agenda.py tests/test_reaction_pause.py tests/test_action_card_windows.py tests/test_activity.py tests/factions/test_flow_coverage.py tests/test_ruling_coverage.py tests/test_actor_guard.py
uv run ruff check src tests
uv run mypy src/core
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx vitest --run src/domains/game-shell/components/ActivityPanel
```

## Out of scope

- Confusing Legal Text (keeps D7).
- New UI components; reuse the reaction banner and existing pickers (players as chips, planets on the map).
