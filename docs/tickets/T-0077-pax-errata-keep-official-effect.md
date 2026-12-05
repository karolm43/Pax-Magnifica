---
id: T-0077
title: A PAX errata can keep the official effect and add only the difference
status: done
owner: builder
scope: backend
created: 2026-12-05
---

## Goal

Most PAX cards keep the official text and add a condition or an effect. A PAX version must be able to reuse the
official effect code and register only its extra behaviour, instead of losing the official effect entirely as it
does today. An official game must not see any PAX behaviour.

## Context

- Rules: `docs/rules/R67.md` §67.8; plan `docs/plans/pax-dodatek-plan.md` chapter 9 point 4 and the coding
  principle in chapter 1 ("take the official effect, extract the shared part, change only the difference").
- Gate today: `src/core/rules_hooks.py:896-919` (`variant_active` vs `registry.variant_replaced`),
  `effect_for` / `inputs_for` behave the same (`docs/WARIANTY.md`). Registry recipe:
  `docs/ARCHITEKTURA_KODU.md` §3a.
- Depends on T-0075 (content set, `assets/config/pax.json`). Read its `## Result` first.

## Steps

1. `assets/config/pax.json` — a per-card field (e.g. `inherit_official: true`) meaning "official hooks/effects
   stay active for this card in PAX". Default false (today's behaviour).
2. `src/core/rules_hooks.py` and the effect/inputs registries — when the flag is set, the official hooks stay
   active and hooks registered for the PAX version (`variant="pax"` or the existing variant marker) run in
   addition. Order: official first, PAX delta second, unless a hook declares otherwise.
3. Document the pattern in `docs/WARIANTY.md` (English): how to code a PAX card as official + delta, with one
   short example.
