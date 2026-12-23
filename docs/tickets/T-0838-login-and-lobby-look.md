---
id: T-0838
title: Login, invite registration and lobby look polished in the game's style
status: done
owner: designer
scope: frontend
created: 2026-12-21
---

## Goal

The first thing an invited friend sees - the login screen, the invite registration and the lobby - looks like
part of the game, not a generic form. User decision 2026-12-21: a polished login screen matters more than speed.

## Context

- Plan: `docs/plans/online-beta.md`. Depends on T-0837 (working screens and their ARIA tests).
- Screens: `frontend/src/pages/LoginPage.tsx`, `InvitePage.tsx`, `LobbyPage.tsx` and their components in
  `frontend/src/domains/account/` (created by T-0837).
- Constraints: `docs/UI_DECISIONS.md`, `frontend/src/ds/STYLE.md`, 12 px font floor, stacking only from
  `frontend/src/styles/zIndexVariables.css`, reuse `frontend/src/ds/` primitives and the main menu's visual
  language (`frontend/src/pages/MainMenu.*`) so menu, login and lobby read as one product.
- Acceptance problems to solve:
  - Login and registration: clear focus order, visible errors next to the field, works at 1280x720 and 1920x1080,
    usable on a laptop touchpad; no FFG artwork that is not already used on the main menu (the login screen is
    the first public surface).
  - Lobby: the table list is the main element; table state (waiting / playing / finished), seats taken, public /
    private and "your table" readable at a glance; online list and chat secondary; empty states for "no tables" and
    "nobody online".
  - Admin screens (T-0839) follow the same look if they exist when this runs.
- Designer authority per `docs/tickets/QUEUE.md` (look only; no request logic or flow changes).
- ARIA-role tests from T-0837 must keep passing; update selectors only if a role or name legitimately changes.

## Steps

1. Baseline shots of the three screens at 1280x720 and 1920x1080 (dev server, plain T-0837 styling).
2. Visual and layout implementation of login, invite registration and lobby.
3. Test / selector updates where a role or accessible name changed.
4. Verification shots at the same two viewports; attach paths in `## Result` for the user to review.

## Done when

- Observable behaviour: the three screens look finished and consistent with the main menu at both viewports.
- Test: T-0837 page tests pass unchanged or with justified selector updates.
- Guard: no font below 12 px; no new z-index outside `zIndexVariables.css`.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/pages src/domains/account
npx vitest --run src/pages src/domains/account
npm run build
```

## Out of scope

- Request logic, routes, redirects (T-0837); the in-game UI.

## Result

Not built. Merged into T-0882: same style, same designer, one way from the login to the first round (queue clean-up, user
decision 2026-12-23). Its acceptance points were copied there.
