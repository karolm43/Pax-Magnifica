---
id: T-0179
title: Tyrant's Lament in battle - its own entrance and its own shot
status: done
owner: designer
scope: frontend
created: 2026-12-07
---

## Goal

When Tyrant's Lament joins a space battle it arrives in its own way, and its dice fire a shot no other ship
has. It is the galaxy's dark relic dreadnought, not a faction ship, and it reads that way.

## Context

- User (2026-12-07): "animacje dla tyrants lament w walce: wejście, strzał, śmierć inna" (death is T-0180).
- Lore: `entities/lore/cardLore.ts:669,862`, flavour `entities/data/relics.ts:201` ("has never responded to a
  hail, and fights under no banner. Wherever it appears, death rains. And then it is gone."). Direction
  (designer owns it): it drops out of warp with no fanfare, silent; the broadside rains down in threes (combat
  5x3, anti-fighter barrage 5x3).
- Builds on T-0177 (`data-relic="tyrantslament"`, the `tyrant` shot kind in `BattleVolley.tsx`, the size/rank
  slot in `formationLayout.ts`) and on the T-0178 hull look. Stop if T-0177 is not `review`/`done`.
- Entrance rules to respect: T-0160 (one continuous fly-in into the final slot, no dead pause) and T-0169
  (shots start on their own hull). Existing entrances are CSS selected by `data-base`; see the war sun and
  faction-unit entrances in `BattleOverlay.module.css`.
- **Tone rule (binding):** `docs/ANIMATIONS.md`.
- User (2026-12-07, verbatim): "zróbmy go trochę większego w walce i strzały też trochę bardziej epickie"
  (make it a bit bigger in battle and the shots a bit more epic). Orchestrator: bigger than a dreadnought,
  clearly the biggest non-war-sun hull, still fitting the formation on both sides; shots heavier, three bolts
  per salvo reading as a broadside, inside the tone rule.

## Steps

1. Entrance for the Tyrant (both sides, every rank), within today's entrance timing.
2. Its shot for the `tyrant` shot kind: combat and anti-fighter barrage, starting on its hull, plus a sound
   chosen from the existing samples.
3. Reduced motion as for other ships.
4. Tests: entrance selector and shot kind applied, shot origin on the hull, reduced motion.
5. Frames into `frontend/test-results/T-0179/` (`npm run fx:sheets -- --only relic`).

## Done when

- The Tyrant's entrance and shot are its own and unlike every other ship; QA green.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/battle src/pages
npx vitest --run src/domains/battle src/pages
```

## Out of scope

- Death (T-0180), map look (T-0178), other ships, backend.

## Progress

- Read: T-0177/T-0178/T-0180 results, T-0160, T-0169, ANIMATIONS tone rule. T-0177 `done`.
- Plan (designer): ENTRANCE = the death in reverse. No fly-in: a pale slit opens ASTERN of its slot
  (arrive-at - 1.5 s), the dark hull unfolds forward out of it (Unit root `[data-relic]`, art frame,
  origin = stern), slit closes, hull lightens to its obsidian look, aura/ring fade in last; all ends
  <= arrive-at + 0.4 s (`FX_TAIL_MS`). Ship's `fleetFly` cancelled for the Tyrant (0,5,0 selector).
  SHOT = its own elements (not the shared `.beam/.muzzle/.impact`): a dark needle with a cold pale rim,
  never the side colour ("fights under no banner"), born from a hairline slit on the hull; impact = a
  small cold flash, no fire. AFB the same, shorter (0.55 s). Sound `laser` slowed (cold whine).
- New module `domains/battle/TyrantLament.module.css`; BattleOverlay: T-0177 copy block removed, one pips
  rule (+ reduced stop).
- User follow-up handled: size 134 / rank 5 / hull 0.6 (`formationLayout.ts`); shots = `tyrantBroadside`
  (groups of 3, 120 ms ripple, 3 gun points across the line of fire, `onHull`), heavier slug 58x7, implode
  ring on impact, `HEAVY_BASES` += tyrant, sound plasma rate 0.7 gain 0.85.
- DONE code: CSS module, BattleVolley (helpers + render branches), BattleFleet (`tyrant`, `data-ty-hull`
  on `.emerge`, slit/course spans, class). tsc/eslint clean.
- DONE: `tyrantArrival.test.tsx` (16 tests green), dev page: Tyrant pair in `HeavyDeathRow`, `RelicBattle`
  fires 3 dice per Tyrant. Frames showed the shared still-ships `.blast` fireball on Tyrant hits; they are
  now excluded from it. Full QA green, frames shot, servers stopped. Result written.

## Result

**Entrance** (the T-0180 death in reverse; motif from lore "black silhouette dropping out of warp", flavour
"fights under no banner"). It does not fly in. Timed from its own `--arrive-at` (A, T-0160):
- A-1.75 s: a thin slit of cold light opens astern of its slot.
- A-1.5 s: the hull pours out of the slit bow first, as a dark streak (bow in the slot, tail still in the
  slit). Then the tail is drawn in and the hull settles on a heavy ease-out.
- A-1.45 to A-0.7 s: a faint course line runs from the slit to the hull.
- A-0.35 to A+0.2 s: the slit closes. From A-0.38 to A+0.1 s the dark silhouette takes its obsidian look.
- Hit points and the name plate come up from A-0.45 s. The relic aura and owner ring come on last, from
  A-0.15 to A+0.35 s.
- Everything ends by A+0.4 s (`FX_TAIL_MS`). It is silent. The hull layer is the unrotated `.emerge`
  (`data-ty-hull`), so `--ex/--ey` stay true.

**Shot** (combat and AFB): its own elements, never the side colour.
- Its three dice leave as one rippled broadside (`tyrantBroadside`): 120 ms apart, from three gun points
  across the line of fire, kept on its hull by `onHull` (T-0169).
- Each round opens a hairline warp slit across the line of fire on the hull (0.12 s lead). The round is a
  heavy black slug (58x7, AFB 30x4) with a cold rim, a pale nose and a faint course line.
- Hit: a cold flash and a ring that close in on themselves. Every other hit grows outwards. No fire, and
  no shared `.blast`.
- Its hits count as heavy (flinch, impact sound). Sound: `plasma` slowed to 0.7, gain 0.85.

**Size** (user follow-up): `formationLayout.ts` size 134 (dn 108, fs 128, ws 136), hull 0.6, rank 5 (back line).

**Follow-ups from T-0180:** (a) one rule in `BattleOverlay.module.css`: its pips fade out at 1.1 s with no
warm flare (+ reduced stop); (b) a Tyrant on each side of `HeavyDeathRow` (`/dev/units?view=death`).

**Tone rule:**
- One idea: warp in, warp out, rounds without a banner. One cold pale tone, dimmer than the hull.
- Every curve decelerates and its control points stay inside 0..1 (tested). The arrival ends exactly in the slot.
- No sparkle, no loop; the aura hands over to its own breath at 0.62.
- Reduced motion: it stands in its slot and nothing of the entrance is drawn. Shots are hidden by the
  shared `.volleyLayer` rule, and their own animations stop too.

**Files:**
- `frontend/src/domains/battle/TyrantLament.module.css` (new).
- `BattleFleet.tsx` (Tyrant branch: class, `data-ty-hull`, slit/course spans).
- `BattleVolley.tsx`: `HEAVY_BASES`, `TYRANT_*`, `isTyrantShot`, `tyrantBroadside`, `gun`, `unitShotSound`,
  the beam/muzzle/impact branches, the `.blast` filter.
- `formationLayout.ts` (Tyrant entries).
- `BattleOverlay.module.css`: the T-0177 placeholder block removed, the pips rule and its reduced stop added.
- `pages/DevUnitHardwarePage.tsx`: `HeavyDeathRow` Tyrant pair; `RelicBattle` fires 3 dice per Tyrant.
- Tests: `domains/battle/tyrantArrival.test.tsx` (new, 16). `pages/DevUnitHardwarePage.test.tsx`: death
  counts are now `[3,3,3,2]`. `tyrantRelic.test.tsx`: header comment only.

**QA** (`frontend/`):
- `tsc -p tsconfig.app.json`: clean.
- `eslint src/domains/battle src/pages`: clean.
- `vitest --run src/domains/battle src/pages src/shared/ui src/styles`: 68 files, 623 tests passed.

**Frames** (`frontend/test-results/T-0179/`):
- `relic-both-entry.png` / `relic-both-salvo.png` (fx:sheets).
- Scrubbed 2x crops: `entry-left-*` (1800-5400 ms; A is about 3.5 s here, because the Tyrant is the only rank),
  `entry-field-*`, `salvo-field-*`, `reduced-entry-3900ms.png`.
- The sheets were shot before the `.blast` fix and still show that warm fireball in the salvo. The
  scrubbed `salvo-field-*` frames come after the fix.
- Servers :8180/:5380 stopped.

**Skipped:** AFB frames (the dev page has no AFB volley; covered by tests); death frames for the pip rule (covered
by test); `npm run build` (no Vite/asset change); backend QA; e2e.

**For the orchestrator:**
- Rank 5 shares the back line with flagship/war sun. In a real fleet A is about 5 s (rank index x 0.32 s + 3.4 s).
- The broadside regroups the Tyrant's bolt times by at most a few hundred ms, which shifts its flinch and
  sounds with them. In the flight path, `plan.to` was computed for the original time.
- Ship hit flinch brightens the gold aura ring of a hit Tyrant (shared `flinch`); untouched.
