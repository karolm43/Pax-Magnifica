---
id: T-0103
title: Paired "take X, put it in Y" input kind; Al'raith Ix Ianovar uses it
status: done
owner: builder
scope: mixed
created: 2026-12-05
---

## Goal

When a card moves things from one place to another, the player does it one item at a time, the way they
would at the table: click the ingress token (its system glows), then click the gravity rift it goes to
(only legal rifts glow); the pair appears as a row "306 → 101 ×"; then the next token. The window says
which step is next ("Pick an ingress token to move" / "Place it in a gravity rift"), never asks for two
unrelated lists, and cannot be confirmed with a token that has no destination. First user: the
Vuil'raith Cabal breakthrough **Al'raith Ix Ianovar** ("move up to 2 ingress tokens into systems that
contain gravity rifts").

## Context

- Rulings (rulings report 2026-12-05, all already implemented and tested — behaviour must NOT change):
  `docs/rules_tirules/F_vuilraith.md:91-97` (`/1` no roll, `/2.1` synergy placement, `/2.2` all tokens
  placed before the choice, `/3` Dimensional Tear counts as a rift, `/3.1` + `R_fracture.md:32` never
  into a system that already has an ingress token ⇒ distinct destinations, `/4` never into a Fracture
  system). Card text `assets/data/breakthroughs/te_breakthroughs.json:69-82` ("up to 2").
- Current spec: `src/core/hooks/factions/cabal.py:552-573` (two `multi` fields `tokens` / `rifts`,
  paired by index in `move_ingress` `cabal.py:586-609`, `rifts` min is a constant 1 so "2 tokens +
  1 rift" passes the form and 422s on the server).
- Input kinds: `src/core/offer_inputs.py` (`choice` :168, `multi` :206, generic validation :388-401,
  `unit_moves` with `MOVE_SEP = ">"` :262 — reuse that separator). Frontend union
  `frontend/src/api/useActionCard.ts:50-94`, `FormValue` :227.
- Prior art for the interaction: `frontend/src/domains/offers/TransitDiodesPicker.tsx` (pick up →
  place queue, map pick via `useMapPick`). The new field generalises it; Transit Diodes migrates in
  T-0104, not here.
- Field routing: `frontend/src/domains/offers/DecisionFields.tsx` (T-0102 must be `done` first —
  same file).
- Existing tests: `tests/factions/test_cabal.py:855-959`, flow `tests/factions/test_flows_cabal.py`.
- Known `⚠️ ASSUMPTION`s from the rulings report, keep current behaviour unchanged: simultaneous
  validation of both moves; Nekro-copied Dimensional Tear offered as a target; offer needs ≥1 rift.

## Steps

1. `src/core/offer_inputs.py` — new kind `pairs`: `pairs(key, label, sources, targets, min, max,
   *, source_label, target_label, distinct_sources=True, distinct_targets=True, hint=None, when=None)`.
   `sources`/`targets` are option lists like `multi` (id, label, meta incl. `position` / `planet`).
   Value = list of `"<source id>>"<target id>"` strings (`MOVE_SEP`). Generic validation: count within
   min..max, each side ∈ its options, distinctness per flags. Serialise it in the web contract the same
   way other kinds are.
2. `src/core/hooks/factions/cabal.py` — replace `tokens` + `rifts` with ONE `pairs` field
   (`source_label="Ingress token"`, `target_label="Gravity rift"`, min 0, max `min(2, …)`);
   `move_ingress` reads pairs; keep every server-side check (distinct, live re-validation).
3. `frontend/src/api/useActionCard.ts` — add the `pairs` variant to `ActionCardInput`.
4. `frontend/src/domains/offers/PairsField.tsx` (new) + route it from `DecisionFields.tsx` — plain,
   working UI (designer polishes later): step line naming the next action with `source_label` /
   `target_label`; while picking a source only unused sources glow on the map (system or planet,
   via `useMapPick`), plus chips; after a source, only legal unused targets glow; each finished pair
   is a row `source → target` with a remove button; a source without target can be cancelled (Esc
   or ×); the field reports `complete` only when every started pair has a target. Counter "1 / 2 moved".
5. `frontend/src/domains/offers/__tests__/PairsField.test.tsx` (new) — pick source → only targets glow;
   pick target → row appears, next source step; distinct targets enforced (a used rift is not offered);
   incomplete pair blocks `complete`; remove row works; value encoding `"306>101"`.
6. `tests/test_offer_inputs.py` (or the existing offer_inputs test file) — `pairs` validation cases
   (count, unknown source/target, duplicate target when distinct).
7. `tests/factions/test_cabal.py`, `tests/factions/test_flows_cabal.py` — update to the new field;
   add the missing case: breakthrough gained while The Fracture is ALREADY in play opens the offer
   right away (`src/core/expeditions.py:163-166`, previously untested).
8. `docs/rules/R62.md:253` — fix ruling numbers to `/1, /2.1`, `/2.2`, `/3`; `docs/rules/R50.md:44-45`
   — drop the stale "out of scope" claim (it is implemented in `cabal.py:501-617`).

## Done when

- Playing Al'raith Ix Ianovar: token glow → click → rift glow (only legal rifts, never an Entropic
  Scar, never a Fracture system, never a rift that already has a token) → click → row; repeat; confirm.
- The window can never send tokens without matching rifts.
- Tests from steps 5–7 pass; `tests/test_flow_coverage.py`, `tests/test_ruling_coverage.py` green.

## QA

```bash
uv run pytest -q tests/factions/test_cabal.py tests/factions/test_flows_cabal.py tests/test_offer_inputs.py tests/test_flow_coverage.py tests/test_ruling_coverage.py tests/test_tickets.py
uv run ruff check src/core/offer_inputs.py src/core/hooks/factions/cabal.py tests/factions/test_cabal.py tests/factions/test_flows_cabal.py
uv run mypy src/core/offer_inputs.py src/core/hooks/factions/cabal.py tests/factions/test_cabal.py tests/factions/test_flows_cabal.py
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/offers src/api/useActionCard.ts
npx vitest --run src/domains/offers
```

(If the offer_inputs test file has another name, use it and write the real name in `## Result`.)

## Out of scope

- Transit Diodes, Field Marshal Mercer, Refit Troops (T-0104).
- Any rule change for Al'raith Ix Ianovar; the `⚠️ ASSUMPTION`s listed above.
- Visual polish, map arrows, animation (designer ticket).

## Result

Status: implementation done, QA green.

Changed files:

- `src/core/offer_inputs.py` — new `pairs(key, label, sources, targets, min, max, *, source_label,
  target_label, distinct_sources=True, distinct_targets=True, hint=None, when=None)`; a generic
  `split_pair` (reused by `split_move`); `needs_player` / `single_params` / `minimal_params` /
  `_enough_options` / `validate_params` handle the new kind (count min..max, both sides from their
  options, per-flag distinctness, omitted field = `[]` when min 0, `max` falls back to the number of
  sources). Web dict: `kind: "pairs"`, `sources`, `targets`, `sourceLabel`, `targetLabel`,
  `distinctSources`, `distinctTargets`; inputs are already passed through as raw dicts, so no
  API/router schema change was needed.
- `src/core/hooks/factions/cabal.py` — `tokens` + `rifts` replaced by one `pairs` field
  (`sourceLabel="Ingress token"`, `targetLabel="Gravity rift"`, min 0, max `min(2, sources, targets)`);
  `move_ingress` parses `"<system>><rift>"`, keeps every check (≤2, distinct sides, live
  ingress/rift re-validation) and moving none stays legal.
- `frontend/src/api/useActionCard.ts` — `pairs` variant of `ActionCardInput`, exported `PAIR_SEP`,
  `buildActionCardParams` maps option IDs to values and keeps `ready=false` while any started pair has
  no target (or count outside min..max).
- `frontend/src/domains/offers/PairsField.tsx` (new) — step line from `source_label`/`target_label`,
  map glow via `useMapPick` (only unused sources, then only unused targets), `MapPickStatus` for the
  current step (count + Show) instead of a list, one row per pair with ×, Esc/× cancels a started pair,
  counter `N / max moved`. Map options are picked ONLY on the map (AGENTS.md); a chip remains only for
  an option without a map id.
- `frontend/src/domains/offers/DecisionFields.tsx` — routes `pairs` to `PairsField`; a `pairs` field is
  part of the T-0102 map-field routing (`MapField`, `isMapFieldFull`), so it starts as the active map
  field and the pick only moves on when every pair is done.
- `frontend/src/domains/offers/PairsField.test.tsx` (new) — picks driven through the map-pick store
  (`onPick`), as other offers tests do: source step → only targets glow, target → row + next source
  step + `306>101`; no chips for systems (map-only rule); incomplete pair blocks ready; a used rift is
  not offered; Esc cancels; remove row; counter/max.
- `tests/test_offer_inputs_structure.py` — `pairs` cases: constructor keys, value encoding via
  `MOVE_SEP`, omitted = `[]`, unknown source/target, malformed pair (source without target), count,
  distinct source/target per flags, `needs_player`/`has_legal_answer`.
- `tests/factions/test_cabal.py` — ingress tests use `ingress_inputs()[0]["targets"]` and
  `{"pairs": [f"{src}>{dst}"]}`; form test rewritten for the single `pairs` field; new
  `test_przelom_fracture_juz_w_grze_oferta_od_razu` (breakthrough gained while The Fracture is
  already in play → offer opens right away, `expeditions.gain_breakthrough` branch at 163-166).
- `tests/factions/test_flows_cabal.py` — flow accepts `{"pairs": [f"{source}>{home}"]}`.
- `docs/rules/R62.md:253` — ruling numbers `1, 1.1` → `1, 2, 2.1`, `1.2` → `2.2`, `2` → `3`.
- `docs/rules/R50.md:44-45` — dropped the stale "out of scope" claim for "by an effect" entries.

QA (all run in this session):

```text
uv run pytest -q tests/factions/test_cabal.py tests/factions/test_flows_cabal.py tests/test_offer_inputs_structure.py tests/factions/test_flow_coverage.py tests/test_ruling_coverage.py tests/test_tickets.py
95 passed in 6.42s
uv run pytest -q tests/factions/test_cabal.py tests/factions/test_flows_cabal.py tests/test_offer_inputs_structure.py tests/factions/test_flow_coverage.py tests/test_ruling_coverage.py tests/test_tickets.py tests/test_offers.py
112 passed in 7.47s
uv run ruff check src/core/offer_inputs.py src/core/hooks/factions/cabal.py tests/factions/test_cabal.py tests/factions/test_flows_cabal.py tests/test_offer_inputs_structure.py
No issues found
uv run mypy src/core/offer_inputs.py src/core/hooks/factions/cabal.py tests/factions/test_cabal.py tests/factions/test_flows_cabal.py
No issues found
cd frontend && npx tsc --noEmit -p tsconfig.app.json
No errors found
cd frontend && npx eslint src/domains/offers src/api/useActionCard.ts
No issues found
cd frontend && npx vitest --run src/domains/offers src/api/useActionCard.test.ts
78 passed
```

Path corrections (files named differently in the ticket):

- offer_inputs tests live in `tests/test_offer_inputs_structure.py` (no `tests/test_offer_inputs.py`).
- flow-coverage guard is `tests/factions/test_flow_coverage.py` (no `tests/test_flow_coverage.py`).
- the new frontend test is colocated (`frontend/src/domains/offers/PairsField.test.tsx`), the repo has
  no `__tests__/` directories; `npx vitest --run src/domains/offers` still covers it.

Review pass (second round):

- `PairsField` no longer renders clickable chips for options that have a map id (planet / `position` /
  `system` meta) — planets and systems are selected only by clicking the map (AGENTS.md). It now shows
  `MapPickStatus` for the current step's map targets (count + "Show", "Pick here" when another window
  owns the map) under the step line; chips remain only for options without a map id.
