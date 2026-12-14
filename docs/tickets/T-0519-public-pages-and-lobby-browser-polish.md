---
id: T-0519
title: Public pages and lobby browser polish - leaders once, honest seat count, accessible home controls
status: done
owner: builder
scope: frontend
created: 2026-12-14
---

## Goal

The Faction Codex page shows each faction's leaders twice; the lobby browser row says "2/6 seated" while bot seats are
drawn as filled; the home screen's pause toggle does not announce its state and still shows under reduced motion; the
"Learn" tiles read their text twice to a screen reader; the round page's tabs work around the design-system Tabs; the
"What's new" copy says a window "closes as soon as everyone has passed" although the bluff delay can keep it open. This
ticket fixes these small but visible inconsistencies.

## Context

- T-0481 (`docs/tickets/T-0481-*.md:195-198`): `FactionSummary` needs a `hideLeaders` prop
  (`frontend/src/domains/setup/FactionSummary.tsx`); export the library's `LabAction` instead of the codex `LabTryIt`
  mirror (`frontend/src/pages/public/codex/**`, `frontend/src/domains/library/**`); add a PAX-positive from-game test.
- T-0482: DS `Tabs.List` does not forward `activateOnFocus` (`frontend/src/ds/**` Tabs; `frontend/src/pages/public/RoundPage.tsx`
  selects on focus itself) - forward the prop and remove the workaround.
- T-0476 nits: "N/M seated" counts humans only while bots render filled; `movedAgo` boundaries untested -
  `frontend/src/domains/network/LobbyRow.tsx`, `LobbyBrowser.test.tsx`.
- T-0472 nits: pause toggle `aria-pressed` + changing label; toggle hidden under `prefers-reduced-motion`; Learn blurb
  announced twice - `frontend/src/pages/home/{Transmission,LearnTiles}.*`.
- T-0483 nit: "closes as soon as everyone has passed" ignores the bluff delay - `frontend/src/content/whatsNew.ts`
  (rule: `docs/rules/R54.md:75`).

## Steps

1. `FactionSummary.tsx` `hideLeaders`; codex page uses it; shared `LabAction`; PAX from-game test.
2. DS Tabs forwards `activateOnFocus`; `RoundPage.tsx` uses it.
3. `LobbyRow.tsx` - seat count includes bots ("N/M filled") or bots render as open - pick the one matching the filled dots;
   `movedAgo` boundary tests.
4. Home: `aria-pressed` + label, reduced-motion hides the toggle, Learn blurb announced once.
5. `whatsNew.ts` - accurate sentence (mentions the bluff delay).

## Done when

- Each point has a test by role (or a text test for `whatsNew.ts`); leaders appear once on a codex page.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/setup src/pages src/ds src/domains/network src/content src/domains/library
npx vitest --run src/domains/setup src/pages src/ds src/domains/network src/content src/domains/library
```

## Out of scope

- Lobby backend (T-0511..T-0513); page layouts.

## Result

Done (builder, not committed). All five steps:

1. **Leaders once + shared `LabAction` + PAX-positive from-game test.**
   `FactionSummary` gained a `hideLeaders` prop (threads through both the base
   and derived-faction bodies; default off, so setup/library are unchanged);
   `FactionCodexPage` passes it, so leaders show only in the codex big-art
   strip. The library's `LabAction` is now exported
   (`ComponentsLibraryBody.tsx`, export only) and the codex `LabTryIt` mirror
   (its own Button + load/open flow) is deleted - it now renders the shared
   `LabAction` with `onClose` no-op and `onError` feeding its status line.
   New PAX-positive from-game test: a game document whose `cardPool.variants`
   is PAX (`web-data`) plus the game's own `/public/game/local/variant-data`
   payload governs the codex (PAX heading/complexity/agent), and the menu
   `/api/public/variant-data/` endpoint is never fetched - the positive
   counterpart to the existing official-from-game test.
2. **DS Tabs `activateOnFocus`.** `ds/forms.tsx` `TabsList` accepts and
   forwards `activateOnFocus` to Base UI's list; `RoundTimeline` passes it on
   the list and its per-tab `onFocus` workaround is removed (arrows/Home/End
   now select through the primitive, horizontal and vertical).
3. **Lobby seat count + `movedAgo` boundaries.** `seatSummary` now reads
   "N/M filled" where N counts every non-open seat (humans + bots, matching
   the filled dots) instead of humans-only "seated". New `LobbyRow.test.tsx`
   pins `movedAgo` at every boundary: null/empty/garbage, future/-0s/59.999s
   (just now), exactly 60s/59min, exactly 1h/23h59m, exactly 24h/47h/48h/30d.
4. **Home controls.** The Transmission pause toggle keeps `aria-pressed` and
   its label now changes with state ("Pause auto-advance" / "Resume
   auto-advance"); it stays hidden under reduced motion (already gated on
   `!reduced`, now also asserted for any `*auto-advance*` button). `LearnTiles`
   no longer points `aria-describedby` at the blurb span inside the link, so
   the blurb is announced once as part of the link name (new
   `LearnTiles.test.tsx`).
5. **What's new (R54.13).** The `reaction-windows` entry now says windows
   "close at once after manual passes, or at the latest bluff moment when
   automatic passes are involved" instead of "close as soon as everyone has
   passed"; a text test pins the bluff wording and rejects the old sentence.

### Changed files

- `frontend/src/domains/setup/FactionSummary.tsx` (+ `.test.tsx`)
- `frontend/src/pages/public/codex/FactionCodexPage.tsx` (+ `.test.tsx`)
- `frontend/src/pages/public/round/RoundTimeline.tsx`
- `frontend/src/ds/forms.tsx` (Tabs only)
- `frontend/src/domains/network/LobbyRow.tsx`, `LobbyBrowser.test.tsx`, new `LobbyRow.test.tsx`
- `frontend/src/pages/home/Transmission.tsx` (+ `.test.tsx`), `LearnTiles.tsx`, new `LearnTiles.test.tsx`
- `frontend/src/content/whatsNew.ts` (+ `.test.ts`)
- `frontend/src/domains/library/ComponentsLibraryBody.tsx` (export only)

### Anti-vacuity

Batch revert by edit (each production hunk undone in my own file only), then
re-ran the seven affected test files: **9 tests failed, 61 passed**, one or
more per item - `FactionSummary hideLeaders` and the codex leaders-once
assertion (`expected <div role="button">… to be null`), both RoundTimeline
keyboard tests (`aria-selected` not moving), both LobbyBrowser seat-count
assertions (`Unable to find … "3/6 filled · 3 free · 2 bots"` / `"3/5 filled
· 2 free · 1 bot"`), Transmission (`Unable to find … button … "Resume
auto-advance"`), LearnTiles (`expected 'blurb' to be null`), whatsNew
(`expected 'Reaction windows close as soon as eve…' to match /bluff
moment/`). All hunks restored by edit; the green run below is after restore.
The `LabAction` sharing is a pure refactor with unchanged behaviour (same
button, same load/open/error flow, exercised by the existing Try-it tests in
both the codex and library files); the PAX-positive from-game test and the
`movedAgo` boundary tests pin pre-existing behaviour that had no production
hunk to revert.

