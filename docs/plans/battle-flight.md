# Battle flight: mass, inertia, thrusters

Status: AGREED decisions 1-10 (user, 2026-12-24). Ticket: T-0904, one finished version in the real battle window. A prototype with
three variants was planned first; the user wants one proper version that joins them (decision 10).

## Problem

The ships in the space battle do not feel like ships (user, 2026-12-24): fast moves with a sharp end, static engines,
fighters that fly at random and without a formation, big ships that arrive like small ones.

Causes in the code (`main`, `b341c8e0`):

- **No mass.** `escortPatrol` (`frontend/src/domains/battle/patrols.ts:297`) sends destroyers and cruisers to a random spot every
  2-4 s in 0.9-1.4 s, with the `dash` easing: full speed after a third of the way.
- **The plume shows speed, not thrust.** `burnOf(vf, vl)` (`flightDirector.ts:106`): a ship that coasts burns, a ship that brakes
  still burns astern. The nozzles have no animation while the director flies (`BattleOverlay.module.css:772`).
- **Fighters circle with a fixed nose.** A wing changes between four orders every 6.6 s and flies orbits, always facing the enemy
  (`patrols.ts:38-41`), so it flies backwards for half of every lap.
- **One entrance for all.** Every ship but the war sun uses `fleetFly`, 3.4 s, ranks 0.32 s apart (`fleetEntry.ts:17-21`).

History, so nobody goes round in circles: T-0031 (too much rotation, "comical", too slow) -> T-0041 (no rotation, fast dashes) ->
T-0154 (dashes erratic, calmer orbits). That is why the user judges the running battle before tests and reviews.

## Decisions

1. **Newton first.** Every move is thrust, coast, counter-thrust. Limited acceleration per hull class; the heavier the ship, the
   slower it starts and the longer it brakes. No move ends with a jump in speed. The plume follows the **thrust**: dark while
   coasting, astern to speed up, bow thrusters to brake, small thrusters on the sides to turn and to slide.
2. **Between the volleys** capital ships hold their station with a slow drift; escorts change place rarely and smoothly; fighters stay
   in a loose wing near the capital ship they cover and change place one by one, each on a curve of its own. No circling on the spot.
   (User, 2026-12-24, round 2: the rigid V looked like one object, not like ships.)
3. **2D rotation is back** (replaces the user decision of 2026-12-04, "nose always to the enemy"). Fighters: nose along the flight
   path, they turn back in a wide arc. Destroyers and cruisers: up to about 25-30 degrees while they move, then nose to the enemy.
   Capital ships: up to about 8-10 degrees, slowly. War sun: none. No spinning on the spot. Hit points, name plates
   and marks stay level. No fake 3D (squeeze, roll, perspective).
4. **Picking ships** (losses and other choices): everybody returns to the place in the formation, nose to the enemy, and stays there.
5. **Volley.** Fighters set out in pairs, spread out, fire in passing, each on its own line at its own target, break away to different
   sides and come home one after the other. They turn by flying a curve whose radius fits their speed. A capital ship is pushed back a little by its own guns. A
   hit pushes and turns its target by a few degrees, thrusters level it out; light ships are thrown, heavy ones barely move. A volley
   takes as long as today.
   - The push goes along the line of the shot, not always straight back as today (`manoeuvres.ts:428-430`), and a hit away from the middle turns the
     hull. Today a fighter is pushed only about twice as far as a dreadnought (26 px against 14 px); the difference must be plain to see.
   - Several hits in one volley add up. The ship drifts on, then its thrusters fire against the drift and bring it back; nothing snaps back.
   - Sustain Damage: the hull takes the blow and stays, with a stutter in the engines. A destroyed ship keeps the push and drifts away as a wreck.
   - A miss moves nobody by force: light ships dodge with their thrusters, capital ships hold their course.
6. **Entrance.** Fighters first, pair by pair, with the escorts; everybody comes from beyond the edge of the screen in one movement,
   and nobody sets out before the window is built. Then the capital ships one by one, slowly, with a long brake on the
   bow thrusters, and the fighters make room. About 8 s in all without a war sun. The controls of the battle work from the first
   moment.
7. **War sun: through the wormhole.** It does not fly in on its engines. It comes out of the wormhole with the speed it already has:
   steady while it passes the opening, then one very long brake into its slot. Its mass shows in what it does to the others: ships near
   the opening are pushed aside a little and steady themselves. The wormhole itself is redrawn (the user asked for a check): today it is
   a dark flat oval with an indigo rim. It opens, strains while the sun passes and collapses behind it.
