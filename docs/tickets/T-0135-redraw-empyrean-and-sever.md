---
id: T-0135
title: Redraw Watcher, Conservator Procyon and Sever
status: open
owner: designer
scope: frontend
created: 2026-12-06
---

## Goal

Two Empyrean animations and the Crimson Sever note get the drawings decided in T-0043. The Watcher plays
both on the map and in the battle window.

## Context

- **2026-12-07 (user: units and heroes only for now; flagships and mechs excluded):** Conservator Procyon moved to
  T-0161. The Watcher (mech) is excluded; Sever stays here, frozen.
- **2026-12-07, later (user): unfrozen.** Scope now = Watcher (map + battle) and Sever (Procyon is done in T-0161).
  The Watcher is an explicit exception to the mech/flagship scope rule (`docs/ANIMATIONS.md`). Tone rule binding.

- Motifs (`docs/ANIMATIONS_PLAN.md`, `🔁 REDRAW (T-0043) — planned:`; `docs/ANIMATIONS_LORE.md`):
  - **Empyrean — Watcher** (mech, map + battle): the black wing closing over the played card until it turns to
    dust (no eye — the eye is the Obsidian's emblem, the Empyrean are faceless).
  - **Empyrean — Conservator Procyon** (hero): a leathery wing folding over the frontier token, no eye (the mist
    and the frontier token stay).
  - **Crimson — Sever** (promissory note): a crimson shear line cutting the wormhole mouth (no straight blade — that
    belongs to the Obsidian).
- Facts and `file:line`: `T-0132` `## Result`, table "Redraw". Battle surface: `domains/battle/BattleSignatureFx.tsx`,
  `BattleFxRecipe` (`docs/ANIMATIONS.md` §3 step 3). Drawing rules as in T-0133 Context.

## Steps

1. Redraw the three recipes and glyphs (Watcher: map and battle recipe from one glyph); remove what only the old ones used.
2. One test per animation; Watcher one for each surface.
3. Stills into `frontend/test-results/T-0135/` (Watcher on the map and in the battle window).
4. `## Result`: R64 row texts and `docs/ANIMATIONS_LORE.md` entries for the scribe.

## Done when

- The three play the planned motif at `/dev/fx`; stills saved; QA green.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/game-shell/components/KeyMoments src/shared/ui/SignatureMarks src/domains/map/components/layers src/domains/battle src/pages
npx vitest --run src/domains/game-shell src/shared/ui src/domains/map src/domains/battle src/pages src/styles
```

## Out of scope

- `src/`, `docs/rules/`, `docs/ANIMATIONS_LORE.md`, other animations.
