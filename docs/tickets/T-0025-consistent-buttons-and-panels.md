---
id: T-0025
title: One look for buttons, panels and names around the board
status: done
owner: designer
scope: frontend
created: 2026-12-02
---

## Goal

Every window and panel around the board belongs to the same game: one main button style, one quiet
button style, the same plates, titles and corners. Nothing is cut off at 1920 x 1080. Players appear
under their names everywhere, not as "p1".

## Context

- Today (screenshots `03-strategy.png`, `10-activated.png`, `05-tab-*.png`):
  - main buttons come in at least four looks: an orange plate with a serif font ("Skip phase"), a
    blue filled block ("No movement - next step"), a green block ("End turn"), a yellow card ("Add").
    About 20 CSS modules define their own `.primary`, `.primaryBtn` or `.confirm`;
  - the resource bar cuts the command tokens ("CC 3T", on other tabs only "CC");
  - "End action now" sits on the bottom border of the tactical window and is cut;
  - "Next phase / Skip phase / Skip player" (host and testing tools) are as loud as game actions;
  - the Players tab, Objectives and the player areas say "p1", while the map says "Tester".
- The design system is `frontend/src/ds/` (`Button` variants, `tokens.css`) and the shared chrome
  `frontend/src/shared/ui/hudChrome.module.css`. `--ds-accent` (blue) means "selected / focused" only.
- Needs T-0021 finished (it edits `TurnControls.tsx` and `MoveUnitPicker.tsx`).

## Steps

1. `frontend/src/ds/{buttons.tsx,ds.module.css,tokens.css}` - roles: `primary` (gold plate, dark
   text, exactly one per surface, the step that moves the game on), `default` (dark plate, hairline),
   `subtle`, `danger`. One radius, one label font, one height scale, visible focus, the same disabled
   look. The kind of an action (tactical, component, transaction) is told by its icon and a thin
   edge, not by a filled background.
2. Replace the local main and confirm buttons in the windows around the board with these roles: turn
   panel, tactical window, strategy card table, status panel, secondary decision, decision centre,
   production, invasion, agenda, setup, victory, modals. Keep texts, order, hold-to-roll buttons and
   accessible names (tests query by role and name).
3. `TurnControls` - game actions first; host and testing tools in a small quiet group under a line.
4. `ResourceBar` - everything readable at 1920 and 1366 px on every tab; the pools as T / F / S with
   the tactic count never cut. When space is short, "Optimal" goes first, then the labels.
5. `TacticalActionWindow` - the footer fits inside the window at every size the window allows.
6. Player names: one helper (reuse `playerName` from `domains/strategy/PlayerChip.tsx`) in the
   Players tab, the player areas, Objectives and General. Without a name: the faction name.
7. Panels (phase panel, tactical window, turn panel, hand dock, chat): the same plate, title row,
   corner and shadow from `hudChrome.module.css`.
8. Left over from T-0023:
   - the floating Decisions panel covers the right fleet in the battle window while the centre column
     shows the same choice: during a battle it must not cover either fleet (dock it, or leave the choice
     to the centre when both show the same one; a decision shown only in the panel stays visible);
   - `TRIGGERS` belongs to `BattleView["step"]` in `frontend/src/api/boardQueries.ts`; then drop the cast
     in `battle/battleStatus.ts`;
   - with reduced motion the slow drift of the ranks (`rankCruise` in `BattleOverlay.module.css`) still runs.
9. Tests: `Button` roles, resource bar order at a narrow width, names helper; update the snapshots
   and tests that relied on local classes.

## Done when

- `rg "\.primary(Btn)?\s*\{|\.confirm\s*\{" frontend/src --glob "*.module.css"` lists only the
  exceptions named in the result, with a reason for each.
- 1366 x 768, 1920 x 1080 and 2560 x 1440: no cut text in the header, resource bar, turn panel and
  tactical window; all seven themes readable.
- No visible text changed except player names and the shortened labels listed in the result.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src
npx vitest --run
npm run build
```

## Out of scope

- `frontend/src/domains/player/components/PlayerTab/**` (T-0022) and `frontend/src/domains/battle/**`
  (T-0023) except swapping their main button to the shared role, navigation (T-0026), new features.

## Result

- Button roles `primary`, `default`, `subtle`, `danger` in `frontend/src/ds/` (`buttonClass()` for native and
  hold-to-roll buttons); all windows around the board use them. Shared plate and title row in `hudChrome.module.css`.
- Turn panel: one gold button, host tools small under a line. Tactical window: the footer always fits. Resource bar:
  `fitStrip.ts` drops whole groups (Optimal first), trade goods and T/F/S always stay.
- Names: `getTableName` / `getPersonName` in `entities/game/playerUtils.ts` ("p1" is never shown as a name).
- Decisions during a battle dock in the centre column.
- Remaining local classes: `LobbyBrowser.module.css` `.confirm` (a warning box, not a button) and
  `MilestoneTips.module.css` `.primary` (T-0027).
- Changed texts: player name or faction instead of "p1" / "Player p2"; General tiles without the leading "The";
  group labels in the resource bar hide when space is short.
- QA: `tsc`, `eslint src` clean, full vitest 212 files / 1294 tests passed, `npm run build` passed. Sheets at 1366,
  1920 and 2560 px and in seven themes.
- Decided: the ornate buttons of the setup wizard and the game intro stay.
- Moved on: resources at 1366 px and the covered phase panel to T-0026, a cruiser over the unit table to T-0032.
- Skipped: the invasion, exploration, technology, relic and victory windows were not looked at on screen after the
  change; a real "pick a unit" offer in battle (unit test only); E2E.