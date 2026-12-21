---
id: T-0825
title: Reaction timing overrides that differ from the card text must carry a reason and a ruling id
status: done
owner: builder
scope: backend
created: 2026-12-20
---

## Goal

A reaction card can only be playable at a moment other than the one its printed text describes if the code says
why, citing a ruling. Anyone changing a card's timing without that justification breaks a test, so the game cannot
quietly drift away from the card text.

## Context

- Spec: `docs/plans/architecture-deepening.md` Â§ "Phase 09". Depends on T-0824 (the verdicts, reasons and ruling ids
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

## Result

- Changed:
  - `src/core/reaction_cards.py` - `ReactionSpec` carries optional `reason` / `ruling` (default `None`,
    not copied into the resolved spec); `declare_reaction` accepts keyword-only `reason` and `ruling`
    and stores them with the override (merging with a previous registration). No timing behaviour change.
  - `src/core/hooks/reactions_combat.py` - T-0824 `reason=` / `ruling=` on `emergency` and PAX `salvage`.
  - `src/core/hooks/reactions_agenda.py` - T-0824 `reason=` / `ruling=` on PAX `bribery` and `confusing`.
  - `tests/test_reaction_overrides.py` - new guard: per content set (official + PAX), active overrides
    with points differing from `classify_window(card.window)` need both `reason` and `ruling` (names
    card, content set, declaring module and both point sets); stale justification (reason/ruling when
    points equal derived) fails; ruling ids resolve against official `tests/rulings.py` corpus or
    `docs/rules_pax` corpus (`pax:` prefix); asserts exactly four justified overrides.
- QA (superseded by Attempt 2 / Attempt 3):
  - `uv run pytest -q tests/test_reaction_overrides.py tests/test_reactions_agenda.py` - 67 passed.
  - `uv run pytest -q tests/test_reaction_overrides.py tests/test_card_hold.py tests/test_timing_reach.py tests/factions/test_flows_action_cards.py` - 92 passed.
  - `uv run python -m tests.rulings C_action_cards` - ran; verified `emergency-repairs/1..3` and
    `bribery/3`, `confusing-legal-text/2` present (PAX ids checked in the corpus test).
  - `uv run ruff check src/core/reaction_cards.py src/core/hooks/reactions_combat.py src/core/hooks/reactions_agenda.py tests/test_reaction_overrides.py` - no issues.
  - `uv run mypy src/core/reaction_cards.py src/core/hooks/reactions_combat.py src/core/hooks/reactions_agenda.py tests/test_reaction_overrides.py` - no issues.
  - Skipped: full suite (out of scope / no full-suite run per instruction).
- Open questions: none.

### Anti-vacuity (superseded by Attempt 2 / Attempt 3)

1. Removed `reason=` from PAX `bribery` in `reactions_agenda.py`, ran
   `uv run pytest -q tests/test_reaction_overrides.py -k differs_from_card_text`:
   `FAILED test_timing_override_that_differs_from_card_text_has_reason_and_ruling[pax-1.1]`,
   assertion `assert not problems` at `tests/test_reaction_overrides.py:70`, message
   `pax-1.1: card 'bribery' (variant 'black_spectrum', override in src.core.hooks.reactions_agenda) declares ...`.
   Restored the line; rerun green (67 passed).
2. Temporarily added `reason="stale probe"` to official `declare_reaction("bribery", ...)`; ran
   `uv run pytest -q tests/test_reaction_overrides.py -k stale`:
   `FAILED test_timing_override_justification_is_not_stale[official]`, assertion
   `assert not problems` at `tests/test_reaction_overrides.py:87`, message
   `official: card 'bribery' (variant None, override in src.core.hooks.reactions_agenda) carries a justification but matches the card text ...`.
   Restored; rerun green.
3. Changed emergency ruling id `/1` to `/99`; ran
   `uv run pytest -q tests/test_reaction_overrides.py -k ruling_ids_resolve`:
   `FAILED test_timing_override_ruling_ids_resolve`, assertion `assert not problems` at
   `tests/test_reaction_overrides.py:121`, message
   `emergency: unknown official ruling id 'C_action_cards/emergency-repairs/99'`.
   Restored; rerun `tests/test_reaction_overrides.py tests/test_reactions_agenda.py` green (67 passed)
   and ruff/mypy clean.

### Attempt 2

- Changed:
  - `src/core/reaction_cards.py` - added the runtime guard `_validate_overrides()` called once from
    `_ensure_loaded()` after the hooks import: for every override active in a content set (reusing the
    registry bound to `rules_hooks` and loading the other content set once) whose explicit points differ
    from `classify_window(card.window)`, `reason` and `ruling` must both be present, else `ValueError`
    naming card id, variant, declaring module and both point sets. `ReactionSpec` records the declaring
    module (`declare_reaction` captures the caller's `__name__`); re-declaration inherits the old
    `reason`/`ruling` only when its points are unchanged (a changed point set drops the old
    justification unless a new one is passed).
  - `tests/test_reaction_overrides.py` - merged the differing/stale guard loops into one
    `_override_problems` helper per content set; ruling ids now resolve against the override's own
    variant corpus (official override -> official corpus and no `pax:`; variant override -> `pax:` id in
    the PAX corpus only); added `test_pax_override_citing_colliding_official_ruling_id_fails`
    (mutates PAX Bribery to official `C_action_cards/bribery/3`) and
    `test_redeclaration_inherits_justification_only_when_points_unchanged` (save/restore `_OVERRIDES`).
- QA:
  - `uv run pytest -q tests/test_reaction_overrides.py tests/test_card_hold.py tests/test_timing_reach.py tests/factions/test_flows_action_cards.py tests/test_reactions_agenda.py` - 153 passed.
  - `uv run ruff check src/core/reaction_cards.py src/core/hooks/reactions_combat.py src/core/hooks/reactions_agenda.py tests/test_reaction_overrides.py` - no issues.
  - `uv run mypy src/core/reaction_cards.py src/core/hooks/reactions_combat.py src/core/hooks/reactions_agenda.py tests/test_reaction_overrides.py` - no issues.
  - `uv run python -c "from src.core import reaction_cards; reaction_cards._ensure_loaded(); print('runtime guard ok')"` - `runtime guard ok`.
  - Skipped: full suite (out of scope / no full-suite run per instruction).
- Open questions: none.

#### Anti-vacuity (Attempt 2)

1. Runtime guard: removed `reason=` from PAX `bribery` in `reactions_agenda.py`, ran fresh
   `uv run python -c "from src.core import reaction_cards; reaction_cards._ensure_loaded()"`:
   exit 1, `src/core/reaction_cards.py:289 in _validate_overrides`,
   `ValueError: Reaction timing overrides that differ from the card text need a reason and ruling:`
   `card 'bribery' (variant 'black_spectrum', declared in src.core.hooks.reactions_agenda): override points ...`.
   Restored the line; rerun printed `runtime guard ok` and full QA command 153 passed.
2. Merge bypass: temporarily replaced `same_points` gating with `old = previous` in `declare_reaction`;
   ran `uv run pytest -q tests/test_reaction_overrides.py -k redeclaration`:
   `FAILED test_redeclaration_inherits_justification_only_when_points_unchanged`, assertion at
   `tests/test_reaction_overrides.py:168` showed the inherited old reason string instead of `None`.
   Restored the gating; rerun green.

### Attempt 3

- Changed:
  - `src/core/reaction_cards.py` - `_validate_overrides` now validates only the content set of the
    registry currently bound in `rules_hooks` and returns immediately when nothing is bound; it never
    constructs a `StaticDataRegistry` (so validating never self-binds a fresh official registry over a
    bound PAX one, and saves a registry load per process). `declare_reaction` compares points as sets in
    `same_points` and keeps `previous.module` when points are unchanged (mirroring `reason`/`ruling`).
  - `tests/test_reaction_overrides.py` - `_module` asserts a recorded module (dead condition fallback
    removed); added `test_runtime_guard_keeps_the_bound_registry` (bind PAX, run `_validate_overrides`,
    bound registry stays the same object).
- QA:
  - `uv run pytest -q tests/test_reaction_overrides.py tests/test_card_hold.py tests/test_timing_reach.py tests/factions/test_flows_action_cards.py tests/test_reactions_agenda.py` - 154 passed.
  - `uv run ruff check src/core/reaction_cards.py src/core/hooks/reactions_combat.py src/core/hooks/reactions_agenda.py tests/test_reaction_overrides.py` - no issues.
  - `uv run mypy src/core/reaction_cards.py src/core/hooks/reactions_combat.py src/core/hooks/reactions_agenda.py tests/test_reaction_overrides.py` - no issues.
  - `uv run python -c "... bind PAX registry ... reaction_cards._ensure_loaded(); assert bound_registry() is reg ..."` - `runtime guard ok, bound registry kept`.
  - Skipped: full suite (out of scope / no full-suite run per instruction).
- Open questions: none.

#### Anti-vacuity (Attempt 3)

1. Bound-registry preservation: temporarily inserted `StaticDataRegistry()` after the bound lookup in
   `_validate_overrides` (reproducing the old self-binding side effect); ran
   `uv run pytest -q tests/test_reaction_overrides.py -k keeps_the_bound_registry`:
   `FAILED test_runtime_guard_keeps_the_bound_registry`, assertion at
   `tests/test_reaction_overrides.py:90` (`assert rules_hooks.bound_registry() is pax_registry` showed a
   different `StaticDataRegistry` object). Removed the probe line; rerun full QA 154 passed.
2. Runtime guard (bound content set): removed `reason=` from PAX `bribery`, ran a fresh process that
   binds `StaticDataRegistry(content_set=variants.PAX)` then calls `reaction_cards._ensure_loaded()`:
   exit 1, `src/core/reaction_cards.py:279 in _validate_overrides`,
   `ValueError: Reaction timing overrides that differ from the card text need a reason and ruling:`
   `card 'bribery' (variant 'black_spectrum', declared in src.core.hooks.reactions_agenda): override points ...`.
   Restored the line; rerun printed `runtime guard ok, bound registry kept`.
