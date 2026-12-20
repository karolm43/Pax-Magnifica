---
id: T-0825
title: Reaction timing overrides that differ from the card text must carry a reason and a ruling id
status: open
owner: builder
scope: backend
created: 2026-12-20
---

## Goal

A reaction card can only be playable at a moment other than the one its printed text describes if the code says
why, citing a ruling. Anyone changing a card's timing without that justification breaks a test, so the game cannot
quietly drift away from the card text.

## Context

- Spec: `docs/plans/architecture-deepening.md` § "Phase 09". Depends on T-0824 (the verdicts, reasons and ruling ids
  in `docs/audit/2026-12-20/TIMING_OVERRIDES.md`). A card T-0824 judged **code wrong** is not fixed here: give it a
  temporary `reason="pending fix T-<id>"` only if the director has opened that fix ticket; otherwise stop and set this
  ticket `blocked`.
- `src/core/reaction_cards.py`: `declare_reaction` (`:104`), override table `_OVERRIDES`, `_ensure_loaded()`,
  `spec_for` (`:239-258`, override points used only when non-empty `:250-252`, keyed by `card_version` `:248,
  261-270`).
- Text-derived points: `classify_window(card.window or "")` (`src/core/game_events.py:734-779`). Catalog:
  `StaticDataRegistry(content_set=...).catalog.get(ComponentCategory.ACTION_CARD, cid)`
  (`src/core/components.py:448-450`).
- Call sites that differ today: `src/core/hooks/reactions_combat.py:558-566` (`emergency`), `:1738-1741`
  (`salvage`, PAX), `src/core/hooks/reactions_agenda.py:1195-1201` (`bribery`, PAX), `:1274-1280` (`confusing`,
  PAX). The other ~82 overrides equal the derived points and need nothing.
- Pure refactor: no timing changes. Programme invariant QA applies.

## Steps

1. `src/core/reaction_cards.py` - `declare_reaction` accepts optional keyword-only `reason: str | None` and
   `ruling: str | None`; store them with the override. No behaviour change.
2. `src/core/hooks/reactions_combat.py`, `src/core/hooks/reactions_agenda.py` - add `reason=` and `ruling=` to the
   four call sites from T-0824's table.
3. `+tests/test_reaction_overrides.py` - for each content set in `RELEASE_SETS`-equivalent (official and PAX): load
   hooks, iterate the overrides, compare declared points with `classify_window` of the catalog card's `window`;
   fail when they differ and `reason`/`ruling` is missing, naming card, file and both point sets. Second test: an
   override with a reason whose points now **equal** the derived ones fails too (stale justification). Third test:
   `ruling` ids resolve to a real ruling id (reuse the id collection in `tests/rulings.py`) or a `docs/rules_pax`
   id for PAX.

## Done when

- The guard passes with exactly four justified overrides; removing any one `reason` makes it fail with the card
  named.
- No change in which windows open (existing reaction tests and flows untouched and green).

## QA

```bash
uv run pytest -q tests/test_reaction_overrides.py tests/test_card_hold.py tests/test_timing_reach.py tests/factions/test_flows_action_cards.py
uv run python -m tests.rulings C_action_cards
uv run ruff check src/core/reaction_cards.py src/core/hooks/reactions_combat.py src/core/hooks/reactions_agenda.py tests/test_reaction_overrides.py
uv run mypy src/core/reaction_cards.py src/core/hooks/reactions_combat.py src/core/hooks/reactions_agenda.py tests/test_reaction_overrides.py
```

## Out of scope

- Fixing a card judged wrong by T-0824 (own ticket).
- PAX promissory `window_override` (`src/core/promissory_play.py:299-317`) and `classify_window` heuristics.
