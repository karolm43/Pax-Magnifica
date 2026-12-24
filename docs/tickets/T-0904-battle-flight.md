---
id: T-0904
title: Battle flight - ships with mass, thrusters, formations and a war sun that comes through a real wormhole
status: review
owner: designer
scope: frontend
created: 2026-12-24
---

## Goal

In the space battle the ships have mass. They speed up, coast and brake with their thrusters; the fleet arrives and holds together in
formation; in a volley the fighters fly real attack runs. A capital ship is felt when it arrives, and the war sun comes out of a wormhole
that looks good. One finished version in the real battle window, no variants.

## Context

- Spec, binding: `docs/plans/battle-flight.md` (decisions 1-10, "Flight and interface", testing decisions).
- User, 2026-12-24: "I want to feel the mass and the realism of the ships, Newton's first law, inertia, but also a sci-fi mood"; "they make
  quick moves that end sharply"; "the engines are very static"; "the fighters fly at random, there is no formation when they enter"; "when bigger
  ships enter I want to feel it"; "ships can turn in 2D, they probably should, for variety, fighters above all"; on three variants:
  "let them make one proper version, Newton, drill and fight, all of it is cool".
- Three rounds failed on taste: T-0031 (too much rotation, comical, slow), T-0041 (fast dashes), T-0154 (erratic, then orbits). Read their
  goals first. Tone: `docs/ANIMATIONS.md`, "Tone rule".
- **Starts on a state that contains T-0877.** It changes `flightDirector.ts`, `flightMath.ts`, `patrols.ts`, `formationLayout.ts` and `BattleFleet.tsx`
  (unit tables in the corners, field behind the hand). The line numbers below are from `main` at `b341c8e0`.
- In `frontend/src/domains/battle/`:
  - `patrols.ts` between volleys; `manoeuvres.ts` volley, victory, wrecks; `flightMath.ts` frame, limits, seeds;
  - `flightDirector.ts` keyframes, plume (`burnOf` `:106`, follows speed today), `setHold` / `setHover`, `emerging`;
  - `fleetEntry.ts` with `fleetFly`, `emerge*`, `portalOpen` in `BattleOverlay.module.css` (`:416-482`, `:3231-3338`): entrance;
  - `shipRetreat`, `warpStreak` (`BattleOverlay.module.css:2942-3095`): retreat;
  - `BattleFleet.tsx`: `.hull` (`:449`) carries sprite, nozzles and plume; hit points and name plate are outside it, so the hull can turn alone.
    Entrance sounds `:905-920`. Nozzles stand still while the director flies (`BattleOverlay.module.css:772`).
  - `BattleVolley.tsx`: shots; `onHull` pulls the muzzle to the shooter's centre, which now also has an angle.
- Faction entrances are timed from `--arrive-at`, war sun parts from `--emerge-clear`; they must still meet their ship when the entrance changes.
- The entrance and the retreat are CSS on `transform`, the flight is `translate` / `scale` of the director. The hand-over between them must not jump in
  place, speed or angle.
- Sound: `battleSound.ts`. The user delivers `assets/extra/sfx/battle/warSunArrive-1.<ext>`; the backend lists the folder by itself.
  Until the file is there the battle plays `warSunEnter`. The map (`WarSunGates.tsx`) keeps `warSunEnter`.

## Steps

1. Baseline: record entrance, 20 s of quiet, a volley, a loss and a retreat; frame times of 28 v 22 ships (quiet, volley).
2. Motion model, in the pure files: thrust, coast and counter-thrust with limits per hull class, and an angle. Plume and thrusters are
   driven by the thrust.
3. Quiet and entrance: the fleet as a formation (spec, decisions 2, 6 and 10).
4. War sun and wormhole (decision 7), with its sound and the braking rumble of the other capital ships (decision 8).
5. Volley: attack runs behind the centre column, recoil, hits (decisions 5 and 10, "Flight and interface").
6. Wrecks and retreat (decision 9); picking ships (decision 4).
7. Watch everything yourself at normal speed and fix it before you hand over: sharp stops, ships that fly backwards without a reason, a plume
   against the physics, ships over the interface, tilted hit points, a jump between entrance and flight.
