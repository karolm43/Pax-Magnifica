---
id: T-0612
title: Faction info carries both asset quotes and the dossier text
status: done
owner: builder
scope: mixed
created: 2026-12-15
---

## Goal

The frontend can show both official faction quotes and the faction dossier ("Shaleri Passage / Population: Unknown /
Government: ... / Tendencies: Expansionist") for every official faction, read straight from the faction data, so the
game intro (T-0613, T-0614) can show them.

## Context

- User request 2026-12-15: in the game intro each faction should show its second quote and the `information` panel.
- Data: `assets/data/factions/base.json:127-131` (Creuss: `quotes` = 2 strings, `information` = one string with
  `\n` lines). Present in `base.json` (17), `pok.json` (7), `keleres.json` (3), `te_factions.json` (5); DS and
  homebrew files have neither field - both must stay optional.
- Quote strings sometimes carry the author after ` - ` and sometimes wrapping `"` (`base.json:128`), sometimes no
  author (`base.json:129`). Do NOT parse here - pass the raw strings; the frontend splits them (T-0613).
- `src/core/models.py:134` `FactionDef` (pydantic, aliases from AsyncTI4 field names).
- `src/api/schemas/setup.py:68` `FactionInfo`; built in `src/api/routers/game.py:238` `_faction_info`, served by
  `GET /factions` (`:265`) and `GET /factions/{id}` (`:275`).
- Frontend type `frontend/src/api/useNewGame.ts:6` `FactionInfo`. About 12 test fixtures build `FactionInfo` literals
  (`grep -r "home_system: null" frontend/src`) - make the new TS fields OPTIONAL so none of them has to change.
- Static data only through the registry (AGENTS.md); no hardcoded quotes.

## Steps

1. `src/core/models.py` - `FactionDef`: `quotes: list[str] = Field(default_factory=list)`,
   `information: str | None = None` (field names match the JSON; English comment).
2. `src/api/schemas/setup.py` - `FactionInfo`: `quotes: list[str] = []`, `information: str | None = None`.
3. `src/api/routers/game.py` - `_faction_info` passes both through.
4. `frontend/src/api/useNewGame.ts` - `quotes?: string[]; information?: string | null;` with a one-line comment
   ("raw asset strings; split in `introDossier.ts`").
5. `tests/test_api.py` - extend `test_get_factions` (`:108`): `ghost` has 2 quotes and `information` starting with
   `"Shaleri Passage\n"`; a DS faction (any id from `assets/data/factions/ds.json`) has `quotes == []` and
   `information is None`.

## Done when

- `GET /factions` returns `quotes` and `information` for official factions and empty/None for the rest.
- `test_get_factions` covers both cases; anti-vacuity: drop the field in `_faction_info` -> the test fails.

## QA

```bash
uv run pytest -q tests/test_api.py tests/test_web_data.py tests/test_components_api.py
uv run ruff check src/core/models.py src/api/schemas/setup.py src/api/routers/game.py tests/test_api.py
uv run mypy src/core/models.py src/api/schemas/setup.py src/api/routers/game.py tests/test_api.py
cd frontend
npx tsc --noEmit -p tsconfig.app.json
```

## Result

- Changed files:
  - `src/core/models.py` — `FactionDef.quotes` (`list[str]`, default empty) and `FactionDef.information`
    (`str | None = None`).
  - `src/api/schemas/setup.py` — `FactionInfo.quotes` / `FactionInfo.information` with defaults.
  - `src/api/routers/game.py` — `_faction_info` passes `quotes` and `information` through.
  - `frontend/src/api/useNewGame.ts` — optional `quotes?: string[]` and `information?: string | null`.
  - `tests/test_api.py` — `test_get_factions` asserts `ghost` has 2 quotes and `information` starting
    with `"Shaleri Passage\n"`; asserts an asset faction lacking both fields returns `[]` / `None`.
- Ticket deviation: `assets/enabled_sources.json` does not enable `ds`, so `StaticDataRegistry` never loads
  `ds.json` and no DS faction is served by `GET /factions` (or `/factions/{id}`). Used `GET /factions/obsidian`
  instead — the `te_factions.json` entry missing both fields (the ticket's own count "te_factions.json (5)"
  out of 6 implies this 6th entry). It still exercises the schema-default empty/None response path.
- QA:
  - `uv run pytest -q tests/test_api.py tests/test_web_data.py tests/test_components_api.py tests/test_pax_content_set.py`
    — 145 passed (4th file added because it imports `src.api.schemas.setup`).
  - `uv run ruff check src/core/models.py src/api/schemas/setup.py src/api/routers/game.py tests/test_api.py`
    — no issues.
  - `uv run mypy src/core/models.py src/api/schemas/setup.py src/api/routers/game.py tests/test_api.py`
    — no issues.
  - frontend: `npx tsc --noEmit -p tsconfig.app.json` — no errors; `npx eslint src/api/useNewGame.ts` —
    no issues.
- Skipped: full pytest suite (instructed not to run; another builder is running it in parallel).
- Open questions: none (deviation above noted for review).
- Backend restart required before manual play to serve the new response fields.

### Anti-vacuity

- Test: `tests/test_api.py::test_get_factions`.
- Reverted the `quotes=list(f.quotes)` / `information=f.information` lines in `_faction_info` (edited out,
  not via git), ran `uv run pytest -q tests/test_api.py::test_get_factions`:
  failed at `tests/test_api.py:128`: `assert 0 == 2` (`len([])` vs 2 quotes on `ghost`).
- Restored the lines and re-ran `uv run pytest -q tests/test_api.py tests/test_web_data.py tests/test_components_api.py tests/test_pax_content_set.py`:
  145 passed.

## Out of scope

- Any rendering (T-0613, T-0614), `factionLore.ts` / `dsFactionLore.ts`, DS quotes.
- Backend restart note: new response fields - the orchestrator tells the user to restart before manual play.
