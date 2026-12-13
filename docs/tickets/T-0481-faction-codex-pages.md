---
id: T-0481
title: Faction Codex - a character page for every faction
status: open
owner: designer
scope: frontend
created: 2026-12-13
---

## Goal

`/codex` is a gallery of tall faction portrait cards, filterable by expansion and complexity. `/codex/<faction>`
is a character page, our strongest material in one place:
- A full-height portrait stage with the faction name, symbol and quote in our display font.
- The lore, as readable long-form text.
- A **"Voices" strip** with play buttons for the faction's real clips (battle cry, home defence, jokes,
  specials).
- Abilities, faction technologies, unique units with sprites, the promissory note, and the breakthrough.
- **Leaders with their art** (agent / commander / hero).
- Starting setup, complexity, and a "Try it" button where a lab scenario exists.
- Prev / next faction navigation.

## Context

- Route shells from T-0480 (`frontend/src/pages/public/CodexPage.tsx`, `PublicPageShell.tsx`).
- Reuse everything, build nothing twice:
  - `FactionPortraitLayer`, `FactionHeader` (quote + author) and `FactionLore`
    (`frontend/src/domains/setup/FactionBackdrop.tsx:62,227-239,400-401`)
  - `FactionSummary` sections (`frontend/src/domains/setup/FactionSummary.tsx`: complexity `:694-697`,
    abilities `:751`, breakthrough `:768`, tech `:799`, units `:816`, leaders `:846`, promissory `:880`,
    start `:897-952`)
  - `CircularFactionIcon`
  - leader art `frontend/public/leaders/<leader>.webp`
  - `FactionSheet.tsx` portrait use
  - lab "Try it" (`frontend/src/domains/library/ComponentsLibrary.tsx:165,188-192`)
  - faction grouping `frontend/src/domains/setup/factionVariants.ts:197-219`
- Voices: `hasVoice` / `sayVoice(faction, category)` / categories from `voiceCategory(file)` in
  `frontend/src/shared/audio/voices.ts:14,44,98` (clips `assets/voices/<faction>/`; folder names such as
  `ghost`, `naaz`, `cabal` are mapped there). Hide the strip when a faction has no clips. Click only, using
  the existing volume settings.
- Lore: every faction has a quote and lore in `frontend/src/entities/lore/factionLore.ts` (e.g. `letnev`
  `:253`, `firmament` `:368`). If a future faction lacks one, render the page without that block. Never
  invent lore.
- Reference rule: `docs/tickets/ref/TIONLINE_REFERENCE.md` "Lead with our strengths". The codex is where
  our art goes big.
- 12 px floor, reduced motion, DS components. Depends on T-0480 and T-0474 (one designer at a time).

## Steps

1. `+frontend/src/pages/public/codex/CodexGallery.tsx` (+ css) — portrait-card grid, expansion + complexity
   filter chips, search box.
2. `+frontend/src/pages/public/codex/FactionCodexPage.tsx` (+ css) and `+VoiceStrip.tsx` — the character page
   composed from the reused pieces.
3. `frontend/src/pages/public/CodexPage.tsx` — render gallery or faction by param; unknown faction → "not
   found" with a link back.
4. `+frontend/src/pages/public/codex/FactionCodexPage.test.tsx` — by role: `/codex/hacan` shows the name
   heading, the quote, an "Abilities" region and leader images with alt text; the voice buttons call `sayVoice`
   (mocked); a faction stubbed without lore renders without the lore heading; the gallery filter narrows the cards.

## Done when

- Every playable faction has a character page with big art, quote, lore, playable voices, leaders and rules
  content. The gallery filters work. No text below 12 px.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/pages/public
npx vitest --run src/pages/public src/domains/setup src/styles
npm run build
```

## Out of scope

- Editing `FactionSummary` content or lore texts. Routing (T-0480). New audio or art files.