8. **Stop: the user judges the running battle.** Give the command and the saves in `## Result`. Tests and reviews come after the yes.
9. After the yes: tests of the spec ("Testing decisions"); update the outdated comments ("NO heading" and "never behind it" in `flightMath.ts`, "No ship
   turns" in `BattleOverlay.module.css`), the row "Space combat" in `docs/ANIMATIONS.md`, and the source of the new sound in `assets/extra/sfx/battle/SOURCES.md`.

## Progress

- Tools in `%TEMP%\opencode\t0904` (not in the repo): `seeds.py` (scenes `fsun`, `fsuns`, `fbig`, `fhits`, `floss` in `saves/t0867/`),
  `run.mjs` + `rec.mjs` + `steps/*.json` (fresh save, recording, frame times), `serve.mjs old|new` (vite of `5eb062e1` / of the worktree).
- `warSunArrive-1.ogg` copied to `assets/extra/sfx/battle/` of the worktree (28.6 s; speech 0-3.3 s, swell 9.5-12 s, strongest 16.5-17.5 s).
- Design: every ship is one simulated body with limited thrust (`flightBody.ts`); entrance, quiet, volley, wreck and retreat only give it
  orders. Ground troops keep the old tracks (`groundMoves.ts`).
- Written, types and lint green (tests that pin the old numbers are red on purpose until the yes): `flightBody.ts` (body), `wingPath.ts`,
  `patrols.ts` (quiet), `manoeuvres.ts` (volley, victory, wreck, entry course), `flightDirector.ts`, `fleetEntry.ts` (timeline),
  `warSunEntry.ts` + `WarSunArrival.tsx/.module.css` (wormhole, one clock), `battleSound.ts` (`playWarSunArrival`), thruster layers in
  `BattleFleet.tsx` (`data-jet`) and CSS. Next: watch recordings (`fhits`, `fsun`, `fsuns`, `floss`, `fbig`) and fix, then frame times.
- 2026-12-24, after user feedback "the wormhole is too flat": wormhole rebuilt as a funnel (`wormholeArt.ts` paints it once, `WarSunArrival.tsx/.module.css` move it, path of the sun in `warSunEntry.ts`); shots in `%TEMP%\opencode\t0904\wormhole` (`old-*`, `new3-*`, `new-two`). Fixed: a side without a war sun cut the shared sound (`BattleFleet.tsx`, `cameThrough`), first word cut by the mount, a wiped fleet vanished for one long render (`useBattleFx.ts`, layout effect), early roll now hurries the sun from the release of the button (`gunsOut`, `BattleOverlay.tsx`). Checked: sound cases, volley, wrecks, withdrawal at 2560. Next: picking, 1920 and 1366, frame times old v new (`run.mjs old|new fbig ... fps --fps`), then `## Result`.
- 2026-12-24, checked: picking (28 ships at 1920 and 1366: `translate` 0, `rotate` none, each on top for the click); probe every 100 ms at 2560, 1920 and 1366 with a tall (`fbig`) and a short (`fhits`) column: only fighters cross the column area and none is slow there; one finding, a fighter over a unit table in 2 samples at 1366 (`fbig`), OPEN.
- Frame times, 28 v 22 without a barrage (new seed `fcalm`, `seeds2.py`), 2560x1440, uncapped, median frame old > new: entrance 3.2 > 1.8 ms, quiet 3.0 > 2.4 ms (3 runs each); VOLLEY 11.0 > 13.5 ms, mean 17.8 > 25.5 ms, p99 242 > 503 ms (5 interleaved runs, CPU load 4-48%): OVER the 10% limit, OPEN. Not the planning (absent from the profile), not `will-change` (tried, no gain). Running: `ab.ps1` > `ab.txt` (old / new / no thruster flames / no hull and flame animation).
- 2026-12-24, user decision: only the owner's roll hurries the war sun (`sunsHurry`, `warSunEntry.ts`; `awaitSuns`, `useBattleFx.ts`; point 8 of the plan). Done. The user ended the checking round: the rest is in `## Result`, "Open".

### Step 9 (2026-12-24, after the user's yes)

- Attempts 1 to 3 are finished; see `## Result`. No preview server runs, nothing is committed.

### Round 2 - the user's verdict of 2026-12-24

"the ships do not glide onto the screen, it is not smooth, they seem to jump at the start; the war sun does not come in after the
announcement, the pause is too long; the portal seems to open twice; the fighters are the worst: they fly like one blob, one object instead
of single ships, and they turn too fast, it does not feel like fighters."

### Round 2 - result

Step 8 again: the user judges the running battle (`node scripts/ui_refactor_dev.mjs fsun --reset --port=5285`; also `fsuns`, `fbig`).

- **Fighters.** Cause: a wing had ONE path, every fighter was fixed to a slot of a turning V, and the hull could turn at 6.5 rad/s. Now every
  fighter has a course of its own, planned once: lines and arcs that fit its speed (`fighterPath.ts`, replaces `wingPath.ts`). In a volley each
  has its lane, depth, run past the target and break-away side (`sortie`, `aimOf` in `manoeuvres.ts`); in the quiet they change place one by one
  (`looseWing`, `patrols.ts`). Turns 1.6 rad/s in the quiet, 2.3 in an attack; the hull limit is 3.2, only a hit throws a fighter round faster.
- **Entrance.** Two causes. (1) Every new piece of flight began a few ms after the frame being drawn and had no backward fill, so for one frame the
  ship stood in its slot: at the start, and at every change of plan (`play`, `flightDirector.ts`). (2) The clock started while the window was still
  being built, and the CSS entrance ran until the director took over. Now the fleet waits unseen beyond the edge until three short frames in a row,
  at most 1.5 s (`started`, `BattleFleet.tsx`). Also: 0.8 s of path in reserve, so a busy page leaves no ship standing.
- **Pause.** 3.45-13.45 s of the sound are left out in playback (`SKIP`, `battleSound.ts`); opening 1.5 s, exit 3.7 s after the last word
  (`WAR_SUN`). With a war sun the capital ships land by 6.5 s. The owner's roll now cuts at most the first 4.2 s.
- **Portal.** Cause: the bent space swelled up at 9.5 s, vanished at 12.6 s and the portal opened at 15 s, which is a first opening to the eye. Now one
  movement leads into the opening (`lensOpen`). With suns on both sides, a choice of ships hurried only one of them; now both (`sunsRush`).
- Checked in `fsuns` at 2560x1440, every frame logged: no ship first seen inside the screen, no jump in the entrance and the first 12 s (84 before
  the fix), one opening and one collapse per sun, both sides together. `tsc`: no error outside the old tests; `eslint`: clean.
- Not checked: how the blend of the sound SOUNDS (the times are logged, nobody has listened), a roll in the middle of the opening, `fbig` with 28
  ships, 1920x1080. Frame time of the volley was over the limit before this round and was not measured again. Tests: step 9.

## Done when

- The user accepts the battle in the running game.
- The plume is dark while a ship coasts, braking shows on the bow, turning on the sides; no ship stops dead.
- Every fighter is a ship of its own: it arrives, waits, attacks and comes home on its own course and in its own time, in a loose wing. It
  turns by flying a curve, nose along its flight path; never on the spot, never a wing turning as one body.
- Every ship glides in from beyond the edge of the screen and brakes in one movement, without a jump.
- The wormhole opens about 1.5 s after the last word of the warning and the sun is out about 3.7 s after it; one opening for each sun.
- Fighters and escorts arrive first, then every capital ship on its own; the controls of the battle work from the first moment.
- No ship is drawn over the centre column, dice, HP bars or unit tables, and none fires, stops, turns or dies behind the column, at 2560x1440,
  1920x1080 and 1366x768, with a short and a tall column.
- While the viewer picks ships, all are in place, nose to the enemy, and can be clicked.
- A hit is felt: a fighter, a cruiser and a dreadnought hit by the same shot react plainly differently, along the line of the shot, and
  recover on their thrusters.
- A volley takes as long as before; hits land on their targets at the planned time.
- 28 v 22 ships: frame times within 10 % of the baseline in every phase; the numbers are in `## Result`. WAIVED for the volley (user decision
  2026-12-24): about +20 % is accepted, because a battle this large will not happen in play.
- Ground combat and reduced motion are unchanged.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/battle
npx vitest --run src/domains/battle src/pages
```

Playwright only if the ticket changes what a spec clicks in the battle.

## Out of scope

- Combat results, dice, backend, layout of the battle window (T-0877), ship sprites and ship sizes, ground combat, flights on the map.
- Screen shake at an arrival (the user is not convinced), new sounds other than the one the user delivers.

## Result

The user accepted the look on 2026-12-24. Step 9 and both reworks are done. The one open item of
"Done when", the volley frame time, was accepted by the user the same day.

### Attempt 3

The look does not change, so there are no new screenshots; nothing was measured again.

1. An arrival is `done` when everybody is in place, with or without a war sun, and not while a sun is still on its way (`over`, `BattleFleet.tsx`).
2. The warning starts anew only while nobody has heard it (`heard`, `WarSunArrival.tsx`). Hidden and opened again, scene, sound and `sunsAt` keep the
   old clock; the sound goes on from there as one voice.
3. The next pieces are spread over 0-400 ms EARLIER (`SPREAD_MS`, `flightDirector.ts`). The reserve now also covers the tick (80 ms) by which a piece is
   laid late, so `SPARE_MS` holds for every ship. The price: pieces are laid somewhat more often.
4. The growth of a ship ends before its piece is laid: no needless animation.
5. All timers of `useVolley` end with the window: the queued volley, the watch for the sun, and also the one that clears a finished volley.
6. One type, `Sides<T>` in `flightMath.ts`; `SunsAt` is gone.

| Broken | Red in |
|---|---|
| 1 a normal end is never done / done while the sun is on its way / done only with a war sun | `fleetEntry.test.tsx` |
| 2 the warning starts over | `fleetEntry.test.tsx` |
| 3 spread to both sides / tick not in the reserve | `flightDirector.test.tsx` |
| 5 timers not cleared / watch not cleared | `useVolley.test.ts` |

The new tests really unmount and mount again after 250 ms with a fresh key: in the first second, with the wormhole open, after the normal end, and
without a war sun. Point 4 has no test of its own. Hide and Return was not tried in the running game.

**QA.** `tsc` and `eslint src/domains/battle`: clean. `vitest src/domains/battle src/pages`: 809 tests passed; the two `fx*Views` files still fail to load (CRLF).

After the reviews: the 7 raw colours of the wormhole (`WarSunArrival.module.css`, `.tsx`) are design tokens or mixes of them. Six colours moved by at
most 11 of 255 per channel (one blue channel in an orange glow by 19), too little to see, so there is no screenshot. The baseline of
`BattleOverlay.module.css` went from 927 to 908. The test `t-0904-again` is gone, and Hide and Return during a rush has a test (red without the guard
on `rushMs`). QA with `src/styles` added: `tsc` and `eslint` clean, 877 tests passed, only the two `fx*Views` files fail to load (CRLF).
Not counted by the guard and unchanged: the pixel palettes `SPACE` and `FORGE` in `wormholeArt.ts` are number triples for the canvas.

### Attempt 2

Rework after both reviews: A1-A11 are fixed, frame time round B is done and stopped as ordered.

**Decided by the user (2026-12-24): the slower volley is accepted, because a battle this large will not happen in play. No more performance
work.** 28 v 22, 2560x1440, frame rate uncapped, old and new build in turns, 5 runs each;
median of the runs, range in brackets:

| Scene | Median frame old > new | 95th percentile old > new | Frames over 16.7 ms old > new |
|---|---|---|---|
| `fcalm` | 10.6 [4.9-10.8] > 12.9 ms [3.5-13.8] (+22 %) | 25.5 > 32.5 ms | 8.7 > 21.1 % |
| `fbig` | 10.6 [7.3-11.2] > 12.7 ms [12.5-14.9] (+20 %, before +90 %) | 25.5 > 34.8 ms | 9.9 > 22.6 % |

- Found in the trace of `fbig`: about 720 of 830 ship animations held a ship STILL; the browser styled each of them in every frame. A ship or hull
  that does not move within a piece is now set once (`STILL_PX`, `STILL_DEG`, `fly` in `flightDirector.ts`).
- Also done: flames with half the keyframes and none for a lone spark, pieces no longer laid all in one tick, free space worked out once per ship
  and field (`freeSpace`), one pose per unit in `inTheOpen`.
- What is left (traces of `fbig`, noisy): per frame style 5.7-7.8 v 2.6-2.8 ms, GPU 11-18 v 8 ms, 31-38 turning hulls v 0. The planner is no longer
  visible in the CPU profile. The longest stalls are in both builds and outside this ticket (map context, `domSignals`, hand dock).
- What the rest would cost in looks: hulls that do not turn and thrusters that stay dark during a volley. With both off, `fcalm` was near the old
  build in the traces of step 9. Nothing smaller was tried.

**Findings**
- A1 A restored entry counts as over for good (`done`), so a quick second mount neither breaks nor replays anything.
- A2 `useWarSunArrival` is a hook now and stages after the director has read the formation. The fault was hidden most of the time: the list of sounds
  staged the scene a second time.
- A3 No second speed any more: scene and sound count from one `zero`, also when a choice of ships hurries the sun.
- A4 The due time of the war suns belongs to the window (`sunsAt`), not to the director. Without a director the shots at a lone sun wait, and with
  other ships beside it nobody aims at the sun in its wormhole (`sunless`).
- A5 `sync` gives every ship the thrust of the new field. A6 CSS entrances, flight and sounds count from `arrival.at` (`lead`).
- A7 An empty side is silent, and its test now fails if it is not. A8 The test reaches a place lower than the enemy's table.
- A9 Tests for the skip and blend, a late join, one voice for two suns, replacing and stopping.
- A10 "4 dmg" is one line at all three sizes. At 1920 the table filled its corner, so its columns stand closer there (4 px instead of 8).
  A long name with several tags can still take a second line.
- A11 The formation is a stacking context of its own, the gate has `z-index: 1`; `enemyOf` is gone; `clamp` and `smooth` come from `flightMath.ts`;
  audio nodes and the listener are released.

**Anti-vacuity.** Each line was broken on its own, the named file went red, the line was restored.

| Broken | Red in |
|---|---|
| A1 restored entry not marked as over | `fleetEntry.test.tsx` |
| A2 the sun stages before the director reads the formation | `fleetEntry.test.tsx` |
| A3 scene at 1.6x after a rush | `fleetEntry.test.tsx` |
| A4 due time only with a director | `fleetEntry.test.tsx` |
| A4 the volley does not wait | `useVolley.test.ts` |
| A4 the sun in its wormhole is a target | `battleVolley.test.tsx` |
| A5 old thrust after a resize | `flightDirector.test.tsx` |
| A6 CSS clock without the lead | `fleetEntry.test.tsx` |
| A7 an empty side plays the engines | `fleetEntry.test.tsx` |
| A8 own low place allowed everywhere | `manoeuvres.test.ts` |
| A9 no skip / no fade / two voices / no stop | `battleSound.test.ts` |
| A11 listener or node left behind | `battleSound.test.ts` |
| Round B: a still ship is animated | `flightDirector.test.tsx` |

**QA.** `tsc` and `eslint src/domains/battle`: clean. `vitest src/domains/battle src/pages`: 802 tests passed; `fxGeometryViews.test.ts` and
`fxSheetsViews.test.ts` still fail to load (CRLF in this worktree, left alone as agreed). No Playwright suite was run.

**Not checked in the running game** (tests only): A1, A4 without a director, A5, and how the released sound ends by ear.

**Screenshots:** `%TEMP%\opencode\t0904\rec\r2-<2560|1920|1366>-3-open`, `-3b-out`, `-5a-wrecks` and `r2-1366-volley-4a`-`4c` (`fbig`). `r2-1920-3-open` was
taken a moment before the opening; `3b-out` shows the open wormhole at that size.

### Step 9 (first attempt; frame times and QA are replaced by Attempt 2)

**The volley is slower than the limit of 10 %.** 28 v 22, 2560x1440, frame rate uncapped, old and new
build in turns; mean over the runs of the median frame:

| Scene | Old | New | Runs each |
|---|---|---|---|
| `fcalm`, volley | 10.1 ms | 12.6 ms (+26 %) | 4 |
| `fbig`, volley | 8.0 ms | 15.2 ms (+90 %; very uneven, old 3.5-10.6, new 13.2-18.1) | 3 |

- 95th percentile: `fcalm` 23 > 33 ms, `fbig` 26 > 48 ms. `fbig` waiting for a choice: 2.2 > 1.9 ms.
- One cause found and fixed: every thruster of every ship had a running animation, also the dark ones (`fly`, `flightDirector.ts`). A new formation
  is also measured in one pass now (`measureHulls`, `BattleFleet.tsx`). No clear gain in the frame time: `fcalm` was 11.0 > 13.5 ms before.
- What is left, from traces of `fcalm`: main thread 13.8 > 16.4 ms per frame, of that style 3.0 > 4.3 and script 2.1 > 2.9. With the turning of
  the hulls and the flames switched off the new build is close to the old one, so the rest is mostly the price of ships that turn and burn.
- Ruled out: flight planning, `will-change`, the layer of the hit points, leaving out turns under 0.7 degrees.
- `fbig` was not traced; its larger gap is not explained.

**Found and fixed in step 9**
- A fighter without room for its curve slid to its new place and turned on the way. It now always flies a curve, a tighter one if needed (`looseWing`, `patrols.ts`).
- 29 % of the hits in simulated volleys landed on a fighter behind the centre column, so the explosion lay over the panel. Such a shot now goes to the
  enemy nearest in height that is in the open; time and roll stay (`inTheOpen`, `manoeuvres.ts`).
- Fighters and wrecks over a unit table (`fbig`): the height of a ship's own place was allowed over the whole field (`aboveTable`, `flightMath.ts`).
  Probe every 100 ms: 1920x1080 none; 1366x768 two single samples, 1 and 4 px at the corner of a table.
- A course over the edge of the field stopped the ship at once; it brakes now (`within`, `flightBody.ts`).

**Checked in the running game**
- Roll in the middle of the opening (`fsun`): one sound, the scene runs on. Reduced motion: everybody in place, no wormhole, no running animation.
- Reload in the entrance: fleet in formation, no wormhole, no sound. A lone war sun as the only target: first shot at 7.6 s of the scene, the sun is out at 7.0 s.
- StrictMode: by tests only (ships, wormhole, sounds, timers).

**Tests.** New `flightBody.test.ts`; `manoeuvres`, `flightDirector`, `fleetEntry` and `warSunEmergence` rewritten for the new model, with the hurry rule.

### Anti-vacuity (break, red, restore, green)

Each line was broken on its own, the named file went red, the line was restored; after that all 490 battle tests were green.

| Broken | Red in |
|---|---|
| `inTheOpen` left out | `manoeuvres.test.ts` |
| fighter slides instead of its curve (`patrols.ts`) | `manoeuvres.test.ts` |
| course goes on over the edge (`flightBody.ts`) | `manoeuvres.test.ts` |
| dark thrusters animated | `flightDirector.test.tsx` |
| `sunsHurry`: the opponent counts / with a bot owner both count | `warSunEmergence.test.tsx` |
| `awaitSuns`: shots at a lone sun do not wait | `warSunEmergence.test.tsx` |
| a roll in the opening rewinds the scene | `fleetEntry.test.tsx` |
| a reload plays the entrance again | `fleetEntry.test.tsx` |

**QA.** `tsc` and `eslint src/domains/battle`: clean. `vitest src/domains/battle src/pages`: 787 tests passed, 2 files failed to load: `fxGeometryViews.test.ts` and
`fxSheetsViews.test.ts`. Not from this ticket: neither they nor `frontend/scripts/fx-*.mjs` were changed. Likely cause: this worktree has those scripts with
CRLF after the `#!` line, the main checkout has LF. No Playwright suite was run.

**Docs.** Row "Space combat" in `docs/ANIMATIONS.md`; `warSunArrive-1` in `SOURCES.md`. The outdated comments were gone already.

**Screenshots:** `%TEMP%\opencode\t0904\rec\final-<2560|1920|1366>-*.png`: `1-entrance`, `2-quiet`, `3-open` and `3b-out` (wormhole), `4a`-`4c-volley`,
`5a` / `5b-wrecks`, `6-picking`. The `3*` shots were taken before the fix of the shots behind the column.

### Steps 1-8

**See it** (in `C:\Users\Karol\Desktop\pax-game-screen-proto`, then "Start space combat"):

```bash
node scripts/ui_refactor_dev.mjs fsun --reset --port=5285
```

| Save | Shows |
|---|---|
| `fsun` | one war sun of yours against a bot: warning, wormhole, volley |
| `fsuns` | war suns on both sides |
| `ftwo` | two war suns of yours |
| `fbot` | the bot owns the war sun |
| `fhits` | strong fire: hits on a fighter, a cruiser and a dreadnought |
| `floss` | many losses of yours: picking ships, retreat |
| `fbig` / `fcalm` | 28 against 22, with / without an anti-fighter barrage |

**War sun.**
- Sound and scene run on one clock (`WAR_SUN`, `warSunEntry.ts`): round 2 changed the times, see "Round 2 - result".
  Other battle sounds step back for the warning and the exit only (`DUCKS`, `battleSound.ts`). The sound plays once, also with two suns.
- Wormhole rebuilt after "too flat": a funnel seen at an angle, its near rim lies over the sun, the stars bend round it, the sun grows
  from a small dark point.
- Who may hurry the sun: point 8 of `docs/plans/battle-flight.md`. A hurried scene jumps to 4.2 s, the sun leaves 2.8 s later.
- Checked once in the running game (`fsun`, 2560x1440): the bot rolled first, scene and sound ran on (7.8 s to 12.5 s of the file, no jump);
  then the owner rolled and the scene went to 14.6 s at once.
- Also fixed: after a slow frame the sun ran up to 0.7 s behind its sound (`WarSunArrival.tsx`, `seek`).
