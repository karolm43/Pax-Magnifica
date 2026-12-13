---
id: T-0472
title: Home screen "Transmission" hero - a cinematic faction broadcast with real voice lines
status: done
owner: designer
scope: frontend
created: 2026-12-13
---

## Goal

The main menu opens on a galactic broadcast, our own idea (user decision 2026-12-13: no Mecatol ring, nothing
borrowed from tionline.app's hero). A full-width faction portrait fills the hero with a slow cinematic camera
drift (Ken Burns). A channel label reads "INCOMING TRANSMISSION · THE EMIRATES OF HACAN". The faction quote
resolves letter by letter like a decoded message, with its author underneath. A "Play transmission" button
plays one of the faction's real voice clips. ◀ ▶ "change channel" with a short static/scanline cut moves to the
next faction, and the channel also changes by itself every ~12 s while idle. Over the broadcast, on the left,
sit our title, a one-line pitch, Play (primary), Training game, and a small row of real stats. Below the hero
come the "Your saga" card (T-0479) and three big Learn tiles: Rules, Faction Codex, How a round works.

## Context

- Visual reference: `docs/tickets/ref/TIONLINE_REFERENCE.md`. Use only its "Lead with our strengths" rule and
  the global rhythm notes. **Do not** build a hex ring, a Mecatol centrepiece or anything from their hero.
- Our material:
  - portraits `frontend/public/faction_portraits/<id>.png` (31 files cover all 33 lore keys; Keleres
    variants share one) via `portraitCandidates` / `FactionPortraitLayer`
    (`frontend/src/domains/setup/FactionBackdrop.tsx:35-62`)
  - quotes + authors in `FACTION_LORE` (`frontend/src/entities/lore/factionLore.ts`; every faction has a
    quote and lore, e.g. `letnev` `:253-255`, `firmament` `:368-370`)
  - portrait staging in `frontend/src/domains/setup/GameIntro.tsx:333` and
    `frontend/src/domains/game-shell/components/KeyMoments/KeyMomentStage.tsx:196`, for the cinematic feel
  - voice playback already exists: `hasVoice`, `sayVoice(faction, category)` and `sayTransmission()` in
    `frontend/src/shared/audio/voices.ts:44,98,112` (manifest `audioManifest.ts`, clips
    `assets/voices/<faction>/` incl. battle/joke/special and `assets/voices/transmissions/transmission1-8.mp3`).
    Use `sayTransmission()` as the channel-change sting and `sayVoice` for "Play transmission". Respect the
    existing volume settings (`frontend/src/shared/audio/audioSettings.ts`); never autoplay. Mind that
    `MenuMusic.tsx` already plays on the menu, so do not fight it.
- Current menu: `frontend/src/pages/MainMenu.tsx` (brand `:207-214`, nav `:216-283`, recent games
  `:104-148`, profile `:154-175`, DLC tile `:285-293`, footer `:302-311`) + `MainMenu.module.css`. Every
  action stays reachable. Recent games become the saga card in T-0479, so leave `:104-148` in place here.
- Style: Ambroise Firmin titles, Handel Gothic labels, orange→gold accent, DS tokens
  `frontend/src/ds/tokens.css`. z-layers from `frontend/src/styles/zIndexVariables.css`. 12 px floor
  (`frontend/src/styles/minFontSize.test.ts`).
- Motion is CSS only. `prefers-reduced-motion` gives a static portrait, the quote shown at once and no
  auto-advance. Audio plays only on a click, never automatically.
- Tiles route to `/rules` (already a page, `frontend/src/main.tsx:123-136`), `/codex` and `/round` (routes
  from T-0480).
- Missing portrait or clip files are expected (`AGENTS.md`). The hero degrades to `CircularFactionIcon` on a
  dark nebula gradient, and the play button hides when the faction has no clip.
- No dependency; first designer slot.

## Steps

1. `+frontend/src/pages/home/Transmission.tsx` + `+Transmission.module.css` — the broadcast: channel label,
   portrait drift, decode-in quote (accessible text present from the start; the animation is decorative and
   `aria-hidden`), play button, ◀ ▶ buttons with an `aria-label`, idle auto-advance paused on hover/focus.
2. `+frontend/src/pages/home/LearnTiles.tsx` + css — 3 tiles with art from existing assets.
3. `frontend/src/pages/MainMenu.tsx` / `MainMenu.module.css` — new hero layout with the nav and actions over
   it; the stats row shows real numbers only (playable factions, lobbies on the network, saved games).
4. `+frontend/src/pages/home/Transmission.test.tsx` — by role: channel label shows a faction name; "Next
   channel" changes it; the quote text is in the document; the play button calls `sayVoice` (mocked); under
   reduced motion no auto-advance. `frontend/src/pages/MainMenu.test.tsx` stays green.

## Done when

- The home screen opens on the broadcast: portrait drift, decoded quote, a real voice clip on click, channel
  switching, our fonts and accent.
- Nothing from tionline.app's hero is reproduced. All old menu actions work. No text below 12 px.

## Progress

- Read: ticket, MainMenu.tsx/.module.css + test, FactionBackdrop (portraitCandidates/FactionPortraitLayer/useFactionAccent), factionLore (FACTION_LORE/getFactionLore), voices.ts (hasVoice/sayVoice/sayTransmission/loadVoices), AudioDirector (loadVoices only mounted in game), motionPolicy (useReducedMotion), tokens/zIndexVariables, StartScreen (100vh overflow-hidden root; factions query already cached), useLobby (useLobbies/useSaves shapes).
- Decisions: Transmission takes `factions?: FactionInfo[]` (MainMenu passes useFactions data; fallback channels derived from FACTION_LORE keys with quotes). Voice button picks first available of special→battle→joke after `loadVoices()`; channel-change sting `sayTransmission()` only on manual prev/next (auto-advance stays silent, never autoplay). Quote a11y: visually-hidden full quote + aria-hidden per-letter decorative decode layer present from start. Layout: MainMenu becomes a scroll container; hero = first viewport (Transmission absolute behind left content), Recent games + DLC move below the hero with LearnTiles (saga slot for T-0479), footer stays last. Stats only from real data (factions length, lobbies count when network query returned, saves count for host).
- Done: Transmission.tsx/.module.css (channels from factions prop or FACTION_LORE fallback, portraitCandidates chain + CircularFactionIcon fallback, Ken Burns drift, static cut, sr-only full quote + aria-hidden letter decode, special→battle→joke voice after loadVoices, sayTransmission sting on manual change only, 12 s idle auto-advance paused on hover/focus, off under reduced motion), LearnTiles.tsx/.module.css (/rules, /codex, /round Links, existing portrait art), Transmission.test.tsx (role queries, mocked voices, fake-timer auto-advance + reduced-motion case).
- Next: rework MainMenu layout/CSS (hero scroll container, pitch, stats); run QA.
- Done: MainMenu.tsx/.module.css reworked — `.layout` scroll container, `.hero` (100svh, Transmission behind, scrim, brand+pitch+nav+stats left, ProfileChip top-right in hero), `.below` (LearnTiles, RecentGames panel in the saga slot, DLC section), footer last with border/background; stats from useFactions/useLobbies(network only)/useSaves, real values only. Transmission overlay moved bottom-right so it never covers the nav. Watch: JSX indent inside hero (eslint), MainMenu.test episodes with new queries (factions/lobbies) unsettled in jsdom.
- Next: QA — tsc, eslint src/pages, vitest src/pages src/styles, build.
- Done: QA all green (tsc, eslint src/pages, vitest src/pages src/styles 90 passed, build). Status set to review; see ## Result.
- Attempt 2 (user feedback): the opaque Transmission nebula background covered the original menu art. Original source found: `StartScreen.module.css` `.root` — `url("/static/extra/main_menu.jpg") center/cover` under two dark gradients (+ vignette), served by the backend from `assets/extra/` (unchanged by attempt 1; Transmission's own solid background hid it). Fix: Transmission root goes transparent (alpha glows only) so `main_menu.jpg` shows through; portrait moves LEFT anchored (art is composed left), fading right via mask; menu column (title/pitch/nav/stats) moves RIGHT with mirrored hover/scrim; quote/label/controls go bottom-left over the faded portrait; Ken Burns made subtle with left/bottom origin so no left-edge gap. Profile chip moves to the hero top-left corner.
- Attempt 2 done: Transmission root transparent (alpha glows only) so StartScreen `.root`'s `/static/extra/main_menu.jpg` shows through; portrait left-anchored with rightward+bottom gradient-mask fade; subtle Ken Burns (origin left bottom, scale 1.06→1.12, translate only left/up — no left-edge gap); quote/label/controls bottom-left. MainMenu column renamed `.menuColumn`, moved to the right grid column with mirrored brand/logo/nav hover/divider/scrim; profile chip top-left. No test changes needed (behaviour/roles unchanged).
- Next: QA — tsc, eslint src/pages, vitest src/pages src/styles, build.
- Attempt 2 QA green (same four commands: tsc/eslint clean, 90 tests passed, build OK). See `### Attempt 2` under ## Result.
- Attempt 3 QA green after final edit (tsc/eslint clean, 96 tests passed, build OK). See `### Attempt 3` under ## Result.
- Attempt 4 (user feedback after commit b72566af; status back to review): measured `faction_portraits/*.png` — 27/31 are exactly 1792×2400 (aspect 0.747); outliers arborec .74, muaat .712, cabal .837, titans .88, deepwrought 1.072; alpha bboxes fill the canvas (x≈full, bottom 1.0, top 0–0.23). Standardise on one frame: height = hero height, `aspect-ratio: 1792/2400`, `object-fit: cover`, `object-position: center top` (muaat alone `center bottom` in one small map — its narrower canvas crops the top headroom instead of the feet). Also: shuffled channel order per mount (Fisher–Yates via Math.random; tests stub it), "Play transmission" replaced by a small speaker-icon button by the channel label, controls pinned (fixed-height bottom-anchored overlay + min-height quote box, incl. narrow strip), stable pause label with aria-pressed, separate hover/focus pause flags, pause toggle hidden under reduced motion, controls flex-wrap.
- Next: implement, test, QA after final edit.
- Attempt 4 QA green after final edit (tsc/eslint clean, 97 tests passed, build OK). See `### Attempt 4 (user feedback after commit)` under ## Result.
- Attempt 5 (user feedback on 6831e855): randomness must be invisible — order seeded ONCE (useRef lazy seed from the first channel list; later bases are reordered by the stored ids, never reshuffled) and no shuffle UI exists. Portraits: actually viewed all 31 PNGs (two contact sheets, temp) + measured bboxes — figures fill the canvas edge-to-edge (heads at canvas top for firmament/yin/empyrean wings/naalu fan/mentak gun/yssaril spear; deepwrought is a small central figure in a wide canvas; nekro a small drone at y≈0.23–0.77 with a beam; cabal/titans/muaat full-bleed). Attempt-4 `cover` + scale-1.12 Ken Burns cropped exactly those edges. New framing: `object-fit: contain` in a box at 94% of hero height (bottom-anchored headroom), zoom 1.0→1.05 about left-bottom origin (whole figure stays in frame at max zoom, desktop and 330px strip), fade mask unchanged. No per-faction focal exceptions needed under contain (letterboxing of the wide outliers is anchored by the default left-bottom position — see Result).
- Next: implement, test (rerender stability), QA after final edit.
- Attempt 5 QA green after final edit (tsc/eslint clean, 98 tests passed, build OK). See `### Attempt 5` under ## Result.
- Attempt 6 (reviewer APPROVE 9/10, two fixes): (1) seed only from the real faction list — new `ready` prop on Transmission (MainMenu passes `!factionsLoading`); while not ready it renders a neutral placeholder (label only, no portrait/quote) and seeds nothing, so the first faction shown is the head of the seeded order and can never swap on data arrival. Test covers loading→arrival→rerender. (2) stale `scale ≥ 1.06` comment at Transmission.module.css:43-44 updated to the 1→1.05 keyframes. StartScreen untouched.
- Next: QA after final edit (tsc, eslint src/pages, vitest src/pages src/styles).
- Attempt 6 QA green after final edit (tsc/eslint clean, 99 tests passed). See `### Attempt 6` under ## Result.
- Attempt 3 (reviewer CHANGES_REQUESTED): (1) narrow <1100px — hero becomes a flex column in flow: Transmission root turns into a 330px strip (position:relative) on top, menu column below it, so quote/◀▶/Play can never sit under the full-height column; (2) persistent Pause/Resume auto-advance toggle (`aria-pressed`, WCAG 2.2.2) + test; nits: LearnTiles drops aria-label for aria-describedby to the blurb; `.belowRow` single child spans full width; tests for hover/focus pause, portrait→CircularFactionIcon fallback, MainMenu stats + 3 Learn links; hero JSX reindented; raw colours swapped to DS tokens where an equivalent exists (legacy warm palette rgb(252 162 43) has no exact token — kept). FactionPortraitLayer not adopted (see code comment in BroadcastPortrait): it needs a full FactionInfo (lore-fallback channels have none), returns null when exhausted (need CircularFactionIcon degrade), and its setup-stage entrance/float animations fight the Ken Burns wrapper; the shared `portraitCandidates` chain is still reused.
- Next: QA after final edit — tsc, eslint src/pages, vitest src/pages src/styles, build.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/pages
npx vitest --run src/pages src/styles
npm run build
```

## Out of scope

- The saga card (T-0479), pages behind the tiles (T-0480..T-0483), the lobby browser and room.
- New art or audio files.

## Result

Files changed:

- `frontend/src/pages/home/Transmission.tsx` + `.module.css` (new) — broadcast hero:
  channel label ("Incoming transmission · <faction>"), portrait via
  `portraitCandidates` (own → hero leader → icon) with `CircularFactionIcon`
  fallback on the nebula gradient, Ken Burns drift, static/scanline cut on
  channel change, decode-in quote (visually-hidden full text present from the
  start + `aria-hidden` letter layer) with author, prev/next channel buttons,
  "Play transmission" (`loadVoices()` on mount; first available clip of
  special→battle→joke via `sayVoice`; hidden when the faction has none),
  `sayTransmission()` sting on manual channel change only, ~12 s idle
  auto-advance paused on hover/focus and off under `prefers-reduced-motion`
  (static portrait, quote at once, no static cut). Motion is CSS-only; text
  floor respected; z-layers from `zIndexVariables.css`.
- `frontend/src/pages/home/LearnTiles.tsx` + `.module.css` (new) — Rules
  (`/rules`), Faction Codex (`/codex`), How a round works (`/round`) tiles with
  existing faction-portrait art (gradient fallback on missing files).
- `frontend/src/pages/home/Transmission.test.tsx` (new) — by role: channel
  label shows a faction, Next/Previous change it (with sting), quote text in
  the document, Play calls mocked `sayVoice("hacan", "special")`, button
  hidden without a clip, fake-timer auto-advance at 12 s, no auto-advance
  under reduced motion.
- `frontend/src/pages/MainMenu.tsx` + `.module.css` — scroll-container layout:
  full-viewport hero (Transmission behind; brand, pitch, existing nav with all
  actions, and a real-stats row over it; profile chip top-right), below-hero
  section with LearnTiles, the untouched Recent games panel (saga slot for
  T-0479) and the DLC section; footer last. Stats show only real values:
  playable factions (`useFactions`), network lobbies (`useLobbies`, network
  mode only, once returned), saved games (host). Every pre-existing menu
  action is unchanged and reachable.

QA (in `frontend/`, all green):

- `npx tsc --noEmit -p tsconfig.app.json` — no errors.
- `npx eslint src/pages` — no issues.
- `npx vitest --run src/pages src/styles` — 11 files, 90 tests passed
  (incl. the unchanged `MainMenu.test.tsx` and new Transmission tests;
  pre-existing React act/router stderr warnings only).
- `npm run build` — built successfully (pre-existing chunk-size warnings).

Skipped: no visual/browser pass (no backend run in this ticket); screenshots
were not part of the QA contract. Deviations/decisions for the orchestrator:
(1) the transmission sting plays only on manual prev/next — auto-advance is
silent so audio never autoplays; (2) voice category order special→battle→joke
(ticket named `sayVoice` but no category); (3) quote/controls sit bottom-right
under the portrait so they never cover the left menu column; (4) Recent games
and the DLC section moved below the hero (saga slot), footer stays last.

### Attempt 2

User feedback: the menu's original background graphic had disappeared, and the
portrait art is composed for the LEFT side with buttons on the RIGHT.

- Original background restored: it was never removed from the code — it lives in
  `frontend/src/pages/StartScreen.module.css` `.root`:
  `url("/static/extra/main_menu.jpg") center / cover no-repeat` under a dark
  linear gradient, an accent radial, and the vignette `::before` (backend-served
  from `assets/extra/`). Attempt 1's opaque nebula background on Transmission
  `.root` (solid `linear-gradient(...)` base) covered it. Transmission's root is
  now transparent with only additive alpha glows, so `main_menu.jpg` shows
  through the hero again, blended with the portrait.
- Layout flipped (`Transmission.module.css`, `MainMenu.module.css`, one class
  rename in `MainMenu.tsx`): portrait anchored left (`left: 0`, flex-start,
  `object-position: bottom left`) with a rightward gradient-mask fade
  (`linear-gradient(to right, #000 52%, transparent 97%)`, plus a soft bottom
  mask composited like `FactionBackdrop`) so the figure melts into the menu art.
  Ken Burns is subtler and gap-proof: `transform-origin: left bottom`, scale
  1.06→1.12, translate only left/up, so the left edge never opens. The menu
  column (renamed `.left` → `.menuColumn`) moved to the right grid column:
  brand/logo right-aligned (origin right, rule gradient flipped), nav
  right-aligned with mirrored accent border/hover slide/divider, stats
  right-aligned; the dark scrim (`hero::before`) flipped to the right edge.
  Quote, channel label, Play transmission and ◀ ▶ controls moved to the
  bottom-left over the faded portrait, clear of the right-hand buttons.
  Profile chip moved from top-right to top-left (the right corner now belongs
  to the title block). Narrow screens (≤1100 px) stack to one column as before.
- Behaviour unchanged: same channels, decode quote, voice-on-click, manual
  sting, 12 s idle auto-advance, reduced-motion static/no-advance. No test
  changes were needed.
- QA re-run (all green): `npx tsc --noEmit -p tsconfig.app.json` clean;
  `npx eslint src/pages` clean; `npx vitest --run src/pages src/styles`
  11 files / 90 tests passed; `npm run build` built (pre-existing chunk-size
  warnings). Still no visual/browser pass (no backend run in this ticket).

### Attempt 3

Reviewer CHANGES_REQUESTED addressed; the attempt-2 layout is unchanged
(portrait left fading right, buttons right, `main_menu.jpg` visible).

- SHOULD_FIX 1 (narrow overlap): below 1100 px the hero is now a flex column
  and Transmission's root becomes a 330 px strip in normal flow
  (`position: relative` in its own media query) with the menu column below it
  — the quote/◀▶/Play controls can no longer sit under the full-height
  `.menuColumn`. `MainMenu.test` additionally asserts the transmission
  controls are enabled and outside the Main-menu navigation (jsdom has no
  layout, so the overlap itself is covered by this structural change).
- SHOULD_FIX 2 (WCAG 2.2.2): persistent "Pause auto-advance" /
  "Resume auto-advance" toggle in the transmission controls
  (`aria-pressed`), independent of the transient hover/focus pause. Tests:
  paused ⇒ no advance after 3×12 s, resume restarts the timer; hover
  (mouseOver/mouseOut) and focus (focusIn/focusOut) pause/resume covered too.
- NIT 3: `BroadcastPortrait` keeps its own small chain on top of the shared
  `portraitCandidates` — deliberately not `FactionPortraitLayer`: that
  component needs a full `FactionInfo` (lore-fallback channels have only
  id/name/leaders), returns `null` when exhausted (we must degrade to
  `CircularFactionIcon`), and its setup-stage entrance/float animations plus
  `--portrait-w` sizing fight the Ken Burns wrapper. Reason recorded in the
  component comment. New test walks the whole candidate chain by failing
  each `<img>` and asserts the circular icon fallback.
- NIT 4: LearnTiles links drop the `aria-label` override; the blurb is now
  referenced with `aria-describedby` (visible text names the link).
- NIT 5: `.belowRow > :only-child` spans the full row, so the DLC section is
  not trapped in the narrow first column when Recent games is absent (guest).
- NIT 6: raw colours in the new/changed CSS replaced with DS tokens where an
  equivalent exists (`--ds-cta-rgb`, `--ds-yellow-4`, `--ds-page` via
  color-mix). The legacy warm palette `rgb(252 162 43)` / `#ffd34a` in the
  pre-existing MainMenu rules has no exact DS token and was kept.
- NIT 7: tests added — pause toggle, hover pause, focus pause, portrait
  fallback to `CircularFactionIcon`, MainMenu stats row + the 3 Learn tile
  links (`/rules`, `/codex`, `/round`), transmission controls outside nav.
- NIT 8: hero JSX in `MainMenu.tsx` reindented to match the section nesting.
- QA run after the final code edit (all green): `npx tsc --noEmit -p
  tsconfig.app.json` clean; `npx eslint src/pages` clean;
  `npx vitest --run src/pages src/styles` — 11 files / 96 tests passed;
  `npm run build` built (pre-existing chunk-size warnings). No
  visual/browser pass (no backend run in this ticket).

### Attempt 4 (user feedback after commit)

Ticket was committed as b72566af (`status: done`); set back to `review` for
this attempt per instruction.

- Random faction order: the channel list is Fisher–Yates shuffled once when
  built (per mount; the menu's factions query is cached/stable), so the
  opening channel is random and ◀ ▶ / auto-advance walk that shuffled order.
  Tests inject `Math.random` (identity shuffle by default; a dedicated test
  with `random() = 0` proves the swapped order).
- Speaker button: the "Play transmission" text button is removed. A small
  speaker-icon button now sits by the channel label
  (`aria-label="Play <faction> voice line"`), plays the same clip on click
  only, and hides when the faction has no clip. Tests updated by role.
- No jumping controls: the overlay is a fixed-height (240–320 px),
  bottom-anchored flex block packed to its end, and the quote box reserves
  `min-height: 108px` bottom-aligned — the ◀ ▶ / pause row (last child) is
  pinned regardless of quote length. The ≤1100 px strip uses the same rule
  (`height: calc(100% - 28px)` inside the 330 px strip). Controls wrap.
- Pause polish (reviewer nits): the toggle label is now stable
  ("Pause auto-advance", only `aria-pressed` changes, with a firmer plate
  when pressed); hover and focus pauses are separate flags; the toggle is
  hidden under reduced motion (no auto-advance there anyway).
- Portrait framing standardised: measured all `faction_portraits/*.png` —
  27 of 31 are exactly 1792×2400 (aspect 0.747); outliers arborec 0.74,
  muaat 0.712, cabal 0.837, titans 0.88, deepwrought 1.072; alpha bboxes fill
  the canvas width and reach the bottom, tops at 0–23%. One frame for all:
  `.portraitBox` at hero height with `aspect-ratio: 1792 / 2400`,
  `object-fit: cover`, `object-position: center top`. The single focal
  exception lives in one map (`FOCAL_POSITION` in Transmission.tsx): muaat
  alone gets `center bottom` because its narrower canvas would crop its feet
  under `center top`. Left anchor, rightward fade mask and gap-free Ken
  Burns (origin left-bottom) are unchanged.
- QA run after the final code edit (all green): `npx tsc --noEmit -p
  tsconfig.app.json` clean; `npx eslint src/pages` clean;
  `npx vitest --run src/pages src/styles` — 11 files / 97 tests passed;
  `npm run build` built (pre-existing chunk-size warnings). No
  visual/browser pass (no backend run in this ticket) — portrait framing was
  verified from the measured file dimensions/bboxes, not screenshots.

### Attempt 5

User feedback on 6831e855: the shuffle must be invisible (random order only),
and the portraits are still cropped — look at the files, mind the Ken Burns
growth. Ticket status set back to `review` while working.

- Invisible randomness: there is no shuffle UI/animation/text (never was) and
  the order is now seeded exactly once. `useChannels` stores the shuffled id
  order in a `useRef` on first sight of a non-empty channel list (in the menu
  the factions are already loaded at mount, so it seeds from the real list);
  every later list — rerender, new array identity, data arriving after a
  lore-fallback first render — is only reordered by those stored ids (new ids
  append in list order), never reshuffled. The first channel shown is simply
  the head of that order; StrictMode double render reuses the same ref seed.
  New test: after Next → Letnev, rerenders (fresh array, changed
  `Math.random`) keep Letnev on screen.
- Portraits inspected as images: all 31 files in
  `frontend/public/faction_portraits/` were viewed on two contact sheets
  (plus the alpha-bbox measurements from attempt 4). The compositions are
  full-bleed: firmament (star-map circle and robed figures) and yin touch the
  canvas top; empyrean's wing tips, naalu's head-fan, mentak's gun,
  yssaril's spear and sardakk's head reach the top/side edges; cabal and
  titans touch the sides; muaat's machine touches top and bottom; deepwrought
  is a small swimming figure with jellyfish in a wide 1.07 canvas; nekro is a
  small drone (y≈0.23–0.77) with a thin beam to the bottom. Attempt 4's
  `object-fit: cover` cropped the side-touching canvases and the 1.12 zoom
  about left-bottom pushed heads/spear/wings out of frame.
- New framing (all factions, no exceptions — see below): the whole portrait
  is shown with `object-fit: contain`, `object-position: left bottom`, in the
  same 1792/2400 box now at 94% of hero height (6% top slack). Ken Burns is
  reduced to scale 1.0 → 1.05 (plus −0.3% vertical) about the left-bottom
  origin: at maximum zoom the image top grows ≈4.7% of hero height into the
  6% slack and the left/bottom edges stay anchored, so head and silhouette
  remain fully in frame at the most-zoomed moment — on the desktop hero and
  in the ≤1100 px strip (94% of 330px leaves 20px slack vs ≈16px growth).
  Wider-than-box canvases (deepwrought, cabal, titans) letterbox inside the
  box and sit left-bottom by the default position; narrower ones (muaat,
  arborec) fill the height. Exceptions needed: none — the attempt-4
  per-faction focal map (`muaat: center bottom`, a `cover` workaround) was
  removed because `contain` needs no focal points; this is recorded in the
  CSS comment at `.portraitBox`.
- QA run after the final code edit (all green): `npx tsc --noEmit -p
  tsconfig.app.json` clean; `npx eslint src/pages` clean;
  `npx vitest --run src/pages src/styles` — 11 files / 98 tests passed;
  `npm run build` built (pre-existing chunk-size warnings). No
  visual/browser pass in the running app (contact sheets were inspected
  instead of screenshots).

### Attempt 6

Reviewer APPROVE (9/10) on attempt 5; two small fixes before commit.

- Seed only from the real faction list: `Transmission` gained a `ready`
  prop (default true). While `ready` is false it renders a neutral
  placeholder — the "Incoming transmission" label alone, no portrait, quote
  or faction name — and `useChannels` seeds nothing and returns no channels.
  `MainMenu` passes `ready={!factionsLoading}` from `useFactions`
  (StartScreen untouched). The seed is taken on the first ready render from
  the real list, so the first faction shown is the head of the seeded order
  and can never be replaced when data arrives or on later rerenders (later
  lists are still only reordered by the stored ids). New test: loading →
  placeholder with no faction → factions arrive → first channel is the
  seeded head and stays put across rerenders (even with a changed
  `Math.random`). `MainMenu.test` now seeds the factions query so the hero
  is ready there, as in the gated app.
- Stale comment fixed: `Transmission.module.css` drift comment now describes
  the actual `kenburns` animation (scale 1 → 1.05, −0.3% vertical, left-bottom
  origin) instead of the old "scale ≥ 1.06" wording.
- QA run after the final code edit (all green): `npx tsc --noEmit -p
  tsconfig.app.json` clean; `npx eslint src/pages` clean;
  `npx vitest --run src/pages src/styles` — 11 files / 99 tests passed.
  (`npm run build` was not in this attempt's QA list.)
