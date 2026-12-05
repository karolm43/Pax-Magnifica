---
id: T-0075
title: One PAX content set replaces the eight variant modules
status: done
owner: builder
scope: backend
created: 2026-12-05
---

## Goal

When a game is created the host picks either the official game or PAX 1.0, nothing else. PAX loads exactly
the cards the user chose card by card, with its own relic deck and a configurable number of Shard of the
Throne copies. An official game is byte-for-byte the same content as today without any variant. Old saves
that used the eight former variant modules are refused with a clear message.

## Context

- Rules: `docs/rules/R67.md` (T-0074; if it is not there yet, use `docs/plans/pax-dodatek-plan.md` chapter 2
  "Potwierdzone" and `docs/plans/pax-karty.md` — the `**Wybór:**` line of every card is the decision).
- Current machinery: `src/core/variants.py` (`replaces` / `adds` / `decks`, `VariantLoadPlan`,
  `validate_selection`, `resolve_new_game`, `game_module_ids`), `assets/config/variants.json` (8 modules),
  `src/core/game_state.py:401-421` (`decks.variants`, `decks.agenda_variant`), `src/core/new_game.py:212-213`,
  `src/core/rules_hooks.py:896-919` (`variant_active`), `src/engine/compute.py:252-308` (per-variant registry
  cache), `docs/WARIANTY.md`.
- Data: `assets/data/**/absol.json`, `assets/data/**/black_spectrum.json`, `assets/data/decks/*.json`.
- Tests today: `tests/test_variants.py`, `tests/test_agenda_deck_variants.py`, `tests/test_config.py`,
  `tests/test_components_real_data.py`, `tests/engine/test_bot_runner.py:469-540`.
- Decisions (user, 2026-12-05): relics Absol > BSP > official + 4 Absol-only relics; Shard of the Throne
  Absol text, default 3 copies, 1-3 chosen at creation; Political Secret = Absol; old variant saves unsupported.
- Not in this ticket: Alliance per faction (T-0076), keeping official effects for errata (T-0077). Until
  T-0077 a replaced card behaves as today (official hook disabled) — that is accepted for now.

## Steps

1. `assets/config/pax.json` (new) — PAX 1.0 manifest: `version: "1.0"`, per category the exact list of
   component ids and their chosen source, the relic deck list, and `shard_copies: {default: 3, min: 1, max: 3}`.
   Build the lists from the `**Wybór:**` lines of `docs/plans/pax-karty.md` (a throwaway script in the
   scratchpad is fine; do not commit a parser of the Polish plan).
2. `src/core/variants.py` — replace the module selection with one content set: `official` or `pax-1.0`.
   Reuse the existing overlay/remap/deck code, but filter BSP/Absol entries by the card list in `pax.json`
   instead of whole categories. Political Secret: Absol wins. Drop `validate_selection` for module pairs.
3. `assets/config/variants.json` — remove the eight player-facing modules (or the whole file if nothing else
   reads it); keep `docs/WARIANTY.md` honest (rewrite it for the content-set model, English).
4. `src/core/game_state.py` — `decks.content_set: Literal["official", "pax-1.0"] = "official"` and
   `decks.pax_shard_copies: int`. Loading a save whose legacy `variants` is non-empty or whose
   `agenda_variant` is not the standard one raises `ValueError` with a message naming the save as created
   with a removed variant.
5. `src/core/new_game.py` + the `/game/new` request model — inputs `pax: bool = False`,
   `pax_shard_copies: int = 3` (outside 1-3 → 422). The `variants` input is removed.
