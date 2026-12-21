---
id: T-0865
title: Game screen UI prototype - 3 whole-screen layout variants at 2560x1440 the user flips between
status: done
owner: designer
scope: frontend
created: 2026-12-21
---

## Goal

The user picks the look of the whole game screen by flipping between 3 clearly different layout variants on the real,
running game (prototype skill, UI branch, sub-shape A: `?variant=a|b|c` on the game route, floating switcher at the
bottom). Target: the user's 2560x1440 monitor, a smaller and calmer UI where nothing overlaps.

## Context

- User 2026-12-21: "UI to jest masakra ... ciągle coś tu nachodzi ... gram na 2560x1440, UI niech będzie mniejsze ...
  podoba mi się tylko dok ręki, reszta do zmiany: wybór kart strategii (dalej nie na środku), decyzje, inne panele;
  panel transakcji do wywalenia i zrobienia na nowo jak w TI online". Designer has a free hand everywhere (hand dock: see the target look below).
- **Visual direction (user 2026-12-21): the user LIKES our style; the problem is that elements stick out and are not
  consistent.** The reference style is: the main menu (`frontend/src/pages/MainMenu.tsx`, `MainMenu.module.css`), the
  player panels under the map (`frontend/src/domains/player/components/deck/PlayerDeck.tsx`, `PlayerDeckRow.tsx`,
  `PlayerDeck.module.css`) and the map itself. Do not invent a new visual language: every other surface (decision
  windows, strategy card pick, tactical panel, Decisions / chat, top bar, Trades) adopts that style - same surfaces,
  borders, type, spacing, colours. The variants differ in **layout, size and placement**, not in style.
- **Hand dock may change too.** Target look = the user's favourite, commit `c588879c` (2026-11-29), shot
  `docs/plans/ref/hand-dock-2026-11-29-c588879c.png`: dark framed tile per card with the **whole** card back inside
  (not cropped), name in bold below, lock icon + timing line in small caps under it; the tab pills with counts, Undo /
  Hold / Boosts on the header row. `git show c588879c:frontend/src/domains/game-shell/components/BottomHandDock/` for
  the code. **All other tabs (promissory notes, relics, planets, etc.) use the same tile look - except the Techs tab**
  (stays as T-0856). All variants share this dock; height may stay low.
- Everything else may move, merge, shrink or be deleted.
- Must show per variant: action phase idle, tactical action panel + simple invasion, decision window (offer),
  strategy card pick (centred), player deck / score column (emblem and VP on one axis), Decisions + chat column, top
  bar, and a **Trades** full-screen view mock (players row of portrait cards with TG / commodities / notes and an
  "OFFER WAITS" / `+ OFFER` state; then a two-column transaction view "YOU GIVE" / "YOU GET" with TG and commodity
  steppers, "Promised for later - not binding" steppers, promissory notes as real cards "one at most", the partner's
  column shows the catalog of notes they could own, "their hand is hidden"). Reference: `docs/plans/trades-rework.md`.
  The Trades mock may use static data.
- UI scale: whole UI is scaled by CSS `zoom` via `--ui-scale` (`frontend/src/state/uiScale.ts`,
  `frontend/src/utils/layoutViewport.ts:4-45`, `frontend/src/styles/themeSharedTokens.css:35-41`); variants may pick a
  smaller default scale for 2560.
- Hard limits: `docs/UI_DECISIONS.md` (map-only planet/system choice, reaction banner slot at the top, nothing covers
  the top bar), layers only from `frontend/src/styles/zIndexVariables.css`, 12 px text floor (at the chosen scale).
- Prototype rules (`.agents/skills/prototype/SKILL.md`, `UI.md`): throwaway, marked as prototype, no tests, no polish,
  one command to run; kept afterwards on branch `prototype/game-screen`, not on main.
- Designer may not switch branches: the **orchestrator** creates a worktree on `prototype/game-screen` (opencode
  `worktree_create`) and runs the designer there, so builder rows on main run in parallel; the orchestrator commits
  the prototype to that branch and tells the user the run command (backend + frontend from the worktree, other ports).
