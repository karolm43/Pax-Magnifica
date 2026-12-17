---
id: T-0571
title: Floating decision modals stay clear of the hand dock and centred; Politics shows full card names
status: done
owner: designer
scope: frontend
created: 2026-12-14
---

## Goal

At 1366 several floating decision windows run under the hand dock or cover what they are about: the capacity and
fleet-pool modals sit left of centre, push Reset / Remove under the dock and cover the units panel, the production
total or the agenda card; the commodities pause window and a held play over a strategy secondary put their bottom
row or "Don't follow" under the dock; the More-below pill lands on a cost or warning line. In the Politics window the
drawn action-card labels are cut ("Courageou...", "AFTE...") while half the window is empty. After this ticket every
floating window is centred in the free area between the banner slot and the hand dock, its cue never sits on text,
and Politics shows whole card names.

## Context

- Findings `docs/audit/2026-12-14/SHELL_REVIEW.md`: SC-11 (`:86`), AG-06 (`:100`), AG-07 (`:101`, verified),
  AG-10 (`:103`), AG-11 (`:104`), AG-12 (`:105`), AG-14 (`:106`), AG-15 (`:107`).
- `frontend/src/shared/ui/AppModal.tsx` + `AppModal.module.css` - clearance at the top today
  (`max(own, --map-viewport-top + 8px, --banner-slot-h + 8px)`), no bottom clearance for `--hand-dock-clear`.
  The More-below cue is the shared `MoreBelowAnchor` (`frontend/src/ds/`, T-0529) - change its placement only through
  AppModal props/CSS, not inside `frontend/src/ds/**`.
- `frontend/src/domains/map/components/RemovalWindowModal.tsx` (capacity / fleet-pool removal, SC-11, AG-10..12).
- `frontend/src/domains/strategy/cards/Politics.tsx` (AG-06 "To bottom" below the fold, AG-07 labels).
- Unavoidable lists (cards) are large clickable chips (AGENTS.md) - widen the chips, never shrink the text below 12 px
  (`frontend/src/styles/minFontSize.test.ts`).
- Opus screenshot check closes the ticket (T-0542).
- Balanced layout, no jumping: `docs/UI_DECISIONS.md` (f) (user decision 2026-12-16).

## Steps

1. `AppModal.tsx` / `.module.css` - bottom clearance `--hand-dock-clear` + 8 px; vertical centring in the free band;
   body padding so the cue never overlaps the last line.
2. `RemovalWindowModal.tsx` - centred, does not cover the production total / agenda card at 1366 (narrower or placed
   beside them), actions above the dock.
3. `Politics.tsx` - card chips wide enough for full names (two lines allowed), "To bottom" / "Place the cards" visible
   without scrolling at 1366.
4. Tests: AppModal bottom clearance style; Politics chip shows the full name (by role).
5. Visual check: `AUDIT_ONLY=CAPACITY,FLEET_POOL,heldPlay,agenda_order,commodities npm run e2e:windows` at 1366 and
   1920; shots in `## Result`.

## Done when

- SC-11, AG-06, AG-07, AG-10, AG-11, AG-12, AG-14, AG-15 gone on the shots; `not-covered` and `in-viewport` 0 on
  those keys.
- (f) checked by eye at 1366x768 and 1920x1080; what was checked is listed in `## Result`.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/shared/ui src/domains/map/components src/domains/strategy/cards
npx vitest --run src/shared/ui src/domains/map/components src/domains/strategy/cards
```

## Out of scope

- `frontend/src/ds/**`, `PillTray.tsx` (T-0569), removal and Politics rules.

## Result

Not executed. Superseded by T-0673 (director 2026-12-17, user: one large designer ticket per surface instead of
small ones); its findings are part of the T-0673 brief (floating-windows checkpoint). No code changed.
