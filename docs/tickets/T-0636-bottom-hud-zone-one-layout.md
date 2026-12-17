---
id: T-0636
title: Bottom HUD zone in one pass - hand dock (incl. planet cards), follow prompt, own strategy card and turn panel never overlap; dock yields to map picks
status: done
owner: designer
scope: frontend
created: 2026-12-16
---

## Goal

The whole bottom of the screen is designed once, as one zone: the hand dock with its tabs (Planets first, then
action cards and the rest), the follow / held-play prompts above it, my own strategy card and the turn panel. Every
piece has its place, nothing covers another, nothing jumps when a prompt appears or my turn changes, the dock is no
larger than its cards and steps aside when I must click a map target under it, and my planets look like a hand of
planet cards. This ticket merges three earlier designer passes over the same files (T-0572 dock size / map-pick
yield, T-0590 planet card look, and the original T-0636 zone layout - director 2026-12-16, user: "no work twice").

## Context

- User reports 2026-12-16: "the hand panel overlaps itself when a strategy card is played and you may join; check it
  in general so it looks good; planets will be added there too". Designer has full authority over the look (QUEUE
  block 87 notes); problems and hard constraints are binding.
- Problems carried over from T-0572 (`docs/audit/2026-12-14/SHELL_REVIEW.md` AG-19 `:111`, AG-29 `:121`, AG-30
  `:122`; AG-19/AG-30 shot before T-0520 - re-shoot first): during held plays and Thunders Edge placement the dock is
  a large mostly empty panel over the left sidebar with card labels cut; in the Thunders Edge ingress step the
  highlighted systems sit behind the dock. Map-pick yield must reuse the strategy dock mechanism from T-0497
  (`frontend/src/domains/strategy/PromptDock.tsx:96-167`), not a second one.
- Planet card look carried over from T-0590: one row of real planet card faces with a small overlap, hover lift,
  exhausted dimmed, pickable glow during a payment, picked lifted with a clear outline, many planets scroll sideways
  with edge fades instead of shrinking; the Filter button quiet in the dock bar; `prefers-reduced-motion` respected.
  Planet cards are `frontend/src/domains/player/components/PlanetCard` (modifier class only if needed).
- Why it overlaps today: four independent `position: fixed` boxes with hard offsets, no shared container:
  - hand dock `BottomHandDock/BottomHandDock.module.css` `.dock` `:8-66` (`bottom: 0`, width/left from
    `--hud-left-w` / `--hud-right-w` `:24-57`); tools row with `UndoControls`, `HoldControls`, `BoostsButton`,
    `SecondaryQueueChip` in `BottomHandDock.tsx:526-547`; banner stack `:667-698`; it publishes `--hand-dock-clear`
    (`useHandDockClear.ts:4-63`), read by ~15 overlays - keep it correct;
  - follow / held-play popups: `SecondaryQueueChip.tsx:109` and `HoldControls.tsx:72`, both `.panel` in
    `HoldControls.module.css:67-77` (`right: 24px; bottom: calc(var(--hand-dock-clear) + 12px)`);
  - own strategy card `TurnControls.module.css` `.cardZone` `:17-27` (`right: 306px; bottom: 20px`), which publishes
    `--hud-right-w` (`TurnControls.tsx:180-185`);
  - turn panel `.actionZone` `TurnControls.module.css:356-370` (`right: 22px; bottom: 20px; width: 268px`).
  - The secondary decision itself (`SecondaryDecisionModal.tsx:288` -> `PromptDock`) - check it in the repro; do not
    change its behaviour.
- The action panel of the tactical action (T-0640..T-0642) will sit in this zone's neighbourhood; leave a stable
  place for it: the panel reads `--hand-dock-clear` and `--hud-right-w`, so keep both measured from the real boxes.
- Lands after: T-0634 (turn panel keeps its size off-turn), T-0588 (Planets tab + Filter), T-0589 (pickable /
  picked planets, drag).
- Hard constraints: cards are played by dragging from the hand - drag keeps working, also while the dock is
  collapsed for a map pick; z-index only from `frontend/src/styles/zIndexVariables.css`; the reaction / held-play
  banner owns the fixed top slot (AGENTS.md); 12 px floor; fits at 1280, 1366, 1920; `docs/UI_DECISIONS.md` (f).
- Style: `frontend/src/ds/STYLE.md` (designer's own, T-0633).
- Opus screenshot check closes the ticket.

## Steps

1. Repro shots at 1366x768 and 1920x1080: a strategy secondary I can follow (dock open on Actions and on Planets),
   a held play pending, my own strategy card ready, my turn and another player's turn, a production payment with
   3 and 12 planets, a Thunders Edge ingress map pick (`AUDIT_ONLY=heldPlay,thunders npm run e2e:windows`). Record
   every overlap and AG-19 / AG-29 / AG-30 as present or gone in `## Result`.
2. `BottomHandDock.module.css`, `HoldControls.module.css`, `TurnControls.module.css` (+ class hooks in
   `BottomHandDock.tsx`, `HandCard.tsx`, `SecondaryQueueChip.tsx`, `HoldControls.tsx`, `TurnControls.tsx` only if
   needed) - one bottom-zone layout; dock sized to its cards, never over the left sidebar text.
3. Map-pick yield: while a map pick targets systems under the dock, the dock collapses to its handle (T-0497
   mechanism); `--hand-dock-clear` follows.
4. Planets tab look (all states above) and the Filter button / popover.
5. Tests next to the dock: collapsed state while a map pick targets under it; `--hand-dock-clear` updates; existing
   drag-to-play tests green.
6. Shots after, every repro case at both widths, in `## Result`, plus what was checked for (f).

## Done when

- In every repro case nothing in the bottom zone covers anything else; card labels are not cut; AG-19, AG-29, AG-30
  gone; drag from hand works; no box jumps when a follow prompt appears or the turn changes; planets read as a hand
  of cards in every state.
- Existing tests in `BottomHandDock/`, `TurnControls/`, `player/components/` stay green; no text under 12 px.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/game-shell/components/BottomHandDock src/domains/game-shell/components/TurnControls src/domains/player/components/PlanetCard
npx vitest --run src/domains/game-shell/components/BottomHandDock src/domains/game-shell/components/TurnControls src/domains/player/components src/styles
```

## Out of scope

- Hand dock behaviour (tabs, filter, payment from planets: T-0588, T-0589); turn panel logic (T-0634); the top bar
  (T-0635); the action panel (T-0640..T-0642); `PromptDock` behaviour; banner components (T-0563).

## Result

Not executed. Superseded by T-0673 (director 2026-12-17, user: one large designer ticket per surface instead of
small ones); its problem list is part of the T-0673 brief (bottom-zone checkpoint). No code changed.
