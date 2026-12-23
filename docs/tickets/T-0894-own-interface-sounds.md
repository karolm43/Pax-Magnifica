---
id: T-0894
title: The game gets its own quiet interface sounds, one sound per action, the old sets and synth go
status: done
owner: builder
scope: mixed
created: 2026-12-23
---

## Goal

The interface sounds like a well-made app: a light dry tick on ordinary clicks, a soft drop when something changes (switch,
confirm, game event), and never two sounds for one action. The user judged these exact sounds by ear and approved them
("1, a bit quieter, and it is good"). Nothing of the rejected sets, the old synth "beeps" or their tools stays behind.

## Context

- Decisions: `docs/UI_DECISIONS.md` section (k). The approved files are ready in `docs/tickets/ref/ui-sounds/` (14 WAV files, about 210 KB,
  with their generator). They are our own work, rendered from code: no licence question. **Do not re-tune, convert or re-level them.**
- Why the old ones annoyed: pure tones of 500-600 Hz played as little melodies, a hover sound on every clickable element, and a
  window sound on top of the click that opened it.
- Engine: `frontend/src/shared/audio/uiSounds.ts` (roles 21, `playUi` 115, `CLICKABLE` 167, `soundForClick` 195, `soundForHover` 226, listeners 238),
  `audioEngine.ts` (`playFile` 116, `loadBuffer` 93), `audioSettings.ts` (`CHANNEL_TRIM` 78).
- Callers: `frontend/src/ds/overlays.tsx:292-293` (window open / close), `frontend/src/main.tsx:56` (error), `shared/audio/AudioDirector.tsx:116-118`
  with `voiceCues.ts:150-189`, `domains/relics/RelicRevealWatcher.tsx:73`, `domains/agenda/councilMotion.tsx:79-80`,
  `domains/offers/AbilityPrompts.tsx:221`, `BottomHandDock.tsx:522,763,857`.
- Main button = the gold plate, `primary` in `frontend/src/ds/buttonClass.ts` (also the default of `Button`). Gold buttons with their own
  class exist too, for example `GameScreen/StrategyPick.tsx:98` and the middle of `GameScreen/Wheel.tsx`.
- Trap: the kit's `Switch` (Base UI, `ds/forms.tsx:132`) may send a second click to a hidden input, and a click on its label is
  forwarded. A native checkbox already has its new `checked` value in a capture listener; `aria-checked` still has the old one.
- To delete: the DEV sets C1-C3 and candidates of T-0851..T-0853 and T-0870, rejected for interface **and battle** on 2026-12-23. The shipped
  battle samples, their synth fallback, faction voices and music stay exactly as they are.
- Line numbers are from 2026-12-23.

## Steps

1. Move the 14 files to `assets/extra/sfx/ui/` and the generator to `+scripts/render_ui_sounds.py`; remove `docs/tickets/ref/ui-sounds/`.
2. `frontend/src/shared/audio/uiSounds.ts`: the roles are exactly the 14 file names. `playUi` plays `/static/extra/sfx/ui/<role>.wav`; a file that fails is
   silent. Files are decoded when the listeners are installed, so the first click is not late. Every play varies its rate by at most 2 %.
   Old `relic` calls play `tech`, old `transition` calls play `activate`; the per-call gains (0.65, 0.7, 0.75, 0.6) go, the levels are in the files.
3. Same file, what a click plays, first match wins: `data-sound`; cancel-like label -> `close`; switch or checkbox -> `toggleOn` / `toggleOff` by the state
   **after** the click, once per click; tab, radio, option, select -> `select`; main button -> `confirm`; everything else -> `click`.
   Hover plays only on enabled main buttons. The main-button test is one helper next to `buttonClass`; gold buttons with their own class get
   `data-sound="confirm"` and count as main buttons for hover.
4. One action, one sound: `ds/overlays.tsx` plays nothing. `AudioDirector.tsx` plays at most one interface sound per batch of new entries, the most
   important one: `turn`, `tech`, `activate`, `confirm`, `draw`. Buttons whose success comes back as such a sound are silent on click
   (`data-sound="none"`, hover kept): Activate in `ActivationConfirm.tsx`, the research confirm in `TechnologyOverlay.tsx`, Confirm choice in `StrategyPick.tsx`.
   A refused action still plays `error`. If more buttons double up, list them in `## Result` with what you did.
