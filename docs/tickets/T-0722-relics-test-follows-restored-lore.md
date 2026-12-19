---
id: T-0722
title: Relic copy test checks which lore entry a copy reads, not its prose
status: done
owner: builder
scope: frontend
created: 2026-12-19
---

## Goal

The Absol Shard of the Throne copies still show three different lore lines (copy 1 the official card's line,
copies 2 and 3 their own), and the frontend unit suite is green again after the user restored the older
official-game lore by hand (commit `7091eadd`, 2026-12-19). No lore text changes.

## Context

- Failing assertion: `frontend/src/entities/lookup/relics.test.ts:66` expects copy 2 to contain
  `"Qanoj watched the light"`. The user's entry now reads "Elder Qanoj turned the jagged crystal in his palm..."
  (`frontend/src/entities/lore/cardLore.ts:853`, key `absol_shardofthethrone2`). The test pins prose, so every
  lore edit breaks it.
- What the test really guards: the copy routing in `getRelicCopyData` (same file's imports) + `lookupLoreOr`
  (`frontend/src/entities/lore/lookupLore.ts:101`). Copy 1 maps to the base `shard` entry through the alias map
  (`cardLore.ts:1600`, `"absol_shardofthethrone1": "shard"`); copies 2 and 3 have their own keys
  (`cardLore.ts:853-854`).
- Lore files are the user's (decision 2026-12-19): never edit `cardLore.ts`, `dsCardLore.ts`, `paxLore.ts` here.
- Reproduce: `cd frontend; npx vitest --run src/entities/lookup/relics.test.ts` -> 1 failed (line 66).

## Steps

1. `frontend/src/entities/lookup/relics.test.ts` - replace the two prose assertions (lines 64-66) with
   assertions that compare each copy's lore to a direct lookup of the entry it must read: copy 1 equals the
   lore of the base `shard` relic, copy 2 equals the entry for `absol_shardofthethrone2`, copy 3 the entry for
   `absol_shardofthethrone3`. Use the lore module's existing exports for the direct lookup (read
   `lookupLore.ts` for the right function); do not copy any lore sentence into the test. Keep the
   `new Set(lores).size === 3` and non-empty checks.

## Done when

- `relics.test.ts` passes and contains no lore prose.
- Anti-vacuity: swapping the copy 2 and copy 3 keys in the routing under test (or pointing copy 2 at `shard`)
  makes the new assertion fail; record the check in `## Result`, then restore.
- No file under `frontend/src/entities/lore/` is modified (`git status` shows only the test file).

## QA

```bash
cd frontend
npx vitest --run src/entities/lookup src/entities/lore
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/entities/lookup
```

## Out of scope

- Any lore text, `cardLore.ts`, `dsCardLore.ts`, `paxLore.ts`, `lookupLore.ts`.
- Other relic tests.
- Do not run while `npm run e2e:windows` (T-0721) is running: no `frontend/src` writes then.

## Result

- Changed: `frontend/src/entities/lookup/relics.test.ts` - replaced the two prose `toContain` assertions with
  `expect(lores).toEqual([lookupLoreOr("relic", "shard"), lookupLoreOr("relic", "absol_shardofthethrone2"), lookupLoreOr("relic", "absol_shardofthethrone3")])`. Kept the distinct-set and non-empty checks. No lore file touched.
- QA:
  - `npx vitest --run src/entities/lookup src/entities/lore` -> PASS (55), FAIL (0).
  - `npx tsc --noEmit -p tsconfig.app.json` -> No errors found.
  - `npx eslint src/entities/lookup` -> No issues found.
  - `git status --short` -> only `frontend/src/entities/lookup/relics.test.ts` and this ticket modified.

### Anti-vacuity

- Temporarily edited `frontend/src/entities/lookup/relics.ts` so copy 2 returned alias
  `absol_shardofthethrone3` and copy 3 returned `absol_shardofthethrone2` (names unchanged, so only the lore
  assertion could catch it); `npx vitest --run src/entities/lookup/relics.test.ts` failed at
  `relics.test.ts:66` (`expect(lores).toEqual([...])`): "AssertionError: expected [ …(3) ] to deeply equal
  [ …(3) ]", showing Qanoj's text as the third element instead of the second.
- Restored `relics.ts` to its original single `return` line by edit; `git diff` for `relics.ts` and
  `frontend/src/entities/lore` is empty. Re-ran the QA commands above green.

### Skipped

- None.
