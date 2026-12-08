---
id: T-0249
title: PAX games never show the underlying mod names (Absol, Black Spectrum, Sigma) - only PAX
status: done
owner: builder
scope: mixed
created: 2026-12-08
---

## Goal

In a PAX game no card name, error message, Activity line or badge mentions "Absol", "ABS", "Black Spectrum", "BSP"
or "Sigma": the player sees the card's own name (e.g. "Political Secret") and the PAX mark. PAX leaders keep their
portraits like official leaders when an image exists.

## Context

- User request 2026-12-08: "everywhere PAX".
- Explore report (2026-12-08, orchestrator session). The visible PAX mark is `frontend/src/shared/ui/PaxCardMark.tsx`
  (keyed on the variant entry, source-agnostic - fine, The Forgotten gets it). Leaks:
  - `src/core/agenda_phase.py:1024` error text "Absol's Political Secret: ...";
  - `src/core/hooks/agendas_pax_2.py:1066` Activity detail "plays Absol's Political Secret";
  - `frontend/src/entities/data/promissoryNotes.ts:52` static name "Absol's Political Secret" (the PAX entry replaces
    the official note in place, `assets/data/promissory_notes/absol.json:9`, `src/core/variants.py:470-480` keeps the
    official identity) - the display name in a PAX game must be "Political Secret"; check how the name reaches the
    UI and fix at the source (registry/variant payload), not by string replace;
  - badge map `assets/config/pax.json:21-24` (`ABS`/`BSP`, no `sigma`) → every PAX source maps to "PAX" (incl.
    `sigma`); update `tests/test_variants.py:57`, `tests/test_pax_content_set.py:241,255`;
  - `frontend/src/entities/lookup/showLeader.ts:1-3` shows portraits only for `base`/`pok`/`thunders_edge` - PAX
    leaders (absol/black_spectrum) lose their portrait; show it when the image exists (images are outside the repo;
    missing images are expected and must fall back as today).
- Grep the backend for other player-facing strings with "Absol"/"BSP"/"Black Spectrum"/"Sigma" (`src/core/**`,
  `src/api/**`, error messages, Activity details, offer labels) and the frontend for literal mod names in rendered
  text. Comments, docstrings, ids and data `source` fields stay.

## Steps

1. Backend strings + badge map + display names via the registry.
2. Frontend: Political Secret name in a PAX game; leader portraits for PAX sources.
3. Tests: a guard test that scans player-facing backend strings (errors raised, activity details, offer labels) for
   the mod names (`+tests/test_pax_no_mod_names.py`); badge payload all "PAX"; vitest for the note name and
   `showLeader`.

## Done when

- No mod name in any player-facing text of a PAX game; the guard test pins it.

## QA

```bash
uv run pytest -q tests/test_variants.py tests/test_pax_content_set.py tests/test_pax_no_mod_names.py tests/test_activity.py tests/test_agenda_phase.py tests/test_tickets.py
uv run ruff check src/core src/api
uv run mypy src/core src/api
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/entities src/shared/ui
npx vitest --run src/entities src/shared/ui
```

If a named test file does not exist, use the one covering that module and say so in `## Result`.

## Out of scope

- Faction-setup grouping of non-base sources (`frontend/src/domains/setup/factionVariants.ts:166-182`; PAX adds no
  factions), data ids, comments.

## Result

### Changed files

- `assets/data/promissory_notes/absol.json` — the in-place errata now carries the card's own name
  (`"Political Secret"`); the Absol text is untouched, so the registry/variant payload renders it.
- `frontend/src/entities/data/promissoryNotes.ts` — same name in the generated frontend copy (kept in
  sync with the asset by hand, `scripts/sync_card_texts.py --check` reports OK).
- `assets/config/pax.json` — `badges` maps every PAX source to `"PAX"` (`absol`, `black_spectrum`,
  `sigma`); no more `ABS`/`BSP`, and the missing `sigma` key is added.
- `src/core/agenda_phase.py` — the vote error says `"Political Secret: exhaust at most …"`.
- `src/core/hooks/agendas_pax_2.py` — the Activity detail says `"plays Political Secret"`.
- `frontend/src/entities/lookup/showLeader.ts` — portraits also for `absol` and `black_spectrum`;
  the image path and the missing-image fallback are unchanged.
