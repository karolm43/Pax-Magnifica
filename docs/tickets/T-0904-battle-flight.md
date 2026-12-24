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
- 28 v 22 ships: frame times within 10 % of the baseline in every phase; the numbers are in `## Result`.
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

Steps 1-7 are finished; step 8: the user judges the running battle. No tests written or run, nothing committed.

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
- Not seen in the game: an opponent's volley at a fleet that is only a war sun (it waits for the sun). For step 9.
- Also fixed: after a slow frame the sun ran up to 0.7 s behind its sound (`WarSunArrival.tsx`, `seek`).

**QA.** `tsc`: no error outside tests; `eslint` on `src/domains/battle` without tests: clean. 53 type errors in four old test files that
use the old model (`manoeuvres`, `fleetEntry`, `warSunEmergence`, `flightDirector`) are left for step 9.

**Frame times**, 28 v 22 (`fcalm`), 2560x1440, median frame: entrance 3.2 > 1.8 ms, quiet 3.0 > 2.4 ms, volley 11.0 > 13.5 ms.

**Open, after the user's yes:**
- Volley frame time in 28 v 22: 13.5 against 11.0 ms, over the 10 % limit; the longest stalls (p99) 503 against 242 ms. The cause is not
  known. Not the flight planning, not `will-change`; runs without the flames or the hull animation were too noisy to tell.
- 1366x768, `fbig`: a fighter over a unit table for a moment (2 samples of a 100 ms probe).
- Not looked at after the rebuild: reduced motion, and a reload in the middle of the entrance.
- Step 9, tests for the hurry rule: opponent first and then the owner; bot owner; suns on both sides; a lone war sun as the only target.
