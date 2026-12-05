---
id: T-0076
title: PAX Alliance note follows its owner's faction
status: done
owner: builder
scope: backend
created: 2026-12-05
---

## Goal

In a PAX game each player's Alliance promissory note shows the Black Spectrum version written for that
player's faction (10 factions have one); every other faction keeps the official Alliance. Today all ten collapse
into the first one ("Arborec Alliance") for every colour. An official game is unchanged.

## Context

- Rules: `docs/rules/R67.md` §67.6.
- Bug facts: `assets/data/promissory_notes/black_spectrum.json:159-249` (all ten use
  `homebrewReplacesID: "<color>_an"`), official template `assets/data/promissory_notes/color.json:37-43`,
  `src/core/variants.py:278-289` (one errata per target key, first wins), `src/core/variants.py:375`
  (`setdefault`).
- Depends on T-0075 (content set `pax-1.0` exists). Read its `## Result` first.
- Effects: a BSP Alliance text may differ from the official one. This ticket resolves the text and identity only;
  the official Alliance effect must keep working for factions without a BSP version. For the ten with a BSP
  version, behave like other replaced cards until T-0077 / P5 code them, and say so in `## Result`.

## Steps

1. `src/core/variants.py` (or the promissory lookup it feeds) — resolve the Alliance errata by the note owner's
   faction, not by the colour key alone.
2. Wherever the web-data / card text for a promissory note is produced — use the owner-aware lookup.
3. `tests/test_pax_content_set.py` or a new `tests/test_pax_alliance.py`: in PAX, Letnev's and Sol's Alliance
   texts differ and match their BSP entries; a faction without a BSP version keeps the official text and effect;
   in an official game all Alliance notes are official.

## Done when

- The three test cases pass; no colour shares another faction's Alliance text.
- The official Alliance flow scenarios in `tests/factions/` stay green.

## QA

```bash
uv run pytest -q tests/test_pax_alliance.py tests/test_pax_content_set.py tests/test_variants.py
uv run pytest -q -n auto --dist worksteal tests/factions
uv run ruff check src tests
uv run mypy src tests
```

## Out of scope

- Coding the BSP Alliance effects (P5).
- Frontend, other promissory notes, `docs/rules/*`.

## Result

**Status: review.** In a PAX game each of the ten factions with a Black Spectrum Alliance receives
its own note (`bsp_<faction>_alliance`); every other faction keeps the official `<color>_an`
Alliance and its official effect. The ten have no coded effect yet - manual until T-0077 / P5.

Why this shape: all ten BSP entries carry `homebrewReplacesID: "<color>_an"` in the assets, but
they are a note per faction, not one in-place errata. `assets/config/pax.json` gains
`faction_notes` (generic template -> faction -> own id); `VariantLoadPlan` treats those ids as
own-id components (`own_ids`) and keeps them out of the errata id map, so `<color>_an` stays the
official card. Dealing swaps the colour template for the faction version, so the note identity
itself selects the text: the existing promissory lookup, `/variant-data` entries and the frontend
lookup need no change.

Changed files:
- `assets/config/pax.json`: `faction_notes` for the ten Alliance notes + `_doc`.
- `src/core/variants.py`: `PaxManifest.faction_notes` parsing/validation,
  `VariantLoadPlan.faction_notes` / `own_ids`, `target()` and `_scan_id_map()` honour own ids,
  `faction_note_id()` helper.
- `src/core/game_setup.py`: `_common_promissory_templates`, `common_promissory_hand`;
  `deal_promissory_notes` deals the faction version.
- `src/engine/simulate.py`: the bot's dealt-note pool uses the same `common_promissory_hand`
  (neighbour change: otherwise the bot would still expect `<color>_an`).
- `tests/test_pax_alliance.py` (new): Letnev and Sol texts differ and match their BSP entries; a
  faction without a BSP version keeps the official text; all ten texts are distinct; the
  `/variant-data` entries carry each faction note; the official effect stays for `<color>_an`
  while the ten are manual; an official game keeps the official Alliance for every colour.

QA (run in this session):
- `uv run pytest -q tests/test_pax_alliance.py tests/test_pax_content_set.py tests/test_variants.py`
  - **39 passed**.
