---
id: T-0481
title: Faction Codex - a character page for every faction
status: done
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

## Progress

- Read the ticket, AGENTS.md frontend conventions, the T-0480 shell/routes tests, T-0474's
  `FactionPickerModal` + CSS, `FactionBackdrop` (`portraitCandidates`, `FactionPortraitLayer`,
  `FactionHeader`, `FactionLore`), `FactionSummary` props/sections, `voices.ts`, `audioManifest.ts`,
  `labApi.ts`, `factionVariants.ts` (`collapseVariants`, `expansionGroup`, labels) and chronicle tokens.
- Findings: `FactionSummary` sections are `Text`, not headings, so the page wraps the summary in a
  labelled "Abilities" region; its `LeaderChip` portraits have empty alt, so the codex adds a big-art
  leaders strip (alt = leader name from the lookup). `FactionLore` fits its font to the slot box, so
  the lore wrapper stays height-auto (long-form) instead of the picker's fixed scrolled slot. Voice
  categories must be enumerated from the manifest (`voiceCategory` per file) because `voices.ts` only
  exposes `hasVoice`/`sayVoice`; `loadVoices()` is called on mount, click-only playback.
- Existing `routes.test.tsx` (out of edit scope) asserts synchronously that `/codex/<id>` shows a
  single paragraph naming the id, so the loading and not-found states each render exactly one
  paragraph containing the requested id.
- Next: write `codex/CodexGallery.tsx` (+css), `codex/VoiceStrip.tsx` (+css),
  `codex/FactionCodexPage.tsx` (+css), rewire `CodexPage.tsx`, add tests, run QA.
- Done: all files written (`codex/CodexGallery.tsx`, `codex/VoiceStrip.tsx`,
  `codex/FactionCodexPage.tsx`, `codex/codexFactions.ts`, `codex/CodexPage.module.css`,
  `codex/FactionCodexPage.test.tsx`, rewired `CodexPage.tsx`). Gallery cards are uncropped
  (`object-fit: contain`, left-bottom); the character page reuses the picker stage,
  lore, voices and `FactionSummary`, adds a big-art leaders strip (alt = leader name),
  lab "Try it" via `labApi`, Keleres variant switching and prev/next over the collapsed list.
- QA so far: `tsc --noEmit` clean; eslint on changed files clean; the new test file passes
  7/7 (hacan heading/quote/Abilities region/leader alts, `sayVoice` on click, no-lore stub,
  Try it present/absent, gallery search+expansion+complexity filters, empty state).
- Next: full ticket QA (`tsc`, `eslint src/pages`, `vitest src/pages src/styles`, `build`),
  then Result. Note for the orchestrator: `FactionSummary`'s own Leaders chips duplicate the
  codex leaders strip (its portraits have empty alt) — hiding that section would need a
  non-breaking prop on `FactionSummary`, out of scope here; flagged in Result instead.
- QA complete (see Result). Only in-scope files changed: `git status` shows the ticket,
  `CodexPage.tsx` and the new `codex/` folder.