- `+tests/test_pax_no_mod_names.py` — AST guard over every non-docstring string in `src/core` and
  `src/api`, guard over the PAX variant payload's name fields, badge payload, and the note's
  official display name.
- `+frontend/src/entities/lookup/showLeader.test.ts` — vitest for the portrait sources.
- `tests/test_variants.py:57`, `tests/test_pax_content_set.py:127,241,259`,
  `frontend/src/entities/lookup/promissoryNotes.test.ts`, `tests/test_agenda_deck_variants.py:138` —
  expectations updated (badges, note name; the deck-variant test still pins the changed effect text).

Not named by the ticket but an immediate neighbour of the change: `tests/test_agenda_deck_variants.py`
asserted the merged note name and its old "name differs from official" premise; it now pins the
official name plus the errata text.

### QA

```bash
uv run pytest -q tests/test_variants.py tests/test_pax_content_set.py tests/test_pax_no_mod_names.py \
  tests/test_activity.py tests/test_agenda_phase.py tests/test_tickets.py      # 178 passed
uv run pytest -q tests/test_agenda_deck_variants.py tests/test_pax_agendas_2.py \
  tests/factions/test_flows_pax_notes.py tests/engine/test_legal_pax_political_secret.py \
  tests/test_card_text_sync.py tests/test_card_texts_sync.py tests/test_pax_literal_guard.py \
  tests/test_pax_coverage.py                                                  # 86 passed (extra neighbours)
uv run ruff check src/core src/api                                             # All checks passed
uv run mypy src/core src/api                                                   # Success: 365 source files
cd frontend
npx tsc --noEmit -p tsconfig.app.json                                          # OK
npx eslint src/entities src/shared/ui                                          # OK
npx vitest --run src/entities src/shared/ui                                    # 39 files, 309 tests passed
```

Skipped: the full backend suite and `tests/engine/` (untouched except the one note test above);
`npm run build` (no imports/assets changed).

### Anti-vacuity

- `test_no_mod_name_in_a_player_facing_backend_string`: with both strings reverted the guard fails at
  `assert leaks == []`, listing `src\core\agenda_phase.py:1024: "Absol's Political Secret: exhaust at most "`
  and `src\core\hooks\agendas_pax_2.py:1066: "plays Absol's Political Secret"` (1 failed, 2 passed).
  Restored → 4 passed.
- `test_every_pax_source_carries_the_pax_badge`: old `badges` map fails at
  `assert set(manifest.badges) == set(manifest.sources())` — extra item `'sigma'` (1 failed, 2 passed).
  Restored → 4 passed.
- `test_no_mod_name_in_a_pax_component_name` + `test_pax_political_secret_keeps_the_official_name`:
  old asset name fails at `assert leaks == []` (`promissory_notes:<color>_ps.name: "Absol's Political
  Secret"`) and at `assert note.name == "Political Secret"` (`"Absol's Political Secret" == 'Political
  Secret'`) (2 failed, 2 passed). Restored → 4 passed.
- `showLeader.test.ts > showLeader > keeps portraits for PAX leaders`: old whitelist fails at
  `expect(showLeader("absol")).toBe(true)` — received `false`. Restored → 5 passed.
- `promissoryNotes.test.ts` with the generated name reverted fails at
  `expect(data?.noteData.name).toBe("Political Secret")` — received `"Absol's Political Secret"`.
  Restored → 5 passed.

### Open questions / notes

- `badges` has no consumer in the frontend today (`variantData().badges` is never read); the fix is
  payload-level, as the ticket asked.
- In the current payload PAX leader errata keep the official `source` (`pok`/`base`), so those portraits
  already rendered; `showLeader` now also covers own-id PAX leaders and is pinned by the vitest.
- Generated reports `docs/PAX_COVERAGE.md` and `docs/PAX_LORE_AUDIT.md` still show the old name in their
  name column — not regenerated (docs, and both files are dirty from parallel tickets); a regeneration
  pass is the orchestrator's call.
- The AST scan covered the whole of `src/core` and `src/api`, so the parallel files
  (`agendas_pax.py`, `agendas_pax_4.py`, `agendas_directives.py`, `agendas_common.py`) contain no
  player-facing mod-name string; nothing to route.
- `src/core/agenda_phase.py`, `tests/test_variants.py` and `tests/test_pax_content_set.py` also carry
  hunks from parallel tickets; only the lines listed above are mine.

