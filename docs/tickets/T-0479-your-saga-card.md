---
id: T-0479
title: "Your saga" card on the home screen
status: done
owner: designer
scope: frontend
created: 2026-12-13
---

## Goal

Under the Transmission hero, the home screen shows your last game as the cover of a chronicle:
- Your faction portrait as a tall plate.
- The chapter title in our display font, e.g. "Round 4 - The Fall of the Barony", with the opener line
  under it.
- A standings strip: faction icons with VP against the target.
- Three key moments as small illustrated beats, using leader or portrait art like the KeyMoments stage.
- A big "Continue the saga" button.

With no saved games, the same card becomes an invitation: "Your saga has not begun", plus Play and Training
game buttons.

## Context

- Data: `frontend/src/pages/home/useLastSaga.ts` (T-0478). Do not fetch on your own.
- Style and art to reuse: `ChronicleBook` look (`frontend/src/domains/chronicle/ChronicleBook.tsx:266-283`),
  `KeyMomentStage` art (`frontend/src/domains/game-shell/components/KeyMoments/KeyMomentStage.tsx:196`),
  `FactionPortraitLayer` / `portraitCandidates` (`frontend/src/domains/setup/FactionBackdrop.tsx:35-62`),
  `CircularFactionIcon`. It replaces the old "Recent games" panel (`frontend/src/pages/MainMenu.tsx:104-148`).
  Keep a small "All saves" link to the existing `LoadGameModal`.
- Reference rule: `docs/tickets/ref/TIONLINE_REFERENCE.md` "Lead with our strengths". This card has no
  tionline counterpart. It is ours.
- 12 px floor, z-layers, reduced motion as in T-0472. Depends on T-0478 and T-0472 (same `MainMenu.tsx`).

## Steps

1. `+frontend/src/pages/home/SagaCard.tsx` + `+SagaCard.module.css` — both states (saga / invitation).
2. `frontend/src/pages/MainMenu.tsx` / `MainMenu.module.css` — place the card under the hero and remove the
   old recent-games panel (its "All saves" entry point stays).
3. `+frontend/src/pages/home/SagaCard.test.tsx` — by role: saga state shows the chapter heading, the standings
   list and the "Continue the saga" button (which calls `load`); the null state shows the invitation buttons.
   `frontend/src/pages/MainMenu.test.tsx` stays green.

## Done when

- The home shows your last game as a chronicle cover with portrait, standings and 3 key moments, and Continue
  loads it. Without saves it invites you to start.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/pages
npx vitest --run src/pages src/styles
npm run build
```

## Progress

- Read ticket, `useLastSaga` contract (`frontend/src/pages/home/useLastSaga.ts:72-82,213-309`:
  `{status, saga, loading, loadError, load}`, saga = `{saveName, round, phase, vpsToWin, you,
  standings, chapterTitle, opener, moments, load}`), `ChronicleBook.tsx:266-283` +
  `ChronicleBook.module.css` (gold `#e9c46a`, ink `#e8e0cf`, Georgia chapter title/opener,
  timeline nodes, standings strip), `MainMenu.tsx:108-152` (old RecentGames to replace) and
  `:327-347` (below-hero slot), `portraitCandidates` chain
  (`FactionBackdrop.tsx:35-46`), Transmission's chain-with-fallback pattern
  (`home/Transmission.tsx:137-160`), `KeyMoment` kinds (`keyMoments.ts:29-194`).
- Done: `frontend/src/pages/home/SagaCard.tsx` + `SagaCard.module.css` — loading placeholder
  ("Unrolling the scrolls…", `aria-busy`), empty invitation ("Your saga has not begun" + Play /
  Training, distinct aria-labels so the hero nav locators stay unique), ready cover (portrait
  plate via `portraitCandidates` walking onError → CircularFactionIcon, eyebrow with round/phase,
  `chapterTitle` heading, `quoted`/`attribution` opener, standings list with VP vs `vpsToWin`,
  moment beats with leader/token art from KeyMomentStage captions, big Continue button
  disabled+"Loading…" while `loading`, `loadError` alert, "All saves" link). CSS mirrors
  ChronicleBook (gold/ink, Georgia, double gilt frame, timeline beats) on DS tokens, 12 px floor,
  reduced-motion + responsive rules.
