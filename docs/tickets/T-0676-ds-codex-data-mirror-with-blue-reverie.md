---
id: T-0676
title: Generated read-only Discordant Stars Codex mirror (34 factions, all components, Blue Reverie DS reworks applied)
status: done
owner: builder
scope: mixed
created: 2026-12-17
---

## Goal

The frontend gets one generated, read-only data file with everything the Faction Codex needs to show the 34
Discordant Stars (DS) factions: the faction records and every component they reference (abilities, faction techs,
units, leaders, promissory notes, breakthroughs, home planets, DS tokens and attachments). Wherever the Blue Reverie
rework changed a DS component, the mirror carries the reworked version. DS stays **not playable**: nothing in the
game, the lobby or the engine can see these entries.

## Context

- User decisions 2026-12-17: DS factions appear in the Faction Codex with ALL their components (display only, no
  rules coding), only when PAX is on (T-0677). The Blue Reverie rework applies **only to DS components**; official
  components that Blue Reverie also replaces (`yinhero`, `yssarilagent`, the official technologies `dxa`, `gd`,
  `gls`, `sar`, `bio`, `pm`, `scc`, `executiveorder`, `is`, `l4`, `lgf`, the `<color>_sftt` note) are NOT touched.
  Freeze exception: the user put this block first in the queue.
- Why a separate mirror: `ds` is not an enabled source (`assets/enabled_sources.json:1-9`) and must stay that way -
  `tests/test_config.py:29-39` (enabled sources must be official) and `tests/test_pax_ds_tiles.py:84-86` assert it.
  `StaticDataRegistry._collect` drops disabled sources (`src/core/registry.py:236-256`), so `/bot/factions` never
  returns DS (`src/api/routers/game.py:270-277`). Do not change any of that.
- Existing generator to model on: `scripts/gen_frontend_mirrors.py` (`MIRRORS` `:68`, `_selected_entries` `:277-288`,
  `_local_image_url` `:302`, `render` `:337`, `main` `:373`); its sync guard `tests/test_frontend_mirrors_sync.py:58-76`.
  The existing 15 mirrors must stay byte-identical (official only).
- DS data (all `"source": "ds"`): `assets/data/factions/ds.json` (34; fields `alias`, `factionName`, `homeSystem`,
  `homePlanets`, `startingFleet`, `startingTech`, `startingTechAmount`, `startingTechOptions`, `commodities`,
  `abilities`, `factionTech`, `leaders`, `units`, `promissoryNotes`, ...), `abilities/ds.json` (103),
  `technologies/ds.json` (68), `units/ds.json` (112; generic units come from the official base units),
  `leaders/ds.json` (103), `promissory_notes/ds.json` (38), `breakthroughs/ds_breakthroughs.json` (34, `faction`
  field), `tokens/ds.json` (9 `ds` entries; skip the 2 `beans` entries), `attachments/ds.json` (17), home planets
  = the 57 `"source": "ds"` files in `assets/planets/`.
- Blue Reverie DS reworks (`homebrewReplacesID` targets that are DS ids): `abilities/blue_reverie.json:229-261`
  (`radiance_br` -> `radiance`, `desperados_br` -> `desperados`, `plausible_deniability_br` ->
  `plausible_deniability`, `stealth_insertion_br` -> `stealth_insertion`), `units/blue_reverie.json:597-608`
  (Daedalon -> `tnelis_mech`), `leaders/blue_reverie.json:315-332` (`edynagent`, `gheminacommander`). Rule: apply
  a Blue Reverie entry only when its `homebrewReplacesID` is an id present in the DS files; the faction keeps
  pointing at the original id, the mirror stores the reworked data under it (or maps id -> reworked entry - your
  choice, but the Codex must show the reworked text).
