---
id: T-0160
title: Fleet entrance - fly straight into the final formation, faction effects on arrival, no dead pause
status: open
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

## Steps (orchestrator's direction; the designer owns the exact curves)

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
