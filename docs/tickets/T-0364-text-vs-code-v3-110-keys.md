---
id: T-0364
title: Text-vs-code v3: the 110 v1-unclear keys get a canonical mapping and a verdict
status: done
owner: orchestrator
scope: docs
created: 2026-12-12
---

## Goal

The 110 keys that were "unclear" in the first text-vs-code review and never re-reviewed get a verdict:
mapped to their real component (or marked "ruling-only / disabled variant / no component"), and each mapped
one read against its asset text and code, so nothing is left unchecked.

## Context

- List: `docs/audit/text_vs_code_v2/SUMMARY.md:69-214` (T-0352) and
  `docs/audit/full_app_review_2026-12-11/wave2_text_vs_code.md:192-233`; slices S-07..S-12 of the T-0342 report.
- Precedent run: T-0328 (`docs/audit/text_vs_code_v2/**`, Muse Ember workers, suspects not findings).
- Workers: Muse Ember `explore` (`opencode-go/muse-ember-1.1-free#high`), read-only, batches of <= 25 keys
  in the order S-12 (classification of Omega variants, `action_cards:general`, `leaders:solhero`) first,
  then S-07..S-11. Opus (`claude-agent/opus#high`) spot-checks 10 random verdicts plus every "mismatch".
- Omega keys of disabled sources are classified only ("disabled content"), never reviewed against code.

## Steps

1. Six waves as above, written as sections of `+docs/audit/text_vs_code_v3/WAVES.md` (key, canonical
   component or class, verdict match / mismatch / n.a., evidence file:line).
2. `+docs/audit/text_vs_code_v3/SUMMARY.md` - counts per verdict, every mismatch listed for the director,
   Opus spot-check hit rate.

## Done when

- All 110 keys have a row; mismatches listed; no code changed.

## QA

```bash
uv run pytest -q tests/test_tickets.py
git status --short
```

## Out of scope

- Fixes (the director tickets the mismatches).

## Result

Six waves (S-07..S-12) cover all 110 keys: 91 match / 0 mismatch / 19 n.a. Orchestrator spot-check: 9/10 confirmed; the `objectives:mine_rare_minerals` mapping is doubtful and flagged for the director to re-check.