- `uv run pytest -q -n auto --dist worksteal tests/factions` - **1759 passed**.
- `uv run ruff check src tests` - clean.
- `uv run mypy src tests` - clean.
- Extra (initial pass): `tests/test_agenda_deck_variants.py tests/test_game_setup.py
  tests/test_promissory_play.py tests/test_chronicle.py` - 87 passed;
  `tests/engine/test_simulate.py tests/test_bot_seat.py` - 34 passed;
  `tests/test_components_real_data.py tests/test_config.py tests/test_active_decks_sync.py` - 9
  passed.
- Full suite: run by orchestrator.

Skipped: frontend QA (no frontend change - the existing lookup resolves the new ids as-is);
full `tests/engine` (only the two simulate/bot-seat files touch the changed helper).

Known gaps:
- For the ten, the official Alliance effect (commander borrowing, return-on-activation) is
  intentionally off until T-0077 / P5 code the BSP text; they are manual.
- Manifest validation does not check that `faction_notes` faction keys are real factions or that
  the target template exists; only the own ids are checked against `cards`. `faction_note_id` /
  `faction_note_family` are hard-wired to `PROMISSORY_NOTE` (the only user today).

### Review fixes

1. **Uncoded note is not a reaction candidate.** `promissory_play.is_implemented(template)` wraps
   `rules_hooks.effect_for(effect_key(template))`; `faction_note_owners` and
   `reaction_pause._notes_react` skip notes without a coded effect. The Black Spectrum Mentak
   Alliance no longer opens a `combat.won/after` pause in PAX. Tests:
   `test_uncoded_pax_alliance_does_not_open_a_reaction_pause` (official registry `[]`, PAX with
   Mentak `[]`) and `test_coded_official_faction_note_still_opens_the_agenda_pause` (Political
   Favor still qualifies).
2. **Hubris uses the Alliance family.** `variants.faction_note_family(registry, "<color>_an")`
   returns the official template plus the `faction_notes` ids from `pax.json` (no faction names
   in Python). `mahact.hubris_no_alliance` forbids the whole family and `hubris_purge` matches it.
   Test: `test_mahact_cannot_receive_a_pax_faction_alliance` (`can_receive` False, transfer
   raises, nothing giveable).
3. **Chronicle pacts.** `chronicle.pact_between` keeps the colour-prefix path and, for a note in
   the Alliance family without a colour prefix, resolves its owner through the bound registry.
   Test: `test_chronicle_recognises_a_pax_faction_alliance` (Letnev pact yes, unseated Sol no,
   official `red_an` unchanged).
4. **Docs and reports.** `docs/WARIANTY.md` documents `faction_notes` and replaces the stale
   T-0076 limitation. Regenerated `uv run python -m src.audit.timing_catalog --write` (no diff)
   and `uv run python -m src.audit.hook_coverage --write` (`docs/pokrycie_hookow/hooki.md`
   picked up an unrelated docstring line already in the working tree).
5. **English/wording.** New comments and docstrings in `src/core/variants.py` and
   `src/core/game_setup.py` are English; the `game_setup` module docstring and
   `deal_promissory_notes` now say the hand is not only the colour's common notes.

Extra QA after the review fixes:
- `uv run pytest -q tests/test_pax_alliance.py tests/test_pax_content_set.py tests/test_variants.py
  tests/test_reaction_pause.py tests/test_chronicle.py` - **67 passed**.
- `uv run pytest -q tests/factions/test_mahact.py tests/factions/test_flows_mahact.py` - **66
  passed**.
- `uv run pytest -q -n auto --dist worksteal tests/factions` - **1759 passed**.
- `uv run ruff check src tests` - clean; `uv run mypy src tests` - clean.
- Full suite: run by orchestrator.

## Correction (2026-12-05)

The rule this ticket implemented (R67 §67.6, 'own text') was wrong: the 10 BSP Alliance texts are the BSP commander abilities, and the Alliance works exactly like the official note (user decision). R67 §67.6 is corrected; T-0091 reverts the dealing. The reaction-pause guard and the Alliance family helper stay.