5. `frontend/src/shared/audio/audioSettings.ts`: `CHANNEL_TRIM.ui` = 1. With the default sliders this is the approved loudness, about 4 dB under the audition page.
6. Delete `uiSynth.ts`, `uiSynthRecipes.ts`, `uiSoundFiles.ts`, `uiSoundLevels.json`, `soundSets.ts`, `devStorage.ts` and their tests (all in
   `frontend/src/shared/audio/`), `scripts/ui_sounds.py`, `tests/test_ui_sounds_script.py`, the set code in `frontend/src/domains/battle/battleSound.ts`, engine
   exports nobody uses any more, and the keys `ui` and `ui_candidates` of the manifest (`src/api/routers/audio.py`, `audioManifest.ts`). The local folder
   `assets/extra/sfx/ui_candidates/` is already deleted (user decision 2026-12-23); its `.gitignore` line stays as a safety net.
7. `frontend/src/pages/DevSoundsPage.tsx`: "Interface" is a plain list of the 14 sounds with when they play and a Play button; sets, candidates and
   recipe sliders go. Battle, voices and music sections stay.
8. Tests: `frontend/src/shared/audio/audio.test.ts` (rules of step 3, one sound for one click on the kit's `Switch` and on its label, hover on main buttons
   only, batch priority), `frontend/src/pages/DevSoundsPage.test.tsx`, `frontend/src/domains/battle/battleSound.test.ts`, `tests/test_audio.py`, `tests/test_battle_sounds.py`; a test that every role has its
   file in `assets/extra/sfx/ui/`.

## Done when

- A click, a tab, a switch on, a switch off, a confirm and a cancel each give exactly one sound, the one from step 3.
- Moving the mouse over cards, tabs and quiet buttons is silent; over a gold button there is one very short tick.
- Opening or closing a window adds nothing to the click; activating a system, researching and picking a strategy card give one sound each.
- `git grep` finds no trace of the synth, the sets or the candidates outside `docs/` and `.gitignore`.
- The user approves the loudness in the running game; if needed only `CHANNEL_TRIM.ui` changes. No backend restart is needed to hear it.

## QA

```bash
uv run pytest -q tests/test_audio.py tests/test_battle_sounds.py
uv run ruff check src/api/routers/audio.py tests/test_audio.py
uv run mypy src/api/routers/audio.py tests/test_audio.py
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/shared/audio src/pages src/domains/battle src/ds
npx vitest --run src/shared/audio src/pages src/domains/battle src/ds src/domains/agenda src/domains/relics src/domains/technology src/domains/game-shell
npm run build
```

## Out of scope

- Shipped battle and map sounds, voices, music, new events with a sound, a separate switch for hover sounds.
- The look of any button; `data-sound` attributes only.

## Result

Done (builder, 2026-12-23). The 14 approved WAVs moved byte-for-byte from `docs/tickets/ref/ui-sounds/` to
`assets/extra/sfx/ui/` (SHA-256 before/after compared identical for all 14) and the generator to
`scripts/render_ui_sounds.py`; the ref folder is removed. `.gitignore`: `assets/extra/sfx/ui/` is **not**
hidden — `git check-ignore` exits 1 for it (only `ui_candidates/` stays ignored, as instructed), so the
files can be committed as-is.

What changed:

- `uiSounds.ts` rewritten: `UiSound` is exactly the 14 roles; `playUi(role)` plays
  `/static/extra/sfx/ui/<role>.wav` at a rate varied by at most 2%, a failed/missing file is silent, and
  `preloadUiSounds()` (new `preloadAudioFiles` in `audioEngine.ts`) decodes all 14 when the listeners are
  installed. All per-call gains are gone; `CHANNEL_TRIM.ui` is 1 in `audioSettings.ts`.
