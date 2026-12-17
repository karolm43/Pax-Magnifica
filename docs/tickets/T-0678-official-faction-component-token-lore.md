---
id: T-0678
title: Official faction components (sleeper, Creuss wormholes, Valefar, Naalu 0, ...) show lore in the faction page, and the gaps get written
status: done
owner: builder
scope: frontend
created: 2026-12-17
---

## Goal

In the faction page (Codex and lobby preview), every "Faction components" chip - the Titans sleeper token, the
Creuss wormhole tokens, the Nekro Valefar tokens, the Naalu "0" token, the Empyrean Void Tether, the Cabal
Dimensional Tear, the Crimson breach/sever, the Bastion galvanize token, the plots, the Deepwrought ocean planets,
Geoform/Terraform - opens with a lore line like every other component. Where an official component has no lore
anywhere, a new text is written in the voice of the existing ones. The one official planet without lore
(`loststation`) gets one too.

## Context

- User request 2026-12-17: "check whether official has lore for everything - not the faction cards, e.g. the
  sleeper token". Audit result (explore, 2026-12-17): all official cards, leaders, techs, breakthroughs,
  abilities, units, notes, objectives, relics, explorations and plots have lore; the gaps are (a) faction
  component chips never show lore and (b) planet `loststation` is empty.
- Chips: `frontend/src/domains/setup/factionComponents.ts:27-45` (`FactionComponent`, no lore field), table
  `:174-281` (Ghost `creussalpha/beta/gamma:175-197`, Naalu `naalu0:198-207`, Nekro `valefarx/y/z:208-231`,
  Empyrean `voidtether:232-241`, Titans sleeper `:47-54,242`, Cabal `dimensionaltear:243-252`, Crimson
  `breach`/`sever:253-269`, Bastion `galvanize:270-278`, Firmament/Obsidian plots `:57-108,279-280`, Deepwrought
  oceans `:297-302`); popover `frontend/src/domains/setup/FactionSummary.tsx:275-306` (title + role only).
- Existing lore to reuse first: `frontend/src/entities/lore/cardLore.ts` `feature` map `:555-585` (`sleeper:579`,
  `wormhole_alpha:556`, `wormhole_beta:559`, `wormhole_gamma:570`, `void_tether:583`, `mirage:575`,
  `breachactive:560`, `severed:578`, ...), `attachment` map `:530-552` (`titanshero` Geoform `:538`, `titanspn`
  Terraform `:549`), `plot` map `:950`, `planet` map `:1222`. Lookup: `frontend/src/entities/lore/lookupLore.ts:45`
  (`lookupCardLore`), `LORE_ALIASES` `cardLore.ts:1434-1516`, renderer `frontend/src/shared/ui/DetailsCard/CardLore.tsx`.
- Text writing (user decision 2026-12-17): the orchestrator runs this builder on **Muse Ember 1.1**
  (`opencode-go/muse-ember-1.1#high`) and the worker loads the `humanizer` skill before writing. Style: match the
  neighbouring official entries in `cardLore.ts` (length 1-3 sentences, in-world voice, no rules, no numbers, no
  game terms like "token" or "ability"); facts only from the faction's own lore (`frontend/src/entities/lore/factionLore.ts`,
  `assets/data/factions/*.json` `lore`) - never invent canon names.

## Steps

1. `frontend/src/domains/setup/factionComponents.ts` - each entry gets a lore key (`{ kind, id }` into
   `cardLore`), reusing an existing entry or alias wherever one exists.
2. `frontend/src/entities/lore/cardLore.ts` - new entries only where nothing exists (expected: `naalu0`, Valefar
   tokens, `dimensionaltear`, `galvanize`, Deepwrought ocean, possibly breach/sever if they differ from the map
   features) plus `planet.loststation`. List every new and reused key in `## Result`.
3. `frontend/src/domains/setup/FactionSummary.tsx` - the component popover renders the lore with `CardLore` (same
   look as other component cards; no new styling).
4. Tests: `frontend/src/domains/setup/FactionSummary.test.tsx` (sleeper chip shows the sleeper lore), and a guard in
   `frontend/src/entities/lore/lookupLore.test.ts`: every `factionComponents` entry resolves to non-empty lore, and
   every official planet in `planets.ts` has non-empty planet lore.

## Done when

