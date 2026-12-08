---
id: T-0246
title: PAX relic deck gets its 30th card - The Forgotten (Sigma)
status: done
owner: builder
scope: backend
created: 2026-12-08
---

## Goal

The PAX relic deck holds 30 cards (with the default 3 Shard copies): The Forgotten joins it. Its owner may, as an
ACTION, exhaust it to produce up to 2 units in a system that contains 1 of their space docks, with the combined cost
reduced by 4, and then must give the card (still exhausted) to the other player with the fewest victory points
(ties broken by initiative order).

## Context

- User decision 2026-12-08 (final): The Forgotten (`assets/data/relics/sigma.json:26-33`, `sigma_forgotten`,
  source `sigma`) is the 30th PAX relic. Card text: "ACTION: Exhaust this card to produce up to 2 units in any system
  that contains 1 of your space docks. Reduce the combined cost of the produced units by 4. Then, give this card to
  the player other than you with the fewest victory points (ties are broken by initiative order)." (The asset text was
  updated to this decision; the earlier "that that" typo is gone.)
- Rulings (`docs/rules_tirules/R_producing_units.md`): an effect outside a tactical action states how many units and
  where (:18); a system ⇒ space area or a planet the player controls in it (:19-21); each of a fighter/infantry pair
  counts toward the limit, producing one still pays the full cost (:14-16); reinforcements limit and the removal rule
  (:22-23); no ships in a system with other players' ships (:25-26); cost must be paid unless the effect says
  otherwise (:30). Fleet pool / capacity rules apply after placement as usual (`docs/rules_tirules/R_production.md`).
  The card is exhausted when given, so the new owner can use it after it readies (status phase "ready cards" step,
  like other relics: check `src/core/exhaust.py` `ready_all_relics`).
- Wiring a non-PAX-source card into PAX: `assets/config/pax.json` lists every PAX entry id → source (`cards.relics`,
  ~:195-218) and the relic deck (~:466-494); the manifest is the only place that decides (`src/core/variants.py`). The
  deck count is pinned by `tests/test_variants.py:216, 230-232` (29 → 30, 27 → 28 unique) and `docs/WARIANTY.md:28-31`;
  `tests/pax_official_decks.json` may list deck ids.
- Production: reuse the existing production machinery (`src/core/production.py`, a production grant like
  `state.production_grant` used by other "produce N units" effects) - no new payment path; the -4 is a cost reduction
  through the existing discount mechanism. Giving the card: the central relic transfer in `src/core/relics.py`; the
  receiver is computed by the engine (fewest VP, ties by initiative order), so there is no decision window.