8. **Sound.** The user delivers a sound of their own for the war sun: `assets/extra/sfx/battle/warSunArrive-1.<ext>`. It is a new event of
   the battle window; the map (`WarSunGates.tsx`) keeps `warSunEnter`. The loudest moment of the file meets the sun leaving the wormhole,
   and the other battle sounds step back for that moment. The other capital ships share one low braking rumble; own sounds come later.
   **Who may hurry the sun** (user decision 2026-12-24): only the owner of the war sun cuts its entrance and its warning short, with their
   combat roll; every viewer sees the same. The opponent's roll alone changes nothing, and the barrage never does. A bot rolls at once, so
   its roll does not count: there the roll of the human opponent hurries the sun, and between two bots both rolls. Suns on both sides share
   one sound and wait for every human owner. When both sides have rolled, the sun always hurries. An opponent who fires early fires at the
   ships that are there; if there is none, the shots wait for the sun, and so do the sun's own shots. A viewer who has to click a ship
   still brings the sun in at once.
   The file begins with a spoken warning that a ship was detected, so it plays from the start of the entrance; the times of the scene are in
   `WAR_SUN` (`warSunEntry.ts`). Source for `SOURCES.md` (step 9): made by the user (2026-12-24).
9. **Ends.** Wrecks keep drifting with the speed they had and turn slowly, engines dead. In a retreat ships turn away and burn at full
   thrust, the heavy ones slowest. Ground combat does not change.

10. **One battle, three layers.** *Newton* is the physics of every ship at every moment. *Drill* is the entrance and the quiet between the volleys:
    the fleet holds together as one body, formations open, close and make room. *Fight* is the volley: the wings carry the scene with long
    attack runs, while the capital ships stand almost still and take the recoil. After the volley the fight settles back into the drill.

**Pause after the warning** (user, 2026-12-24, round 2: "the pause is too long"): the battle leaves out the quiet middle of the sound (3.45 s to
13.45 s, blended over 0.8 s; the file stays as it is). The wormhole opens 1.5 s after the last word, the sun is out 3.7 s after it, still on the
strongest moment. The other capital ships are in place by then. One sun, one opening: space bends straight into it, with no swell before.

No screen shake at an arrival: the user is not convinced, the sound carries the weight.

### Flight and interface

Raised by the user on 2026-12-24: dice and controls stand in the middle, and the fighters fly to the enemy side.

The centre column is opaque and changes its height with its content. Measured on the T-0877 shots: at 1920x1080 it takes 736-1184 px across and
177-703 px down, with about 300 px free under it; at 1366x768 only about 80 px are free under it. Nothing useful is free above it. Today
fighters squeeze round it (`laneOf`, `manoeuvres.ts:210`), and a wide arc with inertia does not fit there.

- **Fighters cross behind the column.** It is an instrument in front of space: the wing dives behind it on a straight line at steady speed, comes
  out on the enemy side, fires, turns in an arc and goes back the same way. It replaces the rule "never behind it" in `flightMath.ts:21`.
- Interface always wins: no ship is ever drawn over the centre column, the dice, the headers with the HP bars or the unit tables.
- A ship fires only while it can be seen, never from behind the column. The hit and its time stay as planned.
- Nobody stops, waits or turns behind the column; a loss is never shown there.
- The unit tables are half transparent: ships go round them, as T-0877 does, and not behind them.
- Everybody is home before the viewer has to click a ship.

Considered and dropped: a lane under the column (no room on small screens) and no crossing at all (less of a fight).

The tone rule in `docs/ANIMATIONS.md` stays: weight over speed, one idea per effect, no candy.

## Implementation decisions

- The result comes from the engine. A flight only dresses it up; a hit still lands on its target at the planned time.
- The architecture stays: pure plans (`flightMath.ts`, `patrols.ts`, `manoeuvres.ts`), one director that lays keyframes for the compositor
  (`flightDirector.ts`), no work per frame. The frame time of 28 v 22 ships stays within 10 % of today (contract of T-0032).
- Rotation belongs to the hull layer (`.hull` in `BattleFleet.tsx:449`, it carries the engines), not to the ship element with its hit
  points and name.

## Testing decisions

Seam: the pure plans. Tests check speed and acceleration limits per hull class, no jump in place, speed or angle between two pieces of a flight,
angle limits per class, plume against thrust (none while coasting), everybody home with angle 0 while the viewer picks, and that shots
still land at the planned time and place. The existing `manoeuvres.test.ts`, `flightDirector.test.tsx` and `fleetEntry.test.tsx` are
adapted, not dropped.

## Out of scope

Ground combat, dice, combat results, layout of the battle window (T-0877), ship sprites, movement on the map, reduced motion (it has no
flights and keeps none).
