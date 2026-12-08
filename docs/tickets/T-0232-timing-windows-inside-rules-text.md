---
id: T-0232
title: Every timing window inside a card's rules text is highlighted, not only the one in the header
status: done
owner: builder
scope: frontend
created: 2026-12-08
---

## Goal

A card with two abilities and two timing windows (for example the PAX Argent commander Trrakan Aun Zulok, or
Elder Qanoj, 2RAM and Claire Gibson whose header window is empty) shows every timing window of its text in the
same green window style the UI already uses for the header window. No window is printed twice.

## Context

- User report 2026-12-08: the UI highlights the timing window in green; cards whose second window sits inside the
  text (or whose `abilityWindow` is `null` since T-0210) lose that highlight.
- Data: `assets/data/leaders/black_spectrum.json` — `bsp_argentcommander` (`abilityWindow` = the second window,
  which the text also contains), `bsp_l1z1xcommander`, `bsp_solcommander`, `bsp_xxchacommander` (`null`, windows
  inside `abilityText`, e.g. "After a planet is readied during the action phase:\n").
- Renderers: `frontend/src/domains/player/components/PlayerTab/board/RulesText.tsx` (used by `LeaderWing.tsx:102`,
  `FactionSheet.tsx:65-66`, `SheetUnit.tsx:232`, `shared/ui/DecisionFrame/DecisionFrame.tsx:272`),
  `domains/cards/components/LeaderDetailsCard.tsx:23-25`, `PromissoryNoteCard/PromissoryNoteCard.tsx:32-33`,
  `game-shell/components/KeyMoments/KeyMomentStage.tsx:201`; find any other card-text renderer (technologies,
  Components library, action cards) with grep for the window style.
- Style: reuse the existing window class (`RulesText.module.css` `.window`); no new look.

## Steps

1. One shared helper (e.g. `shared/rulesText/timingSegments.ts`): split a rules text into segments; a timing
   segment is a line/clause that ends with ":" and opens with a timing phrase (When / After / Before / At the start
   / At the end / During / ACTION / Once per …). Generic, no card ids.
2. `RulesText` and the other renderers use it: every timing segment rendered with the window style; the header
   window is not printed again when the text already contains it.
3. Grep the card data (`assets/data/**` PAX entries in `assets/config/pax.json` and `frontend/src/entities/data`)
   and list in `## Result` every PAX card whose text holds more than one timing window or a window while its
   window field is `null` — the user asked for that list.
4. Vitest: Trrakan (two windows, header not doubled), Elder Qanoj (null header, window in text), an official card
   with one window (unchanged).

## Done when

