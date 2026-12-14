---
id: T-0560
title: Chronicle epithet placeholder closes its own appositive comma
status: done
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

## Result

Changed files:
- `frontend/src/domains/chronicle/buildChronicle.ts` — `fill()` only (plus exporting it for tests): for `Ae`/`Be` whose value contains ", ", append "," when the template text after the placeholder matches whitespace + letter/digit/`{`; punctuation, `'s`, quote and end get no comma; values without ", " (bare names) never get one. Capitalisation pass unchanged.
- `frontend/src/domains/chronicle/buildChronicle.test.ts` — new `epithet closing comma (T-0560)` suite: (a) every `{Ae}`/`{Be}` template in `POOLS`/`OPENERS`/`REPEAL`/`STANDINGS_*` filled with the Arborec epithet has "children of the Symphony" followed by `, . ! ? ; :` or end; (b) same templates with bare "Sol" equal the naive substitution (no stray comma); (c) guard against `{Ae}'s`/`{Be}'s`; plus direct `fill()` branch cases (word, digit, `{`, `.`, `:`, `'s`, quote, end, bare name, `Be`).
- `frontend/src/entities/lore/chronicleLore.ts` — header placeholder comment only: notes `{Ae}`/`{Be}` epithets close their own appositive comma. No template or `FACTION_EPITHET` changes.

### Anti-vacuity

- Before the fix (HEAD logic, tests added first, only `fill` exported): test (a) failed for **42** epithet templates — vitest: `42 epithet template(s) without a closing comma: ... expected [ …(42) ] to deeply equal []`, e.g. `POOLS.conquest: {Ae} took {planet}... => The Arborec, children of the Symphony took Jord...`. (Ticket cites 43 from the lore review; measured on current HEAD templates is 42.)
- Re-verified by temporarily disabling the comma hunk in `fill()` (edit-tool revert, no git): `npx vitest --run src/domains/chronicle/buildChronicle.test.ts` → 2 failed / 7 passed, same `42 epithet template(s)...` assertion and the `fill()` branch test failing at `expected 'The Arborec, children of the Symphony…' to be 'The Arborec, children of the Symphony,…'`.
- Restored the hunk: all green (below).

QA (inside `frontend/`):
- `npx vitest --run src/domains/chronicle src/entities/lore` → 5 files, 33 tests passed.
- `npx tsc --noEmit -p tsconfig.app.json` → exit 0, no errors.
- `npx eslint src/domains/chronicle src/entities/lore` → exit 0, no issues.

Skipped: none of the ticket QA. Open questions: none.

### Orchestrator verification

- Reviewer (Muse Ember): VERDICT: APPROVE; 42 word-following templates confirmed by an independent count (the review's 43 was off by one). NITs only: newline after the placeholder untested, provenance-blind `", "` trigger as specified.
- QA rerun: `tsc` clean, eslint clean, vitest chronicle + lore 33/33.