- Test picks now go through the map-pick store (`useAppStore.getState().mapPick?.onPick(...)`), like
  `SlotsMapField.test.tsx`; it also asserts there is no chip for a system option.
- All Polish comments/docstrings added by this ticket were rewritten in English (`PairsField.tsx`,
  `DecisionFields.tsx`, `offer_inputs.py`, `test_offer_inputs_structure.py`); pre-existing Polish text
  was left untouched.

QA for the review pass (frontend, run in this session):

```text
npx tsc --noEmit -p tsconfig.app.json
No errors found
npx eslint src/domains/offers
No issues found
npx vitest --run src/domains/offers
68 passed
```

Backend re-check after the comment-only edits: `uv run pytest -q tests/test_offer_inputs_structure.py
tests/factions/test_cabal.py` 71 passed; `uv run ruff check src/core/offer_inputs.py
tests/test_offer_inputs_structure.py` clean; `uv run mypy src/core/offer_inputs.py` clean.

Review pass (third round):

- `offer_inputs.needs_player` for `pairs` now counts legal answers (`_pair_answers`, capped at 2)
  instead of comparing `max > min`: "move 1" with 2 tokens × 2 rifts (4 answers) asks the player;
  exactly one answer (1 × 1, min = max = 1, or min = max = 0) is still applied by `single_params`
  (`_pairs_up_to`). The engine never picks a target for the player (R56.1).
