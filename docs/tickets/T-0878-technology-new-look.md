---
id: T-0878
title: Technology screen in the new style - same functions, new look, painted backdrop
status: done
owner: designer
scope: frontend
created: 2026-12-23
---

## Goal

The technology screen looks like part of the new game: the same scene family as battle, invasion and production, with a painted
backdrop. Everything it can do today stays, and stays where players expect it.

## Context

- User decision 83 in `docs/plans/ui-refactor.md`: the screen is good to use but looks outdated. This is a change of look, not of function.
- Code: `frontend/src/domains/technology/TechnologyOverlay.tsx` (1180 lines) on the shared `SceneShell`, `TechnologyOverlay.module.css` (1023 lines).
- Scene edges, top bar and hand: as settled in T-0877.
- **Backdrop:** agenda, battle, invasion and the main menu have painted art; this screen has only a gradient
  (`TechnologyOverlay.module.css:14-25`). The user delivered `assets/extra/tech1.jpeg` on 2026-12-23 (a space
  station in front of a nebula, very wide). Its path stands in one place. If the front end needs it in the asset manifest, regenerate
  with `uv run python -m src.audit --write-manifest`. Do not generate or download other art.
- The picture must not make the tree harder to read: a calm, darker middle. The right half of this picture is bright and full of detail, the
  left half is calm and dark, so it needs dimming behind the tree.
- Technologies are chosen only here, never from a list elsewhere (`docs/UI_DECISIONS.md` (j)).
- Hard limits: `docs/UI_DECISIONS.md`, `frontend/src/ds/STYLE.md`, layers from `frontend/src/styles/zIndexVariables.css`, 12 px floor, ARIA-role tests, no icons in
  text (T-0876), no backend or request changes. `TechnologyOverlay.test.tsx:138` pins the old padding and may change with the shell.

## Steps

1. Baseline shots at 2560x1440: browsing, researching with a choice, paying for the second technology, a skipped prerequisite, faction
   technologies, unit upgrades, another player's tree.
2. The new look for the whole screen. The arrangement of the tree stays recognisable.
3. Shots of the same states and 1920x1080, 1366x768. The orchestrator starts the game and the user judges it.
4. After the yes: tests, selectors, `frontend/src/ds/STYLE.md` if a shared part changed.

## Done when

- The user accepts the screen in the running game.
- Every function of the old screen is still there, with no additional click.
- Owned, researchable, locked and exhausted technologies are told apart at a glance and not by colour alone.
- Names and prerequisites are readable over the backdrop at 2560x1440 and 1366x768.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/technology src/ds
npx vitest --run src/domains/technology src/ds src/styles
npm run build
npx playwright test e2e/window-slots.e2e.ts
```

## Out of scope

- Rules of research, payment logic, backend; the Technology strategy card window (user decision 82).

## Progress

- 2026-12-24: steps 1, 2 and the shots of step 3 done. Next: the user's verdict, then step 4.
- 2026-12-24: round 2 built and shot (`### Round 2 - result`). Next: the user's verdict on it, then step 4.
- 2026-12-24: round 3 built and shot (`### Round 3 - result`). Next: the user's verdict on it, then step 4.
- 2026-12-24: round 3 accepted with two touches; both done, step 4 done (`### Final - result`). Next: review and the ticket's QA after the merge.

## Result

First version for the user to judge. `status` stays `open`, nothing committed, step 4 not started.

**How to look.** In the worktree: `node scripts/ui_refactor_dev.mjs <save> --reset --port=<free, 5283-5299>`. Saves in `saves/t0867/`:

- `tfirst`: Saar picks the free technology. Bio-Stims is exhausted, Chaos Mapping is a faction technology, Transit Diodes needs a skip.
- `tsecond`: the second technology for 6 resources (Fleet Logistics, Dreadnought II; Integrated Economy with two skips).
- `tother`: the browser plays Xxcha, another tree, with an active breakthrough synergy.

**What changed** (only `TechnologyOverlay.tsx` and `TechnologyOverlay.module.css`; no T-0877 file touched)

