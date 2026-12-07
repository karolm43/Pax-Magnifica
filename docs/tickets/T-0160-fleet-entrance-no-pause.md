---
id: T-0160
title: Fleet entrance - fly straight into the final formation, faction effects on arrival, no dead pause
status: done
owner: designer
scope: frontend
created: 2026-12-07
---

## Goal

When a fleet enters the battle window, every ship flies in one continuous, heavy, decelerating move straight into
its final slot - no close-order formation that then spreads into another one, and no still pause before the fleet
"comes alive". The faction entrance effects (Exotrireme bow shock, Super Dreadnought sweep, Advanced Carrier
burn-down, Hybrid Crystal Fighter glow, destroyer/cruiser entrances ...) play as the ship arrives, not mid-flight
and not after a gap. Applies to every unit, in the real game and on `/dev/units`.

## Context

- User (2026-12-07, verbatim, `docs/ANIMATIONS_FEEDBACK.md`): "jak statki wlatują to jest taka chwila pauzy,
  rozjeżdżają się i dopiero pojawia się animacja; ogólnie pomysł spoko, ale bez tej przerwy, że wlatują w szyku, a
  potem ustawiają się w inny - wygląda to dziwnie, pewnie dotyczy to wszystkich".
- Tone rule (`docs/ANIMATIONS.md`): slow and heavy, no bounce/overshoot. Keep that: the fix is continuity, not speed.
- Explore findings (file:line from the T-0146 tree; re-check after the commit):
  - Fly-in: `.formation:not([data-entered]) .ship:not([data-base="ws"])` -> `fleetFly 3.4s` with wave delay
    `rank*0.32s + ph*0.16s` (`BattleOverlay.module.css:371-376`); keyframes `:3065-3080`: 0 % at 62vw, **62 % at
    46px with `--gather*0.8`**, 100 % none. `--gather` (`BattleFleet.tsx:369-370`) compresses each rank towards
    its middle (fighters 0). The 62 -> 100 % segment is the visible "second formation".
  - The pause: `data-entered` is a timer on a constant, not on the animation: `ENTRY_MS = 5400`
    (`BattleFleet.tsx:56`), `ENTRY_WS_MS = 10400` with any War Sun (`:58`, `:800-812`). Front ranks finish at
    ~3.4 s and sit still ~2 s; with a War Sun ordinary ships sit still ~5 s. At `data-entered` the rank sway
    (`rankCruise`, `:935-940`, negative delay -> instant small offset) and the FlightDirector patrols
    (`flightDirector.ts:275, 460-464`, real game only) start.
  - Faction entrance offsets are wave delay + 1.6 .. 2.4 s, i.e. inside the 3.4 s fly (mid-spread), e.g. `--exo-at`
    `:6342` (+2.2 s, bow shock -0.55 s), `--sdn-at` `:2581`, `--dd-at` `:5203`, `--ca-at` `:5861`, Advanced Carrier
    `:6932` (+1.6 s), `--hcf-at` `:7188` (+2.4 s), Prototype War Sun absolute 3.3-3.5 s (`:6528-6561`), ground
    `--inf-at` / `--pd-at` (`:4429-4441`, `:5866-5870`). All are cut at `data-entered`.
  - Sounds on fixed times: `BattleFleet.tsx:848-856` (`arrive` at 4500 ms).
  - Real game vs dev page differ: the dev page has no FlightDirector and no `data-flying`, so the rank sway runs
    there (`BattleOverlay.tsx:162, 511, 629, 724` vs `DevUnitHardwarePage.tsx`).

## Steps

Orchestrator's direction; the designer owns the exact curves.

1. One continuous fly-in: `fleetFly` goes from off-screen to the final slot in one decelerating curve (heavy
   ease-out, no overshoot, no intermediate stop); drop the close-order `--gather` stage (or make it 0 for all). Keep
   the waves (`--rank` / `--ph` stagger) and the War Sun wormhole emergence.
2. One shared arrival anchor per ship, e.g. `--arrive-at` = its wave delay + fly duration, and re-anchor every
   faction entrance offset to it (an effect may start a little before the stop, e.g. the bow shock as the hull
   brakes, but it reads as part of the arrival). Update the CSS comments that state the old timings.
3. `data-entered` when the last non-War-Sun wave has landed (derive from the plan: max rank / ph + fly duration +
   a small margin) instead of the fixed 5400 ms; a War Sun keeps its own longer emergence without freezing the
   rest of the fleet (ordinary ships must not wait ~5 s). The rank sway starts from rest (no instant offset).
   The `arrive` sound follows the computed landing.
4. Same behaviour on `/dev/units` (entrance views) and in the real battle window.
5. Tests: vitest for the computed entered time (fleet with/without War Sun), that `fleetFly` has no intermediate
   positional keyframe, that each faction entrance offset is expressed from the arrival anchor, and that the
   reduced-motion block still stops everything (equal-or-higher specificity, see `heavyFx.test.tsx`).