- Done: wired into `MainMenu.tsx` — `useLastSaga({ enabled: !isGuest })` (Router context already
  present), RecentGames/`formatWhen`/`PanelTitle` removed, SagaCard placed under LearnTiles and
  above the DLC section, hidden for guests (saves are HostOnly, like the old panel); orphaned
  panel/save styles removed from `MainMenu.module.css` (Sign-in styles kept). Tests:
  `home/SagaCard.test.tsx` (ready/loading/empty/load-in-flight/loadError/fallback, by role) and
  two MainMenu cases (host invitation, guest no card).
- Done: QA green (see Result). No further steps.
- Attempt 2 (reviewer polish): shared `domains/chronicle/chronicleTokens.css` (`--chronicle-gold`,
  `--chronicle-gold-rgb`, `--chronicle-ink`, `--chronicle-font`, `--chronicle-node-bg`,
  `--chronicle-gold-hi`, `--chronicle-danger`) imported by `ChronicleBook.tsx` and `SagaCard.tsx`;
  both CSS modules swap literals for tokens (ChronicleBook: token swap only, zero visual change).
  Beats become a real Chronicle timeline (spine + gutter nodes, entries fill the row at any count).
  Eyebrow loses the duplicated round; invitation gains an "All saves" button; PortraitPlate resets
  its source index when candidates change; the cover gets a shared 600px min-height so the loading
  placeholder does not jump. Moment captions: new pure `keyMomentCaption` in `keyMoments.ts`
  (strings identical to the stage's), consumed by SagaCard and by the stage caption components.
  Next: tests + QA (`src/pages src/styles src/domains/chronicle src/domains/game-shell/components/KeyMoments`, build).
- Attempt 2 done: tokens extracted and consumed by both modules; beats rebuilt as a timeline
  (spine + 24px gutter nodes carrying the owner's faction icon, entries fill the row at 1–3
  beats, art thumb inside the entry when the stage has one); eyebrow no longer repeats the round;
  invitation has "All saves"; PortraitPlate resets its index on candidate change (beat art state
  likewise); `.cover` carries a shared 600px min-height for ready/invitation/loading;
  `keyMomentCaption` added to `keyMoments.ts` and consumed by SagaCard + all stage caption/scene
  components (strings byte-identical, CRIMSON/RALNEL/OBSIDIAN caption maps deleted from the stage,
  now-unused imports pruned). QA green — see Result → Attempt 2.
- Attempt 3 (reviewer CHANGES_REQUESTED, breachopen-active regression): fixed
  `keyMoments.ts` crimson breachopen-active to `CRIMSON_CAPTIONS.breachignite.text` (HEAD's
  `placed` logic, verified via `git show HEAD:...KeyMomentStage.tsx`); added table-driven
  `keyMomentCaption.test.ts` (31 cases: every kind/variant incl. breachopen active/inactive/null,
  wormhole token/unit, obsidian puppet counts) pinning HEAD's exact strings; `--chronicle-gold`
  now derives from `--chronicle-gold-rgb` in `chronicleTokens.css` (same #e9c46a); SagaCard cover
  floor drops to 400px under the 900px breakpoint (still shared across states). Next: QA.
- Design notes: cover mirrors ChronicleBook (warm dark gradient, gold rules, Georgia display
  title + italic opener with `quoted`/`attribution`, timeline-style moment beats, standings
  like `ChronicleBook` page closing) on DS tokens; portrait plate reuses the shared
  `portraitCandidates` chain and degrades to `CircularFactionIcon`; chapter heading shows
  `chapterTitle` plus round/phase when present; standings list shows icon + name + VP "x / target".

## Result

- `frontend/src/pages/home/SagaCard.tsx` + `SagaCard.module.css` (new): the chronicle cover in the
  ChronicleBook's visual language (warm dark ground, gold glow/rules, double gilt frame, Georgia
  chapter title + italic opener via `quoted`/`attribution`, standings strip, timeline-style moment
  beats). States: `loading` → quiet "Unrolling the scrolls…" placeholder (`aria-busy`, no buttons,
  no invitation flash); `empty` → "Your saga has not begun" + Play / Training game (aria-labels
  "Play a new game" / "Start a training game" keep the hero nav's "Play"/"Training game" locators
  unique); `ready` → portrait plate (shared `portraitCandidates` chain walked on error, degrading
  to `CircularFactionIcon`), eyebrow with round/phase, `chapterTitle` heading (fallback
  "Round N"), opener, standings list (icon + name + VP vs `vpsToWin`, "· You" on your seat),
  up to 3 moment beats (`KeyMomentStage` captions; leader/Custodians-token/wormhole/tether art
  where the stage has it, else the owner's faction icon), big "Continue the saga" (disabled +
  "Loading…" while `loading`, calls the hook's `load`), `loadError` alert, and the small
  "All saves" link into the existing LoadGameModal.
- `frontend/src/pages/MainMenu.tsx` / `.module.css`: `useLastSaga({ enabled: !isGuest })` rendered
  under the Learn tiles (above DLC); the old Recent games panel and its orphaned styles removed.
  Guests get no saga card (saves are HostOnly — same rule as the removed panel). Everything
  T-0472 built is untouched (Transmission hero, Learn tiles, stats, DLC).
- Tests: `home/SagaCard.test.tsx` (7 cases, by role) + two MainMenu cases (host invitation,
  guest no card) in `MainMenu.test.tsx`.
- QA (frontend/, after the final edit): `npx tsc --noEmit -p tsconfig.app.json` — no errors;
  `npx eslint src/pages` — no issues; `npx vitest --run src/pages src/styles` — 122 passed, 0
  failed; `npm run build` — built (only the pre-existing runtime-asset / chunk-size warnings).
  Backend QA skipped (frontend-only ticket). No commits made.
- For the orchestrator: the chapter heading shows `chapterTitle` only ("Round 4") because
  `buildChronicle` titles chapters that way — the ticket's "Round 4 - The Fall of the Barony"
  flavour has no data source in T-0478's shape, so none was invented. Moment beats hide the
  thumbnail to the faction icon when an image 404s at runtime.

### Attempt 2

Reviewer polish (APPROVE 7/10), all seven points:

1. **Shared Chronicle source.** New `frontend/src/domains/chronicle/chronicleTokens.css` defines
   `--chronicle-gold`, `--chronicle-gold-rgb`, `--chronicle-ink`, `--chronicle-font`,
   `--chronicle-node-bg`, `--chronicle-gold-hi`, `--chronicle-danger` on `:root` with the book's
   original literal values. `ChronicleBook.module.css` swaps every palette/Georgia literal for
   the tokens (its local `--gold`/`--ink` are now aliases over them — token swap only, zero
   visual change); `SagaCard.module.css` drops its copied literals the same way. Both TSX files
   import the tokens file (`ChronicleBook.tsx` gained the one-line side-effect import so the
   variables actually load — the only change there).
2. **Beats as a real timeline.** The 3-column card grid is gone: beats now stack on the book's
   spine (`::before` gold gradient, 34px gutter) with 24px gutter nodes holding the owner's
   `CircularFactionIcon` (feather when no faction is known), art thumb inside the entry when it
   exists. Entries fill the row at 1, 2 or 3 beats (no fixed `repeat(3)`).
3. **Round shown once.** The eyebrow is now just "Your saga · <Phase>"; the round stays in the
   chapter heading. Test asserts "Round 4" occurs exactly once.
4. **Invitation "All saves".** The empty state gains the same small "All saves" button as the
   ready cover (covers "saves exist but none readable"), wired to the LoadGameModal; tested.
5. **PortraitPlate reset.** `useEffect(() => setIndex(0), [candidates])`, the FactionBackdrop
   pattern; the beat art state resets on image change the same way.
6. **Loading height.** `.cover` carries `min-height: 600px` for every state, so the loading
   placeholder lands at the ready cover's height (content taller than 600px can still grow the
   ready cover — a static floor cannot match dynamic content exactly).
7. **One caption source.** New pure `keyMomentCaption(moment, names)` in
   `domains/game-shell/components/KeyMoments/keyMoments.ts` returns the stage's exact
   eyebrow/title/detail strings per kind (name lookups injected, so the file stays pure).
   Consumed by SagaCard's beats and by every stage caption/scene component (Hero, Fracture ×2,
   Breakthrough, Custodians, Converter, Wormhole, Tether, Crimson, RalNel, Obsidian, Ocean);
   the stage's three caption maps were deleted. Rendered strings are unchanged — the full
   KeyMoments suite (incl. cabalFx/breakthrough/obsidian/weld stage tests) passes unmodified,
   which is the behaviour-change guard.

