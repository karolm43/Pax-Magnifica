---
id: T-0869
title: Art direction prototype - three different visual styles on real game screens, the user picks one
status: done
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

- Round 3 (2026-12-22), in work. Plan: bar = two-row wings (resources left, units right) around the tokens, icon page set, real
  menu; vertical map rail (zoom, lenses) left of the board; search in the bar; board area under a fixed 60 px bar so that
  `tableNav` jumps and `SeatBar` work as on `main`; transaction rebuilt in a new file `TradeD.tsx` (partner across the table on
  top, you at the bottom, the deal between, one seal). Own servers: `run.mjs action --port=5399` (backend 8199). Shots: `round3/`.
  - Finding: at 1366x768 the map area is only 700 px tall (`--app-header-height` is overridden there), which is why the area under
    the board peeked out; round 2 hid it with `opacity: 0` (`base.css:49`). Fix = right height, no hiding.
  - **Incident 16:22:56:** the designer created and deleted a temporary `tmp.mjs` in the prototype folder; Vite's watcher died on it
    (`EBUSY`) and took down the designer's server (5399). and the user's (5398 / 8198), same error in its log. `tmp.mjs` is gone;
    the user's server is being restarted for the user, not by the designer. Scratch files go to `fuzz_reports/`, never `frontend/src`.
  - Finished: points 1-10, 12, 13 and decisions 35-36 built, checked and shot; point 11 cancelled by the user. QA green, own
    servers stopped, see `### Round 3` in the result. Checks: `round3.mjs` (1-10), `round3b.mjs` (5, 12, 13).
  - Order: (1) `StyleD.tsx`/`styleD.css`/`data.ts` points 1-10, (2) `TradeD.tsx` point 11, (3) `round3.mjs` shots and critique, (4) QA.
- Round 2 (2026-12-22): style D is built in the worktree (`frontend/src/prototype/artDirection/StyleD.tsx`, `styleD.css`),
  default without `?style=`; first full shot set in `round2/` (`flow.mjs` activation, `card.mjs` picked card, `shots.mjs`).
- Round 2, later user remarks (same day), in work: (1) Tactic/Fleet/Strategy with the real `CommandCounter` art, (2) hand
  dock BAR restyled with written section names and TI Digital-like Undo/Hold/Boosts, cards untouched, (3) picked strategy
  card flips to its back when used, (4) every full view reachable (General and Player were missing). Then: re-shoot, sheet,
  tsc, build, `### Round 2` in the result.
  Done: all four built, final shots at three sizes, sheets, tsc, eslint and build. See `### Round 2` in the result.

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

### Round 2

One combined direction, style D, now the default. From `C:\Users\Karol\Desktop\pax-game-screen-proto`:

```bash
node frontend/src/prototype/artDirection/run.mjs action --reset
```

Open `http://127.0.0.1:5398/game`. `?style=today` is the current app, `a`, `b`, `c` are the first round. `others --no-bots`
and `strategy` start the other two scenes. Nothing is committed.

**What the user asked for, and where it is**

- *Too far from our style, art behind the map:* only `src/ds` colours, type and buttons; plain ground, no artwork.
- *Top bar:* one bar with economy, command tokens, ships and pages. Tactic / Fleet / Strategy are the player's own
  `CommandCounter` tokens (colour and faction emblem), with outlined numbers and names on them. The round is small text.
- *Hand:* the cards are the real `HandCard`, same size, backs and drag. The bar has written names with counts (Planets,
  Action cards, Objectives, Promissory notes, Relics, Technologies). Undo, Hold and Boosts are hairline hexagons with their
  names, in their own cell. One section is open at a time: two do not fit without smaller cards.
- *Actions:* hexagon menu with the seal in its centre, same place and size every turn. Gold = End turn, red = Pass, dark =
  neither, with the reason written on it.
- *Activation:* one panel at the right: chosen system with planet values, the five steps, what to do now, Undo activation,
  End action now, and one gold next step. The chosen system has a gold outline on the map. This is the real flow.
- *Strategy pick:* the eight printed cards, readable; taken ones dark with the owner's name; bonus trade goods as a badge.
- *Picked card:* lies at the lower left as the printed card. When used it flips to its back; pointing at it or focusing it
  turns the face up, larger. Without motion when the system asks for reduced motion.
- *Transaction:* You give / You get on top, each side's stock below, real small note cards, who accepted, and what the button
  does. No faction art beyond the small emblem.
- *Full views:* Objectives, General, Player, Players, Full log and Menu are in the bar. The bar stays on every view, marks the
  open one and has a gold "Map" button back.