6. Stills / short frame sequence in `frontend/test-results/T-0160/` (one plain fleet, one with Exotrireme +
   Prototype War Sun, one with Hybrid Crystal Fighters), servers on your own ports, stopped afterwards.

## Done when

- No ship changes formation after arriving; no visible still gap between landing and the fleet coming alive.
- Faction entrance effects play at arrival for every unit; War Sun emergence intact.
- `## Result` says how the tone rule is kept; QA green.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/battle src/pages
npx vitest --run src/domains/battle src/shared/ui src/domains/map src/pages
npm run build
```

## Out of scope

- Backend; the map flight (`FlightEngines`, map layers); the combat volleys; new looks for any unit.

## Progress

- Done: `frontend/src/domains/battle/fleetEntry.ts` (new: `entryTimes`, `arriveSoundMs`); `BattleFleet.tsx`
  uses it (ENTRY_MS/ENTRY_WS_MS gone, `data-emerged` gate, `--gather` gone, positive `--cruise-delay`);
  `flightDirector.ts` `emerging()` keeps a war sun home until `data-emerged`; CSS: `.ship` anchors
  `--fly-at/--arrive-at/--wave-arrive-at`, one-segment `fleetFly`, every entrance re-anchored, war sun
  selectors -> `:not([data-emerged])`, fleet-entrance stops added at the end of the last reduced block.
- Done: `fleetEntry.test.tsx` (13 tests); QA green: tsc, eslint, vitest battle 291 + shared/ui, map, pages
  333, build OK.
- Done: stills + `gates.json` in `frontend/test-results/T-0160/`; servers stopped. Ticket in review.

## Result

Files (all frontend, not committed):
- `frontend/src/domains/battle/fleetEntry.ts` (new) - `entryTimes()` / `arriveSoundMs()`: the entrance
  timeline derived from the plan (rank, phase, index), mirrored by the CSS anchors.
- `frontend/src/domains/battle/BattleFleet.tsx` - `ENTRY_MS` / `ENTRY_WS_MS` removed; `data-entered` at the
  computed landing; new `data-emerged` gate for the war sun; `--gather` removed; `arrive` sound from the
  landing; rank sway `--cruise-delay` positive (`(no % 4) * 1.3s`), so it starts from rest.
- `frontend/src/domains/battle/flightDirector.ts` - `emerging()`: a war sun starts manoeuvres only once
  its formation has `data-emerged` (the rest of the fleet starts at `data-entered`).
- `frontend/src/domains/battle/BattleOverlay.module.css` - `.ship` anchors `--fly-at`, `--arrive-at`,
  `--wave-arrive-at`; `fleetFly` has one positional segment; every entrance re-anchored; war sun rules
  (emerge, portal, proto corona, PWS entrances, dying-emerge) gated on `data-emerged`; fleet-entrance stops
  added at the end of the last reduced-motion block (same selectors, later = equal specificity).
- `frontend/src/domains/battle/fleetEntry.test.tsx` (new, 13 tests).
- `/dev/units` needed no change: it renders the same `BattleFleet`.

Timeline (space; wave start = rank*0.32 s + phase*0.16 s; A = wave start + 3.4 s = at rest):
- Before: two positional segments - 0 -> 62 % (2.1 s) to 46 px in close order (`--gather`), then a second
  move spreading into the formation 2.1 -> 3.4 s. Entrances at wave start + 1.6..2.4 s (mid-spread).
  `data-entered` fixed at 5400 ms (10400 ms for EVERY ship when a war sun was present): front waves sat
  still ~2 s (~7 s with a war sun). `arrive` at 4500 ms. Sway started with a negative delay (jump).
- After: one segment, 3.4 s, `cubic-bezier(0.22, 0.6, 0.3, 1)`; the hull is within ~10 px of its slot at
  A - 0.7 s and settles on one curve. Entrances: SDN sweep/array A-0.7..A+0.1, ignite A-0.55;
  destroyers `--dd-at` = A-0.7 (link II A-1.4..A+0.4); cruisers `--ca-at` = A-0.7; Exotrireme bow shock
  A-1.25..A-0.15, II lock A-0.8..A+0.4; Advanced Carrier burn-down ends at A+0.4 (I 2.2 s, II 2.8 s);
  HCF glow from the whole wave at rest - 1.5 s, out 0.3 s after. Nothing ends later than A + 0.4 s.
  `data-entered` = last ordinary landing + 400 ms (e.g. 3 ranks: <= 4.6 s; measured on /dev/units
  3966-4708 ms after page load, `gates.json`). War sun: `data-emerged` = 10400 ms, its own; the ordinary
  ships of the same fleet enter at 3973 ms (measured) instead of 10400 ms. `arrive` = last landing - 400 ms
  (war sun alone: 8200 ms, when it reaches its slot). Ground: computed too (attacker = last drop + 2.6 s +
  0.2 s, defender 2.3 s) instead of 5.4 s; its looks were already touchdown-anchored and are unchanged.
- War sun / Prototype War Sun emergence (10 s, portal, corona, PWS I/II at 3.3-5.3 s) unchanged.

Tone rule: no speed-up (flight still 3.4 s, waves unchanged); one ease-out whose four control points are
all in 0..1 (no bounce, no overshoot - asserted in the test); the 46 px stop and the second move are gone;
the sway and the patrols start from rest.

QA (frontend/): `npx tsc --noEmit -p tsconfig.app.json` - no errors; `npx eslint src/domains/battle
src/pages` - no issues; `npx vitest --run src/domains/battle` 33 files / 291 tests passed;
`npx vitest --run src/shared/ui src/domains/map src/pages` 49 files / 333 tests passed; `npm run build` OK.
Stills: `frontend/test-results/T-0160/plain-*.png`, `exo-pws-*.png`, `hcf-*.png` (frozen with `?at=`),
`gates.json` (live gate times). Servers on :8160 / :5360 stopped.

Skipped: backend QA (frontend only); e2e; the real game window (FlightDirector) was not filmed - covered by
the director gate code and the unit tests only.

For the orchestrator: the rank sway phases changed from `-no * 3.1s` to positive `(no % 4) * 1.3s` (rank 3
sways from 3.9 s after landing); the capture script could not be saved to disk (edit permission outside
`frontend/src`), it was run inline.

### Review fixes

Reviewer findings 2-7 fixed; no look changes beyond the requested retime of the sway phases.

- `fleetEntry.ts`
  - `TOUCHDOWN_MS` is now the real touchdown stop: 90 % of the 1.15 s `groundDrop` (1035 ms), not the
    1 s of the `--inf-at` look anchor (which still starts a hair early, as the CSS says).
  - Space branch: `enterMs = landMs + FX_TAIL_MS + MARGIN_MS` (200 ms, same margin as the ground
    branch), so `data-entered` no longer cuts the last frame of the longest entrance.
  - `EntryTimes` gained `empty`; `arriveSoundMs` returns `number | null` and is `null` for an
    empty side, so no 8.2 s heavy settle out of nowhere. `ARRIVE_LEAD_MS` (400) named.
  - Ground constants exported for the CSS-parity test.
- `BattleFleet.tsx`: `--cruise-delay` = `(no * 650) / 1000`s - six distinct phases 0 .. 3.25 s (was
  `(no % 4) * 1.3s`, i.e. ranks 4/5 collided with 0/1); the `arrive` sound is only scheduled when
  `arriveSoundMs` is not null.
- `BattleOverlay.module.css`: the `rankCruise` comment states the new phase step (0.65 s per rank, six
  ranks up to 3.25 s) and that the delay stays positive/from rest.
- `flightDirector.test.tsx`: the test scene carries `data-formation="left"` (as the real one does);
  new test - a `ws` in a formation without `data-emerged` stays `HOME` while a `dn` of the same fleet
  patrols, and starts patrolling once `data-emerged` is set.
- `fleetEntry.test.tsx` (13 -> 20 tests):
  - CSS parity block: parses `groundDrop` (1.15 s, 0.5 s start, rank 0.35 s, index 0.14 s, the 90 %
    `translateY(0)` stop), the attacker `--inf-at` anchor, `groundHold` 0.9 s, the defender
    `--inf-at`/`--pd-at` 0.5 s, `pdPeel` 1.6 s, and the war sun emergence (10 s in `emergeLeft`,
    `emergeRight`, `portalOpen`, `coronaIn`, the 82 % stop = `EMERGE_LAND_MS`, `EMERGE_MS` = 10 s +
    0.4 s). A CSS retime now fails the suite.
  - empty side: `empty` true and no settle sound for space/ground, attacker/defender; a lone war sun is
    not empty.
  - `skipEntry`: both gates down at the first paint (late open).
  - remount after 400 ms (> `REOPENED_MS`): `data-entered`/`data-emerged` present immediately, the key
    is in `SEEN_KEY`, and 12 s of timers do not replay the entrance.
  - the sway test now asserts six distinct phases `0s, 0.65s, 1.3s, 1.95s, 2.6s, 3.25s`.
  - the gate tests fake `performance` too (the gates compare `performance.now()`).

QA (frontend/): `npx tsc --noEmit -p tsconfig.app.json` - no errors; `npx eslint src/domains/battle` -
no issues; `npx vitest --run src/domains/battle` 33 files / 299 tests passed; from the repo root
`uv run pytest -q tests/test_tickets.py` 3 passed.

Skipped: `npm run build` and the sibling folders (`shared/ui`, `map`, `pages`) - no import, asset or
Vite change; no e2e, no stills (no look change).

### User verdict (2026-12-07)

- Accepted.