- Attempt 2 (reviewer CHANGES_REQUESTED): PAX wiring — split `CodexPage` into menu/from-game
  screens mirroring `RulesBrowserPage.tsx:201-234`: menu calls `useContentSetVariantData(paxDefault)`,
  from-game calls `useGameDocument(gameId)` and never the content-set hook (must not clear/apply
  over a running game's variant payload). Both feed a shared body that maps every faction through
  `withVariant("factions", …)` (library pattern, `ComponentsLibraryBody.tsx:315-327`) and passes that
  display list + the effective `pax` flag down, so gallery/header/lore/leaders/voices/lab keys and
  `FactionSummary` all read the same content set. `FactionCodexPage` takes `pax` as a prop instead
  of reading the setting itself.
- Attempt 2 NITs: (4) gallery portrait chain exhausts (img removed, like `FactionPortraitLayer`);
  (5) prev/next hidden for a single entry; (6) voice labels are plain humanised category names
  (invented labels dropped); (7) `onActiveFactionChange` wrapped in `useCallback`;
  (8) load-error message distinguished from not-found on `/codex/:faction`;
  (9) Keleres family tests (gallery collapse + prev/next + variant switch);
  (10) empty-state wording differs with no filter set; (11) DS `TextInput` for gallery search.
- Next: implement, add PAX-agreement + from-game + Keleres tests, run full QA, add
  `### Attempt 2` under Result.
- Attempt 2 done: `CodexPage` split into `CodexFromMenu` (`useContentSetVariantData(paxDefault)`)
  and `CodexFromGame` (`useGameDocument`, no content-set hook) sharing `CodexBody`, which maps
  factions through `withVariant` and passes list + effective `pax` down; `FactionCodexPage`
  takes `pax` as a prop (no more settings read), stable `onActiveFactionChange` via
  `useCallback`, prev/next hidden for one entry. NITs 4–11 implemented (gallery chain exhausts
  with no img, humanised voice labels only, load-error vs not-found split, DS `TextInput`,
  no-filter empty wording). Tests: 13/13 in the codex file (PAX gallery/header/leaders/summary
  agreement, from-game leaves the payload alone and never fetches the content-set endpoint,
  Keleres collapse + prev/next + variant switch, single-entry nav hidden, no-filter empty state).
- Next: full QA (`tsc`, `eslint src/pages`, `vitest src/pages src/styles`, `build`), then
  `### Attempt 2` under Result.

## Result

**Files** (only `CodexPage.tsx` + new `codex/**`, per scope):

- `frontend/src/pages/public/CodexPage.tsx` — gallery for `/codex`, character page for
  `/codex/:faction` (case-insensitive id match), single-paragraph loading/not-found states
  naming the requested id, error state, return-context links preserved.
- `frontend/src/pages/public/codex/CodexGallery.tsx` (+ `.module.css`) — tall portrait cards
  over the collapsed variant list, search box, expansion + complexity filter chips
  (`aria-pressed`), empty state. Portraits: shared `portraitCandidates` chain,
  `object-fit: contain` anchored left-bottom (never cropped, T-0472), `CircularFactionIcon` overlay.
- `frontend/src/pages/public/codex/FactionCodexPage.tsx` (+ `.module.css`) — picker stage
  (`FactionPortraitLayer` soft-edge + `FactionHeader` quote/author, follows the summary's
  derived-faction preview), `VoiceStrip`, long-form `FactionLore` only when lore exists,
  big-art leaders strip (`/leaders/<id>.webp`, alt = lookup name, symbol fallback on error),
  full `FactionSummary` in an "Abilities and faction components" region, Keleres variant
  switching (navigates), prev/next over the collapsed order, back link.
- `frontend/src/pages/public/codex/VoiceStrip.tsx` (+ `.module.css`) — categories enumerated
  from the audio manifest via `voiceCategory`, gated by `hasVoice` after `loadVoices()`;
  click-only `sayVoice`; renders nothing when the faction has no clips.
- `frontend/src/pages/public/codex/codexFactions.ts` — shared collapsed/representative ordering.
- `frontend/src/pages/public/codex/CodexPage.module.css` — not-found back link.
- `frontend/src/pages/public/codex/FactionCodexPage.test.tsx` — 7 role-based tests.

**Lab "Try it":** implemented in `FactionCodexPage` over the shared `labApi`
(`fetchLabIndex`/`loadLab`/`openLabGame`): one button when any of the faction's components
has a save, server error kept on the page (library behaviour). The library's private
`LabAction` (`ComponentsLibraryBody.tsx:207`) is not exported, so ~20 lines of its flow are
mirrored — exporting it would be a small non-breaking dedup for a future ticket.

**QA** (in `frontend/`, after final edit):

- `npx tsc --noEmit -p tsconfig.app.json` — clean.
- `npx eslint src/pages` — clean.
- `npx vitest --run src/pages src/styles` — 16 files, 155 tests passed, including the
  unedited T-0480 `routes.test.tsx` (19 tests) and the new codex file (7 tests).
- `npm run build` — succeeds (CodexPage chunk emitted; only the pre-existing chunk-size warning).

**Anti-vacuity:** the tests assert against real data, not stubs of the page itself — hacan's
real quote text and lore paragraph from `FACTION_LORE`, real ability names ("Arbiters",
"Guild Ships") resolved through the lookup inside `FactionSummary`, and leader portraits by
their lookup names. Voice playback asserts the mocked `sayVoice` received exactly
`("hacan", "battle")` after a click (and that a category absent from the manifest renders no
button). Gallery tests narrow in both directions (search → expansion → complexity) and check
the empty state. "Try it" is asserted absent only after the lab effect has run
(`fetchLabIndex` awaited in `waitFor`), and present + wired to `loadLab`/`openLabGame`
with the exact component key when a save exists. The no-lore stub uses an id absent from
`FACTION_LORE`, so the Lore heading/region absence cannot pass via real data.

**Skipped checks:** `src/domains/setup` suite (no shared file edited; the user's QA set was
`src/pages src/styles`), e2e, and a visual/browser pass (no dev server run; layout follows
the picker stage values, 12 px floor via `--ds-fz-xs` minimum, reduced-motion media queries
in both new stylesheets).

**For the orchestrator to decide (not edited, per scope):**

1. `FactionSummary` also renders its Leaders chips below the codex leaders strip (duplicate
   content; its portraits carry empty alt). A non-breaking `hideLeaders` prop on
   `FactionSummary` would let the codex drop the duplicate — worth a follow-up or acceptance.
2. Exporting the library's `LabAction` for reuse instead of the codex's mirrored flow.

### Attempt 2

Reviewer CHANGES_REQUESTED fixes (SHOULD_FIX + NITs 4–11; the leaders duplication note (2) and
LabTryIt dedup note (3) are left as above):

- **PAX fully wired.** `CodexPage` now splits like `RulesBrowserPage`: `CodexFromMenu` reads
  `paxDefault` and calls `useContentSetVariantData(pax)`; `CodexFromGame` (`?from=game`) calls
  `useGameDocument(gameId ?? DEFAULT_GAME_ID)` and derives `pax` from the game's `cardPool` —
  the content-set hook never runs there, so a running game's variant payload is never cleared
  or overwritten by menu settings. Both feed `CodexBody`, which maps every faction through
  `withVariant("factions", …)` with the payload object as the memo dependency (the
  `ComponentsLibraryBody` pattern) and passes that one display list plus the effective `pax`
  flag to `CodexGallery`/`FactionCodexPage`. `FactionCodexPage` no longer reads the setting;
  `pax` is a prop, and its faction/leaders/voices/lab keys all consume the variant-applied
  record, so every surface agrees with `FactionSummary`.
- **(4)** Gallery `CardPortrait` exhausts like `FactionPortraitLayer`: after the last candidate
  fails, no `<img>` is rendered (no broken-image glyph), and the index resets per candidate chain.
- **(5)** Prev/next navigation is hidden when the collapsed list has a single entry.
- **(6)** Voice button labels are just the humanised category name (`Battle`, `Joke`,
  `Homedefense`, …); the invented label map (`bomb` → "Flagship lost", etc.) is deleted.
- **(7)** `onActiveFactionChange` is a `useCallback` with stable identity.
- **(8)** A failed faction-list load on `/codex/:faction` now says the list could not be loaded
  (and the entry therefore cannot be shown), distinct from the not-found message.
- **(9)** Keleres tests: one gallery card linking `/codex/keleresm`, one prev/next slot for the
  whole family, and the summary variant switch with the current variant pressed.
- **(10)** Empty gallery wording depends on filter state: "No factions match the current
  filters." vs "No factions are available yet." when nothing is filtered.
- **(11)** Gallery search uses the DS `TextInput` (library pattern: placeholder + `aria-label`);
  the hand-rolled input and its CSS are gone.

**Tests:** the codex file now has 13 tests. PAX agreement is proven end to end through the real
`CodexPage` with a stubbed fetch: the payload renames Sol, changes its complexity and replaces
its leader list — gallery link, stage heading, leaders-strip alt text and the summary's
"Complexity: PAX Medium" line all show the PAX variant, and the official agent's name is gone
from the strip. The from-game test seeds a stale PAX payload in the singleton with `paxDefault`
on, opens `/codex/sol?from=game&game=local`, and asserts the official heading, the payload
cleared, and that the content-set endpoint (`/api/public/variant-data/`) was never fetched —
so the split cannot pass vacuously. Voice assertions were updated to the humanised labels.

**QA (after final edit):** `npx tsc --noEmit -p tsconfig.app.json` clean;
`npx eslint src/pages` clean; `npx vitest --run src/pages src/styles` — 16 files, 161 tests
passed (codex file 13/13, unedited routes tests still green); `npm run build` succeeds
(pre-existing chunk-size warning only). Skipped as before: `domains/setup` suite (untouched),
e2e, visual pass.
