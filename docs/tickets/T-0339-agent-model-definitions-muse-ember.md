---
id: T-0339
title: Agent definition files actually route delegated work to Muse Ember
status: done
owner: scribe
scope: docs
created: 2026-12-11
---

## Goal

Every delegated worker the user launches (explore, rulings, builder, scribe, briefer) really runs on
Muse Ember `#high`, not on DeepSeek - what the user sees in the subagent list matches the routing
decision of T-0331.

## Context

- User decision 2026-12-11 (T-0331): almost everything delegated runs on Muse Ember
  (`opencode-go/muse-ember-1.1-free#high`) or SubQ Savant; DeepSeek is out of the default path. T-0331
  marked the five `.opencode/agents/` line changes "user-applied" - they never landed.
- Verified 2026-12-11 by reading the files: `.opencode/agents/explore.md` still says
  `model: opencode-go/deepseek-v4.1-flash#low`; `rulings.md`, `builder.md`, `scribe.md`, `briefer.md`
  still say `opencode-go/deepseek-v4.1-flash#high`. Four investigation subagents launched in the
  director session therefore ran on DeepSeek despite the ticket being `done` - the user caught it.
- Unchanged on purpose: `director` (Opus High), `orchestrator` (Opus Medium), `designer` (Opus Medium),
  `reviewer` (SubQ Savant) keep their current models.
- Precedent T-0286/T-0331: if the harness refuses worker edits under `.opencode/agents/`, the worker
  goes `blocked` with a `## Question` listing the exact five line replacements for the user to apply;
  never silently leave DeepSeek in place and report done.

## Steps

1. `.opencode/agents/explore.md`, `.opencode/agents/rulings.md`, `.opencode/agents/builder.md`,
   `.opencode/agents/scribe.md`, `.opencode/agents/briefer.md` - replace the `model:` line with
   `model: opencode-go/muse-ember-1.1-free#high` in each (changing `#low` to `#high` for explore too).
2. `.opencode/agents/orchestrator.md` - description only: replace "via DeepSeek builders" with
   "via Muse Ember builders" so the file stops claiming the old routing; its `model:` line stays.
3. `docs/tickets/T-0331-default-workers-muse-ember-subq-high.md` - append a short follow-up note under
   its Result (or a `### Attempt 2`) recording that the lines landed only now, via this ticket.

## Done when

- `rg -n "^model:" .opencode/agents` shows Muse Ember `#high` for explore/rulings/builder/scribe/briefer
  and no `deepseek` model line remains in any of the five files.
- A newly spawned explore subagent after this lands reports/logs the Muse Ember model (orchestrator
  verifies once, by spawning one trivial read-only explore).

## QA

```bash
rg -n "^model:" .opencode/agents
uv run pytest -q tests/test_tickets.py
```

## Out of scope

- Any model's other settings (variant, role prompts, permissions) and the `designer`/`reviewer`/
  primary agents.
- `AGENTS.md` / `docs/tickets/README.md` routing text (T-0331 already synced them).

## Question

The harness refused the scribe's edits under `.opencode/agents/` (`Permission denied: edit`, on both
`explore.md` and `orchestrator.md`), per the T-0286/T-0331 precedent the user applies those lines.
Exact five line replacements (line 4 in each worker file; target in all five is
`model: opencode-go/muse-ember-1.1-free#high`), with the state re-verified at the end of this attempt:

1. `.opencode/agents/explore.md:4` — was `model: opencode-go/muse-ember-1.1-free#hig` →
   `model: opencode-go/muse-ember-1.1-free#high` (now fixed on disk by an external edit mid-attempt;
   no action left)
2. `.opencode/agents/rulings.md:4` — was `model: opencode-go/muse-ember-1.1-free#hig` →
   `model: opencode-go/muse-ember-1.1-free#high` (now fixed on disk mid-attempt; no action left)
3. `.opencode/agents/builder.md:4` — already `model: opencode-go/muse-ember-1.1-free#high` →
   keep as is / re-apply the same line, no change needed
4. `.opencode/agents/scribe.md:4` — was `model: opencode-go/muse-ember-1.1-free#hig` →
   `model: opencode-go/muse-ember-1.1-free#high` (now fixed on disk mid-attempt; no action left)
5. `.opencode/agents/briefer.md:4` — was `model: opencode-go/deepseek-v4.1-flash#high` →
   `model: opencode-go/muse-ember-1.1-free#high` (now fixed on disk by an external edit;
   no action left)

Plus, description wording only (its `model:` line stays `claude-agent/opus#medium`):
`.opencode/agents/orchestrator.md:2` — replace `via DeepSeek builders` with
`via Muse Ember builders` (**still to apply**).

## Result

- Verified on disk before editing (user's hand edit had landed four lines, one with a typo):
  - `.opencode/agents/builder.md:4`: `model: opencode-go/muse-ember-1.1-free#high` — already correct
  - `.opencode/agents/explore.md:4`: `model: opencode-go/muse-ember-1.1-free#hig` (missing final `h`)
  - `.opencode/agents/rulings.md:4`: `model: opencode-go/muse-ember-1.1-free#hig` (missing final `h`)
  - `.opencode/agents/scribe.md:4`: `model: opencode-go/muse-ember-1.1-free#hig` (missing final `h`)
  - `.opencode/agents/briefer.md:4`: `model: opencode-go/deepseek-v4.1-flash#high` — still DeepSeek
  - `.opencode/agents/orchestrator.md:2`: description still reads `via DeepSeek builders`;
    `.opencode/agents/orchestrator.md:4` stays `model: claude-agent/opus#medium` (unchanged)
- Edits under `.opencode/agents/` refused by the harness (`Permission denied: edit`) on both
  `explore.md` (model line) and `orchestrator.md` (description), so no agent file was changed by the
  scribe. During this attempt the `#hig` typo in explore/rulings/scribe and the DeepSeek line in
  briefer were fixed by external edits (not the scribe); the ticket stays `blocked` because the
  `orchestrator.md` description wording remains, with the exact replacement in `## Question` above.
  Nothing is reported done while that wording remains.
- `docs/tickets/T-0331-default-workers-muse-ember-subq-high.md`: appended a follow-up note under its
  Result recording this blocked attempt (briefer/orchestrator wording land only once applied).
- QA:
  - `rg -n "^model:" .opencode/agents` — final run: builder/explore/rulings/scribe/briefer all
    Muse Ember `#high`; reviewer SubQ Savant `#high`, director Opus `#high`,
    orchestrator/designer Opus `#medium` unchanged; `orchestrator.md:2` still reads
    `via DeepSeek builders` (the one remaining item).
  - `uv run pytest -q tests/test_tickets.py` — 6 passed.
- No commit made (orchestrator commits).
- Resolution 2026-12-11 (user decision): `.opencode/agents/orchestrator.md` is NOT
  changed — its description wording (`via DeepSeek builders`) stays as is per the
  user's "orchestratora nie zmienajmy". Ticket closed `done` on that basis: all
  five worker model lines verified `opencode-go/muse-ember-1.1-free#high` on disk
  and committed (`6b8af0b6` builder/explore/rulings/scribe, `4501d71` briefer);
  reviewer/director/orchestrator/designer models unchanged.
