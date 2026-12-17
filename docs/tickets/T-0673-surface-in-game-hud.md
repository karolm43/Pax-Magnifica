---
id: T-0673
title: Surface pass - in-game HUD - top bar, sidebar, right rail, bottom zone, announcements and floating windows as one screen (absorbs T-0636, T-0571, T-0586, T-0667)
status: open
owner: designer
scope: frontend
created: 2026-12-17
---

## Goal

The game screen is designed once, as one composition around the map: the top bar, the left turn-order sidebar, the
right Activity rail, the map tools and turn controls, the bottom zone (hand dock with planets, follow / held-play
prompts, my strategy card, the turn panel), phase announcements and the floating decision windows each have their
place, nothing covers anything else, nothing jumps when a prompt appears or the turn changes, and everything uses
the same frame, gold, fonts and controls as the scenes and the menu. The designer owns the look and composition of
this whole surface.

## Context

- User 2026-12-17: "denerwuje mnie ze robimy ta sama robote w malutkich ticketach zamiast miec porzadny UI";
  user decision 2026-12-17: one large designer ticket per surface. This one absorbs four open designer tickets; their
  problem lists, findings and behaviour stay binding - read them as the brief:
  - T-0636 `docs/tickets/T-0636-bottom-hud-zone-one-layout.md` - bottom zone in one layout, dock sized to its cards,
    map-pick yield via the T-0497 mechanism, planet cards in the hand, `--hand-dock-clear` / `--hud-right-w` kept
    measured from the real boxes; AG-19, AG-29, AG-30;
  - T-0571 `docs/tickets/T-0571-floating-modals-clear-dock-and-politics.md` - floating windows centred in the free band
    between the banner slot and the dock, More-below cue never on text, Politics full card names; SC-11, AG-06, AG-07,
    AG-10..12, AG-14, AG-15;
  - T-0586 `docs/tickets/T-0586-activity-feed-docked-right-rail.md` - Activity feed as a docked, foldable right rail
    (`L`, remembered, folded by default under 1440 px) styled as the turn log; this includes its small behaviour
    (fold state, keyboard) - the designer may write it, with tests;
  - T-0667 `docs/tickets/T-0667-phase-announcement-full-width-once.md` - one phase announcement, edge to edge across
    the map area, text centred; other notices evenly inset.
- Before this ticket: T-0670 (one gold, one type system, `tokenDiscipline.test.ts`), T-0668 (alignment / band-width
  audit findings), T-0672 (aligned DS primitives - build on them, do not fork them), T-0671 (scene family - the HUD
  must leave the scenes' frame and the dock contract intact), T-0662 (dock above scenes, real `--map-viewport-top`).
- Edge ownership and per-width rules already exist: `frontend/src/ds/STYLE.md` "Edge ownership" and the 1280 / 1366 /
  1920 paragraph - implement them; change STYLE.md only where this pass sets a better rule.
- Large ticket: the orchestrator may commit at zone checkpoints (top + sidebar, right rail, bottom zone, windows +
  announcements) under this one ticket, each with green QA; `## Result` keeps one section with `### Checkpoint n`.
- Hard constraints: `docs/UI_DECISIONS.md` (e) top bar and the reaction / held-play banner slot never covered, the
  Decisions panel collapses to its pill while another decision window is open, (f) balanced at 1366x768 and
  1920x1080 (also 1280x720), (g) click budget unchanged; planets and systems picked only on the map (plus planet cards
  in the dock during a payment); cards played by dragging from the hand, also while the dock is collapsed; no colour or
  font literal; layers only from `frontend/src/styles/zIndexVariables.css`; 12 px floor; tests by ARIA role.

## Steps

1. Baseline shots at 1280, 1366, 1920 for every state named in T-0636, T-0571, T-0586 and T-0667 Steps 1, plus a
   battle scene and the action panel open (`npm run e2e:windows`, `npm run e2e:shell`, `npm run e2e:flow`); record
   each listed finding as present or gone.
2. Zone by zone, in the order the orchestrator commits: top bar + left sidebar; right rail (T-0586); bottom zone
   (T-0636); floating windows (T-0571) and phase announcement (T-0667).
3. Tests updated for each zone (rail fold + `L` persistence, one announcement per phase change, AppModal bottom
   clearance, Politics full names, dock map-pick yield), e2e selectors updated.
4. After shots at the same states and widths; `## Result` lists every finding from the four absorbed tickets as
   gone or still present (with the reason), and what was checked for (f).

## Done when

- At 1280/1366/1920 no HUD piece overlaps another or the top bar / banner slot; nothing moves on prompt or turn
  change; the dock is no larger than its cards and yields to map picks.
- The findings of T-0636, T-0571, T-0586, T-0667 are gone on the after-shots; T-0668 alignment findings zero for HUD
  components.
- Click budget unchanged; existing and new tests green; `tokenDiscipline.test.ts` green; Opus shot check closes each
  checkpoint.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/game-shell src/shared/ui src/domains/strategy src/domains/map/components src/domains/player/components
npx vitest --run src/domains/game-shell src/shared/ui src/domains/strategy src/domains/map/components src/domains/player/components src/styles
npm run build
npm run e2e:flow
npm run e2e:windows
```

## Out of scope

- `frontend/src/ds/**` primitives (T-0672 owns them; report a primitive bug instead of patching it locally),
  scenes (T-0671), pre-game screens (T-0672), the briefing window (T-0618), game rules and phase flow in `src/`.