4. `tests/test_pax_errata_inherit.py` with a test-only fake component (no real card logic):
   - PAX + `inherit_official` → official hook and delta hook both fire;
   - PAX without the flag → only the PAX hook fires (today's behaviour);
   - official game → only the official hook fires, the delta never runs.

## Done when

- The three cases pass and the existing variant routing tests stay green.
- `reviewer` sees no change to official game behaviour (the orchestrator runs it).

## QA

```bash
uv run pytest -q tests/test_pax_errata_inherit.py tests/test_pax_content_set.py tests/test_variants.py
uv run pytest -q -n auto --dist worksteal --ignore=tests/engine
uv run ruff check src tests
uv run mypy src tests
```

## Out of scope

- Coding any real PAX card (comes in P1's numbers-only ticket and later stages).
- Frontend, `docs/rules/*`, `docs/plans/*`.

## Result

**Status: review.** A PAX entry listed in the new `pax.json.inherit_official` map keeps the
official hooks/effects/inputs/ability and runs its `variant="<source>"` registration as a delta
after them. Without the flag behaviour is exactly as before (official off, variant only, none =
manual); an official game never sees the delta because no component is replaced.

Changed files:
- `assets/config/pax.json`: `inherit_official` (category -> card id list, empty today) +
  `_doc` line. Parsing refuses ids outside the same category's `cards`.
- `src/core/variants.py`: `PaxManifest.inherit_official` + `_pax_inherit` validation;
  `VariantLoadPlan.inherit_official` as `"<category>:<official id>"` component keys (the errata
  overwrites the official component in place, so the asset id is mapped through `id_map`);
  `pax_plan` builds it (id-map refactor reused).
- `src/core/rules_hooks.py`: `inherits_official(component_key)` reads the bound registry's plan;
  `variant_active` keeps the official hook for those cards; `hooks_at` orders official before the
  delta within a hook kind (a different `HookKind` still decides its own precedence); `effect_for`
  composes official effect then delta, `inputs_for` concatenates forms (a delta field with the
  same `key` replaces the official one), `ability_for` does both. Combined callables are cached
  per pair.
- `docs/WARIANTY.md`: `inherit_official` in the manifest contract, a "how to code official +
  delta" section with an example, updated limitations and the change recipe (English).
- `tests/test_pax_errata_inherit.py` (new): a test-only technology with two fake hooks/effects -
  PAX + flag runs official then delta; PAX without the flag runs the delta only; the official
  game runs the official only; inputs merge; manifest parsing/mapping/defaults/validation.

QA (run in this session):
- `uv run pytest -q tests/test_pax_errata_inherit.py tests/test_pax_content_set.py
  tests/test_variants.py tests/test_pax_alliance.py` - **54 passed**.
- `uv run pytest -q -n auto --dist worksteal tests/factions tests/rulings_general` - two runs:
  **3214 passed / 8 failed** and **3216 passed / 6 failed**, all `sqlite3.ProgrammingError:
  Cannot operate on a closed database` in unrelated faction files (different set each run).
  The same files pass single-threaded (`test_rulings_hacan.py test_hacan.py test_rulings_yin.py
  test_saar.py` - **130 passed**) and two of the failures pass alone - the flake belongs to
  `conftest.py`/`flow_harness.py` (T-0090), not this change.
- `uv run pytest -q tests/test_action_cards.py tests/test_action_cards_smoke.py
  tests/test_rules_hooks.py tests/test_rules_hooks_points.py tests/test_cooperative.py` -
  **123 passed, 112 skipped** (extra, the changed routing).
- `uv run ruff check src tests` - **1 error, `tests/test_api.py:3` import-sorting**, from
  T-0090's uncommitted edit to that file (not touched here). `ruff` on the three files this
  ticket changed: clean.
- `uv run mypy src tests` - **clean (735 files)**.

Skipped: full suite (`--ignore=tests/engine`) - **pending T-0090** (the instructed exclusion);
`tests/engine` (untouched); frontend QA (no frontend change); reviewer (orchestrator runs it).

Open questions:
- The ordering "unless a hook declares otherwise" is expressed through the existing `HookKind`
  ordering (REPLACE/FORBID/PERMIT before MODIFY/TRIGGER); there is no per-hook priority field and
  none was added.
- No real card is marked `inherit_official` yet - the flag is empty until a PAX card is coded
  that way (out of scope here).

### Review fixes (second pass)

1. **`ability_for` dropped a delta-only form (MEDIUM).** With the flag set and no
   `register_ability(..., variant=...)` but a `register_ability_inputs(..., variant=...)`, the
   official ability now keeps the merged form (official fields, then delta fields; a delta field
   with the same `key` replaces the official one) instead of discarding the delta. Also fixed the
   mirror case where the delta has neither an ability nor inputs. Tests:
   `test_inheriting_ability_runs_official_then_delta_and_merges_forms`,
   `test_ability_delta_inputs_without_a_delta_ability_still_reach_the_form`,
   `test_official_game_ability_ignores_variant_forms`.
2. **Uncoded inherited card (MEDIUM).** New `rules_hooks.variant_delta_registered(component_key)`
   checks for a variant hook/effect/effect-inputs/ability/ability-inputs on the component.
   `test_every_inherited_card_registers_a_delta` walks `inherit_official` (empty today) and fails
   the moment a card is flagged without a delta; `test_the_inherit_guard_ignores_a_card_without_a_delta`
   covers the negative case. `docs/WARIANTY.md` recipe now says: code the delta first, add the id
   to `inherit_official` last, in the same change (R67.8 forbids playing the official card).
3. **Only the winning source keeps the official effect (MEDIUM).** `pax_plan` now computes, per
   replaced target, which source wins the overlay (`source_order` rank - the same rule as
   `VariantLoadPlan._rank`) and keeps the flag only for that version; a losing errata's flag no
   longer leaks onto the component that stays in the game. Test:
   `test_only_the_source_that_wins_the_overlay_keeps_the_official_effect` (Absol wins over Black
   Spectrum; flagging only the loser yields no inheritance).
4. **Docs.** Added that a delta with `kind=REPLACE` never runs when the official REPLACE succeeds
   first (`triggers.fire` returns immediately), and that "official before delta" is the order
   inside one player's `hooks_at`, not across players (resolution order governs there).
5. **Notes only, no code change.** `_COMBINED_EFFECTS` / `_COMBINED_INPUTS` are never cleared -
   `temporary_hooks` restores `_REGISTRY`, `_EFFECTS` and `_INPUTS` but not them; entries are
   keyed by function objects, so a test keeps a fake alive. `_combined_inputs` assumes every
   merged field has a `key`; fields without one pass through unchanged. `inherits_official` reads
   the single `_BOUND_REGISTRY`, so test isolation relies on rebinding it (pre-existing for all
   variant routing).

QA (second pass, all run in this session):
- `uv run pytest -q tests/test_pax_errata_inherit.py tests/test_pax_content_set.py
  tests/test_variants.py tests/test_pax_alliance.py` - **60 passed**.
- `uv run pytest -q -n auto --dist worksteal --ignore=tests/engine` - **6434 passed,
  112 skipped** in 72.55 s (T-0090 fixed the hang; this includes `tests/factions` and
  `tests/rulings_general`, whose earlier sqlite flake does not reappear).
- `uv run ruff check src tests` - clean.
- `uv run mypy src tests` - clean (735 files).
