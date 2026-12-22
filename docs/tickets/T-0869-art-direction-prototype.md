---
id: T-0869
title: Art direction prototype - three different visual styles on real game screens, the user picks one
status: in-progress
owner: designer
scope: frontend
created: 2026-12-22
---

## Goal

The user flips between three complete, professional visual styles inside the running game and picks one, or parts of
several. The pick becomes the art direction for every later screen of the UI refactor.

## Context

- Spec: `docs/plans/ui-refactor.md`. Method: `.agents/skills/prototype/SKILL.md` and `.agents/skills/prototype/UI.md`.
- Worktree `..\pax-game-screen-proto`, branch `prototype/art-direction` from `ui-refactor`. Throwaway code: it is never
  merged, only the decision and the shots are kept.
- **Artistic freedom (user 2026-12-22): "I want professionalism, but also artistic freedom for the designers."** Shape,
  colour, type, texture, light, spacing, icons and motion are yours. `frontend/src/ds/STYLE.md` and the look rules in
  `docs/UI_DECISIONS.md` (one gold, font roles, cut corners) may be broken here; list what you broke and why.
- Why the last prototype (T-0865) failed: its three variants moved the same boxes around in the same style. The user:
  "none, it did nothing". Here the variants differ in **style**, visible at first glance.
- What the user likes: our main menu, the map and the faction portraits (`frontend/public/faction_portraits/`), the
  graphics and box layout of the battle scenes, and Twilight Imperium Digital on Steam (app 3669430). Local references in
  `fuzz_reports/ui-refactor/` of the main tree: `ti-1.jpg` to `ti-5.jpg`, `ref-user-topbar.png`, `ref-user-hand.png`.
  Learn from its quality and structure; do not copy or commit its artwork, icons or fonts.
- What the user dislikes: boxes in boxes, many competing accents, cards that do not look like cards, an action panel that
  shrinks between turns.
- Still fixed: the game stays playable, board zoom, 12 px font floor, text contrast, the top bar and banner slot stay free.

## Steps

1. Before any code, write in `## Progress` one paragraph per direction: idea, mood, material, type, colour, one signature
   element. At least one is close to the main menu, at least one is clearly bolder. Drop any two that sound alike.
2. Build all three behind `?style=a|b|c` with an on-screen switch, on the real game with a real save: action screen on your
   turn and on another player's turn, strategy pick, one transaction (static content is fine), hand with cards.
3. Look at the shots at 2560x1440 with a critical eye and improve each direction at least once before showing it.
4. Shots of every state per style, plus one side-by-side sheet, into the worktree's `fuzz_reports/art-direction/`.
5. `## Result`: run command and address, shots, broken rules, and your own recommendation with reasons. Set
   `status: review`; the orchestrator gives the user the address and records the answer.

## Progress

Directions (written before any code, 2026-12-22). They differ in light, shape and layout, not only in colour.

- **A "Transmission" (close to the main menu).** Idea: the game screen is the next shot of the main menu film. Mood: warm,
  cinematic, quiet. Material: no panels at all; text and art sit on the menu's nebula, held by soft dark gradients that
  bleed off the screen edges. Type: Ambroise Firmin for the title moments, Handel Gothic for actions, IBM Plex Sans for
  reading. Colour: near-black brown, amber-to-red menu gradient, ivory text. Signature: the active player's large portrait
  melts into the lower left corner, and your actions are a right-aligned text menu like the main menu's.
