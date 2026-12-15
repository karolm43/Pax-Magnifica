---
id: T-0563
title: Reaction and held-play banners - text column never collapses, one timer when both show, Sabotage window has a heading
status: open
owner: designer
scope: frontend
created: 2026-12-14
---

## Goal

When a reaction window opens over the Technology overlay, its text column shrinks to about 64 px and the card name
reads one word per line ("The Uni..."). When a held play and a reaction window are open at the same time, two
stacked banners each show their own timer and take about 110 px of the top slot. The Sabotage window has no visible
heading. After this ticket the banner text always gets a readable column, a held play plus a reaction pause read as
one compact block with one timer, and every banner names what it is.

## Context

- Findings `docs/audit/2026-12-14/SHELL_REVIEW.md`: SC-01 (`:76`, verified on the image), AG-16 (`:108`), AG-20 (`:112`).
- Files: `frontend/src/domains/game-shell/components/BottomHandDock/ReactionBannerShell.tsx`,
  `ReactionPauseBanner.tsx`, `HeldPlayBanner.tsx` + `HeldPlayBanner.module.css` (heading at `HeldPlayBanner.tsx:87`).
- Window layout rule (AGENTS.md, user decision 2026-12-09): the banner owns the fixed top slot, nothing covers it;
  it publishes its height as `--banner-slot-h` which scenes and `AppModal` use for clearance - keep publishing it.
- Timer source: the reaction pause timer and the held-play timer come from the same `web-data` fields they read today;
  this ticket changes presentation only (which banner shows the clock), never timing.
- Audit sidecar checks to turn green: `no-clipped-text` on SC-01 keys, `visible-title` on AG-20 keys
  (`frontend/e2e/audit/windowChecks.ts`).
- Tests query by ARIA role; banners are `role="status"` regions with a name.
- Every designer ticket closes only after an Opus screenshot check (`.opencode/agents/orchestrator.md`, T-0542).

## Steps

1. `ReactionBannerShell.tsx` (+ its CSS) - the text column has a minimum readable width (card title on one line with
   ellipsis at worst); buttons wrap under the text instead of squeezing it. Fix the root cause (grid/flex basis), not
   a per-overlay override.
2. `ReactionPauseBanner.tsx` / `HeldPlayBanner.tsx` - when both are visible, render them as one block: the held play
   line plus the reaction line, one timer (the one that ends first); combined height no taller than today's single
   two-row banner.
3. `HeldPlayBanner.tsx` - a visible heading naming the held card (Sabotage case included) and an accessible name.
4. Tests next to the components: long card title keeps a readable column (class/style assertion), both banners ->
   one timer element, heading present by role.
5. Visual check: `AUDIT_ONLY=reactionPause,heldPlay npm run e2e:windows` at 1366 and 1920; shots of SC-01 (reaction
   over Technology), AG-16 and AG-20 in `## Result`.

## Done when

- SC-01, AG-16, AG-20 gone on the shots at both widths; `no-clipped-text` and `visible-title` green on those keys.
- `banner-top-slot` check still 0 failures.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/game-shell/components/BottomHandDock
npx vitest --run src/domains/game-shell/components/BottomHandDock
```

## Out of scope

- `BottomHandDock.tsx` / `.module.css` (T-0572), scene clearance inside overlays (T-0564..T-0568), reaction timing.