- The scene uses the shared `data-keeps-hand` edges and scene heading. The hand stays as the player left it; it used to fold on opening.
- Backdrop `assets/extra/tech1.jpeg`, path in one constant (`TECHNOLOGY_BG`), dimmed, its calm side behind the tree. No manifest change needed.
- Tree: the same four columns and levels. A numbered wire shows how many symbols a level needs and how far the player reaches.
- Every tile says its state in words: `Owned` (filled), `Exhausted` (striped), `Can research` (solid outline), `Skip N` (dashed),
  `Missing N` (dim, lock). Gold marks the picked one. The endless glow is gone.
- Rail beside the hand: details, prerequisites, payment. The bill, decline and `Research` always stay in its lower corner.

**Moved or left out, please judge**

- The colour counts are only on the column heads now (they were in the title bar too); the heads stay in view while the tree scrolls.
- Unit upgrades stand above the breakthrough, not below it.
- "Ignore prerequisites" shows only when something is missing. Before, it also listed planets that could not be clicked, and the AI
  Development Algorithm button for a unit upgrade that did not need it.

**Shots**: `%TEMP%\opencode\t0878\before` and `after`, `<state>-<width>.png` at 2560x1440, 1920x1080, 1366x768. States: `browse`, `choice`,
`second` (payment), `skip`, `skip2`, `faction`, `unit`, `locked`, `owned`, `other`. `after\c-*.png`: board shown, reopened, hand folded, banner space
(simulated), 1180x800. With the hand open the tree scrolls at 1366x768; the payment planets scroll in the rail at 1920x1080 and below.

**QA**: `tsc` 0, `eslint src/domains/technology` 0. `vitest --run src/domains/technology`: 3 red, all in `TechnologyOverlay.test.tsx`, left for step 4:

- "clears the top bar / reaction banner through its own padding-top": the shared scene edges do this now.
- "collapses the detail pane to a strip until a technology is picked": the rail has one width.
- "names the tile by the full catalog name and wraps it to two lines": only the `min-height: 52px` pin; the height follows the window.

`src/domains/strategy`, `src/domains/offers`, `src/ds` and `src/styles` are green.

**Skipped**: step 4, Playwright, full vitest, `npm run build`. Research was not sent to the server. Not seen on screen: gain mode, Propagation, paid
skips, Riftmeld, Brother Omar, Aello, Specialist Compounds, Xander's commodities; their logic is unchanged, only their styles are new.

### Round 2 - the user's verdict of 2026-12-24

The screen is accepted, with one correction. Needs T-0902 merged into the worktree (it sends the sources of the symbols).

- The user wants to see at a glance how many symbols of each colour they have: technologies, plus planets with a technology specialty, plus other effects of the game.
  Today the number on a column head counts technologies only.
- Each colour shows its total and what it is made of. Technologies count always; a planet counts once per use, because it is exhausted for it; an exhausted planet is
  visible but not in the total. These three must be told apart without hovering, and not by colour alone. Which planet or card it is may stand in the tip.
