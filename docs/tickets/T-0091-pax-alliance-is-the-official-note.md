---
id: T-0091
title: In PAX every Alliance is the official note that grants the owner's commander
status: open
owner: builder
scope: mixed
created: 2026-12-05
---

## Goal

In a PAX game every player gets the official Alliance note with its official effect: the holder uses the owner's
commander ability (the PAX commander where the faction has one), and the note returns under the official rules.
The Alliance card shows that commander's text, as it does in an official game. Nothing else changes.

## Context

- Rules: `docs/rules/R67.md` §67.6 (corrected 2026-12-05 — read it first), rulings
  `docs/rules_tirules/C_promissory_notes.md` "Alliance".
- Bug: T-0076 (`d760ac10`) took the 10 `bsp_<faction>_alliance` entries
  (`assets/data/promissory_notes/black_spectrum.json:159-249`) as separate cards and deals them through
  `faction_notes` in `assets/config/pax.json` (~lines 399-416) and `game_setup.common_promissory_hand`. Their texts
  are word for word the BSP commander abilities (`assets/data/leaders/black_spectrum.json:70,119,179`, …), so in
  PAX those 10 factions lost the official Alliance effect.
- Keep from T-0076 (general, correct): `promissory_play.is_implemented` (an uncoded note cannot open a reaction
  pause), `variants.faction_note_family` used by Hubris and the chronicle (the family shrinks back to the official
  template once nothing maps to faction notes). Remove the mechanism only if nothing else needs it; otherwise leave
  it empty and documented.
- Check: does the frontend Alliance card show the owner's commander text in PAX — the PAX (BSP) commander, not the
  official one? (`frontend` `PromissoryNoteCard` / `getPromissoryNoteData`, `isAlliance`, `/variant-data`.)

- Rulings report 2026-12-05 (rulings agent) — orchestrator decisions on its points:
  - Delete the faction-note mechanism instead of keeping an always-empty helper: `faction_notes` in `pax.json`
    (and `_doc` lines 10-13), `variants.faction_note_id` / `faction_note_family` (`variants.py:721-744`), the
    branch in `game_setup.py:83`, `chronicle._faction_pact` (`chronicle.py:35-60`), the faction-note code in
    `src/audit/pax_coverage.py:201-236`. Hubris (`mahact.py:422-447`) goes back to the official template. Keep
    `promissory_play.is_implemented` and its reaction-pause filter; fix the docstring example at
    `promissory_play.py:224-225`.
  - The 10 `bsp_*_alliance` ids must leave `pax.json` `cards.promissory_notes`: otherwise the overlay turns them
    into an in-place errata of `<color>_an` (`variants.py:407-418,474-501`) — one faction's text for every colour.
  - Frontend step 4 is verify + vitest only: `PromissoryNoteCard.tsx:58-71` + `leaders.ts:20-41` already show the
    owner's commander from `/variant-data`.
  - Tests assert data and sources (commander id, `owned_sources`, BSP text), never that a BSP commander ability
    fires — in PAX the commander ids still run the official hooks (P5 debt, R67 §67.6).
  - R67 §67.2 counts and the L1Z1X/Xxcha reminder wording are fixed by the orchestrator (docs).

## Steps

1. `assets/config/pax.json` — the 10 `bsp_*_alliance` ids are not dealt: drop the `faction_notes` mapping (and
   drop the ids from `cards` if their presence there makes them dealable or makes them `variant_replaced` targets
   of `<color>_an`). `<color>_an` must stay the official component in PAX.
2. `src/core/game_setup.py`, `src/core/variants.py` — with no mapping, PAX hands equal official hands for the
   Alliance; keep or simplify the helper (no dead branches that suggest a feature).
3. `tests/test_pax_alliance.py` — rewrite to the corrected rule (gaps 1-5 of the rulings report):
   - PAX: for all 10 BSP factions plus one control faction, the hand holds `<color>_an`;
     `pax.variant_plan` has no faction notes; `catalog.get(PROMISSORY_NOTE, "bsp_letnev_alliance") is None`;
     `"promissory_notes:<color>_an" not in pax.variant_replaced`;
   - PAX: owner's commander unlocked + `<color>_an` in the holder's play area ⇒ `alliance_commanders(...)` returns
     the owner's commander id, its source is in the holder's owned sources, and
     `registry.leaders[<id>].ability_text` is the BSP text;
   - PAX: the note returns on activation of a system with the owner's units, including structures only;
   - PAX: Hubris forbids receiving and purges at setup; chronicle `pact_between` finds the Alliance;
   - official game unchanged.
4. Frontend only if step "Check" finds the wrong commander text: show the owner's PAX commander on the Alliance
   card in PAX games (vitest).
5. `docs/WARIANTY.md` — replace the T-0076 paragraph with the corrected behaviour. Regenerate
   `uv run python -m src.audit.timing_catalog --write` and `uv run python -m src.audit.hook_coverage --write`.

## Done when

- In PAX every faction's Alliance is `<color>_an` with the official effect; no `bsp_*_alliance` is ever dealt.
- The Alliance card in PAX shows the owner's PAX commander text.
- Full non-engine suite green.

## QA

```bash
uv run pytest -q tests/test_pax_alliance.py tests/test_pax_content_set.py tests/test_variants.py tests/test_pax_errata_inherit.py
uv run pytest -q -n auto --dist worksteal --ignore=tests/engine
uv run ruff check src tests
uv run mypy src tests
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx vitest --run src/domains/cards src/entities
```

## Out of scope

- Coding BSP commanders (P5), other promissory notes, `docs/rules/*` (already corrected), `docs/ANIMATIONS_PLAN.md`.
