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

- Round 2 (2026-12-22): style D is built in the worktree (`frontend/src/prototype/artDirection/StyleD.tsx`, `styleD.css`),
  default without `?style=`; first full shot set in `round2/` (`flow.mjs` activation, `card.mjs` picked card, `shots.mjs`).
- Round 2, later user remarks (same day), in work: (1) Tactic/Fleet/Strategy with the real `CommandCounter` art, (2) hand
  dock BAR restyled with written section names and TI Digital-like Undo/Hold/Boosts, cards untouched, (3) picked strategy
  card flips to its back when used, (4) every full view reachable (General and Player were missing). Then: re-shoot, sheet,
  tsc, build, `### Round 2` in the result.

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

State 2026-12-22, final: second critique round fixed, final shots and sheet taken, tsc and build green, own servers stopped.
See `## Result`.

Build plan: new HUD per style mounted in `PannableMapView.tsx` behind `?style=`, old HUD hidden but still mounted so its
windows and handlers keep working. Hooks: `TurnControls.tsx` (turn actions), `BottomHandDock.tsx` (hand and card drag),
`StrategyCardTable.tsx` with `useStrategyPicker` (pick), `useActivityFeed` with `describeActivity` (log),
`usePlanetEconomics` (resources), `useMainTabStore` (navigation).

Earlier block, resolved: the designer role could not write into the worktree; the user chose (2026-12-22) an `edit` allow rule
for the worktree's `frontend/**` in `designer.md`, and writes have worked since.

## Result

**Run it** (from `C:\Users\Karol\Desktop\pax-game-screen-proto`; own ports 8198 / 5398, own save copies; stopped now):

```bash
node frontend/src/prototype/artDirection/run.mjs action --reset
```

Open `http://127.0.0.1:5398/game?style=a` (or `b`, `c`). The small grey bar at the top centre switches the style and jumps
between Live game, Your turn, Their turn, Strategy pick and Transaction without a reload. Instead of `action`, `others`
starts with Mahact acting (add `--no-bots` to hold it there) and `strategy` with your real pick.

**Shots** in the worktree's `fuzz_reports/art-direction/`: `sheet.png` (rows A, B, C; columns your turn, other turn, strategy,
transaction, hand), `<style>-1-your-turn` to `<style>-5-hand` at 2560x1440, and `<style>-1-your-turn-1920x1080` /
`-1366x768`. `wip/` holds working shots only.

**Checked:** `tsc` and `npm run build` exit 0. In the browser: Activate system starts the real step, and it survives a switch
from C to A; claiming Technology reached the server; Escape closes the transaction; zoom steps work; no interface text of
the new HUD or hand is under 12 px (measured at 2560x1440); the action bar has the same position and size on your turn and
on another player's turn in all three styles. Dragging a card to play it was not tried in the new hand.

**Rules broken on purpose**

- All three: the one-gold rule, the `STYLE.md` font roles and the shared panel recipe, because each style needs its own
  light, type and material. Card fronts are redrawn from art already in the repo, so cards read as cards. The hand shows
  all groups at once.
- A: no panels at all; serif display titles; the strategy cards use their own eight colours as full surfaces.
- B: hexagons in place of cut corners; Slider for labels; card art tinted blue so that only players carry colour.
- C: a light interface in a dark design system; book serif; one vermilion accent; paper sheets tilted by a degree.

**Not real or not restyled:** the transaction is static content and sends nothing. Objectives, Players, General, combat,
decision windows and the map tiles keep the old look. At 1366x768 a few long card names break mid-word, and in A and C
overlapped cards hide the end of their names until hovered.

**Recommendation: A "Transmission".** It continues the main menu and gives the portraits the most room, both of which the
user already likes. It has no boxes at all, which answers "boxes in boxes" directly, and the existing dark windows can move to
it one by one. Take one idea from C: a single large control for the next step, as A's text menu is the quietest of the
three. Weak point of A: its text sits on art, so every new screen needs its dark gradients checked for contrast.
B is the clearest to operate but the closest to TI Digital, and its blue cards are harder to tell apart. C is the most
original, but the dark map fights the paper and every remaining window would have to be repainted before it looks whole.

**For the orchestrator:** give the user the address, record the pick in `docs/plans/ui-refactor.md`. Nothing is committed.

## Round 2 (user answer 2026-12-22)

No style was picked whole. Build one combined direction, `?style=d`, from decisions 13-19 in `docs/plans/ui-refactor.md`.
The user's own words (Polish):

> za daleko odeszliśmy od styli strony trochę tło nad mapą nie może być grafiką bo jest nieczytalnie opcja a najładniejsza ale
> ręka mi się nie podoba w opcji b górny pasek ogólny zamysł odrby ale wgyląda neiporfesionalnie więc styl a nie chcemy też
> tyle grafik frakcji to za dużo szczególnie karty używamy tylko tułów kart jak teraz nie dawaj tam grafik pasek może być tez
> asymetryczny rzedami jak w grze na steam nie jest też ważne która runda tak bardzo no i najważniejsze ten cały panel pod
> planszą zostaje niezmieniony on też am dobry ui jego nie ruszamy z c jest spoko przycisk ale to dajmy koniec tury tam panel
> aktywacji jej do przemyslaniea to menu kołowe fajne z b tylko pass koniec tury na środku, strtegy pcik chce widzieć te karty
> i ich grafiki tak samo w grze chce miec ta karte jak wybrałem tanzakcji to wgl nie rozumiem jest za mało info za dużo
> grafiki frakcji karty mają być jak karty małe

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