- Effects that fit any colour (Prophet's Tears, AI Development Algorithm for unit upgrades) and an active breakthrough synergy are visible too, and never
  added to the total of one colour as if they were certain.
- The wire with the levels says how far the player reaches; it must not contradict the new total.
- The tree of another player shows the same for that player.
- Save copies: `tfirst`, `tsecond`, `tother`; add one with a ready and an exhausted specialty planet of the same colour.

### Round 2 - result

For the user to judge. `status` stays `open`, nothing committed, step 4 not started. The rest of the accepted screen is unchanged.

**What changed** (`TechnologyOverlay.tsx`, `TechnologyOverlay.module.css`, new helper `symbolTally.ts`)

- The number on a column head is the total: technologies + effects of that colour + usable planet specialties. Under it stands what it is made of, in
  words and shapes: filled card "2 technologies", diamond "1 effect", disc "1 planet". Names are in the tip and in the head's accessible name.
- Exhausted planets have their own muted line with a striped disc: "1 planet exhausted, not counted". When one colour has it, all four heads keep the line,
  so the trees start at the same height.
- A strip above the tree, "Not in the totals", lists the active synergy and what fits any colour (Prophet's Tears, AI Development Algorithm, Doctor Carrina,
  Inheritance Systems, Brother Omar's infantry, Riftmeld). It stays in view while the tree scrolls and is absent when there is nothing to say.
- The synergy badge on a head shows the other colour; dashed = locked.
- The wire follows the total: solid as far as technologies and effects reach, dashed where the player has to use a planet.
- Prerequisites in the rail: a symbol from an effect reads "1 via Brother Omar"; it was wrongly called "via synergy".
- The technology pick inside a decision form (`TechPickField`) gets no symbol data, so it shows no total instead of the old false 0.

**How to look.** `node scripts/ui_refactor_dev.mjs <save> --reset --port=<5283-5299>`: `tfirst`, `tsecond`, `tother`, and two new saves:

- `tplanets`: Sem-Lore ready and Lazar exhausted, both cybernetic.
- `tsources`: the same plus Brother Omar, Prophet's Tears, AI Development Algorithm and an active synergy.

**Shots**: `%TEMP%\opencode\t0878\round2\<save>-<2560|1920|1366>.png` for all five saves; `tsources-pick-<width>` (X-89 picked), `tplanets-tip-2560` (the tip),
`tplanets-after-first-2560` (second research, the planet used for the first one is now exhausted), `tsources-scrolled-1366`.

**QA**: `tsc` 0, `eslint src/domains/technology` 0. Skipped as ordered: vitest, Playwright, build.

**Limits**

- With an active synergy a tile can read "Can research" above the lit wire (`tother`, Cybernetic): the wire shows only the colour's own total, the strip explains the rest.
- "Another player's tree" is the window opened by another seat (`tother`, Xxcha). There is no view of somebody else's tree from your own seat.
- Seen in the game: technology, planet, exhausted planet, effect, Prophet's Tears, AI Development Algorithm, synergy. Not seen: Doctor Carrina, Inheritance Systems,
  Omar's infantry, Riftmeld, the pick inside a decision form.
- The tip opens on hover only, not on keyboard focus.

**Questions (data that is not sent; no request or backend was changed)**

- Jol-Nar's Analytical ignores a prerequisite for free, but the window gets only the lowered `missing`, so the strip cannot name it. Should the backend send it?
- The PAX Quantumcore gives synergy for all four colours; the payload still sends only the breakthrough pair, so the strip and the badges name only that pair.

**Tests for step 4**

- The three red ones listed in `## Result`.
- New `symbolTally.test.ts`: total and lasting count, an exhausted planet left out, a planet with two specialties, `anyColourEffects`.
- `TechnologyOverlay.test.tsx`: a head by `getByRole("group", { name: /Cybernetic: 2 symbols/ })`, the "Not in the totals" list present and absent, no total for a bare gain pick,
  "via Brother Omar" in the prerequisites.

**Opus shot check (Round 2): OK** - `%TEMP%\opencode\t0878\round2\`: `tsources-1920.png`, `tplanets-1920.png`, `tsources-pick-1366.png`, `tother-2560.png`. Totals match the listed sources,
exhausted planets stand apart, no overlap with the top bar. The tree scrolls above the open hand ("More below"), at 1366x768 from level 3 of Propulsion down. Waits for the user's verdict.

### Round 3 - the user's verdict of 2026-12-24 on Round 2

Small corrections; the rest of the screen is accepted. Same save copies.

1. Column head: the large number is misleading, a player reads it as the number of own technologies. Replace it with a row of the colour's own symbols, one per
   symbol: full ones from technologies, a different shape or outline for a planet and for an effect (not by colour or shade alone). Separately, in words, the number
   of technologies: "2 techs". The two must not be mistaken for each other.
2. An exhausted planet stays visible and apart from the symbols that count, as in Round 2.
3. The strip "Not in the totals" goes away. Above the tree: "Any colour" and small multicolour symbols, each with the name of its card (The Prophet's Tears, AI
   Development Algorithm, ...); the description on hover. A limit such as "unit upgrades only" must not be lost.
4. The synergy is no longer in that row: it shows only in the heads of its two colours, and must be understood there without the strip.
5. The row of symbols fits its head at 1366x768 also with many symbols (7 or more), and the total can be read by a screen reader.

### Round 3 - result

For the user to judge. `status` stays `open`, nothing committed, step 4 not started. No T-0877 file touched.

**What changed** (`TechnologyOverlay.tsx`, `TechnologyOverlay.module.css`, `symbolTally.ts`)

1. Column head: no large number. A row with one symbol of the colour per counted symbol: the full symbol = a technology, inside a diamond = an effect, inside a
   ring = a planet. Apart from it, on the right of the colour's name, in words: "2 techs". With nothing to show the row says "No symbols".
2. An exhausted planet stands behind the word "exhausted", outside the counting row: small, grey, dashed ring, struck through.
3. "Not in the totals" is gone. Above the tree: "Any colour", then for each effect a small symbol of all four colours and the card's name. The card itself shows on
   hover or keyboard focus. A limit is always written next to the name ("unit upgrades only"). With no such effect the row is absent.
4. The synergy is only in the heads of its two colours: "Synergy: also counts as [symbol]" when active, "Synergy with [symbol] locked" before that.
   The Breakthrough panel under the tree is still there.
5. Symbols that do not fit move closer together and stay in one row. The head's accessible name has the total and the sources: "Cybernetic: 8 symbols; 6 technologies:
   ...; 2 planets: Cealdri, Sem-Lore; 1 exhausted planet, not counted: Lazar".

Icons before words removed (T-0876): "Synergy active", "Locked - not in effect" and "Researched:" in the title bar. "Researched:" is now written out at every width.
The wire with the levels still follows the total (unchanged from Round 2).

**How to look.** `node scripts/ui_refactor_dev.mjs <save> --reset --port=<free>`: `tfirst`, `tsecond`, `tother`, `tplanets`, `tsources`, and new `tmany`
(8 cybernetic and 7 propulsion symbols, an exhausted planet in each, active synergy, both "Any colour" cards).

**Shots**: `%TEMP%\opencode\t0878\round3\`

- `<save>-<2560|1920|1366>.png` for all six saves; `heads-<tmany|tsources|tother>-<width>.png` are close-ups of the heads.
- `hover-any-2560` (the card on hover), `hover-head-2560` (the head's tip), `second-stage-2560`, `tsecond-pay-1366` (payment).
- `crowded-12-1366`: 12 symbols in one head, five of them copied into the page for the shot; no save has that many.

**QA**: `tsc` 0, `eslint src/domains/technology` 0. Skipped as ordered: vitest, Playwright, build.

**Limits**

- With an active synergy a tile can still read "Can research" above the lit wire (`tmany`, Assault Cannon): the wire shows the colour's own symbols, the synergy line
  in the head explains the rest.
- The tip of a column head opens on hover only; a screen reader gets the same text from the head's name.
- Not seen on screen: Doctor Carrina, Inheritance Systems, Brother Omar's infantry and Riftmeld in the "Any colour" row, and the pick inside a decision form.
- The two data questions of Round 2 (Jol-Nar's Analytical, the PAX Quantumcore) are still open.

**Tests for step 4** (replace the Round 2 list; the three red ones in `## Result` stay)

- New `symbolTally.test.ts`: total and lasting count, an exhausted planet left out, a planet with two specialties; `anyColourEffects` with its limits.
- `TechnologyOverlay.test.tsx`: a head by `getByRole("group", { name: /Cybernetic: 2 symbols/ })` with "1 tech" as its only visible count; the number of symbols equals
  the total; an exhausted planet named "not counted"; the list "Any colour" with "unit upgrades only", absent without effects; the synergy in its two heads only, active
  and locked; no symbols and no tech count for a bare gain pick; "via Brother Omar" in the prerequisites.

### Round 3 - accepted by the user on 2026-12-24

"I like it", with two last touches:

1. The icon before "Skip 1" goes, and by the same rule (T-0876) the icons before "Owned", "Exhausted", "Missing N" and any other state word. Icons on real buttons stay.
2. The breakthrough box loses the ability text of the card; it has no influence on research.

### Final - result

**The two touches**

- Tiles tell their state by word, fill and outline only; the word stands at the right edge, no gap is left. The rail had no icon before a state word.
- The breakthrough box has the name, the two colours, the sentence on the synergy and "Synergy active" / "No colour synergy" / "Locked - not in effect". It is 73 px high at
  1920x1080 and 74 px at 1366x768. This box never had the card on hover, so nothing was added.

**Step 4**

- `symbolTally.test.ts` (new, 7 tests): lasting and total count, exhausted planet left out, a planet with two specialties, any-colour effects with cards and limits.
- `TechnologyOverlay.test.tsx` (22 tests, 12 of them new): heads, exhausted planet, "Any colour" row present and absent, synergy in two heads (active and locked), no ability text, bare
  gain pick, "1 via Brother Omar", every state word without an icon.
- The three red tests of the first version pinned the old layout and now check the new one:
  - top bar and banner: `data-keeps-hand` on the scene (gone under another scene) and the shared edges in `ds/FullscreenWindow.module.css`;
  - rail: instead of the old 200 px strip, its content and the Research button before and after a pick, and its one width. The attribute `data-detail`, which no style
    used any more, is removed;
  - tile height: `--tile-h` with its 46 px floor instead of 52 px. The two-line name checks are unchanged.
- `frontend/e2e`: only `visual/windows.visual.ts` names this screen, by "Technology research", which did not change. No edit.
- `STYLE.md` and `docs/UI_DECISIONS.md`: no edit. Step 4 asks for `STYLE.md` only if a shared part changed; this ticket changed none.

**Files**: `TechnologyOverlay.tsx`, `TechnologyOverlay.module.css`, `TechnologyOverlay.test.tsx`, `symbolTally.ts` (new), `symbolTally.test.ts` (new), all in
`frontend/src/domains/technology/`. The screen depends on the shared scene edges of T-0877 (`ds/FullscreenWindow.module.css`), so T-0877 has to be merged with it or before it.

**QA**: `tsc` 0, `eslint src/domains/technology` 0, `npx vitest --run src/domains/technology`:

```text
Test Files  3 passed (3)
     Tests  48 passed (48)
```

Skipped as ordered, left for the orchestrator after the merge: Playwright, full vitest, `src/ds`, `src/styles`, `npm run build`.

**Shots**: `%TEMP%\opencode\t0878\final\`: `<tfirst|tplanets|tsources>-<1920|1366>.png`, `tsources-breakthrough-<1920|1366>.png` (scrolled down to the box).
The top bar in them is the one another designer is working on.

### Anti-vacuity

Each change was undone alone in what vitest loads (a config outside the repo rewrites the source; no file changed, the user had the game open). 29 tests in the two files; all
green again without the rewrite.

| Undone | Red |
|---|---|
| effects not in the lasting count | 1: lasting and total |
| exhausted planet counted | 3: both counts, exhausted planet, symbols of the head |
| "unit upgrades only" removed | 2: effects of any colour, the row above the tree |
| "Any colour" row removed | 1: the row above the tree |
| "N techs" shows the total | 1: technologies apart, in words |
| synergy in all four heads | 2: active, locked |
| ability text back in the box | 1: breakthrough without its ability text |
| an icon before the state word | 5: one per state |

**Still open** (from Round 2, backend data, not part of this ticket): Jol-Nar's Analytical and the four colours of the PAX Quantumcore are not sent to this window.

### Rework 1 - after two reviews (both CHANGES_REQUESTED)

The accepted look is unchanged (no layout, spacing or wording beyond the review list). Work in `frontend/src/domains/technology/**`, `src/core/strategy_cards/technology.py` (view data only) and their tests, plus the three `TechnologyOverlay` callers that passed the deleted `playerRgb` prop (`strategy/cards/Technology.tsx`, `offers/TechPickField.tsx`, `offers/ResearchOfferOverlay.tsx` - neighbour edits, prop only). No `frontend/src/domains/battle/**` touched. No commit.

**Bugs fixed**

1. Second research (`techModel.afterFirstResearch`): relic ids are now compared bare with the `relic:<id>` skips; the paid skip is dropped by card and its planets leave the payment and specialty dicts, its trade goods leave `tradeGoods`. The view sends `passive_relic_skips` (PERMIT `technology.ignore_prerequisite_passive`); a passive relic (PAX Prophet's Tears) stays offered, and a missing flag (older backend) counts as spent - no faction or card-name check in the frontend.
2. Psychoarchaeology: the engine really allows the second use - `specialty_skip_options` includes exhausted planets under the PERMIT and `apply_research` does not exhaust specialty planets, and `plan_research` validates the second research against the same options. So the view now also sends `specialty_without_exhaust`, and `afterFirstResearch` keeps a specialty planet spent on the first research (still usable, still in `specialties`/`specialtyOptions`/symbol sources) while a planet that PAID still leaves the payment dict. Fixed in code, not just noted.
3. A `locked` tile with nothing missing now says "Locked" (`Missing 0` gone).
4. One planet with two equal specialties counts and names once: "1 planet: Tiamat (2 symbols)" (ready and exhausted alike); the two symbols still count in the total and in the symbol row.
5. `symbol_sources` absent (older backend): the owned technologies of the tree are the sources (`toResearchOptions`), with an `owned_colors` fallback in `tallySymbols` - no more "No symbols" / "0 techs" in normal research. A bare gain pick still claims none.
6. Duplicate React key in `PrereqList` when the backend sends the same effect twice: the key carries the index. `PrereqList` now takes its effects from `tallySymbols(...).effects`.
7. At `data-lw-max-1200` `.body` is the scrolling box, so a `MoreBelowAnchor` (the existing `useMoreBelow`/`MoreBelowCue`) hangs on `.body` itself; wide it never shows. The test points at `.body`.

**Small**

8. A tile's accessible name repeats the word the tile shows ("Skip 1", "Missing 1", "-2 fleet"); a column head is focusable (`tabIndex 0`, the "Any colour" pattern) so its tip opens by keyboard; in a gain pick the tile says "Can gain"; "Owned" on yellow now uses `--ds-ink-hi` (the default ink fell under 4.5:1 on the yellow fill).
9. Leftovers deleted: `styles.playerName` (no such class), `data-cued`, `--att-rgb`/`playerRgb` (prop and the three callers), the unused `--tc` on prereq rows and breakthrough spans.

**Tests**

- `TechnologyOverlay.test.tsx`: the `.panel` check and every CSS-text regex (`block`, `sceneCss`) removed; the `data-keeps-hand` checks kept. New: locked-without-missing, can-gain and fleet price in the name, Tiamat counting, absent `symbol_sources`, the wire following the total (`data-lit`/`data-reached`), head focusable, duplicate-effect keys, the narrow `.body` cue.
- `techModel.test.ts`: second research - spent relic gone, passive PAX relic kept, paid card with its planets and trade goods gone, Psychoarchaeology keeping the specialty planet.
- Backend: `passive_relic_skips` empty for the official Tears (`tests/test_relics.py`), `["prophetstears"]` for PAX (`tests/test_pax_relics_a.py`), and `specialty_without_exhaust` false/true around Psychoarchaeology (`tests/factions/test_yin.py`).

**Merge condition (correction to `### Final - result`)**: T-0878 needs from T-0877 also `BottomHandDock.module.css` and `gameScreen.css` (`--hand-w`, `--dock-w`), not only `FullscreenWindow.module.css`.

**QA** (once, at the end): `npx tsc --noEmit -p tsconfig.app.json` 0; eslint on the changed files 0; `npx vitest --run src/domains/technology src/styles/tokenDiscipline.test.ts src/styles/minFontSize.test.ts`: 76 passed, 1 failed - `minFontSize` flags a pre-existing committed line in `domains/game-shell/.../TopBar.module.css:83` (`calc(27px + 5px * ...)` read as a 5px font), a file this rework does not touch (git-clean); backend `uv run --no-sync pytest -q tests/test_technology.py tests/test_relics.py tests/factions/test_yin.py tests/test_pax_relics_a.py tests/rulings_general/test_rulings_fix_tech_control.py`: 263 passed; ruff and mypy on the changed backend files clean. No Playwright, no full suites, no server stopped.

### Anti-vacuity

Each production change was temporarily reverted by editing only my own files, the new tests run red, then the change restored and run green (final green runs above).

| Reverted | Red |
|---|---|
| relic filter (bare ids vs `relic:<id>`) | "does not re-offer a relic the first one exhausted": `expected [ 'prophetstears', 'otherrelic' ] to deeply equal [ 'otherrelic' ]` |
| passive-relic exemption | "a passive PAX relic stays offered for the second research" |
| paid-skip drop (card, planets, trade goods) | "the second research drops the paid skip, its planets and its trade goods" |
| Psychoarchaeology keep (specialty planet) | "Psychoarchaeology: a specialty planet spent on the first research stays usable" |
| tree derivation without `symbol_sources` | "without symbol_sources the owned technologies of the tree are the sources" |
| "Locked" / "Can gain" tile words | "a locked tile with nothing missing says Locked"; "in a gain pick the tile says Can gain" |
| distinct-planet counting | "counts a two-specialty planet once, with its symbols named" |
| head `tabIndex` | "the column head is focusable" |
| indexed effect key in `PrereqList` | "the same effect sent twice renders twice without a duplicate key" |
| `.body` cue anchor | "at data-lw-max-1200 the More below cue hangs on .body" |
| backend `passive_relic_skips` / `specialty_without_exhaust` | PAX view test; `assert view["specialty_without_exhaust"] is True` (`assert False is True`) |

Green again after restore: technology vitest 62 passed, backend file set 263 passed.

### Rework 2 - second and last rework round

1. Doctor Carrina: `grantSkips` is now always empty after the first research - the engine ends every grant with the first research, used or not (`consume_research_grants` in `apply_research`). Test uses an UNUSED grant.
2. `.bodyCue`: `display: none` by default, so the wide grid takes no second row (the accepted screen is exactly as before); at `data-lw-max-1200` it is `display: flex; align-items: flex-end` like the shared `.sceneCue`. The wrong comment is corrected. Measured live (`node scripts/ui_refactor_dev.mjs tsources --reset --port=5290`, own server stopped after): at 1920x1080 the tree (944 px) and rail (930 px) heights are identical with and without the cue element; at 1180x800 in narrow mode the More below button (bottom 594.3) sits wholly above the hand dock (top 609.6). Note: at 1180x800 the auto UI scale (0.85) makes the layout width 1388 px, so `data-lw-max-1200` is inactive in a fresh profile - the narrow measurement forced the attribute to exercise the narrow CSS. Shots: `%TEMP%\opencode\t0878\rework2\` (`wide-1920x1080.png`, `wide-1920x1080-nocue.png`, `narrow-1180x800.png`), looked at.
3. The wide-layout behaviour test is restored without CSS regexes: with the tree pane taller than its box, the More below cue stands in its own strip under the tree's scroll box and clicking it scrolls that box.
4. The second `symbol_sources` fallback in `symbolTally` (and its test, and the blank-name handling in `ColumnHead`) is deleted. The derivation in `toResearchOptions` stays, covered by the old-backend tests in `techModel.test.ts` and the overlay head test.
5. `compoundPlanets` after the first research also drops planets paid in the first research: Specialized Compounds needs a ready planet, also with Psychoarchaeology. Test asserts the paid planet leaves `compoundPlanets` while its specialty stays usable.
6. A gain tile's accessible name now reads e.g. "Priced Tech - remove 2 fleet tokens" (the tile still shows "-2 fleet"). The misleading tests are renamed to what they check (hand claim, shell cue anchor structure, tile accessible name), and the faked dialog scroll is dropped.
7. Backend: one engine test sends both researches through the same specialty planet with Psychoarchaeology (`tests/factions/test_yin.py`): the planet covers a missing BIOTIC in the first and again in the second research and is never exhausted.

**QA** (once): `npx tsc --noEmit -p tsconfig.app.json` 0; eslint `src/domains/technology` 0; `npx vitest --run src/domains/technology`: 63 passed; `uv run --no-sync pytest -q tests/factions/test_yin.py`: 26 passed; ruff and mypy on the changed backend file clean. Not run: minFontSize (red from `TopBar.module.css:83`, belongs to T-0877), Playwright, full suites. The backlog items named in the round brief were not touched.

### Anti-vacuity

| Reverted | Red |
|---|---|
| `grantSkips: []` (back to the used-only filter) | "an unused grant still ends with the first research": `expected [ { …(2) } ] to deeply equal []` |
| `compoundPlanets` union with paid planets (back to specialty-only) | Psychoarchaeology test: `expected { spec: [ 'BIOTIC' ], …(1) } to deeply equal { spec: [ 'BIOTIC' ] }` |
| cue strip rendering in `CuedScroll` | "shows the More below cue inside the tree…": `Unable to find role="button" and name "More below"` |

Green again after restore: technology vitest 63 passed, `test_yin.py` 26 passed.

### Closing list

1. **Propagation.** Read first: in `apply_research` (`src/core/technology.py:1279-1299`) grants are consumed and WHEN triggers fire, then the replacement returns before `grant_technology` and before any prerequisite exhaustion (specialty planets, AIDA, relics, the paid skip and its payment all stay unspent; no "after research" trace). A research COST is paid before `apply_research` is called (`strategy_cards/technology._research_with_cost`), so cost planets stay exhausted. The same technology may be picked again (never owned; `plan_research` also exempts an owned tech while replaced). The ruling (`F_nekro.md` Propagation 1-3) agrees: the secondary is still paid for, "when" fires, "after" never does - no disagreement, nothing changed in the engine, nothing for the backlog. `afterFirstResearch` now follows this via `options.propagation` (no faction names): tree, `ownedColors` and symbol sources unchanged, no prerequisite spending, `aida`/relics/paid skips/trade goods kept, grants still end, cost planets stay exhausted, and `researched` still appends the pick because the strategy draft lists it either way. Tests: `techModel.test.ts` (Propagation case) and a new backend test sending both researches of a Propagation player through the engine (`tests/factions/test_nekro.py`): same tech and same specialty planet twice, never owned, planet never exhausted.
2. Planet skips are recognised explicitly (a bare skip naming a specialty planet of the second options; `aida` and prefixed skips excluded), and the exhausted-planet set is built once for `planets` and `compoundPlanets`.
3. `parsePaidSkip` sits beside `paidSkipValue` and is used in `afterFirstResearch`.
4. Dead code: `Pips` empty branch and default size gone (both callers pass a size), `.noPrereq` deleted, `AnyColourEffect` no longer exported, old-backend sources derived only when `symbol_sources` is absent (present-but-empty stays empty; test added).
5. `research_view` asks for the relic list once.
6. The rail test is renamed to what it checks (placeholder, then detail + enabled Research).

**QA** (once): eslint `src/domains/technology` 0; `npx vitest --run src/domains/technology src/domains/offers src/domains/strategy`: 258 passed; `uv run --no-sync pytest -q tests/factions/test_nekro.py`: 46 passed; ruff and mypy on the changed backend files clean. `tsc` is red only in `domains/battle/manoeuvres.test.ts` (the designer's in-flight T-0904 work, five missing exports from `./patrols`); no errors in any technology file. Battle untouched, no commit.

### Anti-vacuity

| Reverted | Red |
|---|---|
| Propagation branch in `afterFirstResearch` (`replaced = false`) | "Propagation: the replaced first pick is not owned…": `expected 'owned' to be 'skippable'` |

Green again after restore: technology vitest (in the 258 above), `test_nekro.py` 46 passed.

### Orchestrator check (2026-12-24)

Reviews after Rework 2: ponytail APPROVE; code review one SHOULD_FIX (Propagation), fixed in the closing list. The orchestrator read that hunk against `apply_research` and accepted it
without another review round. Opus shot check: OK (`t0878/final/tplanets-1920.png`, `tsources-1366.png`, `t0878/rework2/wide-1920x1080.png`, `narrow-1180x800.png`).
Open: the ticket's `## QA` after the merge with T-0877.

### Orchestrator, final QA (2026-12-24)

- Run once with T-0877 on the same branch: tsc clean, `eslint src e2e` clean, Vitest 4446 passed, build green, Playwright `window-slots` passed.
