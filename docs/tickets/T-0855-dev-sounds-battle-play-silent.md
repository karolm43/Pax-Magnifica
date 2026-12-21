---
id: T-0855
title: /dev/sounds Battle and map Play buttons are silent
status: done
owner: builder
scope: frontend
created: 2026-12-21
---

## Goal

On `/dev/sounds` every Play button in the "Battle and map" section is audible (sample file when present, synth
fallback otherwise), from the very first click, exactly as the same sound plays in a game.

## Context

- User report 2026-12-21: the Battle and map sounds on `/dev/sounds` do not play.
- Page: `frontend/src/pages/DevSoundsPage.tsx:332-380` (`BattleSection`: `preloadBattleSounds()` on mount, Play
  calls `unlockAudio()` then `playBattleSound(name)`). The UI section uses `playSynth` (`:48-60`), which waits for
  `ctx.resume()` because "a first click races resume" - the battle Play does not.
- Engine: `frontend/src/domains/battle/battleSound.ts` - `muted` from `localStorage["battle.sound.muted"]`
  (`:133-135`, set by the in-game battle mute), `audio()` -> `sharedAudioContext()` (`:177-179`),
  `preloadBattleSounds` (`:229-249`, returns early without a context), `playBattleSound` (`:481-514`), `output()`
  (find which channel/volume it uses).
- Hypotheses to check first (diagnose, do not guess): (1) battle mute flag set in localStorage silences the dev
  page; (2) the context is suspended / not yet created on mount so preload never runs and the first play races
  resume; (3) `output()` routes into a channel whose volume is 0 or not connected outside a game; (4) the
  `/bot/battle/sounds` fetch fails on the dev server.

## Steps

1. Reproduce in a test (fake AudioContext) and, if possible, in the dev server; record the root cause in
   `## Result`.
2. Fix in `DevSoundsPage.tsx` (and `battleSound.ts` only if the root cause is there, without changing in-game
   behaviour): Play waits for resume like `playSynth`; if the battle mute flag is on, the page shows it with a
   button to unmute (the dev page must not silently respect a hidden mute).
3. `frontend/src/pages/DevSoundsPage.test.tsx` - a test that fails before the fix (e.g. suspended context or mute
   flag set -> Play still reaches the audio graph / shows the unmute control).

## Done when

- Every Battle and map Play is audible on the first click on a fresh tab of the dev server.
- In-game battle sound behaviour unchanged (`src/domains/battle` tests green).
- Anti-vacuity: the new test fails with the fix reverted.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/pages src/domains/battle
npx vitest --run src/pages src/domains/battle
```

## Out of scope

- New battle sounds or levels; the UI candidates work (T-0851..T-0854).

## Result

Root cause (diagnosed, hypotheses 1+2 confirmed in code; 3+4 ruled out):

1. **Hidden battle mute (primary, silence for every sound):** `playBattleSound` early-returns when the
   persisted `localStorage["battle.sound.muted"]` flag is set (`battleSound.ts:482`), and `/dev/sounds`
   never showed it. The flag is easy to have set: the in-game battle mute (`BattleOverlay`) or
   `/dev/unit-hardware`, which calls `setBattleMuted(true)` on mount of its sections
   (`DevUnitHardwarePage.tsx:1411` etc.) and never unsets it. UI/voice/music sections ignore that flag,
   so only Battle and map went silent - matching the report.
2. **Suspended-context race on the first click:** Battle Play called `unlockAudio()` (fire-and-forget
   `resume()`) and immediately `playBattleSound()`, scheduling audio into a still-suspended context.
   The UI section's `playSynth` already waits for `ctx.resume()` for exactly this reason; the battle
   Play did not.
3. Ruled out: `output()` routes through a positive-gain node (`MASTER * channelVolume("effects")`,
   defaults > 0) into a compressor bus connected to `destination`, usable outside a game. Ruled out:
   `/bot` is proxied to the backend in `vite.config.ts`, and even a failed `/bot/battle/sounds` fetch
   degrades to the synth fallback (`loadSampleIndex` resolves `{}`), so it cannot silence everything.

Fix (`DevSoundsPage.tsx` only; `battleSound.ts` unchanged, in-game behaviour untouched):

- New `playBattle()` mirrors `playSynth`: `unlockAudio()`, kick `preloadBattleSounds()`, then wait for
  `ctx.resume()` when suspended before calling `playBattleSound(name)`.
- `BattleSection` reads `isBattleMuted()` and, when muted, shows a status line ("Battle sounds are
  muted (the in-game battle mute)…") with an **Unmute battle sounds** button that calls
  `setBattleMuted(false)` and hides the banner; the page no longer silently respects the hidden mute.

Changed files: `frontend/src/pages/DevSoundsPage.tsx`, `frontend/src/pages/DevSoundsPage.test.tsx`,
this ticket.

QA (in `frontend/`):

- `npx tsc --noEmit -p tsconfig.app.json` - exit 0.
- `npx eslint src/pages src/domains/battle` - exit 0.
- `npx vitest --run src/pages src/domains/battle` - 65 files, 695 tests passed.

### Anti-vacuity

Tests were added before the fix (production change absent = reverted state) and run:

- `waits for the suspended context to resume before playing a battle sound` - FAILED pre-fix:
  `playBattleSound` was called synchronously into the suspended context
  (`expect(playBattleSound).not.toHaveBeenCalled()`).
- `shows an unmute control when battle sounds are muted and clears the flag on click` - FAILED
  pre-fix: `getByText(/Battle sounds are muted/)` found nothing (`DevSoundsPage.test.tsx:197`).

After the fix both pass, and the full `DevSoundsPage.test.tsx` run is 11/11 green.

Skipped: live dev-server click-through (fake-AudioContext tests cover both paths instead, per step 1
"if possible"); no backend QA (frontend-only change).

### Attempt 2 rework

Merged `playSynth`/`playBattle` into one `playWhenReady(action)` (unlock, resume if suspended, then
the action) used by both UI Play (`playRecipe`) and battle Play (`playBattleSound`); dropped the
redundant `preloadBattleSounds()` call from the click path (mount effect and `playBattleSound` itself
already preload) and the redundant `aria-label` on the Unmute button (its text is the accessible
name). The "Fix" bullet above describing `playBattle()` is superseded by this. QA re-run green:
`tsc` exit 0, `eslint src/pages src/domains/battle` exit 0, `vitest --run src/pages src/domains/battle`
65 files / 695 tests passed. Anti-vacuity from attempt 1 still applies (same tests, unchanged).
