---
id: T-0134
title: Redraw Peace Accords, Xxekir Grom, Rin and Mageon Implants
status: open
owner: designer
scope: frontend
created: 2026-12-06
---

## Goal

Four live animations get the drawings decided in T-0043: two Xxcha, one Jol-Nar, one Yssaril.

## Context

- **2026-12-07 (user: units and heroes only for now):** Xxekir Grom and Rin moved to T-0161. Peace Accords and
  Mageon Implants stay here, frozen until the user unfreezes non-unit animations.

- Motifs (`docs/ANIMATIONS_PLAN.md`, `🔁 REDRAW (T-0043) — planned:`; `docs/ANIMATIONS_LORE.md`):
  - **Xxcha — Peace Accords**: garden fronds and a shell seal closing over the new planet (no olive branch).
  - **Xxcha — Xxekir Grom** (hero): the dome as a Xxcha shell with growth rings (no generic force dome).
  - **Jol-Nar — Rin, the Master's Legacy** (hero): a laboratory tank, technology cards swapping through the water.
  - **Yssaril — Mageon Implants**: cards sliding out of the rival's shadow, one peeling away (no shadow claw).
- Facts and `file:line`: `T-0132` `## Result`, table "Redraw". Drawing rules and recipe grammar as in T-0133 Context.

## Steps

1. Redraw the four recipes and glyphs; remove what only the old drawings used.
2. One test per animation for the new shape; card counts follow the fact (Rin: the real number of swapped techs).
3. Stills into `frontend/test-results/T-0134/`, large and at 40 % zoom.
4. `## Result`: the new R64 §64.4/64.5 row texts and `docs/ANIMATIONS_LORE.md` entries for the scribe.

## Done when

- The four play the planned motif at `/dev/fx`; stills saved; QA green.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/game-shell/components/KeyMoments src/shared/ui/SignatureMarks src/domains/map/components/layers src/pages
npx vitest --run src/domains/game-shell src/shared/ui src/domains/map src/pages src/styles
```

## Out of scope

- `src/`, `docs/rules/`, `docs/ANIMATIONS_LORE.md`, other animations.
