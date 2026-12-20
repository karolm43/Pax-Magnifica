---
id: T-0826
title: Hardcoded component-id tables are pinned to the catalog and cannot grow unlisted
status: open
owner: builder
scope: backend
created: 2026-12-20
---

## Goal

When a card exists in several copies (four Sabotages, four Direct Hits, ...), every copy behaves the same. If the
card data ever gains a copy the code does not know about, a test fails instead of that copy silently doing nothing in
the game.

## Context

- Spec: `docs/plans/architecture-deepening.md` § "Phase 09" (decision: tables stay literal because they feed
  import-time registration; a guard pins them to the catalog plus an AST ratchet).
- Tables found (explore 2026-12-20): `src/core/card_hold.py:35` `SABOTAGE_IDS`; `src/core/reaction_cards.py:177`
  `_NOT_REWINDABLE`; `src/core/hooks/reactions_invasion.py:85` `_MJETS`; `src/core/hooks/reactions_combat.py:96`
  `_MORALE_BOOST`, `:98` `_SKILLED_RETREAT`, `:99` `_SHIELDS_HOLDING`, `:101` `DIRECT_HIT`;
  `src/core/hooks/reactions_tactical.py:76` `_FLANK_SPEED`, `:140` `_WAR_MACHINE`;
  `src/core/hooks/reactions_agenda.py:764` `_DIPLOMATIC_PRESSURE`, `:889-893` veto ids;
  `src/core/hooks/action_card_inputs_board.py:38-39` `_PIRATE_CONTRACTS`, `_STRATEGIZE_CARDS` (copies at
  `src/core/hooks/action_cards_board.py:62-63`); `src/core/hooks/agendas_pax_4.py:101` `_EMERGENCIES`;
  `src/core/hooks/frontier_cards.py:42` `ENIGMATIC_DEVICE_IDS`.
- Catalog: `registry.catalog.all(category)` (`src/core/components.py:452-454`) returns id -> component with `name`;
  no name search API - filter by `name` in the test. Content sets: official and PAX (`StaticDataRegistry(content_set=...)`).
- Existing related audit: `src/audit/compliance_sweep.py:576-587` `_core_literals`, `INLINE` class `:1133-1134`
  (official 1, PAX 5 today) - leave it as is.
- Ratchet pattern to copy: `tests/rulings_debt.json` ("may only shrink").

## Steps

1. `+tests/test_component_id_tables.py` - a table `TABLES = {"src.core.card_hold.SABOTAGE_IDS": ("action_card",
   "Sabotage"), ...}` covering every table above (import each constant). For each content set: the catalog ids of
   that category whose `name` matches must be a subset of the table (missing copy = failure naming the id); table
   ids absent from every content set's catalog fail too (dangling id). Where a table intentionally holds a subset
   (e.g. only some veto copies), document it in the entry with an explicit expected set and a one-line reason.
2. Same file - AST ratchet: scan `src/core/**/*.py` for module-level tuple/list/set/frozenset literals with >= 2
   string elements that are all catalog ids (any category); any such constant not in `TABLES` fails with its
   `module.NAME`.
3. If a real missing copy is found, do **not** fix it here: report it in `## Result` and leave the test marked
   `xfail(strict=True, reason="fix ticket pending")` for that one entry; the director opens the fix ticket.

## Done when

- The guard lists every table above and passes (or has strict xfails for real gaps, each reported).
- Adding a fake fifth `sabo5` "Sabotage" entry to a copied catalog in the test's own anti-vacuity case fails the
  subset check; adding a new id tuple to a scratch module fails the ratchet.

## QA

```bash
uv run pytest -q tests/test_component_id_tables.py
uv run ruff check tests/test_component_id_tables.py
uv run mypy tests/test_component_id_tables.py
```

## Out of scope

- Converting tables to runtime catalog queries or lazy registration.
- Any change under `src/`.