- Game state for shots: load a save (`uv run python -m src.api --save saves/<file>.db`) or the visual fixtures
  (`npm run e2e:visual:fixtures`).

## Steps

1. Baseline shots at 2560x1440 of the states listed above (current main).
2. Build variants a, b, c behind `?variant=` with the floating switcher (prototype-named files next to the real
   components, e.g. `+frontend/src/prototype/gameScreen/README.md` with the run command and what each variant tries).
3. Shots of each variant for the same states at 2560x1440 (and one 1920x1080 check that nothing overlaps).
4. `## Result`: the shot grid and the run command. The user picks a variant or a mix; the director records the pick in
   T-0866.

## Done when

- The user can run the game, flip `?variant=a|b|c` and compare; shots are in `## Result`.
- `npx tsc --noEmit -p tsconfig.app.json` passes (prototype code compiles); nothing else required.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
```

## Out of scope

- Behaviour changes, tests, backend, the Techs tab, merging to main (the prototype lives on `prototype/game-screen`).

## Result

### Attempt 2

Re-shot all 30 variant images and retained the nine main references. Reviewed the full screens, including each 1920×1080 idle shot. `npx tsc --noEmit -p tsconfig.app.json` and `git diff --check` passed. The first cold Vite navigation timed out; after startup, Playwright verified the seven Orbit controls and deck round trip on port 5398. The local mock showed Saar / Ral Nel and no doubled articles in all three transaction views.

The same gallery paths now compare three different ways to use the board:

- **A · Inbox:** turn order, actions and a compact tile tray on the left. Decisions stay above a shared Activity / Chat rail on the right.
- **B · Bridge:** phase, initiative and commands in one horizontal strip. A taller hand rack stays beside the map; messages open on demand.
- **C · Orbit:** the board starts clear. Edge buttons open turn, action, strategy, hand and communication panels. Tactical prompts still appear automatically.

The 2560×1440 opening zoom is **45%**, up from main's 40% (41% with a reaction banner). **Players & VP** jumps directly to the real player rows, with each enlarged emblem centred above its score. **Map** returns to the board. Trades now uses the viewer rather than the active player: the comparison shows The Clan of Saar giving and The Ral Nel Consortium on the other side. The mock substitutes the full faction name once per placeholder.

Worktree `C:\Users\Karol\Desktop\pax-game-screen-proto`, branch `prototype/game-screen`. From that directory:

```powershell
node frontend/src/prototype/gameScreen/run.mjs
```

Open `http://127.0.0.1:5398/game?variant=a` (API 8198). Switch layouts in place using the bar below the hand; `Trades` there also works outside your turn. No query gives the original game. The launcher uses the worktree's disposable `saves/prototype.db`, not the original. Normal game actions can change the copy. Trade selections and Ready are illustrative only.

**Shot grid:** open `C:\Users\Karol\Desktop\pax-game-screen-proto\fuzz_reports\prototype_game_screen\index.html` locally. Click any image for full size. Files in the same folder:

| State | Main | A · Inbox | B · Bridge | C · Orbit |
|---|---|---|---|---|
| Action idle | main-idle.png | a-idle.png | b-idle.png | c-idle.png |
| Tactical production | main-tactical.png | a-tactical.png | b-tactical.png | c-tactical.png |
| Simple invasion | main-invasion.png | a-invasion.png | b-invasion.png | c-invasion.png |
| Agent offer | main-offer.png | a-offer.png | b-offer.png | c-offer.png |
| Strategy pick | main-strategy.png | a-strategy.png | b-strategy.png | c-strategy.png |
| Player deck | main-deck.png | a-deck.png | b-deck.png | c-deck.png |
| Decisions + chat | main-chat.png | a-chat.png | b-chat.png | c-chat.png |
| Partners | main-trades.png | a-trades.png | b-trades.png | c-trades.png |
| Transaction | main-transaction.png | a-transaction.png | b-transaction.png | c-transaction.png |
| Idle, 1920×1080 | — | a-1080.png | b-1080.png | c-1080.png |

