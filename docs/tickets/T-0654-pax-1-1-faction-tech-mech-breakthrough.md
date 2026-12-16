---
id: T-0654
title: PAX 1.1 faction cards - Impulse Core (Yin), Lazax Gate Folding (Winnu, coexistence), Valkyrie Particle Weave, Reclaimer, Archon's Gift
status: open
owner: builder
scope: backend
created: 2026-12-16
---

## Goal

In a PAX game five faction components follow their Black Spectrum Beta 0.1 texts: Impulse Core must destroy 1-3
ships (no zero-ship stall), Lazax Gate Folding sends 1 infantry (2 without the Custodians token) into coexistence
on Mecatol Rex when it can, Valkyrie Particle Weave commits its extra ground forces in the commit step, Reclaimer's
infantry option needs a legendary planet (Mecatol Rex only if legendary), and Archon's Gift waives tokens for every
strategy card of the player you coexist with.

## Context

- Rules: `docs/rules/R62.md:527,530,532`, `docs/rules/R67.md:457-458,487-492`, `docs/rules_pax/C_technology.md`,
  `C_units.md` after T-0648 (P10, P11, P12, P16, P17).
- Passive clauses keep working while exhausted (`docs/rules_tirules/R_exhausted.md:14`, `F_winnu.md:29`): the LGF
  adjacency clause and Archon's Gift swap must not check the exhausted state.
- New texts:
  - `bsp_ic` (technologies): "ACTION: Exhaust this card to destroy 1, 2, or 3 of your cruisers or destroyers in 1 system; for each ship destroyed, produce 1 hit against another player's units in 1 adjacent system. That player must assign those hits to their non-fighter ships, if able. Then, you may produce 1 infantry in your home system for each of your ships destroyed."
  - `bsp_lgf`: "After you activate a system, you may exhaust this card; during this tactical action, the Mecatol Rex system is adjacent to each system that contains your structures.\n\nACTION: Exhaust this card to commit 1 infantry from your reinforcements to Mecatol Rex, or 2 if you don't own the custodians token. Place those units into coexistence, if able; otherwise, resolve an invasion."
  - `bsp_vpw`: "When you commit 1 or more ground forces to a planet, you can commit up to 1 ground force from each planet in the active system and in adjacent systems that do not contain 1 of your command tokens.\n\nAfter making combat rolls during a round of ground combat, if your opponent produced 1 or more hits, you produce 1 additional hit."
  - `bsp_winnu_mech` (units) ability: "After you resolve a tactical action during which you gained control of this planet, you may place 1 PDS or 1 space dock on this planet; if it is a legendary planet, you may place 1 infantry instead."
  - `bsp_xxchabt` (breakthroughs): "When you exhaust a planet, you may swap its resource and influence values for that exhaustion.\n\nWhile you have units coexisting on a planet another player controls, you can perform the secondary abilities of that player's strategy cards without spending command tokens."
- Code:
  - IC `src/core/hooks/factions/yin.py:561-899` (`_ic_max_ships` 572-576, min 1 now; infantry cap 664);
    amount `src/core/card_amounts.py:490`.
  - LGF `src/core/hooks/factions/winnu.py:420-544` (action 504-544; amounts `card_amounts.py:491-492` change
    2/+1 -> 1/+1); coexistence: TE coexistence helpers (`src/core/coexistence.py`, tests `tests/test_coexistence.py`).
  - VPW `src/core/hooks/factions/sardakk.py:175-186,730-775`.
  - Reclaimer `src/core/hooks/factions/winnu.py:271-356` (`_infantry_instead` 276-283 drops Mecatol Rex unless legendary).
  - Archon's Gift `src/core/hooks/factions/xxcha.py:918-951`.
- Tests: `tests/test_pax_tech_faction.py:298-365,506-603,1013-1040,1229`, `tests/test_pax_mechs_breakthroughs.py:815-880,1478-1585,2259-2330`,
  `tests/factions/test_flows_yin.py`, `tests/factions/test_flows_winnu.py`, `tests/factions/test_flows_sardakk.py`,
  `tests/factions/test_flows_xxcha.py`, `tests/engine/test_legal_windows.py:933`.
- Guards: flow coverage, activity, ruling coverage.
- Depends on T-0648 and T-0653 (`card_amounts.py` / `technologies/black_spectrum.json` shared).
- T-0648 dropped `C_technology/impulse-core/1` and `/2` in PAX 1.1; remove or rewrite their citations at `tests/factions/test_flows_pax_tech.py:1407,1464`.

## Steps

1. Data texts above.
2. IC: 1-3 ships, one system; hits to one chosen adjacent system and player; 0..N free infantry on home planets.
3. LGF: ACTION commits 1 (2 without holding the Custodians token) from reinforcements; coexistence when Mecatol Rex
   is controlled by another player, otherwise landing + invasion; Custodians token removal rule unchanged (P11).
4. VPW: extra commits inside the same Commit Ground Forces step (P12); clause 2 unchanged.
5. Reclaimer: infantry option only on a legendary planet (P16).
6. Archon's Gift: every strategy card of the coexisted-with player (P17).
7. Tests per card + wording-vs-code table in `## Result` (`card | clause | code | matches? | test`).
8. `tests/rulings_status.json`; `uv run python -m src.audit.pax_coverage --write`.

## Done when

- Each card behaves per its new text in PAX; official versions unchanged.
- LGF: with Mecatol Rex held by another player the infantry coexist (no combat); with it uncontrolled an invasion
  resolves; the adjacency clause still works while LGF is exhausted.
- IC cannot be used to destroy 0 ships.
- Guards green.

## QA

```bash
uv run pytest -q tests/test_pax_tech_faction.py tests/test_pax_mechs_breakthroughs.py tests/test_coexistence.py tests/factions/test_flows_yin.py tests/factions/test_flows_winnu.py tests/factions/test_flows_sardakk.py tests/factions/test_flows_xxcha.py tests/test_activity.py tests/factions/test_flow_coverage.py tests/test_ruling_coverage.py
uv run pytest -q tests/engine/test_legal_windows.py
uv run ruff check src tests
uv run mypy src/core
```

## Out of scope

- General technologies (T-0653); leaders and notes (T-0655).
