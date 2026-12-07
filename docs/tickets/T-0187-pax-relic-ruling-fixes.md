---
id: T-0187
title: PAX relics follow the new rulings - Prophet's Tears, Thalnos, Quantumcore, Luxarch, Obsidian
status: open
owner: builder
scope: backend
created: 2026-12-07
---

## Goal

Five PAX relics behave as their rulings say: The Prophet's Tears ACTION is real research, The Crown of Thalnos
counts only ships' capacity, Quantumcore moves the Plenary Orbital only to a legal planet, a placed Luxarch
Treatise leaves the play area, and losing The Obsidian trims an over-limit unscored secret objective.

## Context

- Rulings (in force): `docs/rules_pax/C_relics.md` — The Prophet's Tears `[C]` ACTION, The Crown of Thalnos `[C]`
  capacity (ships only, no space dock), Quantumcore `[U]` Plenary move (DEPLOY conditions), Luxarch Treatise
  `[U]` out of the play area, The Obsidian `[U]` over-limit discard (scored never discarded, no VP lost).
  `docs/rules/R59.md` §59.10 corrected in T-0185.
- Contradicting code (T-0185 report): Prophet's Tears `src/core/hooks/relics_actions.py:846`, `:868-873`
  (direct grant, no prerequisites); Thalnos `src/core/hooks/relics_pax_b.py:535-543` (whole capacity report);
  Quantumcore `relics_pax_b.py:796-809`, `:851-873` (any planet; conditions only in `_orbital_planets`
  `:969-1009` — reuse it); Luxarch `relics_pax_b.py:650-666`, Neuraloop offer `relics_events.py:186-189`;
  Obsidian no trim in `relics_events.py:219-240`, `firmament_pax.py:458`, `relics.py:246-259`.
- Research must go through the central technology point (`core/technology.py`).
- **Precondition:** the five pending PAX tickets are committed and T-0186 is `review` or `done` (shared files).

## Steps

1. Prophet's Tears ACTION → two normal researches through the central point, prerequisites checked. Per the
   Absol FAQ (`docs/rules_pax/SOURCE_absol_faq.md` "The Prophet's Tears") the card is purged **before** the
   research, so its own ignore-prerequisite/draw clause does **not** apply to these two.
1a. Luxarch Treatise activation of a system with own token: the tactic-pool token goes to reinforcements, not
   into the system (Absol FAQ "Luxarch Treatise", rule 5.2a) - check and fix if the code places it.
2. Thalnos → dice limit from ships only.
3. Quantumcore → Plenary destination filtered by the DEPLOY conditions; the card re-attaches.
4. Luxarch → placing it moves it out of `player.relics` (not offered to Neuraloop or relic effects) until purged.
5. Obsidian → one trim in the central relic-loss path: over the limit ⇒ discard 1 unscored secret (player
   choice window if several); all scored ⇒ nothing.
6. Tests per step (`tests/test_pax_relics_b.py`, `tests/test_pax_relics_*.py` as fits) + flow scenarios where a
   player decision appears; Activity feed lines.

## Done when

- Each of the five behaviours is covered by a test through the API or the central core function.

## QA

```bash
uv run pytest -q tests/test_pax_relics_b.py tests/test_activity.py tests/test_ruling_coverage.py tests/test_flow_coverage.py
uv run ruff check src/core
uv run mypy src/core/hooks/relics_actions.py src/core/hooks/relics_pax_b.py src/core/hooks/relics_events.py src/core/relics.py
```

## Out of scope

- T-0186 items, `frontend/**`, `docs/rules_pax/**`.
