---
id: T-0606
title: Pre-game style review - findings per screen and one shared style spec for menu, subpages and lobby
status: done
owner: orchestrator
scope: docs
created: 2026-12-15
---

## Goal

One review document lists everything that looks bad or inconsistent on the pre-game screens and fixes one shared
style (page frame, header and back link, panels, buttons, type scale, spacing, background) that the designer tickets
T-0607, T-0608 and T-0609 apply. The user's words (2026-12-15): "they look bad now; the style must be consistent and
nice everywhere".

## Context

- Shots: T-0605 gallery `fuzz_reports/shell/shots/index.html` (every pre-game screen at 1280, 1366, 1920).
- Earlier findings to fold in: `docs/audit/2026-12-14/SHELL_REVIEW.md` SH-01..SH-12, SH-23..SH-26, SH-30 (the open
  part of T-0573, now superseded) and T-0604 (main-menu block narrower at 1101-1366 px, now superseded).
- Today's state (explore 2026-12-15): no menu subpage uses a shared page shell; each has its own CSS module
  (`StartScreen.module.css`, `MainMenu.module.css`, `LobbyBrowser.module.css`, `LobbyCreator.module.css`,
  `CodexPage`/`RoundPage` modules). `RulesBrowserPage.tsx` uses the most `@/ds` primitives. Design system:
  `frontend/src/ds/` (`index.ts`, `tokens.css`, `base.css`); in-game scenes use `ds/FullscreenWindow.tsx`.
- Kept user decisions: main menu = rotating faction transmission (T-0538, T-0539, T-0598, T-0601: no stats row, no
  pause / arrows, portraits flush left, centred speaker, staged quote); lobby = draft table (T-0527, T-0528, T-0537).
- Review on Opus (user decision 2026-12-15: pre-game look on Opus Medium); a DeepSeek worker may pre-read sheets,
  Opus writes the verdicts and the style spec.

## Steps

1. Read every shot of the T-0605 gallery. Write `+docs/audit/2026-12-15/PREGAME_REVIEW.md`:
   - `## Style spec` - one page: page frame (max width, margins, background treatment), header row (title, back,
     actions), panel surface, button hierarchy, type scale (12 px floor), spacing scale, colour tokens; every value
     named as an existing `ds/tokens.css` token or a new token to add.
   - `## Findings` - one row per problem: id `PG-<nn>`, screen, width, what is wrong, the fix, owner ticket
     (`T-0607` public pages, `T-0608` main menu + menu modals, `T-0609` lobby browser + creator + lobby room / Milty).
   - Mark which SH-xx / T-0604 items are still present and map them to PG ids.
2. `docs/tickets/QUEUE.md` notes: one line with the count of findings per owner ticket.

## Done when

- `PREGAME_REVIEW.md` exists with the style spec and a finding list covering every gallery screen (or an explicit
  "no finding" per screen), each finding assigned to T-0607, T-0608 or T-0609.

## QA

```bash
uv run pytest -q tests/test_tickets.py
```

## Out of scope

- Code changes; in-game windows; faction preview content.

## Result

PREGAME_REVIEW.md written by the orchestrator (Opus) from the T-0605 gallery: style spec + 32 findings PG-01..PG-32 (T-0607: 9 + shared PG-01/02, T-0608: 9, T-0609: 12); SH/T-0604 mapping included.
