---
id: T-0331
title: Route almost all delegated work to Muse Ember #high or SubQ Savant by default
status: done
owner: scribe
scope: docs
created: 2026-12-11
---

## Goal

Almost everything the orchestrator or director delegates runs on Muse Ember (`#high`) or SubQ
Savant by default, recorded in the general rules (`AGENTS.md`) and in the agent definitions, so no
session has to ask which worker model to dispatch. The three primary agents stay on Claude.

## Context

- User decision 2026-12-11: "puszczaj wszystko prawie na muse ember albo subq"; variant confirmed:
  "oczywiście high".
- `AGENTS.md:137-140` — the harness paragraph still names DeepSeek V4.1 Flash workers. `AGENTS.md:149`
  also mentions DeepSeek compaction summaries.
- `.opencode/agents/builder.md:4`, `explore.md:4`, `rulings.md:4`, `scribe.md:4`, `briefer.md:4` —
  `model: opencode-go/deepseek-v4.1-flash#high` (`explore.md` is `#low` today; the user said high for
  all). `reviewer.md:4` already is `opencode/subq-savant-1.4-free#high` and stays. `director.md:4`,
  `orchestrator.md:4`, `designer.md:4` stay on Claude (precedent: T-0286 agent-file changes are
  applied by the user).
- `docs/tickets/README.md:3-6` — harness description naming DeepSeek workers; keep it in sync. Note a
  parallel session may hold uncommitted hunks there: stage only this ticket's lines.
- The director's edit permission covers `docs/tickets/**` only, which is why this ticket carries the
  `AGENTS.md` and `.opencode/agents/` edits for the scribe/user instead of the director applying them.

## Steps

1. `AGENTS.md` (Agent harness) — replace the DeepSeek worker sentence (lines 137-140) with: the
   orchestrator drives QUEUE.md through Muse Ember workers (`opencode-go/muse-ember-1.1-free#high`;
   `builder`, `explore`, `rulings`, `scribe`, `briefer`) — almost everything delegated runs on Muse
   Ember or SubQ Savant (user decision 2026-12-11); SubQ Savant (`opencode/subq-savant-1.4-free#high`)
   is the alternate when Ember is at its limit and the `reviewer`; DeepSeek is out of the default
   path; `designer` stays Opus Medium. Also reword the line-149 compaction sentence so it no longer
   names DeepSeek (summaries run on a non-Claude worker).
2. `.opencode/agents/builder.md`, `explore.md`, `rulings.md`, `scribe.md`, `briefer.md` line 4 —
   `model: opencode-go/muse-ember-1.1-free#high` (user applies `.opencode/agents/` edits, per the
   T-0286 precedent). `reviewer.md`, `director.md`, `orchestrator.md`, `designer.md` unchanged.
3. `docs/tickets/README.md` lines 3-6 — name Muse Ember workers instead of DeepSeek, matching step 1.

## Done when

- `AGENTS.md` states the Muse Ember / SubQ default routing (with the 2026-12-11 user decision) and
  no longer presents DeepSeek as a worker model.
- All five worker agents (`builder`, `explore`, `rulings`, `scribe`, `briefer`) declare
  `opencode-go/muse-ember-1.1-free#high`; `reviewer` stays SubQ Savant `#high`; the three Claude
  primaries are unchanged.
- Guard: `tests/test_tickets.py` stays green; a text search finds no `deepseek` left in
  `AGENTS.md`, `.opencode/agents/` or `docs/tickets/README.md`.

## QA

```bash
rg -n deepseek AGENTS.md .opencode/agents docs/tickets/README.md
uv run pytest -q tests/test_tickets.py
git diff --check -- AGENTS.md .opencode/agents docs/tickets/README.md
```

## Out of scope

- Any application code (`src/`, `frontend/`, `tests/` behaviour) — model routing only.
- Rewriting historical mentions of DeepSeek in `docs/handoff/ACTIVE.md`, `docs/PROGRESS.md`, QUEUE
  history notes or done tickets.
- Changing the `director`, `orchestrator` or `designer` models, or the `reviewer` (already SubQ).
- Committing hunks belonging to a parallel session in the same files.

## Result

- `AGENTS.md` (Agent harness, former lines 137-140): replaced the DeepSeek worker sentence — the
  orchestrator now drives `docs/tickets/QUEUE.md` through Muse Ember workers
  (`opencode-go/muse-ember-1.1-free#high`; `builder`, `explore`, `rulings`, `scribe`, `briefer`),
  almost everything delegated runs on Muse Ember or SubQ Savant (user decision 2026-12-11), SubQ
  Savant (`opencode/subq-savant-1.4-free#high`) is the alternate when Ember is at its limit and the
  `reviewer`, DeepSeek is out of the default path, and `designer` stays Opus Medium
  (`frontend/src/**` only). Line 149 compaction sentence reworded: summaries run on a non-Claude
  worker, so the transcript is not re-billed to Claude.
- `docs/tickets/README.md` lines 3-6: `builder` now named as Muse Ember `#high` and `reviewer` as
  SubQ Savant `#high`, instead of DeepSeek V4.1 Flash.
- Not edited by the scribe (user applies `.opencode/agents/` edits, T-0286 precedent) — line 4 of
  each of these five files, `model: opencode-go/deepseek-v4.1-flash#high` →
  `model: opencode-go/muse-ember-1.1-free#high`:
  - `.opencode/agents/builder.md:4` (`#high` → `#high`)
  - `.opencode/agents/explore.md:4` (`#low` today → `#high`)
  - `.opencode/agents/rulings.md:4` (`#high` → `#high`)
  - `.opencode/agents/scribe.md:4` (`#high` → `#high`)
  - `.opencode/agents/briefer.md:4` (`#high` → `#high`)
  `reviewer.md`, `director.md`, `orchestrator.md`, `designer.md` unchanged.
- QA:
  - `rg -n deepseek AGENTS.md .opencode/agents docs/tickets/README.md` — hits only in the five
    pending agent files above, each at line 4 (`builder`, `explore` `#low`, `rulings`, `scribe`,
    `briefer`); no hits in `AGENTS.md` or `docs/tickets/README.md` (the search is case-sensitive, so
    the capitalised "DeepSeek is out of the default path" in `AGENTS.md` does not match). The
    deepseek-free Done-when completes once the user applies the five line replacements above.
  - `uv run pytest -q tests/test_tickets.py` — 6 passed.
  - `git diff --check -- AGENTS.md .opencode/agents docs/tickets/README.md` — clean, no output.
    Note `AGENTS.md` is gitignored (`.gitignore:134`), so `git diff` shows only the README hunk;
    the `AGENTS.md` wording was verified on disk by the `rg` run above.
- Anti-vacuity: not applicable — docs-only change, no behaviour or test added.
- No commit made (orchestrator commits); nothing outside `AGENTS.md`,
  `docs/tickets/README.md` and this ticket was touched.
- Follow-up (T-0339, 2026-12-11): the user's hand edit landed the Muse Ember line in `builder.md`
  correctly (`#high`) but with a `#hig` typo (missing final `h`) in `explore.md`, `rulings.md` and
  `scribe.md`, while `briefer.md` still said `deepseek-v4.1-flash#high`. The scribe's retry via T-0339
  was refused by the harness (`Permission denied: edit` under `.opencode/agents/`), so T-0339 is
  `blocked` with the exact five line replacements (plus the `orchestrator.md` description wording) in
  its `## Question` for the user to apply. The `#hig` typo in explore/rulings/scribe was fixed by an
  external edit during that attempt, as was briefer's DeepSeek line; only the `orchestrator.md`
  description wording remains to be applied via T-0339.