- Click rules in order: `data-sound` (unknown/bare values fall through) → cancel label → `close` →
  switch/checkbox → `toggleOn`/`toggleOff` → tab/radio/option/select → `select` → main button →
  `confirm` → else `click`. One `isMainButton` helper sits next to `buttonClass` (primary class,
  `data-sound="confirm"`, or a gold `confirm`-named class). Hover plays only on enabled main buttons;
  `data-sound="none"` silences the click but keeps a main button's hover tick.
- Toggles: a switch/checkbox click is resolved one timer tick after capture (post-click
  `aria-checked`/`checked`) and forwarded duplicates for the same control in that tick are dropped —
  verified end-to-end on the kit `Switch` (control and label each give exactly one sound) and on a
  native checkbox. Cleanup clears pending timers; the `installed` guard keeps StrictMode single.
- One action, one sound: `ds/overlays.tsx` plays nothing on open/close; `AudioDirector` collects the
  batch's UI cues and plays at most one (`pickUiCue`: turn > tech > activate > confirm > draw);
  `phase.start` uses `activate`, the relic reveal uses `tech`, the council ballot uses `activate`.
  `data-sound="none"` on Activate (`ActivationConfirm`), the Research confirm (`TechnologyOverlay`)
  and Confirm choice (`StrategyPick`); the Wheel's gold end-turn seal gets `data-sound="confirm"`.
  A refused action still plays `error` (unchanged `main.tsx`).
- Deleted: `uiSynth.ts`, `uiSynthRecipes.ts`, `uiSoundFiles.ts`, `uiSoundLevels.json`, `soundSets.ts`,
  `devStorage.ts` and their tests, `scripts/ui_sounds.py`, `tests/test_ui_sounds_script.py`, the set
  code in `battleSound.ts` (candidates, `playBattleSetSound`, `forceCurrent`, `refreshBattleSounds`),
  and the `ui`/`ui_candidates` manifest keys (`src/api/routers/audio.py`, `audioManifest.ts`; one stale
  docstring sentence in `battle.py` removed so the grep criterion holds). Shipped battle samples, their
  synth fallback, voices and music are untouched.
- `/dev/sounds` Interface is a plain list of the 14 sounds with when they play and a Play button;
  sets, candidates and recipe sliders are gone. Battle, voices and music sections unchanged.
- `BottomHandDock.tsx`: **corrected in Attempt 2** — the first attempt's claim here was wrong (see
  `### Attempt 2` point 1).

QA (this session):

- `uv run pytest -q tests/test_audio.py tests/test_battle_sounds.py` — 11 passed (includes the new
  every-role-has-its-file test over `assets/extra/sfx/ui/`).
- `uv run ruff check src/api/routers/audio.py src/api/routers/battle.py tests/...` — clean;
  `uv run mypy src/api/routers/audio.py tests/test_audio.py` — clean.
- `npx vitest --run src/shared/audio src/pages/DevSoundsPage.test.tsx src/domains/battle/battleSound.test.ts`
  — 47 passed. Touched-component tests (ActivationConfirm, StrategyPick, Wheel, TechnologyOverlay,
  councilMotion, AbilityPrompts, overlays) — passed.
- `npx eslint src/shared/audio src/pages src/domains/battle src/ds` — clean (one unsafe-assignment in
  the new page test fixed).
- `npx tsc --noEmit -p tsconfig.app.json` — clean at the end (earlier errors were in T-0886's
  `windowStory.ts`, since resolved by that builder; not mine).
- `npm run build` — succeeds (2m46s; only the usual chunk-size warning).
- The QA-folder vitest run (`src/ds src/domains/agenda src/domains/relics src/domains/technology
  src/domains/game-shell`) shows 48 failures, all in T-0886's in-flight reaction-banner files
  (`ReactionPauseBanner`, `HeldPlayBanner`, `reactionPlayables`, `ReactionBannerShell`) plus
  `CouncilMessages` (`TypeError: (tilePositions ?? []) is not iterable`) — another ticket's mid-work
  errors in this shared checkout; noted, not fixed. Every file this ticket touched passes.