### QA

Run in `frontend/` after the final edit:

- `npx tsc --noEmit -p tsconfig.app.json` - clean (exit 0).
- `npx eslint src/domains/setup src/pages src/ds src/domains/network src/content src/domains/library` - clean (exit 0).
- `npx vitest --run src/domains/setup src/pages src/ds src/domains/network src/content src/domains/library` - **45 files, 400 tests passed**.

Skipped: e2e and a visual/browser pass (no layout change; other workers own
e2e per scope). Open questions: none.

### Attempt 2

Reviewer fixes (SHOULD_FIX + 2 NITs), tests written first:

1. **Derived preview leaders (SHOULD_FIX).** The codex leaders strip now
   follows the stage faction (`stageFaction`, which already tracks the
   derived preview via `onActiveFactionChange`) instead of the base faction:
   `orderedLeaders` and the `LeaderArt` faction id read `stageFaction`. In the
   Firmament → Obsidian preview the strip shows Obsidian's leaders and the
   summary still hides its chips, so each viewed faction's leaders appear
   exactly once (previously Obsidian's appeared zero times). New by-role test
   (`FactionCodexPage.test.tsx`): Firmament base leaders in the strip →
   "View Obsidian" (derived fetched from `/bot/factions/obsidian`) → Vos
   Hollow / Aroz Hollow / Sharsiss Hollow each one `img`, no summary chip
   buttons, Myru Vos gone → "Back to The Firmament" restores the base strip.
   On the attempt-1 code this failed with `Unable to find role="img" and name
   "Vos Hollow"`.
2. **LabAction size (NIT).** `LabAction` gained a `size` prop defaulting to
   `"xs"` (library call sites unchanged); the codex passes `size="sm"`,
   restoring its pre-sharing button size. The codex Try-it test now asserts
   the `btn_sm` class (and not `btn_xs`) - it failed on attempt-1 code
   (`Expected the element to have class: btn_sm`).
3. **whatsNew Quick-windows qualifier (NIT, R54:68,75).** The
   `reaction-windows` entry now reads "With Quick windows on (the default),
   … close at once after manual passes, or at the latest bluff moment when
   automatic passes are involved. With Quick windows off, every window lasts
   its full time." The text test adds `/Quick windows on/` and
   `/Quick windows off[^.]*full time/` - it failed on attempt-1 code
   (`expected … to match /Quick windows on/`).

Anti-vacuity: the three new/updated assertions were run against the
attempt-1 code first - 3 failures (derived `Vos Hollow` img missing, Try-it
`btn_sm` class missing, whatsNew `/Quick windows on/` missing), 21 passed in
those files; after the fixes all green (below).

QA (after final edit, in `frontend/`):

- `npx tsc --noEmit -p tsconfig.app.json` - clean (exit 0).
- `npx eslint src/domains/setup src/pages src/ds src/domains/network src/content src/domains/library` - clean (exit 0).
- `npx vitest --run src/domains/setup src/pages src/ds src/domains/network src/content src/domains/library` - **45 files, 401 tests passed** (400 + the new derived-preview test).

Changed in attempt 2: `frontend/src/pages/public/codex/FactionCodexPage.tsx`
(+ `.test.tsx`), `frontend/src/domains/library/ComponentsLibraryBody.tsx`,
`frontend/src/content/whatsNew.ts` (+ `.test.ts`). Skipped: e2e/visual (as
attempt 1). Open questions: none.
