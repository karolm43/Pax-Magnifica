## Stan
Orchestrator session 2026-12-17 (PAX 1.1 block 9a + designer lane 9b) is committed: block 9a fully closed, designer lane stopped after T-0673 on user's word. Next block starts in a fresh session from this file + `docs/tickets/QUEUE.md`.

## Zrobione
- Block 9a PAX 1.1 closed: T-0652 001886a4, T-0653 b7334f79, T-0654 8dfde839, T-0655 56c74f20, T-0656 df574304 (docs + PROGRESS), T-0685 c44dcd86 (rulings: Lucky Shot keeps kills after Scramble Frequency reroll, leaves normal SCD hits intact; T-Ro / Intimidate Council tested; no PAX todo rulings left).
- Designer lane 9b: T-0675 363cf9a6 (headings back to pre-T-0670 faces), T-0668 356e4cd4 (warning-only audit checks), T-0671 eae9da64 (invasion/battle scenes), T-0672 13d5f359 (front of house + DS primitives + lobby seat map), T-0673 04830ef6 (in-game HUD).

## Do zrobienia
- Director writes and orders fix tickets from `docs/tickets/QUEUE.md` Backlog 2026-12-17 entries, first the bot engine suite (open item 1 below).
- Not started: T-0618 briefing window look (`docs/tickets/T-0618-*.md`, designer, all deps done) - only when user reopens the designer lane.

## Decyzje
- Bot engine suite is red: `uv run pytest -n auto tests/engine` = 11 failed / 321 passed, identical 8 failures at cb212cb7 (pre-PAX 1.1); worst is fuzz "JSON round-trip changes fields ['setup']" mid-setup - treat as possible real save/load bug.
- PAX lore leaves as is: 248 of 275 PAX cards show official lore or their own text, 0 empty (user).
- Backend restart required on next run: PAX 1.1 hooks/assets, T-0660 coexist_declined, T-0665 invasionPossible.

## Otwarte pytania
- Other Backlog 2026-12-17 items: `/relic/use` unmapped in bot_http (test_route_coverage); `frontend/src/entities/data/systems.ts` hand-kept mirror says "Luthien IV" (should be VI) - generate from `assets/systems`; `frontend/trailer` still selects "PAX 1.0 expansion" label; T-0673 unverified (AG-12 Council + Fleet Pool overlap, populated multi-round Activity rail, live action->status band, 1366 hand fan "+1 >" overlaps card 4); T-0672 nits; T-0668 audit false positives (ObjectiveTable text vs cell, StoresGauge gutter, hint chip svg).
- ⚠️ ASSUMPTION: T-0673 checks unverified only because nobody looked on a populated save; no report says they fail.

## Pliki
- docs/handoff/ACTIVE.md (this file; not committed)
- parallel session only, do not touch: docs/tickets/T-0688-ds-lore-rewrite-leaders.md, docs/tickets/T-0691-pax-lore-sweep.md, docs/audit/2026-12-17/
