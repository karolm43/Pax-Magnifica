---
id: T-0596
title: Look of the setup window - home panel, secret pick, and a proper Custodians + public objectives reveal
status: open
owner: designer
scope: frontend
created: 2026-12-14
---

## Goal

The first screen of every game looks finished: a clear two-column layout (Your home | Secret objective), planet cards
with unit chips that read at a glance, big secret objective cards with an obvious "keep" state, a calm waiting list
with player chips. The ending is a small ceremony instead of today's plain rows: the Custodians token drops onto
Mecatol Rex, then the two Stage I objectives flip face up as real objective cards (the other eight shown as face-down
backs in two short stacks), then **Begin**. The user called the current public objectives part ugly - this replaces it.

## Context

- Behaviour from T-0594 (`GameSetupOverlay.tsx`, `HomeSetupPanel.tsx`), shell `FullscreenWindow` from `@/ds`
  (already used by the overlay, `GameSetupOverlay.tsx:18`).
- Current look: `frontend/src/domains/setup/GameSetupOverlay.module.css` (399 lines); objective rows `ObjectiveRow`
  Stage I/II (`GameSetupOverlay.tsx:475-480`), Custodians stage art `token_custodian.png` (`:427`).
- Reuse game card components (same object = same component): `SecretObjectiveCard`
  (`frontend/src/domains/cards/components/SecretObjectiveCard`), the public objective card component used by the
  objectives panel (grep `PublicObjectiveCard` / `ObjectiveCard` under `frontend/src/domains/objectives`), card backs
  `assetUrl("/player_area/cardback_public1.png")` / `public2` (`BottomHandDock/HandCard.tsx:69-76`).
- Animations: no invented dice; card flips and the token drop are allowed; respect `prefers-reduced-motion`.
- 12 px text floor; z-index only from `frontend/src/styles/zIndexVariables.css`; nothing covers the top bar.
- Balanced layout, no jumping: `docs/UI_DECISIONS.md` (f) (user decision 2026-12-16).

## Steps

1. `GameSetupOverlay.module.css` (+ `+frontend/src/domains/setup/HomeSetupPanel.module.css`) - two-column layout,
   home panel, secret cards, waiting list.
2. Reveal sequence - token drop + card flips + face-down stacks + Begin (class hooks in `GameSetupOverlay.tsx` only).
3. Check by eye at 1366x768 and 1920x1080 for a 1-planet home (e.g. Sol), a 3-planet home (e.g. Arborec/Ghosts) and a
   tech chooser (Winnu); list what you saw in `## Result`.

## Done when

- Setup screen and reveal look finished at both sizes; tests green; no text under 12 px.
- (f) checked by eye at 1366x768 and 1920x1080; what was checked is listed in `## Result`.
- The home column and the secret objective column end on the same line (no long bar left / short bar right); the
  reveal ceremony is centred.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/setup
npx vitest --run src/domains/setup src/styles
```

## Out of scope

- Behaviour, `GameIntro.tsx`, the lobby.
