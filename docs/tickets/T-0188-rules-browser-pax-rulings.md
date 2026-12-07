---
id: T-0188
title: Rules browser shows the PAX rulings in a PAX game
status: open
owner: builder
scope: mixed
created: 2026-12-07
---

## Goal

A player opening Rules in a PAX 1.0 game (or with PAX on in the main menu) reads the PAX rulings in the same
pages and the same style as the official tirules: on "Relics" the PAX relics show their PAX rulings, marked with
the PAX mark; relics PAX did not change keep the official text. In an official game nothing changes.

## Context

- User request 2026-12-07: PAX rulings must be visible in Rules, same style as the rest.
- PAX corpus: `docs/rules_pax/` (`README.md` format; `C_relics.md` first file). Each point has a class tag
  (`[A]`/`[B]`/`[C]`/`[U]`, `[C?]` = not in force) and a `src:` line — **internal metadata, not shown to players**.
- Rules browser backend: `src/config.py:24` `RULES_DIR`, `src/core/rules_content.py` (`load_index`,
  `load_topic`), `src/api/routers/rules.py:31-48`. Frontend: `frontend/src/domains/rules/` (`MarkdownView.tsx`).
- PAX on/off source in the frontend: running game `isPaxGame` (`frontend/src/entities/data/officialSources.ts`),
  outside a game the same pattern as the Components library PAX chip (T-0182, `paxDefault`).
- Mark: `frontend/src/shared/ui/PaxCardMark` look (`PaxIcon` on the gold disc) — reuse, no new design.

## Steps

1. `src/core/rules_content.py` — `load_topic(rules_dir, slug, pax_dir=None)`: when a PAX file with the same slug
   exists, a `##` card heading present in the PAX file replaces the official section of that heading (PAX cards
   the official file lacks are appended in the PAX file's order); strip class tags and `src:` lines; drop
   `[C?]` points, `## Open questions` and `## Implementation gaps`; mark replaced/added headings as PAX in the
   returned structure. Pure function, no HTTP.
2. `src/api/routers/rules.py` — `?content_set=pax-1.0` on the topic (and index, if it lists headings) route;
   `config.RULES_PAX_DIR`.
3. Frontend Rules screen — passes the content set (game: from the game document; menu: a PAX chip like the
   library, initial `paxDefault`); a PAX heading renders the PAX mark next to it (same placement as card titles).
4. Tests: `tests/test_rules_content.py` (merge, stripping, `[C?]` dropped, official untouched without PAX);
   API test for the param; vitest for the PAX mark on a PAX heading and no mark in an official topic.

## Done when

- "Relics" in a PAX game shows the PAX rulings with marks; the official game shows the official page unchanged.
- No class tag, `src:` line or open question is visible to players.

## QA

```bash
uv run pytest -q tests/test_rules_content.py tests/test_actor_guard.py
uv run ruff check src/core/rules_content.py src/api/routers/rules.py src/config.py
uv run mypy src/core/rules_content.py src/api/routers/rules.py src/config.py
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx vitest --run src/domains/rules
```

## Out of scope

- Writing rulings (`docs/rules_pax/**` content), `docs/rules_tirules/**`.
