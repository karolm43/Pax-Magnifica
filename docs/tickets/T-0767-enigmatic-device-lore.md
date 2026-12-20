---
id: T-0767
title: Codex exploration tile shows the lore of every copy (Enigmatic Device ed1 + ed2 and all multi-copy cards)
status: done
owner: builder
scope: frontend
created: 2026-12-19
---

## Goal

In the Codex (card browser) an exploration card with several copies keeps one tile ("x2", "x3"), but its lore shows
the official flavour text of **every** copy, not only the first one. Example: Enigmatic Device shows both the `ed1`
"needle" text and the `ed2` "silver pinwheel" text. User (2026-12-20, Polish): "to lore ma być dla obu".

## Context

- **Rewritten 2026-12-20.** The earlier "relic lore line" version is cancelled: director check (explore run) showed
  the in-game paths already show the right lore per copy - hand dock / Player tab (`HandCard.tsx:176-191` ->
  `CardLore kind="exploration" id=ed1|ed2`), exploration window (`ExplorationOverlay.tsx:44-45`) and reveal banner
  (`CardRevealBanner.tsx:110-127`) all get the exact id from `frontier_cards` / `cardId`. The fake relic
  `enigmaticdevice` is never rendered in a real game (backend never puts it in `player.relics`; only tests inject it),
  so it needs no lore.
- The gap: `frontend/src/domains/cards/model/cardPoolBrowser.ts:250-272` `explorationPool` groups copies by
  `name + text` (`:257`), keeps the first copy's alias and `flavor: lookupLoreOr("exploration", card.id, ...)`
  (`:268`); later copies only bump `copies` (`:259-260`) and their lore is dropped. Affects every multi-copy
  exploration card whose copies have different flavour texts (lore in `frontend/src/entities/lore/cardLore.ts`
  exploration map, e.g. `:895-896` for `ed1`/`ed2`).
- `PoolEntry.flavor` is a string today - read how the Codex tile renders it (find the consumer of `flavor`) before
  choosing the smallest shape (e.g. distinct texts joined as separate paragraphs, or `flavor` becoming a list).
- `cardLore.ts` is user-curated: do NOT edit it; texts are read, not written.

## Steps

1. `cardPoolBrowser.ts` - when a copy joins an existing tile, add its lore (via the same `lookupLoreOr` call) if it
   is not already there; identical texts are not repeated. Copy order = deck order (`ed1` before `ed2`).
2. The Codex tile consumer of `flavor` - render several lore texts as separate paragraphs (no new styling beyond
   what a paragraph break needs).
3. Tests next to `cardPoolBrowser.ts` (existing test file, or `+cardPoolBrowser.exploration.test.ts`): Enigmatic Device
   tile has `copies: 2` and both `ed1` and `ed2` texts; a multi-copy card whose copies share one text shows it once.

## Done when

- Codex Enigmatic Device shows both official texts; no duplicated text on cards whose copies share lore; tests green.
- `### Anti-vacuity`: skip the merge in step 1 -> the Enigmatic Device test fails.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/cards
npx vitest --run src/domains/cards src/entities/lore
```

## Out of scope

- `cardLore.ts`, `paxLore.ts`, `dsCardLore.ts` contents; the fake relic `enigmaticdevice`; other Codex categories
  (action cards with copies - a follow-up only if the same gap exists there, note it in `## Result`).

## Result

Changed files:

- `frontend/src/domains/cards/model/cardPoolBrowser.ts` - `explorationPool` reads each copy's lore via
  `lookupLoreOr`; a joining copy appends its lore to `PoolEntry.flavor` separated by `\n\n` unless the same
  text is already there (deck order preserved, e.g. `ed1` before `ed2`). `PoolEntry.flavor` stays `string`.
- `frontend/src/domains/cards/components/CardPoolBrowser/CardPoolBrowser.tsx` - renders each `\n\n`-separated
  lore text as its own `<p>` inside the `.flavor` footer block.
- `frontend/src/domains/cards/components/CardPoolBrowser/CardPoolBrowser.module.css` - zero paragraph margin
  and a 0.6em gap between consecutive flavor paragraphs (no other styling change).
- `frontend/src/domains/cards/model/cardPoolBrowser.test.ts` - Enigmatic Device tile (`copies: 2`, flavor
  equals `ed1` + `\n\n` + `ed2` in deck order); shared-lore duplicate tile (variant-injected Frontier copies)
  keeps one text.
- `frontend/src/domains/cards/components/CardPoolBrowser/CardPoolBrowser.test.tsx` - tile renders two
  flavor strings as two separate paragraphs.

QA (run in `frontend/`):

- `npx tsc --noEmit -p tsconfig.app.json` - pass (no output).
- `npx eslint src/domains/cards` - pass (no output).
- `npx vitest --run src/domains/cards src/entities/lore` - 12 files, 55 tests passed.

Skipped checks: none (frontend-only scope). No commit/stage performed.

### Anti-vacuity

- Merge disabled in `cardPoolBrowser.ts` (existing-copy branch only bumps `copies`), ran
  `npx vitest --run src/domains/cards/model/cardPoolBrowser.test.ts`:
  `explorationPool - lore kopii na kafelku Codex > Enigmatic Device: copies 2 i oba teksty ed1 + ed2 w kolejności talii`
  failed at `expect(entry?.flavor).toBe(`${ed1}\n\n${ed2}`)` (`cardPoolBrowser.test.ts:127`) - flavor had only the
  `ed1` text. Restored merge -> file green.
- Paragraph rendering reverted in `CardPoolBrowser.tsx` to a single `<p>{entry.flavor}</p>`, ran
  `npx vitest --run src/domains/cards/components/CardPoolBrowser/CardPoolBrowser.test.tsx`:
  `renders each copy's lore as its own paragraph` failed at `expect(paragraphs.map((p) => p.textContent)).toEqual([...])`
  (`CardPoolBrowser.test.tsx:86`) - expected `["First lore", "Second lore"]`, received `[]`. Restored -> file green.

Open questions / follow-up: `actionCardPool` has the same gap for action cards grouped by `automationID`/window
(e.g. `direct_hit` `dh1`-`dh4` have different lore, only the first is kept); `deckPiles.entriesFromIds` also keeps
only the first copy's lore for exploration/action groups. Left untouched per out-of-scope; a follow-up ticket can
reuse the same paragraph merge.
