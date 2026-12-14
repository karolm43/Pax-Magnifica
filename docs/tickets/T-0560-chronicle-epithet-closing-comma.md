---
id: T-0560
title: Chronicle epithet placeholder closes its own appositive comma
status: open
owner: builder
scope: frontend
created: 2026-12-14
---

## Goal

Chronicle sentences that open with a faction epithet read correctly: "The Federation of Sol, builders of the great
shipyards, took Jord" instead of "...builders of the great shipyards took Jord". A faction with no epithet still reads
"Sol took Jord" (no stray comma).

## Context

- Source: `docs/audit/2026-12-14/LORE_REVIEW.md`, `## T-0555 verdict`, recurring problem 1: 43 of 60 `{Ae}`
  templates put a verb right after the epithet. User decision 2026-12-14: fix in logic, not by rewriting templates.
- `frontend/src/entities/lore/chronicleLore.ts:49-...` `FACTION_EPITHET` values are appositives with a comma
  ("the Arborec, children of the Symphony"); line 7-8 documents `{Ae}` / `{Be}`.
- `frontend/src/domains/chronicle/buildChronicle.ts:93-98` `fill()` replaces `{key}` and capitalises sentence
  starts; `:130-133` `ep()` falls back to the bare name (`nm`) when there is no epithet; `:373` the `fall` pool
  passes a label as fallback.
- No template uses `{Ae}'s` / `{Be}'s` today (checked 2026-12-14).
- Tests: `frontend/src/domains/chronicle/buildChronicle.test.ts`.

## Steps

1. `frontend/src/domains/chronicle/buildChronicle.ts` - in `fill()`, for `Ae` / `Be` only: if the substituted value
   contains ", " (an appositive) and the template text right after the placeholder is whitespace followed by a letter,
   digit or `{`, append "," to the value. Followed by punctuation, `'s`, a quote or the end -> no comma. Values without
   ", " never get one. Keep the capitalisation pass.
2. `frontend/src/entities/lore/chronicleLore.ts` - update the placeholder comment (lines 6-8) to say the epithet closes
   its own comma; no template string changes.
3. `frontend/src/domains/chronicle/buildChronicle.test.ts` - (a) every template in `POOLS`, `OPENERS`, `REPEAL`,
   `STANDINGS_*` that contains `{Ae}` / `{Be}`, filled with the Arborec epithet, contains
   "children of the Symphony" followed by `,`, `.`, `!`, `?`, `;`, `:` or the end of the string; (b) the same templates
   filled with a bare name ("Sol") never contain "Sol,"+" " followed by a lowercase verb that the template did not
   have; (c) a guard that no template uses `{Ae}'s` / `{Be}'s`.

## Done when

- Test (a) fails on HEAD for the 43 templates and passes after; (b) and (c) pass.
- Chronicle output for a game with epithet factions reads with the closing comma.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/chronicle src/entities/lore
npx vitest --run src/domains/chronicle src/entities/lore
```

## Out of scope

- Template wording, `FACTION_EPITHET` values, battle lore (T-0561).