Files beyond attempt 1, per the reviewer's extended scope: `domains/chronicle/chronicleTokens.css`
(new), `domains/chronicle/ChronicleBook.module.css` (token swap), `domains/chronicle/ChronicleBook.tsx`
(import line), `domains/game-shell/components/KeyMoments/keyMoments.ts` (helper),
`KeyMomentStage.tsx` (caption consumption + unused-import prune).

QA (frontend/, after the final edit): `npx tsc --noEmit -p tsconfig.app.json` — no errors;
`npx eslint src/pages src/domains/chronicle` — no issues (also ran eslint on the two touched
KeyMoments files — clean); `npx vitest --run src/pages src/styles src/domains/chronicle
src/domains/game-shell/components/KeyMoments` — 372 passed, 0 failed; `npm run build` — built
(8009 modules; only the pre-existing runtime-asset / chunk-size warnings). No commits made.

### Attempt 3

Reviewer CHANGES_REQUESTED (8/10) addressed:

- **SHOULD_FIX (crimson breachopen-active).** Fixed in `keyMoments.ts`: the active branch now
  reads `CRIMSON_CAPTIONS.breachignite.text` ("All systems that contain active breaches are
  adjacent") instead of breachopen's own empty `caption.text` — exactly HEAD's `placed` logic
  (verified with `git show HEAD:.../KeyMomentStage.tsx`: `side === "active" ? CRIMSON_CAPTION.breachignite.text : "Inactive: it does not link systems yet"`).
- **NIT 2 (caption pin test).** New `keyMomentCaption.test.ts`: 31 table-driven cases over every
  kind and variant (hero ±resolvers, custodians, fracture roll/Al'raith, breakthrough ±resolver,
  converter ±names, wormhole token placed/moved + unit-carried, tether placed/moved, tide
  card/no-card, dive, icon, ralnel both fx, obsidian 0/1/3 puppets, crimson every fx incl.
  breachopen active/inactive/null-side, signature), asserting HEAD's exact eyebrow/title/detail.
- **NIT 3 (phone floor).** `SagaCard.module.css`: under the 900px breakpoint `.cover` min-height
  drops 600px → 400px, still shared by ready/invitation/loading (no jump).
- **NIT 4 (one gold source).** `chronicleTokens.css`: `--chronicle-gold-rgb` is now the single
  source and `--chronicle-gold: rgb(var(--chronicle-gold-rgb))` derives from it (233 196 106 =
  #e9c46a exactly, so ChronicleBook renders identically).

QA (frontend/, after the final edit): `npx tsc --noEmit -p tsconfig.app.json` — no errors;
`npx eslint src/pages src/domains/chronicle src/domains/game-shell/components/KeyMoments` — no
issues; `npx vitest --run src/pages src/styles src/domains/chronicle
src/domains/game-shell/components/KeyMoments` — 403 passed, 0 failed (372 + 31 new caption
cases); `npm run build` — built (only the pre-existing runtime-asset / chunk-size warnings).
No commits made.

## Out of scope

- Hook logic (T-0478), backend (T-0477), the Chronicle modal itself.