6. `src/engine/compute.py` — cache the registry per content set (and shard copies if it matters).
7. Tests: rewrite `tests/test_variants.py` / `tests/test_agenda_deck_variants.py` for the new model and add
   `tests/test_pax_content_set.py`:
   - official set: no entry with source `absol`/`black_spectrum`, `variant_replaced` empty, every deck equal to
     today's official composition (snapshot taken before your change);
   - PAX set: every id in `pax.json` resolves; relic deck = 27 + (shard copies - 1); Political Secret is the
     Absol text; one card from each category shows its chosen version;
   - `pax_shard_copies` 1 and 3 change the relic deck size; 0 and 4 → 422 through the API;
   - a legacy save with `variants: ["bsp_cards"]` fails to load with the message.

## Done when

- `/game/new` with `pax: true` gives the PAX content; without it the official content, identical to before.
- The tests above pass; the old module-pair conflict test is gone because pairs no longer exist.
- `tests/test_actor_guard.py` and `tests/test_config.py` stay green.

## QA

```bash
uv run pytest -q tests/test_pax_content_set.py tests/test_variants.py tests/test_agenda_deck_variants.py tests/test_config.py tests/test_components_real_data.py tests/test_actor_guard.py
uv run pytest -q tests/engine/test_bot_runner.py
uv run pytest -q -n auto --dist worksteal --ignore=tests/engine
uv run ruff check src tests
uv run mypy src tests
```

## Out of scope

- Frontend (T-0080), arena/bench flags (T-0079), Alliance (T-0076), effect inheritance (T-0077).
- Coding any PAX card effect.
- Editing `docs/plans/*` or `docs/rules/*`.

## Result

**Status: review.** One content set (`official` | `pax-1.0`) replaces the eight modules.

Changed files:
- `assets/config/pax.json` (new): 268 selected entries (12 action cards, 60 agendas, 3 breakthroughs,
  8 explores, 5 plots, 22 leaders, 26 promissory notes, 27 public objectives, 22 relics, 18 secret
  objectives, 46 technologies, 19 units), explicit agenda (60) and relic (27) decks,
  `shard_copies {default: 3, min: 1, max: 3}`, and five `replaces` overrides for data without
  `homebrewReplacesID` (BSP action cards/explores, `absol_quantumcore`). Built once from the
  `Wybór:` lines (throwaway parser, not committed).
- `assets/config/variants.json` deleted; `.gitignore` un-ignores `pax.json` instead.
- `src/core/variants.py`: content-set model (`OFFICIAL`, `PAX`), `PaxManifest`/`parse_pax`,
  per-id `selected`/`replaces` filters on the existing overlay, explicit `deck_cards`,
  `pax_shard_copies` expansion, legacy shims for the arena (`resolve_new_game`, `game_module_ids`).
- `src/core/registry.py`: `StaticDataRegistry(content_set=...)`, legacy `variant_ids` maps to PAX
  when non-empty; hooks bind automatically only for the official set.
- `src/core/game_state.py`: `decks.content_set`, `decks.pax_shard_copies` (1-3); validator refuses
  saves with non-empty legacy `variants` or non-standard `agenda_variant`.
- `src/core/new_game.py`, `src/api/schemas/setup.py`, `src/api/routers/game.py`: `pax: bool`,
  `pax_shard_copies: int`; old `variants`/`agenda_deck` inputs removed (`extra=forbid` -> 422).
- `src/api/context.py`, `src/engine/compute.py`: registry cached per content set.
- `src/api/web_objectives.py`, `src/core/objectives.py`, `src/config.py`: content-set deck plumbing.
- `docs/WARIANTY.md`: rewritten for the content-set model (English).
- `scripts/gen_active_decks.py` + generated `frontend/src/entities/data/activeDecks.ts`: the module
  list is now empty (the switch itself is T-0080); needed for `test_active_decks_sync.py`.
- Tests: rewrote `tests/test_variants.py`, `tests/test_agenda_deck_variants.py`; new
  `tests/test_pax_content_set.py` + `tests/pax_official_decks.json` snapshot; updated
  `tests/engine/test_bot_runner.py` to `pax: true`.

