---
id: T-0195
title: Rules browser - PAX topics inside the normal groups, one PAX mark everywhere
status: open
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
   vitest for the index (PAX topic inside its group, marked) and the mark (seal form without variant data).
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
