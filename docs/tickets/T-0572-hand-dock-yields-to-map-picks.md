---
id: T-0572
title: Hand dock yields to map picks and never covers the sidebar or cuts card labels
status: done
owner: designer
scope: frontend
created: 2026-12-14
---

## Goal

During held plays and Thunders Edge placement the hand dock is a large mostly empty panel over the left sidebar with
card labels cut by the viewport. In the Thunders Edge ingress step the window says "Click a highlighted system" while
the highlighted systems sit behind the hand dock. After this ticket the dock is no larger than its cards, does not
cover the sidebar text, and steps aside while the player has to click a map target under it.

## Context

- Findings `docs/audit/2026-12-14/SHELL_REVIEW.md`: AG-19 (`:111`), AG-29 (`:121`), AG-30 (`:122`); AG-19 and AG-30
  were taken before T-0520 (HUD bottom stack) landed - re-shoot first and drop what is gone.
- `frontend/src/domains/game-shell/components/BottomHandDock/BottomHandDock.tsx` + `.module.css`; the dock publishes
  `--hand-dock-clear` that scenes and modals use - keep it correct for any new height.
- Precedent: T-0497 made the strategy dock step aside from map-pick targets - reuse that mechanism (find it with
  `graphify query "strategy dock steps aside map pick"`), do not invent a second one.
- Cards are played by dragging from the hand (AGENTS.md) - drag must keep working while the dock is collapsed
  (expanding on hover/focus is fine).
- Opus screenshot check closes the ticket (T-0542).
- Balanced layout, no jumping: `docs/UI_DECISIONS.md` (f) (user decision 2026-12-16).

## Steps

1. Re-shoot `AUDIT_ONLY=heldPlay,thunders npm run e2e:windows` at 1366; record AG-19 / AG-30 as present or gone.
2. `BottomHandDock.tsx` / `.module.css` - dock height and width follow the cards; labels not cut; no overlap with the
   left sidebar text.
3. Map-pick yield: while a map pick targets systems under the dock, the dock collapses to its handle (same rule as the
   strategy dock, T-0497).
4. Tests next to the dock: collapsed state while a map pick targets under it; `--hand-dock-clear` updates.
5. Shots in `## Result` at 1366 and 1920.

## Done when

- AG-19, AG-29, AG-30 gone on the shots; drag-to-play still works (existing dock tests green).
- (f) checked by eye at 1366x768 and 1920x1080; what was checked is listed in `## Result`.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/game-shell/components/BottomHandDock
npx vitest --run src/domains/game-shell/components/BottomHandDock
```

## Out of scope

- `ReactionBannerShell.tsx`, `ReactionPauseBanner.tsx`, `HeldPlayBanner.tsx` (T-0563), map rendering, card playability.

## Result

Not executed. Superseded by T-0636 (director 2026-12-16, user: "no work twice"): its problems (AG-19, AG-29, AG-30, dock size, map-pick yield) are designed in the one bottom-zone pass. No code changed.
