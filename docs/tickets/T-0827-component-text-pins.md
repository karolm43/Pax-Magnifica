---
id: T-0827
title: Every component's card text is pinned to the version it was last verified against
status: open
owner: builder
scope: backend
created: 2026-12-20
---

## Goal

The project knows, for every card, ability and leader, which wording of its text the implementation was checked
against. When the text in the card data changes, that component is flagged as "text changed since verification"
until someone re-checks it, so the game cannot keep playing an old version of a card without anyone noticing.

## Context

- Spec: `docs/plans/architecture-deepening.md` § "Phase 09" (pins file is the dated artefact; seed rule).
- Component text access: `ComponentBase.texts`, `window`, `raw` (`src/core/components.py:86-94`), catalog
  `get`/`all` (`:448-454`). Existing text accessor to mirror: `src/audit/compliance_sweep.py:590-596`
  `_catalog_text` (joins `texts`, adds agenda `raw["target"]`). Hash = sha256 over a normalised JSON of
  `{texts, window}` (sorted keys, stripped whitespace); numbers live inside the text (`src/core/card_amounts.py:169-189`).
- Component key format = the compliance sweep key (`"<category>:<id>"`, e.g. `action_cards:sabo1`); content sets
  official and PAX each get their own section in the pins file.
- Seed rule: all components at their current hash with `"verified": "baseline-2026-12-20"`, except components whose
  asset `texts`/`window` changed between the last review wave `80eb709f` (2026-12-12) and `HEAD`
  (`git diff --name-only 80eb709f..HEAD -- assets/`; compare old vs new JSON per id) -> `"verified": null`
  (unverified). The seeding is a one-off function in the module (`--seed`), not a separate script.
- Single-component review packet: reuse `src/audit/text_vs_code.py` rendering (`_render_entry`, text block
  `:709-716`) for one key.
- JSON registry patterns: `tests/pax_rulings_status.json` (`"_doc"` header key).

## Steps

1. `+src/audit/text_pins.py` - pure functions: `component_hash(component) -> str`; `load_pins(path)`;
   `check(registry, pins) -> list[PinIssue]` with kinds `unverified` (no pin or `verified` null),
   `text_changed` (hash differs), `stale_pin` (pinned key no longer in catalog). CLI:
   `--seed` (rule above, writes the file), `--pin <key> --by <T-xxxx|user>` (store current hash + date + by),
   `--packet <key>` (print the single-component review packet), `--check` (exit 1 on issues, list them).
2. `+docs/audit/text_pins.json` - written by `--seed`; header `"_doc"` explains fields and the re-pin procedure.
3. `+tests/test_text_pins.py` - hash is stable across key order/whitespace; a changed text yields `text_changed`;
   a removed component yields `stale_pin`; `--pin` clears the issue; the committed pins file loads and covers every
   official and PAX catalog component (no key missing).
4. `## Result` lists every component seeded as unverified (these become the first re-verification batch).

## Done when

- `docs/audit/text_pins.json` exists and covers every component of both content sets.
- Editing one card's text in a test copy of the catalog flips exactly that key to `text_changed`.
- Unverified seed list is reported.

## QA

```bash
uv run pytest -q tests/test_text_pins.py tests/test_text_vs_code.py
uv run python -m src.audit.text_pins --check
uv run ruff check src/audit/text_pins.py tests/test_text_pins.py
uv run mypy src/audit/text_pins.py tests/test_text_pins.py
```

Note: `--check` may exit 1 because of seeded `unverified` keys; that is expected and reported, not a QA failure.

## Out of scope

- `src/audit/compliance_sweep.py` and `src/audit/gate.py` (T-0828).
- Re-verifying the unverified components (director tickets after this one).
- Pinning code (only asset text/window are pinned).