- Every official faction component chip shows a lore line; `loststation` has lore.
- Guard test fails if a new faction component is added without lore; anti-vacuity: blank one entry, the guard fails.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/setup src/entities/lore
npx vitest --run src/domains/setup src/entities/lore
```

## Out of scope

- Rewriting existing lore; DS components (T-0679..T-0682); card texts or rules; layout changes.

## Result

Done. Every official faction-component chip popover now renders its lore via `CardLore`
(`component.lore` = `{ kind, id }`, required on `FactionComponent` so TS forces a key on
every new entry). `FactionSummary`'s component popover adds `<CardLore>` after the Role
section; no new styling. DS entries (from T-0677) carry `source: "ds"` and a lore key
pointing at their DS id, so `CardLore` resolves them through `dsCardLore.ts` once T-0682
writes those texts (renders nothing today, as intended).

### Lore keys - reused (existing entries, nothing rewritten)

| Component | Key |
|---|---|
| Titans sleeper | `feature/sleeper` |
| Ghost Alpha/Beta/Gamma wormholes | `feature/wormhole_alpha`, `feature/wormhole_beta`, `feature/wormhole_gamma` |
| Empyrean Void Tether | `feature/void_tether` |
| Crimson Breach / Sever | `feature/breachactive`, `feature/severed` |
| Firmament/Obsidian plots (official and Black Spectrum sets) | `plot/enervate`, `plot/siphon`, `plot/seethe`, `plot/assail`, `plot/extract` |
| Nekro Valefar X / Y / Z | `technology/vax`, `technology/vay`, `breakthrough/nekrobt` |
| Bastion Galvanize | `ability/galvanize` |
| Deepwrought oceans (component planets) | `planet/ocean1`..`planet/ocean5` - already shown via `PlanetList`/`PlanetDetailsCard`; no new entry needed |

Geoform/Terraform (`attachment/titanshero`, `attachment/titanspn`) already had lore and are
not faction-component chips; unchanged.

### Lore keys - new (written with the `humanizer` skill loaded; facts from `factionLore.ts`)

| Key | Text |
|---|---|
| `feature/naalu0` | "In the crystal cities of Druaa, council business is settled by telepathic regard long before envoys speak a word aloud. Visitors leave unsure whether answers were given or simply found waiting in their own thoughts." |
| `feature/dimensionaltear` | "Flesh knits thick around the rift's anchor, where a Vuil'raith gateway holds open against the dock's shadow. Hulls fold through the seam and emerge without ever crossing open space." |
| `planet/loststation` | "A scarred station turns slowly above its berths, running lights blinking over hulls left dark at the docks. Salvage crews hail the silent channels and keep their distance, unsure whether anyone still answers." |

Placement in `cardLore.ts` follows the generator's label sort (`dimensionaltear` after
Demilitarized Zone, `naalu0` after Mirage, `loststation` after Lost Fleet), so a template
regeneration keeps the file stable. `gen_lore_template.py --check` runs clean; it warns
(`feature:naalu0`, `feature:dimensionaltear` "has text, engine does not use this card") -
the same note it prints for other kept texts, and written texts are never overwritten.
Not touched: `dsCardLore.ts`, `lookupLore.ts`, generator-templated alias sections.

### Lore keys - DS entries (point at DS ids; texts are T-0682's)

`feature/glory`, `feature/wound`, `feature/gledge_core`, `feature/sigil` (map tokens);
`attachment/gledgebase`, `attachment/encryptionkey`, `attachment/lizhotrap`..`attachment/lizhotrap6`,
`attachment/veldyrtaxhaven`, `attachment/veldyrbroadcasthub`, `attachment/veldyrreservebank`,
`attachment/veldyrorbitalshipyard`, `attachment/automatons`, `attachment/garden_worlds`,
`attachment/olradin_mech_res`, `attachment/olradin_mech_inf` (planet attachments).

### Changed files

- `frontend/src/domains/setup/factionComponents.ts` - `lore` (required) + `source` on
  `FactionComponent`, keys on every entry (official, plots/BSP, DS), `factionComponentFactionIds()`.
- `frontend/src/domains/setup/FactionSummary.tsx` - `CardLore` in the component popover.
- `frontend/src/domains/setup/FactionSummary.test.tsx` - sleeper chip shows the sleeper lore.
- `frontend/src/entities/lore/cardLore.ts` - three new entries above.
- `frontend/src/entities/lore/lookupLore.test.ts` - guards: every official faction component
  (both plot sets, skipping `source: "ds"`) resolves to non-empty lore; every official planet
  in `planets.ts` (`OFFICIAL_SOURCES`) has non-empty planet lore.

### Anti-vacuity

Blanked `feature/sleeper` to `""` (edit tool), ran
`npx vitest --run src/entities/lore/lookupLore.test.ts src/domains/setup/FactionSummary.test.tsx`:
2 failed - `AssertionError: titans:sleeper: expected null not to be null` (guard) and the
sleeper-popover test. Restored the text; both files green again (19 passed).

### QA

- `cd frontend; npx tsc --noEmit -p tsconfig.app.json` - clean.
- `npx eslint src/domains/setup src/entities/lore` - clean.
- `npx vitest --run src/domains/setup src/entities/lore` - 33 files, 328 tests passed.
- `uv run pytest -q tests/test_gen_lore_template.py tests/test_card_source_guard.py` -
  11 passed, 1 failed: `test_generated_files_are_in_sync` (audit count 248/275 vs 245/272
  from another session's uncommitted `docs/PAX_COVERAGE.md`). This failure pre-exists this
  change (verified before the first edit) and this change adds no new failure there.

No skipped checks. No open questions.


Orchestrator: reviewer APPROVE, QA green (vitest setup+lore+public 385, tsc/eslint clean; test_gen_lore_template red only from the parallel session's docs/PAX_COVERAGE.md). NIT: component guard has no cardinality assert.