- **B "Command Table" (hologram, nearest to TI Digital's structure).** Idea: the admiral's holo table on a flagship. Mood:
  cold, precise, technical. Material: deep ultramarine glass with thin cream drafting lines. Type: Slider for labels and
  numbers, IBM Plex Sans for reading. Colour: navy and cream, player colour only as identity. Signature: everything you
  can press or be is a hexagon - a honeycomb of player portraits and a honeycomb command cell around one large hex.
- **C "Imperial Archive" (clearly bolder).** Idea: the paper table of the Lazax bureaucracy on Mecatol Rex; the map lies
  on a pale star chart. Mood: ceremonial, bright, tactile. Material: bone paper, ink, engraved rules, real shadows; the
  only light interface of the three. Type: an old-style book serif for titles, a plain sans for reading. Colour: bone and
  ink with one vermilion. Signature: the wax seal - the next step is a round seal you press, a transaction is a treaty
  with two seals.

Dropped: a player-coloured poster style with slanted slabs (too close to B in shape, and six player colours would compete).

Done: references and game-shell code read; two seed saves copied into the worktree (`saves/art-action.seed.db` from
`fuzz_reports/ingame_review/seed/game/midgame_action_r2.db`, `saves/art-strategy.seed.db` from `midgame_strategy_r3.db`,
both git-ignored, not yet opened in the game). No prototype code exists yet; no server was started.

Next, once unblocked: launcher `frontend/src/prototype/artDirection/run.mjs` (8198 / 5398), shared data layer, then A, B, C.

State 2026-12-22 13:20: worktree has the launcher (`run.mjs`), `art.ts` (URL switch), `data.ts` (real data, presses the hidden
old buttons), `CardFace.tsx`, `HandGroup.tsx`, `ArtDirection.tsx`, `base.css`, style A written, B and C next. The PAX 1.0
seeds were unusable; scenes are now cut from `saves/prototype.db`: `art-action` (your turn), `art-others` (Mahact acting,
start with `--no-bots`), `art-strategy` (your pick, two cards taken), all with a normal hand and scores.

State 2026-12-22, later: A, B and C all built and running, `shots.mjs` takes every state. First critique round fixed (old log
and toolbar hidden, board clears hand and tokens, faces reframed, C seal moved onto the chosen decree). Next: second look,
real other-player turn from `art-others`, 1080p and 768p shots, sheet, tsc + build, Result.

Build plan: new HUD per style mounted in `PannableMapView.tsx` behind `?style=`, old HUD hidden but still mounted so its
windows and handlers keep working. Hooks: `TurnControls.tsx` (turn actions), `BottomHandDock.tsx` (hand and card drag),
`StrategyCardTable.tsx` with `useStrategyPicker` (pick), `useActivityFeed` with `describeActivity` (log),
`usePlanetEconomics` (resources), `useMainTabStore` (navigation).

## Question

The designer role cannot write into the worktree. The first file there was refused with `Permission denied: edit`:
`.opencode/agents/designer.md` denies `edit` on `*` and allows only `frontend/src/**`, `frontend/index.html`,
`frontend/e2e/**` and `docs/tickets/**`, and `..\pax-game-screen-proto` is outside those paths. The shell could write the
files, but that would go around the deny rule, so it was not used. Which way should it be opened?

1. Run the designer in a session whose directory is the worktree, so `frontend/src/**` should match there. The ticket in
   the main tree may then be out of reach, so progress would need another place.
2. Add an `edit` allow rule for the worktree's `frontend/**` to `designer.md`. The session keeps the main tree and the
   ticket. The exact path form for a folder outside the project has not been tested.
3. Explicit permission to write the worktree files through the shell for this ticket only.

**Answer (user, 2026-12-22):** option 2. **Retry after it:** the same session wrote to the absolute path
`C:\Users\Karol\Desktop\pax-game-screen-proto\frontend\src\prototype\artDirection\run.mjs` and was refused again with
`{"error":{"type":"permission.rejected","message":"Permission denied: edit"},"content":[]}`; the rule was not in the file yet.
**Resolved:** the user added the rule to `designer.md` (line 63); the third write, same absolute path, succeeded.

## Done when

- The three styles are told apart at a glance on the side-by-side sheet, without reading labels.
- Every listed screen works in every style, and the user can switch without a reload losing the game.
- The user has picked a style or named the parts to combine; the answer is written into `docs/plans/ui-refactor.md`.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npm run build
```

No unit tests and no code reviews: the code is thrown away.

## Out of scope

- Production code, backend, battle, agenda and setup screens, sounds.
