---
id: T-0298
title: No text under 12 px on the player board, main menu, chat, chronicle, search and tutorial
status: done
owner: designer
scope: frontend
created: 2026-12-09
---

## Goal

The player tab and faction sheet, the main menu, chat, chronicle, chess clock, board search, tab dropdown, the
"who am I" badge, the components library and the tutorial callouts show no text under 12 px, and nothing overflows
or gets clipped because the text grew.

## Context

- User decision 2026-12-09: minimum 12 px for UI text everywhere. Tokens are raised by T-0295 (this ticket starts
  after it); this ticket fixes the hard-coded sizes.
- Exempt (same rule in T-0295..T-0299): text in the zoomable map world, `pages/Dev*`, text baked into an image.
  A kept literal carries `/* font-floor-exempt: <reason> */` on the same line - T-0299's guard reads that marker.
- Hard-coded sizes under 12 px (`file:line`, 2026-12-09):
  - `frontend/src/domains/player/components/PlayerTab/board/SheetUnit.module.css:101,111,180,241,297,304,323`;
    `board/CommandWing.module.css:236`; `board/FactionSheet.module.css:219`; `board/LeaderWing.module.css:111`
  - `frontend/src/domains/player/components/PlayerTab/PlayerTab.module.css:197`; `TablePanels.module.css:90,135`;
    `TableStrip.module.css:73,111`
  - `frontend/src/domains/player/components/ArmyStats/ArmyStats.module.css:57,131,184,201`;
    `composition/Nombox.module.css:19,53,106`; `deck/PlayerDeck.module.css:119,289,419,434`;
    `Leader/CompactLeader.module.css:123`; `PlayerCardHeader/PlayerCardHeaderCompact.module.css:18`;
    `PlayerCardShared/PaxHoldings.module.css:29,45`; `StrategyCard.module.css:119`; `UnitCard/UnitCard.module.css:262`
  - `frontend/src/pages/MainMenu.module.css:217,248,287,338,351,444,463`
  - `frontend/src/domains/chat/ChatPanel.module.css:66,173,181,257`; `chronicle/ChronicleBook.module.css:204,211,247,263,313`;
    `chronicle/ChronicleButton.module.css:55`; `clock/ChessClockPanel.module.css:62,75`;
    `search/BoardSearch.module.css:66,82,140,164`; `tabs/components/TabDropdownView.tsx:115`;
    `network/WhoAmIBadge.module.css:56`; `library/ComponentsLibrary.module.css:171`
  - `frontend/src/domains/tutorial/Callout.module.css:20`; `CoachSection.module.css:48`; `HelpPopover.module.css:6`
    (the 11 px `?` help icons counted 2,857 times in `docs/audit/2026-12-09/WINDOWS.md` Findings 1)
  - Dev pages - mark exempt, do not resize: `frontend/src/pages/DevFxPage.module.css:66`,
    `DevIndexPage.module.css:91`, `DevUiPage.module.css:41,111,140`, `DevUiPage.tsx:105`, `DevUnitHardwarePage.tsx:252`
  - Also look for `em`/`rem` sizes that compute under 12 px and inline `fontSize` in `.tsx` of these folders.
- T-0292 (in progress in another session) edits `frontend/src/domains/library/ComponentsLibrary.tsx` and its test;
  this ticket touches only `ComponentsLibrary.module.css` and starts after T-0292 is committed.

## Steps

1. Each file in `## Context` - every size under 12 px becomes a type-role variable from
   `frontend/src/styles/typography.css` (`--text-data` or larger) or a literal of at least 12 px; keep hierarchy
   with weight / tracking / case / colour. Exempt text (Dev pages, on-map) gets the marker.
2. Fix the layout where the bigger text no longer fits - the faction sheet and the unit rows are dense; prefer
   wrapping or a wider column to cutting text.
3. Check the player tab, faction sheet, main menu, chat and chronicle by eye at 1366x768 and 1920x1080 (dev server)
   and say in `## Result` what was looked at.

## Done when

