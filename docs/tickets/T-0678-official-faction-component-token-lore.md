---
id: T-0678
title: Official faction components (sleeper, Creuss wormholes, Valefar, Naalu 0, ...) show lore in the faction page, and the gaps get written
status: open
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