Other rows are 2560×1440. The centred strategy pickers use a shallow fan, 4×2 grid and straight row respectively. The user can mix these in T-0866.

Files: `frontend/src/prototype/gameScreen/{README.md,run.mjs,GameScreenPrototype.tsx,prototype.css}` and integration in `PannableMapView.tsx`, `TurnControls.tsx`, `BottomHandDock.tsx`, `ZoomControls.tsx`, `uiScale.ts`. Uses the Vite dev server, not a production build. `npx tsc --noEmit -p tsconfig.app.json` and `git diff --check` passed. No tests, lint, build or backend QA per prototype scope.

Opus shot check: attempt 1 sent back (variants were near copies of main, A/B mirrored, map smaller, Trades sides
inverted). Attempt 2 OK (`a-idle`, `b-idle`, `c-idle`, `b-1080`, `b-transaction`, `c-offer`): three distinct layouts,
map 45%, Trades sides right. Open for the user: every variant moves the hand dock from the bottom tray into a left
column grid (tile look kept). Code reviewers skipped on purpose (throwaway prototype, never merged to main).
Committed to `prototype/game-screen` as `816334fa`.

## Progress

- Attempt 2 complete: `prototype.css:165` keeps the deck headers below the seat bar. `GameScreenPrototype.tsx:100` uses the viewer for Trades. Gallery and README updated; next step is layout selection.

- Attempt 2 last pass: the seat bar covered the lane headings, not the rows; reserved its height above `Player areas` in `prototype.css:170`. `GameScreenPrototype.tsx:16` now accounts for a live reaction above Bridge. Verified all three Trades headings and note text in Playwright. Next: refresh the preview, final grid and TypeScript.

- Attempt 2 visual pass: `PannableMapView.tsx:253` contains the strategy overlay inside the game-state frame. Orbit now hides only the panel. Bridge header width, tactical slots and deck re-anchoring corrected; default board now 45% vs 40% on main. First capture verified Saar gives, Ral Nel receives the offer, no doubled articles (`GameScreenPrototype.tsx:98`). Next: verify adjusted screenshots and compile.

- Attempt 2 implementation: `GameScreenPrototype.tsx:25` switches Inbox, Bridge and Orbit, with Players & VP navigation and viewer-based Trades. `prototype.css:109` starts the new board framing and drawer rules. Next: inspect live captures and correct any clipping.

- Attempt 2: the old `GameScreenPrototype.tsx:19` shrank the board, and `prototype.css:49` mirrored the same rails. Replacing these with one inbox, horizontal commands, and edge drawers. `PlayerDeck.tsx:47` already supplies the rows; navigate straight to them rather than stopping mid-scoreboard. Next: layouts, viewer-relative Trades, re-capture and tsc.

- Final: all 39 PNGs linked in `fuzz_reports/prototype_game_screen/index.html:1`. Checked whole screens and corrected the Console dock at 1080 and strategy margins (`prototype.css`, final rules). Confirmed the live route with all three switches after disabling the Windows file watcher in `run.mjs:12`. Final TypeScript check passed. Next: user layout choice in T-0866.

- Baselines in `pax-game-screen-proto/fuzz_reports/prototype_game_screen/main-*.png`. The copied save starts in a reaction pause; isolated fixtures use `scripts/e2e_server.py:168` to stop bots advancing them. `frontend/src/styles/windowSlots.css:43` owns the rail geometry. Next: three rail arrangements, shared tiles, Trades, screenshots and type check.
- `frontend/src/prototype/gameScreen/GameScreenPrototype.tsx:13` mounts the switcher and local Trades mock. `prototype.css:1` scopes the three layouts. Next: verify all states by eye and check TypeScript.
- First type check passed. Whole-screen review found the Mirror toolbar over the invasion heading and the compact board behind the tray. Moved the toolbar to the message side and adjusted initial map framing (`GameScreenPrototype.tsx:13`). `run.mjs:5` launched the copied game on 8198/5398; the live clock releases the pause for idle. Next: final captures and recheck changed TS.