- No size under 12 px left in the files listed, except marked exemptions.
- The listed surfaces show no clipped or overflowing text at 1366x768.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/player src/domains/chat src/domains/chronicle src/domains/clock src/domains/search src/domains/tabs src/domains/network src/domains/library src/domains/tutorial src/pages
npx vitest --run src/domains/player src/domains/chat src/domains/chronicle src/domains/tutorial src/pages
npm run build
```

## Out of scope

- Files of T-0296 / T-0297, `frontend/src/ds/**`, `frontend/src/styles/**`, `ComponentsLibrary.tsx` (T-0292).
- Trailer files (`frontend/trailer/**`, `docs/trailer/**`).

## Progress

- Done: scripted swap (BOM/EOL byte-wise) 60 sub-12 px sizes -> var(--text-data) in 25 files; ChatPanel font shorthands; 5 Dev CSS + 2 Dev tsx marked font-floor-exempt; TabDropdownView.tsx:115 fontSize 11 -> 12; TableStrip .skimmed/.vp small floors. Next: layout check of dense rows, QA, Result.
- Done: QA green (tsc, eslint, vitest 63 files / 426 tests, build). Result written.

## Result

Files (CSS in the listed folders plus three inline sizes; no layout changes):
- Scripted, byte-wise (no BOM in any of these files at HEAD or now; diffs stay line-local, `numstat` N/N):
  every `font-size: 11px|11.5px` -> `var(--text-data)` (12 px) - 58 lines in 24 files: player `SheetUnit` (7),
  `CommandWing`, `FactionSheet`, `LeaderWing`, `PlayerTab`, `TablePanels` (2), `TableStrip` (2), `ArmyStats` (4),
  `Nombox` (3), `PlayerDeck` (4), `CompactLeader`, `PlayerCardHeaderCompact`, `PaxHoldings` (2), `StrategyCard`,
  `UnitCard`; `MainMenu` (7); `ChatPanel:181,257`; `ChronicleBook` (5); `ChronicleButton`; `ChessClockPanel` (2);
  `BoardSearch` (4); `WhoAmIBadge`; `ComponentsLibrary.module.css:171`; tutorial `Callout`, `CoachSection`,
  `HelpPopover` (the "?" trigger).
- `ChatPanel.module.css:66,173` shorthands: `font: 700 11px/18px` -> `font: 700 var(--text-data)/18px`,
  `font: 11px ...` -> `font: var(--text-data) ...`.
- `TabDropdownView.tsx:115` `fontSize` 11 -> 12 (the "▾" glyph).
- Bare `<small>` (UA `smaller`): `TableStrip.module.css` `.skimmed small` ("On Data Skimmer") and new `.vp small`
  ("/ 10 VP · #2" inside a 12 px row) -> `max(var(--text-data), 0.8333em)` (T-0296 shape). Every other `<small>`
  in the scoped `.tsx` (EmpirePanel, EmpireDock, TablePanels, SheetUnit, PlayerDeckRow, TourChapterList) is
  under a rule that sets 12 px or more after this change.
- No rem/em/clamp size under 12 px exists in scope (`MainMenu:95` clamp minimum is 0.8rem = 12.8 px).
- Exempt (dev pages, not player UI, marked `/* font-floor-exempt: dev page, not player UI */`):
  `DevFxPage.module.css:66`, `DevIndexPage.module.css:91`, `DevUiPage.module.css:41,111,140`, `DevUiPage.tsx:105`,
  `DevUnitHardwarePage.tsx:252`.

QA (in `frontend/`):
- `npx tsc --noEmit -p tsconfig.app.json` -> No errors.
- `npx eslint src/domains/player src/domains/chat src/domains/chronicle src/domains/clock src/domains/search src/domains/tabs src/domains/network src/domains/library src/domains/tutorial src/pages`
  -> No issues.
- `npx vitest --run src/domains/player src/domains/chat src/domains/chronicle src/domains/clock src/domains/search src/domains/tabs src/domains/network src/domains/library src/domains/tutorial src/pages src/ds src/styles`
  -> 63 files, 426 tests passed.
- `npm run build` -> built in 2m 44s (only the existing chunk-size warning).
- Line endings: 8 changed files are CRLF in the working tree and LF at HEAD; that comes from the
  `core.autocrlf=true` checkout (same as T-0297), and the diffs stay line-local.

### Anti-vacuity

`rg -n "font-size:\s*([0-9]|1[01])(\.\d+)?px|font-size:\s*0\.[0-6]\d*rem|font-size:\s*(smaller|x-small|xx-small)|fontSize:\s*([0-9]|1[01])\b|var\(--text-[a-z]+,\s*([0-9]|1[01])px\)|clamp\(([0-9]|1[01])px|font:[^;]*\b([0-9]|1[01])(\.\d+)?px" <player chat chronicle clock search tabs network library/ComponentsLibrary.module.css tutorial pages>`
(T-0296 regex plus a `font:` shorthand term):
- Before: 69 lines = 61 player-UI sizes + 7 dev-page sizes + `DevUnitHardwarePage.tsx:342` (15 px, a false hit).
- After: the 7 dev-page lines, each with the exempt marker, plus `DevUnitHardwarePage.tsx:342` (15 px, matched by
  the `font:` term, not under 12). 0 unmarked sub-12 sizes. `rg -c font-floor-exempt` -> 7 markers, all in `pages/Dev*`.

Skipped / for the orchestrator:
- Step 3 eye check at 1366x768 / 1920x1080 not done: I have no browser in this session and Playwright is yours.
  Watch these in the audit: `SheetUnit .upgrade span` (vertical text), `.count`/`.keywords` chips (fixed 18 px
  line-height, 12 px fits), `TableStrip .seatText small` (already ellipsis at HEAD, now 0.5 px bigger),
  `Nombox .compactFactionName` (nowrap).
- T-0299's guard: the two dev `.tsx` markers sit inside the object literal (`fontSize: 11 /* font-floor-exempt ... */,`),
  on the same line as the size.
- Backend QA skipped (frontend only).