- `git grep` for the synth/sets/candidates outside `docs/` and `.gitignore`: no trace (only the kept
  `render_ui_sounds.py` references remain).
- Skipped per test budget: Playwright and the full suite (not in the QA list).

### Anti-vacuity

Production reverted by editing only my own hunks, tests run red, then restored and green:

- `soundForHover` main-button check removed → `soundForHover: enabled main buttons only` failed
  (`expected <button id="plain"> to be null`) and the install hover test failed (`expected 2 to be 1`).
- Toggle deferral removed (immediate capture-time answer) → kit Switch test failed
  (`expected […(2)] to deeply equal ['/static/extra/sfx/ui/toggleOn.wav']` — two sounds, wrong state).
- `UI_CUE_PRIORITY` reversed → `pickUiCue` failed (`expected 'draw' to be 'confirm'`).
- Router `ui` key temporarily restored → `test_manifest_lists_only_audio_files_by_folder` failed
  (`Left contains 1 more item: {'ui': []}`).

After restoring: `audio.test.ts` + page + battle tests 47 passed, backend tests 11 passed.

Open questions: none. Loudness approval in the running game is the user's (only `CHANNEL_TRIM.ui`
would move). No backend restart needed for the frontend; the manifest key removal rides on the next
restart of the running game, which is harmless (the old build is not running this code).

### Attempt 2

Both reviews' points fixed (builder, 2026-12-23):

1. **Two sounds for one click — corrected.** The Attempt 1 claim that "the 60 ms same-sound gap
   absorbs any click+drop overlap" was wrong: the gap is per role, so a gold button's `click`/
   `confirm` never absorbs the separate `drop`. Removed `playUi("drop")` from the banner play path
   (`onPlayCard`) and the HandCard button `onPlay` path in `BottomHandDock.tsx`; `drop` now plays
   only for a real drag-and-drop onto the zone. The banner components themselves were not touched.
   Tests (in `BottomHandDock.test.tsx`, stub tile wired through the real dock handlers with the real
   global listener): button play gives exactly `[confirm.wav]`, drag-and-drop gives exactly
   `[drop.wav]` — complete played-file lists.