QA (all run in this session):
- `uv run pytest -q tests/test_pax_content_set.py tests/test_variants.py tests/test_agenda_deck_variants.py tests/test_config.py tests/test_components_real_data.py tests/test_actor_guard.py` — **368 passed**.
- `uv run pytest -q tests/engine/test_bot_runner.py` — **16 passed**.
- `uv run pytest -q -n auto --dist worksteal --ignore=tests/engine` — **6395 passed, 112 skipped**.
- `uv run ruff check src tests` — clean.
- `uv run mypy src tests` — clean.

Skipped: full `tests/engine/` (only `test_bot_runner.py` is in the ticket; rest untouched),
frontend `tsc`/`eslint`/`vitest` (only the generated module array changed; the UI switch is T-0080),
arena/bench runs (T-0079).

Open questions / known gaps (already ticketed):
- The 10 Black Spectrum Alliance notes still share one official id (`<color>_an`), so one version
  wins for every colour until T-0076.
- A replaced card has its official hook disabled and is manual tracking until T-0077.
- `absol_quantumcore` has no `homebrewReplacesID` in `assets/data`; it is mapped explicitly in
  `pax.json.replaces` instead of editing assets.

### Review fixes (second pass)

- `scripts/gen_lore_template.py`: ported off `variant_ids`/`variant_modules`/`variant_deck_ids`
  to the PAX manifest (10 Absol-only agenda fields, no aliases); added `--check` for a dry run.
- `assets/config/pax.json`: 50 namesake Absol agendas are now errata on the official ids
  (`replaces.agendas`, incl. renamed `Classified Document Leak` and `Research Grant Allocation`);
  only the 7 no-namesake agendas (10 cards, Emergency Session x4) stay new ids. `decks.agenda`
  is the official 50-card deck + those 10 = 60. T-0077 can inherit official effects.
- `src/core/variants.py`: `content_set_id(version)` derives `pax-<version>` and
  `validate_content_set` names the expected id; `validate_shard_copies` reads the manifest range;
  `repeat_relic`/`badges` come from `pax.json`; badges are returned only for a PAX registry.
- `src/core/game_state.py`: `pax_shard_copies` is `int | None` (None in an official game, so no
  PAX-only value in the state); PAX states validate the id and the copy range.
- `src/core/new_game.py`: validates `content_set` and the copy range (`ValueError`), sets None
  for official, and no longer has a `type: ignore`.
- `src/api/routers/game.py`: binds the chosen registry's hooks before `create_game`.
- `src/api/schemas/setup.py`: `pax_shard_copies: int | None = None` (manifest supplies the
  default and the range).
- Leftovers: `tests/test_game_events.py` moved to `content_set=PAX` and the errata model; stale
  `variants.json` comments updated in `sources.py`, `fracture.py`, `objectives.py`,
  `test_components_real_data.py`, `test_official_cards_engine.py`; `game_module_ids` removed
  (no caller left), `resolve_new_game` kept because `src/arena/` still uses it.

QA after the review fixes:
- targeted set (incl. `test_game_events.py`): **408 passed**.
- `uv run python scripts/gen_lore_template.py --help` — OK; `--check` — `OK (aliases: 0, new Absol: 10)`.
- `uv run pytest -q tests/engine/test_bot_runner.py` — **16 passed**.
- `uv run pytest -q -n auto --dist worksteal --ignore=tests/engine` — **6400 passed, 112 skipped**.
- `uv run ruff check src tests` — clean; `uv run mypy src tests` — clean.

Known limit (later ticket): all Shard copies share one relic id; value-based relic code
(`relics.py:52`, `deck_piles.py:72`, `exhaust.py:213`) must learn to distinguish copies.

Orchestrator verification 2026-12-05: full non-engine pytest 6400 passed / 112 skipped; arena+greedy+legal_cache+bot_runner 75 passed; mypy src tests clean; ruff src tests clean; frontend tsc clean, vitest 1653 passed. Reviewer findings on T-0075 fixed in the second pass.
