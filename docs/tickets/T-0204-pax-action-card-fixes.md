---
id: T-0204
title: PAX action card fixes - Tactical Bombardment, Confusing Legal Text, Hack Election, Ghost Squad, Salvage, Direct Hit
status: open
owner: builder
scope: backend
created: 2026-12-07
---

## Goal

The PAX action cards follow our rulings: the player of Tactical Bombardment assigns its hits and Assail's +1 applies
to its dice; Confusing Legal Text's role change has its effect; Hack Election may follow another outcome change;
Ghost Squad moves from any planets; Salvage is playable with nothing to capture; Direct Hit sees a ground force that
used SUSTAIN DAMAGE against Space Cannon Defense.

## Context

- Rulings: `docs/rules_pax/C_action_cards.md` (`## Tactical Bombardment` incl. [U] user 2026-12-07,
  `## Confusing Legal Text`, `## Hack Election`, `## Ghost Squad`, `## Salvage`, `## Direct Hit`).
- Gaps: `src/core/hooks/action_cards_economy.py:305-325`, `:389-400`, `:419-426`; `src/core/hooks/reactions_agenda.py:1155-1160`,
  `:1163-1166`, `:1203-1207`, `:1229`; `src/core/hooks/reactions_invasion.py:578-596`, `:628-630`;
  `src/core/hooks/reactions_combat.py:1261-1295`, `:1480-1490`; `src/core/invasion_defense.py:203-243`.
- Lane C, after T-0203.

## Steps

1. Tactical Bombardment: the card's player assigns each hit to a planet; each owner picks which of their planets;
   roll modifiers through the central roll point (`rules_hooks.roll_vs`).
2. Confusing Legal Text: the role clause gets its consumer (proponent/dissenter rank), remove `declare_partial`.
3. Hack Election: allowed after another outcome change; Ghost Squad: several source planets; Salvage: playable with
   no hits; Direct Hit: record `sustain_trace` for ground forces under Space Cannon Defense.
4. Tests: `tests/test_pax_action_cards.py`, `tests/test_pax_capture.py`; API flows where the card is player-usable
   (`tests/factions/test_flows_absol.py` or the faction flow file); Activity lines; update the gap entries.

## Done when

- All listed gaps gone; tests green.

## QA

```bash
uv run pytest -q tests/test_pax_action_cards.py tests/test_pax_capture.py tests/factions/test_flows_absol.py tests/test_activity.py tests/test_tickets.py
uv run ruff check src/core/hooks src/core/invasion_defense.py
uv run mypy src/core/hooks src/core/invasion_defense.py
```

## Out of scope

- `frontend/**`.