2. **Toggle direction from the pre-click state, properly paired.** Direction is now decided at
   capture time from the before-state (`aria-checked` still old on a switch → ON unless "true";
   a native checkbox's already-new `checked` is the direction), so a server-controlled switch
   whose state returns seconds later no longer plays the wrong direction. The kit Switch's hidden
   checkbox is a sibling of the `role="switch"` element (confirmed in the Base UI source), so the
   forwarded click is paired through the shared parent and dropped within 40 ms — pairing, not the
   60 ms role gap. Tests: kit switch, its label, a controlled switch that never updates, a native
   checkbox, and a fast second click (+100 ms) — all asserting the complete played-file list, with
   a controlled monotonic `performance.now` instead of sleeps (the fixed 80 ms order-dependent
   sleep is gone).
3. **Gold buttons with their own class get explicit markers.** Removed the "confirm inside a class
   name" matching from `isMainButton`; gold buttons now carry `data-sound="confirm"` (`MyCard` Play,
   the HandCard Play button — play variant only, the red Discard variant stays an ordinary click —
   and the Wheel's gold next-step cell when `data-next`) and silent gold buttons carry `data-main`
   (StrategyPick's Confirm choice: silent click, hover tick kept; Activate and Research are primary
   plates, so their hover was already kept with `data-sound="none"`). Wheel seal vs. feed: **corrected in
   Attempt 4** — ending the turn does not produce a `phase.start` entry, so the suppression added here
   (`isMyEndTurn` in `voiceCues.ts`) guarded against nothing and is removed.
4. **Tests.** Toggle tests compare complete played-file lists. Added pins: `data-sound="none"` on
   Activate, Research and Confirm choice (plus `data-main` on the last), `data-sound="confirm"` on
   the Wheel seal and the HandCard Play button, and a Modal open/close test asserting zero played
   files.
5. **Leftovers removed** (each grepped first: `channelInput`, `dropCachedBuffers`, `refreshAudioManifest`
   and `uiUrl` had no remaining users): the four exports, their stale mock keys in five test files,
   the orphaned candidate/set/slider/copy CSS in `DevSoundsPage.module.css`, the double import in
   `AudioDirector.tsx`, the orphaned doc comment and redundant condition in `buttonClass.ts`, the
   stale manifest docstring in `audio.py`, the "candidates" test in `tests/test_battle_sounds.py`,
   literal backticks in the `/dev/sounds` note, and the "one file each" test title.
   Noted, not changed (pre-existing, per instructions): the feed's behaviour after a long
   disconnect — entries present at page open are treated as seen, so their sounds are skipped;
   that predates this ticket.

QA (this session): `npx vitest` targeted (audio, DevSoundsPage, battleSound, BottomHandDock,
HandCard, ActivationConfirm, TechnologyOverlay, StrategyPick, Wheel, councilMotion, AbilityPrompts,
overlays, and the four mock-touched preview/codex files) — all passed (86 in the final combined run;
124 in the component batch). `uv run pytest -q tests/test_audio.py tests/test_battle_sounds.py` —
10 passed; ruff and mypy clean. `npx eslint` on the QA list plus touched files — clean.
`npx tsc --noEmit -p tsconfig.app.json` — clean. `npm run build` — succeeds (2m21s, chunk-size
warning only). No Playwright, no full suite (test budget).

#### Anti-vacuity (Attempt 2)

Each fix reverted by editing only my own hunk, tests run red, then restored and green:

- Point 1: restoring `playUi("drop")` in the HandCard `onPlay` path →
  `playing by the gold button…` failed with played files `[confirm.wav, drop.wav]`.
- Point 2: restoring post-click-state reading and dropping the sibling pairing →
  `soundForClick` toggle expectations, the kit Switch test and the server-controlled switch test
  failed (3 failures).
- Point 3: ignoring the explicit markers in `isMainButton` and stubbing `isMyEndTurn` to false →
  the hover test failed (`expected null to be <button id="gold">`) and the `isMyEndTurn` test
  failed (`expected false to be true`).

After restoring: audio tests 37 passed, dock/hand/page/battle batch 86 passed, backend 10 passed.

### Attempt 3

Last normal round (builder, 2026-12-23):

1. **Batch suppression narrowed — corrected in Attempt 4: removed.** This round replaced the
   whole-batch silence of Attempt 2 with `uiCueForBatch`, which left out only a `phase.start` after my
   own hand-over. Its premise was wrong: my end of turn never causes a `phase.start` entry (see
   Attempt 4 point 1).
2. **Pairing-window comment made true, both sides tested.** The comment now says a genuine second
   click *after* the 40 ms window plays its own sound and one *inside* it is treated as the
   forwarded duplicate. Boundary tests on the kit Switch: +39 ms dropped (complete list stays
   `[toggleOn.wav]`), +41 ms plays (`[toggleOn.wav, toggleOff.wav]`).
3. **Banner-row play test added** in `BottomHandDock.test.tsx` (banner files and their tests
   untouched): the dock-test doubles render a real banner row button wired through the dock's
   `onPlayCard`; clicking it gives exactly one sound (`click.wav` with the plain stub of this round,
   `confirm.wav` with the real button's class since Attempt 4). Re-adding `playUi("drop")` on that path
   turns it red (see anti-vacuity).
   Known leftover, not fixed here (pre-existing): a refused switch action shows no `error` sound
   (`useBoardEditor.ts`); it predates this ticket.

QA (this session): `npx vitest --run src/shared/audio/audio.test.ts
src/domains/game-shell/components/BottomHandDock/BottomHandDock.test.tsx` — 64 passed;
`npx eslint` on the changed files — clean; `npx tsc --noEmit -p tsconfig.app.json` — clean (no
T-0886 type errors showing at the end of this session). No build this round (docs/tests/logic-only
per instructions), no Playwright, no full suite.

#### Anti-vacuity (Attempt 3)

- Point 1: removing the caused-by-me exclusion in `uiCueForBatch` → the batch test failed at
  `expect(uiCueForBatch([myEnd, phase], ctx())).toBeNull()` with `"activate"` received.
- Point 3: restoring `playUi("drop")` in `BottomHandDock`'s `onPlayCard` → the banner-row test
  failed with played files `[click.wav, drop.wav]`.

Both restored green (64 passed). The BottomHandDock hunk was re-read around the edit (T-0886 is
active in that file) and restored to its Attempt 2 form.

### Attempt 4 (Opus)

1. **End-of-turn suppression removed.** `isMyEndTurn` and `uiCueForBatch` are gone from `voiceCues.ts` with
   their tests. An automatic phase change is only a `phase_started` fact on the closing entry
   (`src/core/activity.py:2737-2741`); a `phase.start` entry comes only from `/phase/next` and
   `/phase/skip`. `AudioDirector.tsx` collects the interface names in its one loop over `cuesForEntry` and
   plays the `pickUiCue` winner. New `frontend/src/shared/audio/AudioDirector.test.tsx` sends whole batches
   through the mounted director: my end alone = nothing, + my next turn = `turn`, + another player's
   research = `tech`, + a phase started by the host = `activate`, several cues = the top one, once.
2. **The real double: "Skip phase".** `nextPhase` (`/phase/next`) has no caller in the interface. `skipPhase`
   has three buttons, all quiet (`subtle` or a menu row), so `data-sound="none"` and no `data-main`:
   `TurnControls.tsx`, `ScreenMenu.tsx` (its `Item` passes the attribute on) and `StrategyCardPicker.tsx`. All three
   files are outside this ticket's row: attribute only. One test per button in the test file beside it.
   "Skip player" keeps its click: its `turn.next` entry sounds only for the player who gets the turn.
3. **Banner row stub** in `BottomHandDock.test.tsx` has the real `buttonClass("primary", "sm")` and gives exactly
   `[confirm.wav]`. Two tests of that block now play `confirm`, so each runs one second later on a shifted
   `performance.now` (the 60 ms same-sound gap would swallow the second).

Known leftover: a refused "Skip phase" is now silent. The call is a plain `post`, not a mutation, so the
`error` sound of `main.tsx` does not cover it (same cause as the switch in Attempt 3 point 3).

QA: `npx vitest --run` on `src/shared/audio`, `TurnControls.test.tsx`, `ScreenMenu.test.tsx`,
`src/shared/ui/StrategyCardPicker` and `BottomHandDock.test.tsx`: 127 passed; the dock file again after a
lint fix in its test: 24 passed. `npx eslint` on the changed files: clean. `npx tsc --noEmit -p tsconfig.app.json`: clean.
Skipped as instructed: Playwright, full suites. Not run: build, backend checks (no backend change).

### Anti-vacuity (Attempt 4)

- Point 1, with the old `uiCueForBatch` still in place: "my end of turn + a phase started by the host" failed,
  `expected [] to deeply equal [ 'activate' ]`.
- Point 1, with `playUi(cue.name)` per cue in the loop instead of the collected pick: "several cues" failed,
  `expected [ 'confirm', 'activate', 'tech', …(1) ] to deeply equal [ 'tech' ]`.
- Point 2, before the attributes: the "Skip phase is silent on click" test failed in all three files,
  `expected 'click' to be null`.

All green with the changes in place (127 passed).

### Verification (orchestrator, 2026-12-24)

- Both reviews APPROVE after three rework rounds (two by the builder, the last one by Opus, night rule of `QUEUE.md`).
- QA: pytest 16 passed, ruff, mypy, tsc and eslint clean, `npm run build` ok. Vitest on `shared`, `pages`, `battle`, `ds`, `agenda`, `relics`, `technology`,
  `game-shell`, `map`, `offers`, `setup/preview`: 2683 passed, 5 failed. The five are in `CouncilMessages.test.tsx`, come from the uncommitted T-0886 in the same
  checkout (`useActivityContext` in the reaction banners) and are fixed there.
- Known leftover: a refused "Skip phase" or a refused switch gives no `error` sound (plain requests do not pass the global error cue).