**My readings, for the user to confirm**

- Ships in place of technology colours: one icon per ship type with the number on the board, the number left to build on hover.
- The "Objectives" section keeps that name, because it holds the public objectives too, not only the secret ones.
- The strategy card back is redrawn as SVG after `SC<n>Back.png`: the file is 128 px and looked soft at about 295 px.

**Shots** in the worktree's `fuzz_reports/art-direction/round2/`: `sheet-main-vs-d.png` (current app beside D), `sheet-d.png`,
and `1-your-turn`, `2-other-turn`, `3-activation-a` to `-e`, `4-strategy-pick`, `5-card-in-play-a` to `-d`, `6-transaction`
at 2560x1440, 1920x1080 and 1366x768; `7-view-*` at 2560x1440. `wip/` is working material.

**Not real or not restyled:** the transaction is static content and sends nothing. The full views, the menu row, decision
windows, combat and the map keep the old look; the full views leave an empty strip of about 50 px at the bottom. The hand bar
was not checked with a queued secondary (a fourth tool). Styles A, B and C now show the real hand dock too.

**QA (worktree, 2026-12-22):** `npx tsc --noEmit -p tsconfig.app.json` no errors; `npx eslint` on the prototype folder and
`BottomHandDock.tsx` no issues; `npm run build` passed. `views.mjs` opened every full view and came back to the map at all three
sizes. Skipped: vitest and e2e (throwaway code); the flip back to the face when a card is readied was not played through,
and reduced motion was not checked in a browser. Own servers (5399 / 8199) are stopped.

### Round 3

Style D, corrected. Same start command and address as round 2. `run.mjs strategy --no-bots` shows the real strategy pick. In the
action save the switch bar's "Strategy pick" is only a preview, and its Take button sends nothing.

1. *Bar:* "Custodian Engine", board search, and counts for infantry, mechs and structures next to the ships.
2. *Pages:* one icon set, the open page lit. Below about 1880 px only the icons stay, with their names as accessible names.
3. *Menu:* a real menu (settings, shortcuts, how to play, tour, undo, bug report and the rest) instead of the old header row.
4. *Map tools:* zoom, Fit and all lenses in one rail left of the board, with their keys.
5. *Strategy card* (decisions 35, 36): smaller; used or not, it lifts 4-7 px, grows 1.03 and has a thin light outline. A click or
   Enter opens the hand's own info bar (`SmoothPopover` + `StrategyCardDetailsCard`). A used card stays on its back. Second click,
   Escape or a click outside closes it. The click never plays the card.
6. *Activity:* the whole log scrolls (wheel, PageDown); a new entry does not move the line being read.
7. *Area under the board:* back, with its seat bar and jumps (G, 3, B).
8. *Seal:* text font, no turning. During a strategy pick it says whose pick it is instead of "End turn".
9. *Less text:* "played this round", "choose a system on the map" and similar lines are gone.
10. *Symmetry:* the gaps left and right of the tokens are equal: 21.7 / 20.0 / 17.0 px at 2560 / 1920 / 1366, also when every
    count has two digits.
11. *Transaction:* **cancelled by the user.** A rebuilt panel (`TradeD.tsx`) is in the code, compiles and only plays a local demo:
    it sends nothing. Not a proposal; its shots were removed.
12. *Strategy pick* (decision 32, `FanD.tsx`): the printed cards as a fan at the foot of the map. Bar, players, activity and hand
    stay visible. A card under the pointer or focus comes out large and upright; its neighbours do not move. A click keeps it out
    and shows "Take <card>" at its foot; Escape puts it back. Taken cards stay, dark, with the owner's emblem and name. Trade
    goods are a badge. Same picture on another player's pick: cards can be read, not taken. The player list goes in pick order.
    A small arrow folds the fan away.
13. *One axis* (decision 33, `art.ts:axisMargin`): Mecatol Rex is placed from the window's centre, so the scrollbar no longer
    pushes it. Centre x by `getBoundingClientRect`, Fleet token / Mecatol Rex (the tile picture):

    | Window | Your turn | Activation | Strategy pick | Fan |
    | --- | --- | --- | --- | --- |
    | 2560x1440 | 1279.99 / 1279.99 | 1279.99 / 1279.99 | 1279.99 / 1279.99 | 1279.99 |
    | 1920x1080 | 960.00 / 959.99 | 960.00 / 959.99 | 960.00 / 959.99 | 959.99 |
    | 1366x768 | 682.98 / 682.99 | 682.98 / 682.99 | 682.98 / 682.99 | 682.99 |

    At most 0.01 px apart also after zoom + pan + Fit, a window resize and back, log and menu opened and closed, and coming back
    from Objectives.

