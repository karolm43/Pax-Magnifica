---
id: T-0938
title: PAX - Lazax Gate Folding is shot at, two animations start, X-89 also saves units that are destroyed on arrival
status: open
owner: builder
scope: mixed
created: 2026-12-25
---

## Goal

In a PAX game the infantry of Lazax Gate Folding faces Space Cannon Defense like any other landing. The animations of Lazax Gate Folding and The Obsidian play when the cards are used. X-89 Bacterial Weapon may also save ground forces that are destroyed as they arrive.

## Context

PAX is v1.1 and does not decide the release gate; the official cards must not change. Lines of 2026-12-25.

1. **Gate Folding.** `docs/rules_pax/C_technology.md:662`: the ACTION opens its invasion with `space_cannon_defense=False` (`src/core/hooks/factions/winnu.py:557`), although the card (`assets/data/technologies/black_spectrum.json:361`) does not forbid SPACE CANNON.
   The official ACTION places infantry on a planet the player controls and has no invasion.
2. **Its animation.** `frontend/src/domains/game-shell/components/KeyMoments/keyMoments.ts:573` wants exactly 1 infantry; the PAX card may place 2.
3. **The Obsidian.** The PAX hook (`src/core/hooks/relics_passive.py:239-252`) has no `covers=`, unlike the official one (`:213`), so the draw of a secret writes no note and the scene never starts. The note must not say which secret was drawn.
4. **X-89** (`docs/rules_pax/C_technology.md:661`): `unit_ops.destroy_intruders` (`src/core/unit_ops.py:104`) destroys ground forces on arrival (Sundered, Ahk Creuxx) without the offer. Danger named there: a pause must hold in every production, deploy and
   move path, and a repeated sweep could queue the same loss twice.

Guards: `tests/test_pax_ruling_coverage.py`, `tests/test_activity.py`.

## Steps

1. `winnu.py`: the Space Cannon Defense step is kept when the card opens an invasion; coexistence still has none. Delete the gap note.
2. `keyMoments.ts` and `relics_passive.py`: both scenes start; the drawing itself exists (T-0148) and shows 1 or 2 infantry without a text or number.
3. X-89: write the plan into `## Result` first, with every caller of `destroy_intruders`. Use the pause that the other destructions already use (`core/destruction.py`). If it does not fit without a second mechanism, stop at this point: finish the other three,
   leave the gap note, and describe in `## Result` what is missing.
4. Tests in `tests/test_pax_unit_upgrades.py`, `tests/test_pax_tech_generic_b.py`, `tests/factions/test_flows_relics.py`, and a vitest case for each scene.

## Done when

- PDS of another player on Mecatol Rex fires at the infantry of the PAX card; an official game is unchanged.
- Both animations start in a PAX game, with 1 and with 2 infantry; the other players do not learn the secret.
- X-89: offered once for units that arrive under Ahk Creuxx, by a move, a production and a deploy; or the reason in `## Result`.
- `### Anti-vacuity`.

## QA

```bash
uv run pytest -q tests/test_pax_unit_upgrades.py tests/test_pax_tech_generic_b.py tests/test_pax_tech_faction.py tests/factions/test_flows_relics.py tests/factions/test_flows_winnu.py tests/test_pax_ruling_coverage.py tests/test_activity.py
uv run ruff check src tests
uv run mypy src tests
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx vitest --run src/domains/game-shell/components/KeyMoments
```

## Out of scope

- The look of the animations (T-0931), official cards, other PAX cards.