- The four commanders above show each window in green, once; official cards look as before.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/player src/domains/cards src/shared src/domains/game-shell/components/KeyMoments
npx vitest --run src/domains/player src/domains/cards src/shared src/domains/game-shell src/domains/library
```

## Out of scope

- `src/**`, card data changes, new visual style.

## Result

Every timing window inside a card's rules text is printed in that renderer's own header-window style, and the
header is never printed twice. Two shapes count as a window: the window on its own line ("After a planet is
readied during the action phase:", the shape of the data field `abilityWindow`) and the timing clause that opens
a paragraph as prose ("At the start of a space combat, ...", "When you are the defender you may ...").

**Changed files**

- `frontend/src/shared/rulesText/timingSegments.ts` (new) - the splitter. `timingWindowOf` = a line that opens
  with a timing phrase (When / Whenever / After / Before / During / At the start / At the beginning / At the end /
  At any time / Once per, or a bare `ACTION:`) and ends with `:`. `proseClauseOf` = a paragraph that opens with
  one of those phrases and has no colon: the clause runs to its first comma/colon ("At the start of a space
  combat,"), or - when there is no comma - to where the effect starts (`you | that player | they | each player |
  the active player | players` + `may | can | cannot | must`), giving "When you are the defender". A paragraph
  without either break stays plain (no whole sentence is ever marked), and a timing phrase mid-sentence is prose.
  `headerWindow` drops the data field when the text prints the same window or opens with the same clause;
  `rulesSegments` = header + text segments.
- `frontend/src/shared/rulesText/TimingText.tsx` (new) - renders the segments; the classes come from the caller,
  so no renderer gets a foreign look. A `window` is its own line, a `clause` runs on in its sentence.
- `frontend/src/domains/player/components/PlayerTab/board/RulesText.tsx` + `RulesText.module.css` - the board's
  own `.window` (block, gold) stays untouched and gains an inline `.clause` in the same ink. Covers
  `LeaderWing`, `FactionSheet`, `SheetUnit` and `DecisionFrame`.
- `frontend/src/shared/ui/DetailsCard/DetailsCardSection.tsx` + `DetailsCard.module.css` - a window inside a
  dossier body is printed in the dossier's own `.label` (the section-title ink, the object's colour): the window
  as its own `<p class="label">`, the clause as an inline `<b class="label">`. `.windowLine` only resets the
  paragraph margin - no new look. Covers every leader / action card / ability / tech / relic / agenda / unit /
  promissory-note dossier and the Components library.
- `frontend/src/domains/cards/components/LeaderDetailsCard.tsx` - the section title is the header window only
  when the text does not already print it.
- `frontend/src/domains/cards/components/ActionCardDetailsCard.tsx` - same header rule (no visual change for
  cards whose text does not repeat the window).
- `frontend/src/domains/cards/components/PromissoryNoteCard/PromissoryNoteCard.tsx` - alliance commander: same
  header rule; windows inside `abilityText` use the card's own `styles.window`.
- `frontend/src/domains/game-shell/components/KeyMoments/KeyMomentStage.tsx` - hero scene prints the ability
  through `TimingText` with no class, so its own `.abilityText b` gold applies, inline; header no longer doubled.
- Tests: `frontend/src/shared/rulesText/timingSegments.test.ts` (new),
  `frontend/src/domains/player/components/PlayerTab/board/RulesText.test.tsx` (new),
  `frontend/src/domains/cards/components/leaderTimingWindows.test.tsx` (new).

**QA** (all run in this session, from `frontend/`)

| Command | Outcome |
| --- | --- |
| `npx tsc --noEmit -p tsconfig.app.json` | exit 0, no output |
| `npx eslint src/domains/player src/domains/cards src/shared src/domains/game-shell/components/KeyMoments` | exit 0, no output |
| `npx vitest --run src/domains/player src/domains/cards src/shared src/domains/game-shell src/domains/library` | 116 files, 692 tests passed |

Skipped: nothing from the ticket's QA block. No backend change, so backend QA was not run.

### Anti-vacuity

Reverted the change with the new tests in place: `RulesText.tsx` / `DetailsCardSection.tsx` reset to HEAD and
`proseClauseOf` short-circuited to `null`, then ran
`npx vitest --run src/shared/rulesText src/domains/player/components/PlayerTab/board/RulesText.test.tsx
src/domains/cards/components/leaderTimingWindows.test.tsx`:

```
FAIL proseClauseOf > marks the timing clause that opens a paragraph, up to its comma
  AssertionError: expected null to be 'At the start of a space combat,'
FAIL proseClauseOf > marks the trigger when the card has no comma
  AssertionError: expected null to be 'When you are the defender'
FAIL splitTimingSegments > splits Claire Gibson into both of her timing clauses
  AssertionError: expected [] to deeply equal [ { kind: 'clause', ...(1) }, ...(1) ]
FAIL headerWindow > drops the header when the text opens with the same timing clause
  AssertionError: expected 'When you gain this card' to be null
FAIL leader dossier > marks 2RAM's prose timing clause in the section label's ink
  AssertionError: expected [] to have a length of 1 but got +0
FAIL RulesText > marks 2RAM's prose timing clause without breaking the sentence
  AssertionError: expected [] to have a length of 1 but got +0
FAIL RulesText > highlights Trrakan's window inside the text without printing the header twice
  AssertionError: expected 2 to be 1 // Object.is equality
Tests 17 failed | 15 passed
```

Restored the files and re-ran the same command: 3 files, 32 tests passed. The full QA block above was then
re-run on the restored tree with the same green result. The official-card tests stay green in both runs (that is
their point: unchanged).

**PAX card list** (Step 3, scanned `assets/data/**` for entries with `source` absol/black_spectrum)

- **Window repeated in the text** (header was printed twice): `bsp_argentcommander` - Trrakan Aun Zulok,
  `abilityWindow` = "When 1 or more of your units make a roll for a unit ability:", the same line also opens the
  effect paragraph of `abilityText`.
- **No window field, window inside the text**: `bsp_xxchacommander` - Elder Qanoj (`abilityWindow: null`,
  "After a planet is readied during the action phase:" on its own line).
- **No window field, prose timing**: `bsp_l1z1xcommander` - 2RAM ("At the start of a space combat, ...") and
  `bsp_solcommander` - Claire Gibson ("During the Move Ships step, ..." and "When you are the defender you may
  ..."). All three clauses are now marked; no card prints "null" (T-0228 guard still green).
- **No card has two different windows.** No PAX faction ability and no PAX action card carries a window inside
  its text.
- **Promissory notes have no window field at all** (the type has none): 22 Black Spectrum notes open with
  their window in `text` - `<color>_bsp_ps`, bsp_ambuscade, bsp_antivirus, bsp_arborec_alliance,
  bsp_argent_alliance, bsp_convoys, bsp_favor, bsp_fires, bsp_ghost_alliance, bsp_iff, bsp_letnev_alliance,
  bsp_malevolency, bsp_mentak_alliance, bsp_ms, bsp_muaat_alliance, bsp_pop, bsp_ragh, bsp_spynet,
  bsp_tekklar, bsp_war_funding, bsp_winnu_alliance, bsp_xxcha_alliance. Each holds exactly one.

**Open questions / notes**

- The prose rule follows the design answer: a boundary is a comma/colon or a permission phrase (`you may / can /
  cannot / must`, also "that player", "they", "each player", "the active player", "players"). A paragraph that
  opens with a timing phrase but has neither (e.g. `ds.json` "During setup place the 2 Cheiran dreadnought...")
  stays plain - say the word if such paragraphs should be marked to the effect verb too.
- Visual note for the dossiers: superseded by fix round 1 - an inline clause now has its own `.clause` (the
  label's colour, body face), while a full window line keeps `.label`.
- ~~The rule marks ~410 paragraphs across the enabled sources~~ - superseded by fix round 1: prose clauses are
  marked only where the card prints no window of its own (49 field-carrying bodies across all sources, 0 marked).
- ~~`UnitDetailsSections.AbilitySection` ... was left alone~~ - superseded by fix round 1, item 4: it now uses
  the same helper.
- `docs/PROGRESS.md` not touched (orchestrator owns the block write-up and the commit).

### Fix round 1 (review)

1. **Prose clauses only where the renderer prints no window of its own.** `splitTimingSegments(text, { clauses })`
   defaults to on; `rulesSegments` turns it off as soon as `headerWindow(...)` yields a header. The dossier gates
   on its section title (a titled section already prints the window in the label), so every header-window body -
   Bunker, action cards, leaders with a window - stays prose. Measured on `assets/data/**`: bodies that open with
   a prose timing and carry a window field = 49 across all sources (6 in the enabled set), now **0** marked; the
   no-field bodies (promissory notes, permanent effects rendered without a timing, unit abilities) keep their
   clause (1050 across all sources).
2. **Inline clause = the renderer's window colour + bold, body face.** Dossier: new `.clause`
   (`color: rgb(var(--k))`, weight 600, the label's brightness) - never `.label` inline; a full window LINE keeps
   `.label` + `.windowLine`. `PromissoryNoteCard`: new `.clause` (`--ds-ink`, body size). Board `RulesText`
   `.clause` unchanged (gold); Key Moments keeps its own `<b>`.
3. **Inline renderers keep the separator.** The splitter no longer trims the break *before* a window (only the
   break *after* it, which the block window already ends), so an inline renderer reads "...abilities.\n\nWhen 1
   or more..." and the window keeps its trailing space. The lossy expectation in `timingSegments.test.ts` now
   asserts the kept break; the new `TimingText.test.tsx` pins `abilities\.\s+When 1 or more` and
   `unit ability:\s+You may`.
4. **Unit abilities.** `UnitDetailsSections.AbilitySection` renders `unit.ability` through `TimingText` with its
   own `.abilityWindow` / `.abilityClause` (the ability section title's colour), so the unit dossier marks the
   same clause the board's `SheetUnit` (via `RulesText`) does. The earlier note that the unit dossier was out of
   scope is corrected here.
5. **Same-line header.** `headerWindow` also drops a header the text opens with: a phrase of 3+ words that
   starts the text at a word boundary ("ACTION: Commit..." through its inline clause, "When you gain this card
   you gain..."), while a one-word category ("Action") can never swallow prose ("Action cards are adjusted as
   follows:"). `KeyMomentStage` prints a header window with its colon again ("At any time:"), as it did before.
6. **Tests added:** anaphor "When you do, ..." not marked; "Choose 1:" / "PRODUCTION 2:" not marked; inline
   ACTION clause; clauses off for a header-window card; Bunker's dossier body unchanged; inline whitespace kept;
   a unit ability clause highlighted in the dossier; same-line header dedupe.

**QA (fix round)** - from `frontend/`:

| Command | Outcome |
| --- | --- |
| `npx tsc --noEmit -p tsconfig.app.json` | exit 0, no output |
| `npx eslint src/domains/player src/domains/cards src/shared src/domains/game-shell/components/KeyMoments` | exit 0, no output |
| `npx vitest --run src/domains/player src/domains/cards src/shared src/domains/game-shell src/domains/library` | 118 files, 706 tests passed |
| `npx vitest --run src/domains/library src/domains/game-shell` (review) | 76 files, 413 tests passed |

**Anti-vacuity (fix round)** - three probes, each restored before the next:

- feature off (`proseClauseOf` -> `null`) plus the old lossy trim, the gate off and the prefix guard off:
  `18 failed | 28 passed` across the five test files, e.g.
  `expected null to be 'At the start of a space combat,'`,
  `expected 'Your units in systems that contain yo...' to match /their unit abilities\.\s+When 1 or mo.../`,
  `expected [] to have a length of 1 but got +0` (unit ability, 2RAM);
- gate off only (clauses always on): Bunker negative
  `expected <b class="_clause_f0e7f4"></b> to have a length of +0 but got 1`;
- prefix guard ineffective (`opens = false`): `expected 'When you gain this card' to be null`.

Restored: the five files 46/46, then the full block 118 files / 706 passed.

**Open notes (fix round)**

- Sections whose title is a plain word ("Ability", "Effect", "Requirement", "Objective") also suppress clauses,
  because the gate is the title rather than knowledge of a window field. So `PlanetAbilityDetailsCard`
  (title "Ability") and the ability "Effect" section stay plain; marking those needs a `timing` prop on
  `DetailsCard.Section` (not done - outside the review's list).
- The unit dossier draws the window in the unit card's `--k`, the board in gold: same highlighting, each
  surface's own ink.
- Files touched this round: `timingSegments.ts`, `TimingText.test.tsx` (new), `DetailsCardSection.tsx`,
  `DetailsCard.module.css`, `PromissoryNoteCard.tsx` / `.module.css`, `KeyMomentStage.tsx`,
  `UnitDetailsSections.tsx`, `UnitDetailsCard.module.css`, `bodyTimingWindows.test.tsx` (new),
  `leaderTimingWindows.test.tsx`, `RulesText.test.tsx`, `timingSegments.test.ts`.