**Shots** in the worktree's `fuzz_reports/art-direction/round3/`, at three sizes unless noted: `00-round2-vs-round3` (sheet, 2560),
`1-your-turn`, `1-other-turn` (2560), `1-bar-full`, `3-*` menu, `4-*` lenses and search, `5-areas-*`, `5-card-unused-*` and
`5-card-used-*` (rest, hover, open), `6-*` activation, `7-*` log, `9-*` pages, `10-pick-1` to `-5` (yours, hover, chosen, theirs,
folded), `12-before-today` (the fan on `main`, 2560 and 1366).

**Not real or not done:** the transaction (11). The fan has no choice of recipient for the law Checks and Balances and was not tried
with two cards per player. At 1366x768 the text on the small fan cards is readable only on the raised card. Decision windows,
combat and the full pages keep the old look inside.

**QA (worktree):** `tsc` no errors, `eslint` on the prototype and `PannableMapView.tsx` no issues, `npm run build` passed.
`round3.mjs` and `round3b.mjs` at three sizes: no console errors, no interface text under 12 px or cut in the screens they measure
(turn, menu, areas, activation, pick), and the fan overlaps no panel. Skipped: vitest and e2e (throwaway code), reduced motion in
a browser. Nothing is committed. Servers 5399 / 8199 are stopped; the user's 5398 / 8198 were left running.

**For the orchestrator:** the real `StrategyCardPicker` covers Checks and Balances, so the final fan must keep that part.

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

## Round 3 (user answer 2026-12-22, after playing with style D)

Style D stays the base; the user listed corrections and has not accepted it yet. Decisions 20-29 in
`docs/plans/ui-refactor.md`. The user's own words (Polish):

> dużo uwag w starym panelu mieliśmy inne przyciski też różne lensy ustawineie skrótku klawiszowe itd, ten, te przyciski
> brzydkie [Objectives / General / Player / Players / Full log / menu], rozwiniącie tymi 3 kreskami włacza jakiś dziwny pasek
> bez sensu tam może ustawienia, nie wiem czy to wina że to tylko podglad ale nie ma całęgo obszartu pod planszą, karta
> strategi za duża i za bardzo skacze jak najeżdzam ramka też brzydka, brakuje pieczhty mechów i struktur na górze, pisze wgl
> samo custodian czemu nie custodian engine, activity nie wiem czy ma się przesuwać ale nie jest scrolable na razie nie wiem
> czy robić, end turn się dziwnie przekręca i nie lubie ten czionki wgl dawajmny mniej tekstu, np played this round bez sensu,
> albo choose a system on map, karta stregi niepotrzenie się przekręca jak jest już zagrana na druga stonr po najezdzie

Causes found by the orchestrator (worktree, `frontend/src/prototype/artDirection/`):

- Area under the board: `base.css` last rule sets `_bottomHud_` to `opacity: 0`. It is `BoardHud.tsx`: score track, public
  objectives, laws and every player's area. It was hidden by the prototype, not removed from the game.
- Lenses, search, guide, shortcuts, settings: they live in `TabsControls.tsx`, hidden together with the old header.
- Menu button: toggles `data-art-header`, which shows the old header row.
- Strategy card: `styleD.css:103-105` (scale 1.45, flip back on hover, 2 px gold frame). End turn: `styleD.css:243` (rotate).
- Activity: `styleD.css:159` (`overflow: hidden`, seven entries).

Added by the user during round 3:

> a i nie ma symetri miedzy zasobami po lewej i jednostkami jedno do prawej drugie do lewej wyśrodkowane, panel tranzkacji jest
> totalnie do brzepudowy ale to pewnie reszta też

> a to dodam że strategy phase jej do wywalnie akutalnie ten starty z kartami ułożonymi w wachlarz był ładny można go
> przebudowac ale chce tak karty i widzieć dalej ui

> mała rzecz ale ważna niech plansza będzie symetrycznie pod środkiem paska na góze czyli jakby linia z fleet pionowa przechodzi
> przez środek planszy

> a to jeszcze 1 rzecz karta strategi wcyzerpana i nie daliekanie może skakać i może miec box ale delikatny coś co miała już a i
> nawet czyweprana da się klilknąć z jej opisem co robi jak zwykłą

> przy tym klikniięciu na kartę strategi chodziło mi że jest ten pasek info jak np na karcie kacji nie dosłownie awers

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