- Docs: new section `## The Forgotten` in `docs/rules_pax/C_relics.md` (`[U]` points: deck membership, "up to 2
  units" counting each of a pair, where, the -4 reduction, the receiver rule, gives exhausted card);
  `docs/rules/R67.md` relic table row; regenerate the
  PAX lore audit if a guard asks (`docs/PAX_LORE_AUDIT.md` via `scripts/gen_lore_template.py`) and
  `uv run python -m src.audit.pax_coverage --write`.

## Steps

1. `pax.json` entry + deck; hook for the ACTION (variant gated to the content set that lists it).
2. Production grant: up to 2 units, cost -4, any system with the owner's space dock; after the window ends
   (produced or skipped) the engine gives the card to the other player with the fewest victory points (ties by
   initiative order, never the owner).
3. Activity line (produce + give); playability (needs a space dock on the board; not exhausted).
4. Tests: deck size 30; produce 2 units paying cost-4; fighter pair counts as 2; no ships where enemy ships are;
   receiver by fewest VP, tie by initiative, owner skipped; the card stays with the owner until the window closes and
   is then given exhausted and readied at status phase; numbers parsed from the card text; API flow (produce and
   skip); bot answers (`tests/engine/test_legal_windows.py`).

## Done when

- A PAX game's relic deck has 30 cards and The Forgotten works end to end through the API.

## QA

```bash
uv run pytest -q tests/test_variants.py tests/test_relics.py tests/test_production.py tests/test_activity.py tests/test_pax_ruling_coverage.py tests/test_pax_literal_guard.py tests/factions/test_flow_coverage.py tests/test_tickets.py
uv run pytest -q tests/engine/test_legal_windows.py
uv run python -m src.audit
uv run ruff check src/core
uv run mypy src/core
```

## Out of scope

- Other Sigma cards, official games, `frontend/**` beyond generic windows (relic chip and detail card already render
  any relic).

## Result

Status: review (2026-12-08). User decision 2026-12-08 changed the card twice; the final text is wired everywhere:
cost reduction **4** (read from the card), receiver **the other player with the fewest victory points (ties by
initiative order)**, transferred **after the production window ends** (produced or skipped).

### Changed files

- `assets/config/pax.json` - `cards.relics.sigma_forgotten` -> `sigma`, `decks.relic` entry (28 ids, 30 cards with 3
  Shards), doc line names the Sigma source.
- `assets/data/relics/sigma.json` - final text and flavour text (typos fixed; the `that that` typo is gone).
- `src/core/hooks/relics_sigma.py` (new) - blocker, system input, the ACTION effect (exhaust + 2-unit free grant with
  the card's own `cost_delta`) and a `POINT_PRODUCTION_FINISHED` hook that gives the card away after the window.
- `src/core/hooks/__init__.py` - imports the new module.
- `src/core/card_amounts.py` - relic branch + patterns; "up to 2 units" and "by 4" are parsed from the relic text.
- `src/core/unit_catalog.py` - `dock_systems()`: the ONE dock-system scan (planet or space area, `countsAs` aware).
- `src/core/production.py` - `cost_reduction`/`cost_reduction_sources` include the grant's flat discount;
  `POINT_PRODUCTION_FINISHED` now fires for every sourced card grant (standalone or free), on produce and on skip.
- `src/api/routers/production.py` - the view always serves `costReduction`/`costReductionSources`, grant included.
- `src/core/rules_hooks.py` - `_version_in_play`: a content-set-only component resolves its variant
  effect/inputs/ability and `variant_delta_registered` through `variants.variant_source_of` (the old
  `replaced_by` path returned `None` and made such a card inert). Only `sigma_forgotten` is such a component today.
- Tests: `tests/test_relics.py` (deck/30, text-driven -4 arithmetic with a patched card text, fighter pair, where,
  enemy ships, give after produce, give after skip + status ready, receiver rules, form, official inert), 
  `tests/test_production.py` (view shows the grant discount), `tests/test_activity.py` (give facts),
  `tests/test_variants.py` + `tests/test_pax_content_set.py` (deck 28/29/30), `tests/test_pax_coverage.py`
  (28 relics / 242 rows), `tests/factions/test_flows_absol.py` (real API: playable -> play -> produce and skip ->
  give + facts), `tests/engine/test_legal_windows.py` (bot plays the relic and answers its production window).
- Docs: `docs/rules_pax/C_relics.md` (six `[U]` points, "Then, give" timing, excess resources lost),
  `docs/rules/R67.md` (S = Sigma legend, 28 relics, deck 30, Sigma row), `docs/WARIANTY.md`, generated
  `docs/PAX_COVERAGE.md`, `docs/PAX_LORE_AUDIT.md` and `frontend/src/entities/lore/paxLore.ts` (The Forgotten lore).
- Frontend card mirror: `frontend/src/entities/data/relics.ts` synced with
  `uv run python scripts/sync_card_texts.py` (`sigma_forgotten.text` now the final text), plus the flavour text
  mirror fixed to the asset's corrected one.

### QA (run in this session)

- `uv run pytest -q tests/test_variants.py tests/test_relics.py tests/test_production.py tests/test_activity.py
  tests/test_pax_ruling_coverage.py tests/test_pax_literal_guard.py tests/factions/test_flow_coverage.py
  tests/test_tickets.py` -> **267 passed**.
- `uv run pytest -q tests/engine/test_legal_windows.py` -> **42 passed**.
- `uv run python scripts/sync_card_texts.py --check` -> `OK`; `uv run pytest -q tests/test_card_text_sync.py` ->
  **5 passed**.
- `uv run python -m src.audit` -> `Wynik: OK` (exit 0; the frontend embedded-data diff lines are pre-existing
  warnings).
- `uv run ruff check src/core src/api/routers/production.py` -> all checks passed;
  `uv run mypy src/core` -> no issues (280 files), and `mypy` on every changed test file.
- Also green: `tests/test_pax_content_set.py`, `tests/test_pax_coverage.py`, `tests/test_gen_lore_template.py`,
  plus `mypy`/`ruff` on every changed test file.

### Anti-vacuity

- `rules_hooks.variant_delta_registered` reverted to `replaced_by`: `assert ... is True` failed; restored -> green.
- `_version_in_play` reverted to `replaced_by` only (first review round): 9 of 10 unit tests failed, first at
  `assert implemented`; restored -> green.
- The effect forced back to literal `units=2, cost_delta=-4.0`: the patched-card-text test failed at
  `assert (grant.units, grant.cost_delta) == (1, -3.0)` (got `(2, -4.0)`); restored -> green.
- `scripts/sync_card_texts.py --check` before the mirror sync reported `relics.ts: sigma_forgotten.text`
  (exit 1, `tests/test_card_text_sync.py` fails on it); after the sync it prints `OK` and the guard passes.
- The give temporarily moved back into the ACTION effect: `test_forgotten_gives_the_card_when_production_is_skipped`
  failed at `owner.relics == [FORGOTTEN]` and both API flows failed at the "card still with the owner" assertion;
  restored -> green.
- `production.produce` condition reverted to `standalone`: the produce-path flow and discount tests failed at
  `"sigma_forgotten" not in ...relics`; restored -> green. `skip_grant` condition disabled the same way: skip tests
  failed; restored -> green.
- `cost_reduction` reverted to hooks only: the view test failed (`-0.0 != 4.0`); restored -> green.
- `_receiver` returning the first other player: the fewest-VP test failed; restored -> green.
- `sigma_forgotten` removed from `decks.relic`: deck test failed; restored -> green.
- The re-exhaust line commented out: the receiver's exhausted list was empty in the unit and engine tests; restored.

### Skipped / notes

- No frontend component QA: only data mirrors changed (`paxLore.ts`, `relics.ts`); the sync guard and the TS data
  generators are the relevant checks.
- The production view now shows the grant discount (backend payload). The frontend's own "not enough resources"
  gate still compares the printed cost, an existing limitation shared with PAX Freelancers; frontend changes are out
  of scope for this ticket.
- The give uses the standard `POINT_PRODUCTION_FINISHED` continuation. A player who never closes the window keeps
  the card; the window is mandatory only in the sense that it stays open until produce or finish.

### Open questions

- None. The text, the 4-resource reduction, the receiver rule and the give timing come from user decision 2026-12-08.

