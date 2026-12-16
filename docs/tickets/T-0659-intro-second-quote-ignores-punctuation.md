---
id: T-0659
title: Game intro shows the faction's second quote, not the lore quote again (Mahact "KNEEL." vs "KNEEL")
status: done
owner: builder
scope: frontend
created: 2026-12-16
---

## Goal

In the game intro spotlight every faction shows its SECOND quote. Today the Mahact band shows "KNEEL." -
the same quote the roster card already shows - instead of "To most other races, the Mahact are a dark fairy
tale turned to life. ...". After this ticket the lore quote is recognised in the asset quotes even when the
two differ only by punctuation, so the next quote is shown.

## Context

- User report 2026-12-16 (in chat): "why do I see the Mahact main quote in the intro panel and not the second one?"
  Bug in built behaviour - allowed under the QUEUE freeze rule.
- `frontend/src/domains/setup/introDossier.ts:52-58` `quoteKey` strips quotation marks, dashes and whitespace,
  lowercases and takes 40 chars - but keeps other punctuation. `secondQuote` (`:78-91`) skips the asset quote whose
  key equals the lore key and returns the next one.
- Mahact: lore quote `"KNEEL"` (`frontend/src/entities/lore/factionLore.ts:296`) -> key `kneel`; asset quotes
  `assets/data/factions/pok.json:143` `["\"KNEEL.\" - Airo Shir Aur", "To most other races, ..."]` -> first key
  `kneel.` - no match, so the lore quote itself is returned as the "second" quote.
- Caller: `frontend/src/domains/setup/GameIntro.tsx:561-562` (`secondQuote(loreQuote(faction.id)?.text, faction.quotes)`).
- Tests: `frontend/src/domains/setup/introDossier.test.ts`, `GameIntro.test.tsx`.

## Steps

1. `frontend/src/domains/setup/introDossier.ts` - `quoteKey` ignores all punctuation (keep letters and digits, any
   script: e.g. `/[^\p{L}\p{N}]/gu`), then lowercases and compares the first 40 characters.
2. `frontend/src/domains/setup/introDossier.test.ts` - a case with the Mahact shape (lore `KNEEL`, assets
   `"KNEEL." - Airo Shir Aur` + a second quote) returns the second quote; existing cases stay green.
3. Audit every faction once: a throwaway check (test or script, not committed unless it is a test) that for each
   faction with a lore quote and asset quotes, `secondQuote` never returns a quote whose key equals the lore key;
   list any other faction that was affected in `## Result`.

## Done when

- Mahact case returns the "To most other races ..." quote; the new test fails with step 1 reverted.
- No faction's intro band repeats its lore quote (step 3 list in `## Result`).

### Anti-vacuity

- Revert step 1 and run the new test: it must fail.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/setup
npx vitest --run src/domains/setup
```

## Out of scope

- Quote texts in `factionLore.ts`, `dsFactionLore.ts` or `assets/` (no data edits).
- The intro look (T-0614) and the main-menu transmission (T-0658).

## Result

Changed files:

- `frontend/src/domains/setup/introDossier.ts` — `quoteKey` now keeps only letters/digits
  (`/[^\p{L}\p{N}]/gu`), then lowercases and slices to 40 chars.
- `frontend/src/domains/setup/introDossier.test.ts` — new Mahact case (`KNEEL` lore vs
  `"KNEEL." - Airo Shir Aur` asset quote + second quote).
- `docs/tickets/T-0659-intro-second-quote-ignores-punctuation.md` — status `review`, this section.

QA (inside `frontend/`):

- `npx tsc --noEmit -p tsconfig.app.json` — No errors found.
- `npx eslint src/domains/setup` — No issues found.
- `npx vitest --run src/domains/setup` — 27 files / 292 tests passed.

Step 3 audit (throwaway vitest file, deleted after run; scanned all
`assets/data/factions/*.json` factions with a lore quote and asset quotes — 32 entries):

- No faction's `secondQuote` returns a quote whose new key equals the lore key (0 failures).
- Factions whose lore-quote matching was previously broken and is fixed by this change:
  - `mahact` (`pok.json`): lore `KNEEL` vs asset `"KNEEL." - Airo Shir Aur` (same quote, punctuation differed).
  - `saar` (`base.json`): lore `"O, Lisis, you whose fate is forever carved. into the backs of the weary. Your spectre is all we see."` vs asset `"O, Lisis, ... carved into the backs ..."` (period vs no period inside the sentence; old key kept `.`).

### Anti-vacuity

- Reverted step 1 in `introDossier.ts` (restored old `quoteKey`), ran
  `npx vitest --run src/domains/setup -t "Mahact"`: FAIL —
  `AssertionError: expected { text: 'KNEEL.', author: 'Airo Shir Aur' } to deeply equal { text: 'To most other races, ...', author: null }`
  at `introDossier.test.ts:76`.
- Restored step 1, ran `npx vitest --run src/domains/setup/introDossier.test.ts` — 21 passed.

Skipped checks: none (no backend/data/look changes).
