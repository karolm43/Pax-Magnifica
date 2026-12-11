---
id: T-0313
title: PAX Ghost Squad also reacts to the holder's own commit
status: done
owner: builder
scope: backend
created: 2026-12-10
---

## Goal

In the PAX content set, Ghost Squad reads "After **a player** commits units to land on a planet you control", so the
holder can play it after their own commit, not only after another player's. Today the engine reuses the official
"another player" relation.

## Context

- Card text: PAX `assets/data/action_cards/black_spectrum.json:69-70` ("After a player commits units to land on a
  planet you control. Place 1 infantry on that planet. Then, move any number of ground forces ..."); official
  `assets/data/action_cards/action_cards.json:1142` ("After another player commits ..."). PAX selection:
  `assets/config/pax.json:35`, `:326` (`bsp_ghost_squad` replaces `ghost_squad`).
- Ruling: `docs/rules_tirules/R_abilities.md:65` - an ability that refers to "a player" may be used on the player
  resolving it. PAX ruling file `docs/rules_pax/C_action_cards.md:86-103` (T-0310 adds the line). User decision
  2026-12-09: card text beats our summaries.
- Code: shared window `src/core/hooks/reactions_invasion.py:472` (`subject=OTHER` for both sets), PAX effect/inputs
  `:669-714`. Existing tests: `tests/test_pax_action_cards.py:1014`, `:1432`; official
  `tests/rulings_general/test_rulings_ac_combat_move.py:1026-1086`.
- Ordering: T-0301 owns `reactions_invasion.py`; start after T-0301, T-0310 and T-0312 are committed.

## Steps

1. `src/core/hooks/reactions_invasion.py` - the PAX `bsp_ghost_squad` window accepts any player's commit (the holder's
   own included); the official `ghost_squad` keeps "another player".
2. `tests/test_pax_action_cards.py` - the holder commits to their own planet and plays PAX Ghost Squad; the official
   card in the official set still refuses that.

## Done when

- PAX: playable after the holder's own commit; official: unchanged.

## QA

```bash
uv run pytest -q tests/test_pax_action_cards.py tests/test_reactions_invasion.py tests/rulings_general/test_rulings_ac_combat_move.py
uv run ruff check src/core/hooks/reactions_invasion.py tests/test_pax_action_cards.py
uv run mypy src/core/hooks/reactions_invasion.py tests/test_pax_action_cards.py
uv run python -m src.audit
```

## Out of scope

- Other PAX action cards; the official card; trailer files.

## Result

- `src/core/hooks/reactions_invasion.py`: the PAX (`variants.BLACK_SPECTRUM`) `ghost_squad`
  `declare_reaction` now uses `subject=ANY` instead of `OTHER`, with a comment citing
  `R_abilities.md:65` ("a player" includes the resolving player). The official declaration keeps
  `OTHER`, so the official card still requires another player's commit. No faction-id branches and
  no hardcoded card data — the existing variant/relation mechanism carries the difference.
- `tests/test_pax_action_cards.py`: new `test_ghost_squad_pax_reacts_to_own_commit`
  (`@pax_ruling("C_action_cards/ghost-squad/9")`) — the holder is the attacker who committed to
  their own planet: PAX is playable and resolves (infantry placed on the landed planet, then the
  move clause moves one from the second planet), while the official registry refuses the same
  state (not playable, `play_action_card` raises `ValueError`).

### Anti-vacuity

- With the production change reverted by edit (`subject=ANY` back to `OTHER` on the PAX
  declaration only): `uv run pytest -q tests/test_pax_action_cards.py::test_ghost_squad_pax_reacts_to_own_commit`
  FAILED at `tests\test_pax_action_cards.py:1040`: `assert row["playable"], row` —
  `AssertionError: {'card_id': 'ghost_squad', 'playable': False, 'reason': 'There is no open window for this card right now.', ...}`.
- Change restored (`subject=ANY`): the same command passed (`1 passed`), and the full QA below is green.

### QA

- `uv run pytest -q tests/test_pax_action_cards.py tests/test_reactions_invasion.py tests/rulings_general/test_rulings_ac_combat_move.py tests/test_pax_ruling_coverage.py` — 172 passed (incl. the `pax_ruling_coverage` guard: `C_action_cards/ghost-squad/9` now cited, guard green).
- `uv run ruff check src/core/hooks/reactions_invasion.py tests/test_pax_action_cards.py` — clean.
- `uv run mypy src/core/hooks/reactions_invasion.py tests/test_pax_action_cards.py` — no issues.
- `uv run python -m src.audit` — `Wynik: OK` (pre-existing frontend-diff warnings only).

Skipped: none of the ticket QA. Open questions: none.
