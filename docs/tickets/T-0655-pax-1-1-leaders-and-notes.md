---
id: T-0655
title: PAX 1.1 leaders and notes - Emissary Taivra, Imperial Seal, Support for the Throne, Malevolency
status: open
owner: builder
scope: mixed
created: 2026-12-16
---

## Goal

In a PAX game Emissary Taivra lets you pick wormhole types that replace the active system's own wormholes for the
tactical action, Mathis Mathinus' Imperial Seal only fires off another player's strategic action, Support for the
Throne follows its reformatted text (1 VP per token, tokens discarded on return), and Malevolency can only be
passed at the end of your own tactical action.

## Context

- Rules: `docs/rules_pax/C_leaders.md:226-240,349-356`, `C_promissory_notes.md:55-78,159-168`,
  `F_firmament.md:135-140`, `docs/rules/R67.md:126,192-194,539-542,577-585` after T-0648 (P13, P15, P18, P19).
- New texts:
  - `bsp_ghostagent` (leaders) window "After a player activates a system that contains a non-delta, non-epsilon wormhole:", text "You may exhaust this card; if you do, choose any number of wormhole types on the game board. During this tactical action, players ignore all wormholes in the active system and treat that system as containing 1 wormhole of each chosen type."
  - `bsp_winnuhero` window "After you perform the secondary ability of another player's strategy card during their strategic action:", text "You may purge this card to perform the primary ability of that strategy card."
  - `<color>_bsp_sftt` (promissory_notes): "When you receive this card from the [color] player, place it faceup in your play area.\n\nAfter the \"Score Objectives\" step, if this card has no tokens and your own \"Support for the Throne\" is not in the [color] player's play area, place 1 of your control tokens on it, or 2 if no other \"Support for the Throne\" has a token.\n\nThis card gives you 1 victory point for each token.\n\nIf the [color] player is eliminated, or if you activate a system that contains any of their units, discard the tokens and return this card to that player."
  - `bsp_malevolency`: "At the end of your tactical action:\n\nSpend 1 influence to give this card to your neighbor; you can use this ability even if you are the Obsidian player.\n\nAt the end of the status phase, if this card is in your hand and you are not the Obsidian player, you must reveal it and remove 1 command token from your fleet pool. Then, take it back to your hand." (the `_x0003_` glyph disappears).
- Code:
  - Taivra `src/core/hooks/factions/ghost.py:751-945` (types 754-760, choices 777-788, cut pairs 860-935);
    wormhole layer `src/core/board_graph.py` (`unit_wormholes`, `wormholes_at`).
  - Imperial Seal `src/core/hooks/factions/winnu.py:811-849`; strategic action context `src/core/strategic_action.py:701,845`.
  - SFTT `src/core/hooks/promissory_pax.py:1436-1570` (token count rule "no other SFTT has a token", P18),
    `src/core/elimination.py:195-196`, `src/core/promissory_play.py:676-707`.
  - Malevolency `src/core/hooks/promissory_pax.py:519-563` (condition 526-530: active player only), firmament helpers.
- Tests: `tests/test_pax_leaders_b.py:130-170,289,578-620,1533-1700,2017-2064`, `tests/test_pax_gate_leaders.py:526-600`,
  `tests/test_pax_promissory_notes.py:246-328,860-952,1446-1469,1704-1968`, `tests/factions/test_flows_ghost.py:298`,
  `tests/factions/test_flows_winnu.py:123-168`, `tests/factions/test_flows_firmament.py:475`.
- Guards: flow coverage, activity, ruling coverage, actor guard.
- Depends on T-0648, T-0654 (`winnu.py` shared), T-0647 (`leaders/black_spectrum.json` shared).
- T-0648 dropped `C_promissory_notes/malevolency/4` in PAX 1.1; remove or rewrite its citation at `tests/factions/test_flows_pax_notes.py:909`.

## Steps

1. Data texts above.
2. Taivra (P13 as changed by the user 2026-12-16): trigger needs a wormhole that is neither delta nor epsilon;
   input = at least 1 of the alpha / beta / gamma types present on the board (delta and epsilon are never
   offered, an empty choice is refused with `ValueError`); for the tactical action the active system's own
   wormholes are ignored for every player and it holds exactly the chosen types.
3. Imperial Seal (P15): offered only after you resolve the secondary of another player's card during that player's
   strategic action.
4. SFTT (P18): 2 tokens only if no Support for the Throne anywhere (incl. other copies you hold) has a token; text
   and Activity wording "tokens discarded" on return.
5. Malevolency (P19): give offer only at the end of the holder's own tactical action.
6. Tests per card + wording-vs-code table in `## Result`.
7. `tests/rulings_status.json`; `uv run python -m src.audit.pax_coverage --write`.

## Done when

- Each card behaves per its new text in PAX; official versions unchanged.
- Taivra: choosing only beta in an alpha system makes it adjacent to beta systems and no longer to alpha systems for
  that action; an empty choice or a delta/epsilon choice is refused (tests).
- Malevolency is not offered at the end of another player's tactical action (test).
- Guards green.

## QA

```bash
uv run pytest -q tests/test_pax_leaders_b.py tests/test_pax_gate_leaders.py tests/test_pax_promissory_notes.py tests/factions/test_flows_ghost.py tests/factions/test_flows_winnu.py tests/factions/test_flows_firmament.py tests/test_activity.py tests/factions/test_flow_coverage.py tests/test_ruling_coverage.py tests/test_actor_guard.py
uv run ruff check src tests
uv run mypy src/core
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx vitest --run src/domains/game-shell/components/ActivityPanel
```

## Out of scope

- T'ro (T-0647, wording only). Other leaders.
