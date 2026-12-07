---
id: T-0195
title: Rules browser - PAX topics inside the normal groups, one PAX mark everywhere
status: done
owner: builder
scope: mixed
created: 2026-12-07
---

## Goal

In a PAX game the Rules browser has no separate "PAX 1.0" tab: PAX-only topics (Leaders, and any PAX topic without
an official counterpart) appear inside the same groups as the official topics of their kind, and every PAX heading
carries the same PAX mark (the gold seal used on cards), never a bare icon.

## Context

- User report 2026-12-07: "one ugly tab at the top, PAX 1.0 - group these rules; why is the PAX symbol sometimes
  the seal and sometimes something else".
- T-0188 (committed 6862ec8f) added PAX-only topics and `PaxHeadingMark`
  (`frontend/src/domains/rules/components/PaxHeadingMark.tsx`). Its review noted the mark falls back to an
  icon-only form when the variant payload is not loaded yet (`PaxHeadingMark.tsx:29`).
- Grouping: `src/core/rules_content.py` (`group_of`, `RULE_PREFIXES`, `list_pax_topic_slugs`, `_pax_only_topic`);
  official groups come from the tirules prefixes (`C_` components, `R_` rules, `F_` factions).
- PAX topics in `docs/rules_pax/`: `C_*.md` (components), `F_firmament.md` (faction), `R_absol_rules.md` (rules),
  `C_leaders.md` (no tirules counterpart). `README.md` and `SOURCE_absol_faq.md` are never topics.

## Steps

1. Backend: a PAX-only topic takes the group of its prefix (`C_` -> the components group, `F_` -> factions,
   `R_` -> rules), with a readable title (e.g. "Leaders"); no extra "PAX 1.0" group. A PAX topic that overlays an
   official one stays one entry.
2. Frontend: remove the separate PAX tab/section; the PAX-only topics show in their groups with the PAX mark next
   to the topic name in the index.
3. One mark: `PaxHeadingMark` always renders the gold seal form of `PaxCardMark`, independent of whether variant
   data is loaded (it only needs to know the heading is PAX).
4. Tests: `tests/test_rules_content.py` (grouping of every `docs/rules_pax` file; no PAX group exists);
   vitest for the index (PAX topic inside its group, marked) and the mark (seal form without variant data) —
   `frontend/src/domains/rules/components/PaxHeadingMark.test.tsx`,
   `+frontend/src/domains/rules/components/TopicIndexPanel.test.tsx`.
5. Screenshot check of the index and a topic page in a PAX game (own Vite + `scripts/e2e_server.py` on free ports,
   never :5173/:8000) into `frontend/test-results/T-0195/`.

## Done when

- No "PAX 1.0" tab; Leaders sits with the component topics; every PAX mark in the browser is the seal; QA green.

## QA

```bash
uv run pytest -q tests/test_rules_content.py tests/test_rules_api.py tests/test_tickets.py
uv run ruff check src/core/rules_content.py
uv run mypy src/core/rules_content.py
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/rules
npx vitest --run src/domains/rules
```

## Out of scope

- Content of `docs/rules_pax/*.md`; the Components library; any `src/core/hooks/**`.

## Result

### Changed files

Backend:

- `src/core/rules_content.py` — PAX-only topics keep the group of their prefix (no PAX group);
  `_readable_title_line` drops the internal `PAX 1.0` title prefix (`Leaders`, `Absol rule changes and
  agenda-phase rulings`); PAX files are read with `utf-8-sig` (`C_leaders.md` carries a BOM that hid its `# `
  heading); `TopicIndexEntry.pax_only` marks PAX-only entries; overlaid topics stay one unmarked entry.
- `src/api/schemas/common.py` — `TopicIndexEntryDTO.pax_only` (immediate neighbour of `rules_content`, needed
  by the index mark; not named in `## Steps`).
- Tests: `tests/test_rules_content.py` (group of every `docs/rules_pax` file, no PAX group, readable titles,
  `pax_only`), `tests/test_rules_api.py` (same through the API).

Frontend (`frontend/src/domains/rules/**` plus the named mark component):

- `shared/ui/PaxCardMark.tsx` — extracted `PaxSeal`: the plain gold seal without a variant-data lookup;
  `PaxCardMark` keeps its exact old behaviour and look.
- `components/PaxHeadingMark.tsx` — always `PaxSeal`, no props, independent of variant data; `MarkdownView`
  renders it for any heading listed in `pax_headings`.
- `components/TopicIndexPanel.tsx` — PAX-only entries (`paxOnly`) get the same seal next to the topic name.
- `types.ts` / `hooks/useRulesIndex.ts` — `paxOnly` mapped from the DTO `pax_only`.
- `RulesBrowserPage.tsx` — the menu PAX toggle (the "PAX 1.0 tab") is gone; the menu follows `paxDefault`,
  a game follows its document.
- Tests: `components/PaxHeadingMark.test.tsx` (seal without variant data, same seal with data),
  `components/TopicIndexPanel.test.tsx` (new: Leaders inside Components, marked; official topic unmarked; no
  PAX section), `RulesBrowserPage.test.tsx` (game content set, attribution, menu default, no PAX tab, links).

### QA

- `uv run pytest -q tests/test_rules_content.py tests/test_rules_api.py tests/test_tickets.py` — 50 passed.
- `uv run ruff check src/core/rules_content.py src/api/schemas/common.py tests/test_rules_content.py
  tests/test_rules_api.py` — all checks passed.
- `uv run mypy src/core/rules_content.py src/api/schemas/common.py` — no issues.
- `npx tsc --noEmit -p tsconfig.app.json` — no errors.
- `npx eslint src/domains/rules src/shared/ui/PaxCardMark.tsx` — no issues.
- `npx vitest --run src/domains/rules` — 5 files / 24 tests passed.
- `npx vitest --run src/shared/ui/PaxCardMark.test.tsx` — 6 passed (extra: the shared mark was refactored).

### Screenshot check

Own backend `scripts/e2e_server.py --port 8195` + Vite `--port 5395` (`:5173`/`:8000` untouched), a PAX game
created with `POST /game/new {"pax": true}`, Playwright at 1400×900. Both servers stopped afterwards.
Files in `frontend/test-results/T-0195/`:

- `index-pax-game.png` — index of the PAX game: no PAX tab; "Absol rule changes and agenda-phase rulings"
  marked inside Rules; 2 index seals.
- `topic-leaders.png` — `Leaders` in Components with the seal; the topic title and each heading carry it
  (23 seals).
- `topic-relics-seals.png` — merged topic: PAX sections sealed (26), untouched ones (Book of Latvinia,
  Circlet of the Void) not.
- `index-menu-no-pax-tab.png` — main menu Rules header after removing the PAX toggle.

Probe result: `{"indexSeals": 2, "paxTabs": 0, "topicSeals": 23, "headingSeals": 26, "errors": []}`.

### Skipped

- Full backend/frontend suites and `npm run build`/`npm run e2e` — not in `## QA`; the change is
  backend-rules-content + rules frontend, covered by the targeted commands above.

### Open questions

- The "PAX 1.0 tab" in the report was the menu `ToggleChip` in the Rules header; removed per Steps 2 /
  Done when. Consequence: in the menu the content set now follows `paxDefault` only (the DLC switch), with no
  in-page switch. The Components library chip was not touched (out of scope).