- Edyn starting tech is NOT in any asset: `ds.json` Edyn has `startingTechAmount: 3` + 8 `startingTechOptions`;
  Blue Reverie says "Choose any 2 technologies that have different colors and no prerequisites." (source: the
  user's Blue Reverie paste, 2026-12-17). Store it as data, not code: `+assets/config/ds_codex.json` with a `_doc`
  naming the source, holding per-faction overrides (`edyn`: `startingTechText` = that sentence verbatim,
  `startingTechAmount: 2`, `startingTechOptions` = all technologies with no prerequisites (the generator may
  resolve the list or leave it empty and rely on the text - the Codex shows the text).
- Guards: `tests/test_no_hardcoded_data_guard.py`, `tests/test_card_source_guard.py` (`src/audit/card_sources.py`
  scans frontend files for disabled-only action-card names; the mirror has no action cards - if it still flags,
  add a reasoned allowlist entry), `tests/test_frontend_mirrors_sync.py`.

## Steps

1. `+assets/config/ds_codex.json` - Edyn override as above, `_doc` with source and the rule "display only; DS is
   not an enabled source".
2. `+scripts/gen_ds_codex.py` (reuse helpers from `scripts/gen_frontend_mirrors.py`; do not change its outputs)
   writing `+frontend/src/entities/data/dsCodex.ts`: typed records keyed by id for `factions`, `abilities`,
   `technologies`, `units`, `leaders`, `promissoryNotes`, `breakthroughs`, `planets`, `tokens`, `attachments`,
   only entries reachable from the 34 DS factions plus the DS tokens/attachments; Blue Reverie DS reworks applied;
   Edyn override applied; image URLs local like the other mirrors. Use the existing frontend types
   (`FactionInfo`-compatible faction shape, the same shapes as `abilities.ts`, `tech.ts`, `units.ts`, ...) so
   `FactionSummary` can render them unchanged. Header comment: generated, command to regenerate, display only.
3. `+tests/test_ds_codex_mirror.py` - mirror equals generator output; 34 factions; every id referenced by a
   faction resolves in the mirror (abilities, techs, units except generic base units, leaders, notes,
   breakthrough, home planets); `radiance`, `desperados`, `plausible_deniability`, `stealth_insertion`,
   `tnelis_mech`, `edynagent`, `gheminacommander` carry the Blue Reverie text; no official id (`yinhero`,
   `yssarilagent`, `gd`, ...) appears; Edyn starting tech text present; `ds` still absent from
   `assets/enabled_sources.json`.
4. Run the existing mirror generator and confirm no diff in the 15 official mirrors.

## Done when

- `frontend/src/entities/data/dsCodex.ts` exists, generated, with all 34 DS factions and their components;
  reworked DS components show the Blue Reverie text; Edyn shows the Blue Reverie starting-tech text.
- No official mirror, registry, enabled source or API response changed.
- `tests/test_ds_codex_mirror.py` green; anti-vacuity: drop the Blue Reverie step and the rework assertions fail.

## QA

```bash
uv run python scripts/gen_ds_codex.py
uv run python scripts/gen_frontend_mirrors.py
git diff --stat frontend/src/entities/data
uv run pytest -q tests/test_ds_codex_mirror.py tests/test_frontend_mirrors_sync.py tests/test_config.py tests/test_pax_ds_tiles.py tests/test_no_hardcoded_data_guard.py tests/test_card_source_guard.py
uv run ruff check scripts/gen_ds_codex.py tests/test_ds_codex_mirror.py
uv run mypy scripts/gen_ds_codex.py tests/test_ds_codex_mirror.py
cd frontend && npx tsc --noEmit -p tsconfig.app.json
```

## Out of scope

- Any UI change (T-0677), any lore (T-0678..T-0682).
- Enabling `ds` or `blue_reverie` as a source, touching `assets/config/pax.json`, the registry, `/bot/factions`.
- Blue Reverie reworks of official components (Yin hero, Yssaril agent, official techs, action cards) and the
  Blue Reverie factions (`uydai`, `pharadn`, ...).
- DS action cards (`uncharted_space`) and DS relics.

## Result

status: done.

Changed files:

- `assets/config/ds_codex.json` (new) — `_doc` + `overrides.edyn` (`startingTechText` verbatim, `startingTechAmount: 2`,
  `startingTechOptions: []`; the Codex shows the text). **Note for commit:** `.gitignore` ignores `assets/config/*`
  and only whitelists `engine_config.json`, `effects_status.json`, `pax.json`, so this file needs `git add -f` or a
  `!assets/config/ds_codex.json` line (`.gitignore` is outside my scope).
- `scripts/gen_ds_codex.py` (new) — generator reusing `scripts/gen_frontend_mirrors.py` helpers (`type_fields`,
  `_clean_asset_value`, `_local_image_url`); emits `factions` (34, `FactionInfo`-compatible + optional
  `startingTechText`), `abilities` (91 referenced), `technologies` (68 DS faction techs), `units` (112),
  `leaders` (103), `promissoryNotes` (37 referenced), `breakthroughs` (34), `planets` (60), `tokens` (9 ds,
  beans skipped), `attachments` (17). Reachable filtering drops the 12 unreferenced/outdated DS abilities and the
  unreferenced `dspnblex` note (faction `blex` is not one of the 34). Blue Reverie replacement is applied only
  when `homebrewReplacesID` exists in the DS entries, keeping the original id and dropping `homebrewReplacesID`.
- `frontend/src/entities/data/dsCodex.ts` (new, generated) — typed records keyed by id; header says generated,
  regenerate command, display only.
- `tests/test_ds_codex_mirror.py` (new) — mirror == generator; 34 factions; all referenced abilities/faction techs/
  units (except 8 generic base units)/leaders/notes/breakthroughs/home planets resolve; 7 Blue Reverie reworks
  match the source entries; no Blue Reverie official target or `*_br` key; Edyn text/amount/options; `ds` still
  absent from enabled sources; no external URLs.
- `src/audit/card_sources.py` — one reasoned `ALLOWED` entry for `("frontend/src/entities/data/dsCodex.ts",
  "contagion")`: DS ability id in the data mirror, not an action-card reference (guard flagged lines 490/1256).
- `docs/tickets/T-0676-ds-codex-data-mirror-with-blue-reverie.md` — status + Result.

Data decisions / notes:

- Three DS home planets (`auldane`, `solitude`, `vadarian` for `celdauri`, `lanefir`, `vaden`) live in
  `assets/planets/*.json` with `"source": "eronous"`, not `"ds"`. They are included (only when referenced as a
  faction home) so every faction home planet resolves; the other 57 `"ds"` planets are included as the ticket
  specifies (60 planets total). `bannerhall1..3`/`grove` are among the 57 `ds` files.
- DS factions reference 16 official starting techs (`aida`, `det`, `gd`, ...). They are not duplicated into the DS
  mirror (only the 68 `source: "ds"` techs are), keeping the "no official id appears" contract; the official
  `tech.ts` mirror resolves those ids for T-0677.

QA (all run in this session):

- `uv run python scripts/gen_ds_codex.py` — wrote `frontend/src/entities/data/dsCodex.ts`.
- `uv run python scripts/gen_frontend_mirrors.py` — wrote the 15 official mirrors; `git diff --stat
  frontend/src/entities/data` shows no tracked diff (only `dsCodex.ts` untracked/new).
- `uv run pytest -q tests/test_ds_codex_mirror.py tests/test_frontend_mirrors_sync.py tests/test_config.py
  tests/test_pax_ds_tiles.py tests/test_no_hardcoded_data_guard.py tests/test_card_source_guard.py` — 61 passed.
- `uv run ruff check scripts/gen_ds_codex.py tests/test_ds_codex_mirror.py` — no issues.
- `uv run mypy scripts/gen_ds_codex.py tests/test_ds_codex_mirror.py` — no issues.
- `cd frontend && npx tsc --noEmit -p tsconfig.app.json` — no errors.
- Skipped: none.

### Anti-vacuity

- Temporarily disabled `_apply_blue_reverie` in `scripts/gen_ds_codex.py` (returned raw DS entries), ran
  `pytest -q tests/test_ds_codex_mirror.py -k "blue_reverie_reworked or blue_reverie_component"`:
  `test_blue_reverie_reworked_ds_components_carry_the_reworked_text` failed at
  `tests/test_ds_codex_mirror.py:164` (`AssertionError: abilities:radiance source` / `'ds' == 'blue_reverie'`),
  and `test_no_official_blue_reverie_component_leaks_into_the_mirror` failed at `tests/test_ds_codex_mirror.py:187`
  (`assert set() == {...}`). Restored the call, regenerated, `pytest -q tests/test_ds_codex_mirror.py` — 8 passed.

Open questions: none.


Orchestrator: reviewer APPROVE, QA green (61 passed, ruff/mypy/tsc clean, official mirrors byte-identical). NIT left: units not filtered to referenced ones (112 vs 87), display-only.

### Follow-up (user 2026-12-17): The prefix

- `assets/config/ds_codex.json`: added `"factionNamePrefix": "The "` with a `_doc` line recording the
  2026-12-17 user decision (DS faction names get the "The" prefix like official factions); no names listed.
- `scripts/gen_ds_codex.py`: `_build_factions` prefixes every faction `name` from that config key, skipping a
  name that already starts with the prefix; ids and component texts are unchanged.
- `frontend/src/entities/data/dsCodex.ts`: regenerated (34 faction names now start with `"The "`, e.g.
  `"The Augers of Ilyxum"`, `"The Bentor Conglomerate"`; no `"The The "`).
- `tests/test_ds_codex_mirror.py`: added `test_faction_names_have_the_config_prefix` (prefix read from config,
  every name equals prefix + raw name, starts with `"The "`, no doubled prefix); updated the faction-name check.
- Ticket status stays `done`.

QA:

- `uv run python scripts/gen_ds_codex.py` — wrote `frontend/src/entities/data/dsCodex.ts`
  (`git diff --stat frontend/src/entities/data`: 34 faction `name` lines changed, 34+/34-).
- `uv run pytest -q tests/test_ds_codex_mirror.py tests/test_frontend_mirrors_sync.py
  tests/test_card_source_guard.py` — 45 passed.
- `uv run ruff check scripts/gen_ds_codex.py tests/test_ds_codex_mirror.py` — no issues.
- `uv run mypy scripts/gen_ds_codex.py tests/test_ds_codex_mirror.py` — no issues.
- `cd frontend && npx tsc --noEmit -p tsconfig.app.json` — no errors.

Anti-vacuity: temporarily removed `factionNamePrefix` from `assets/config/ds_codex.json`; ran
`pytest -q tests/test_ds_codex_mirror.py -k faction_names` ->
`test_faction_names_have_the_config_prefix` failed at `tests/test_ds_codex_mirror.py:140` with
`KeyError: 'factionNamePrefix'`. Restored the key; `pytest -q tests/test_ds_codex_mirror.py` — 9 passed.