- Tests in `tests/test_offer_inputs_structure.py`: min = max = 1 with 2 × 2 asks; 1 × 1 min = max = 1
  auto-applies `306>101`; an omitted mandatory field is rejected; `max` above the number of targets
  stays bounded/rejected as duplicate.
- `docs/rules/R62.md:253`: only `/1` for the no-roll permit, `/2.1` synergy colours, `/2.2` all
  ingresses placed, `/3` Dimensional Tear is a rift, `/3.1` not into a system that already has an
  ingress, `/4` never into The Fracture; the 2026-11-30 "no from/to pairing" sentence replaced with
  the shipped one `pairs` field ("ingress token → gravity rift", one pair at a time, user decision
  2026-12-05).
- Stale "ruling 1.2" → "2.2" in `cabal.py` (`_open_ingress_window`, `ingress_offer`),
  `src/core/fracture.py:214`, `tests/factions/test_cabal.py`.
- `docs/AUDIT_OFFER_INPUTS.md:52` describes the shipped `pairs` field.
- `docs/rules/R50.md:6` no longer claims breakthrough abilities are not coded (aligned with 44-46).
- Bot: `legal_tactical.param_variants` enumerates `pairs` answers (`_pair_variants` /
  `_pair_sets_of_size`: every size up to `max`, distinctness respected, bounded per size), so the bot
  really moves ingress tokens instead of always answering "move none". Test
  `test_param_variants_enumerate_pairs_fields` in `tests/engine/test_legal_choices.py` checks the
  minimal answer, single pairs, both 2-pair bijections and that every variant validates.
- Remaining Polish in the `pairs`/`split_pair`/`_pairs_up_to` additions translated to English.
- Hook coverage regenerated: `uv run python -m src.audit.hook_coverage --write` changed only
  `docs/pokrycie_hookow/hooki.md` (plus `POKRYCIE_HOOKOW.md` / `przypadki_szczegolne.md` regenerated
  unchanged). The Cabal row `event:fracture.ingress_placed:after` changed "ruling 1.2" → "ruling 2.2"
  (the hook report embeds the docstring); 10 unrelated rows also refreshed from other sessions'
  source changes already in the tree. Nothing staged.

QA (third round, run in this session):

```text
uv run pytest -q tests/test_offer_inputs_structure.py tests/factions/test_cabal.py tests/factions/test_flows_cabal.py tests/engine/test_legal_choices.py tests/factions/test_flow_coverage.py tests/test_ruling_coverage.py tests/test_tickets.py
151 passed in 133.82s
uv run ruff check <every changed .py>
No issues found
uv run mypy <every changed .py>
No issues found
```

Frontend files were not touched in this round.

Skipped: none.

Open questions: none. Behaviour of Al'raith Ix Ianovar (rulings, order, assumptions) unchanged — only
the input shape did.

