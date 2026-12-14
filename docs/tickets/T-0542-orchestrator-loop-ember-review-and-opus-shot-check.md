---
id: T-0542
title: Orchestrator loop - Muse Ember workers, edge-case review brief, Opus screenshot check for designers
status: done
owner: orchestrator
scope: docs
created: 2026-12-14
---

## Goal

Make two lessons from blocks 79-80 permanent in the orchestrator loop. A Muse Ember builder works when review is
mandatory and the reviewer brief names the edge cases (save/load, backend restart, StrictMode), since without them
those bugs got through. A Muse Ember designer is usable only when Opus (the orchestrator) looks at the screenshots
itself before closing the ticket.

## Context

- `.opencode/agents/orchestrator.md:2` - the description still says "DeepSeek builders, SubQ reviewer".
- `.opencode/agents/orchestrator.md:62-63` - step 2 says "DeepSeek workers" and "designer (Claude Opus)" with a
  `/usage` question before every designer.
- `.opencode/agents/orchestrator.md:67-71` - step 4 runs `reviewer` but says nothing about the brief's content and
  has no screenshot step.
- Evidence: T-0521, T-0526, T-0528, T-0529 ran on a Muse Ember designer and needed 2-3 attempts; the StrictMode
  pill-number bug (T-0521) and the save-breaking hook binding (T-0486) are the kind of edge cases a generic review
  missed.
- User decision 2026-12-14 (block 81 request): builder, designer and reviewer on Muse Ember; review mandatory
  with an explicit edge-case list; designer only with an Opus screenshot check, written permanently into the loop.
- Nobody but the user may edit `.opencode/**` (director's edit was rejected 2026-12-14; precedent T-0286, applied by
  the user). The orchestrator applies the text below only if the user grants the edit; otherwise the user pastes it.

## Steps

1. `.opencode/agents/orchestrator.md:2` description -> `Autonomous Execution Conductor (Opus Medium). Executes
   docs/tickets/QUEUE.md end-to-end via Muse Ember builders, designer and reviewer, an Opus screenshot check, and
   real QA without stopping between tickets. Never writes application code.`
2. `.opencode/agents/orchestrator.md:62-63` (step 2) -> replace both bullets with:
   - `Run up to **3-4 Muse Ember workers (`builder`) in parallel** when file sets are strictly disjoint.`
   - `Run at most **1 `designer`** at a time. Muse Ember (`opencode-go/muse-ember-1.1-free#high`, passed as
     `model`) is a usable designer **only together with step 4b**. Ask the user for `/usage` % only before an
     Opus designer; skip it above ~60-80% and hand off instead.`
3. `.opencode/agents/orchestrator.md:69` (step 4, reviewer bullet) -> append:
   `Review is mandatory for every ticket, any model. The reviewer brief lists the edge cases by name, never
   "check edge cases": save/load (old saves still load, new state fields serialise and round-trip), backend
   restart (state from `saves/`, new routes), React StrictMode (double mount and effects: no duplicated ids,
   requests, timers or pill numbers), plus the ticket's own cases from `## Done when`. The reviewer answers each
   listed case with file:line or "not covered".`
4. `.opencode/agents/orchestrator.md` - new step after step 4 (before the rework loop bullet applies to it too):
   `4b. **Opus screenshot check (every `designer` ticket):** after reviewer APPROVE and green QA, open the
   screenshots yourself (read the PNGs; at least 1366x768 and 1920x1080, plus any size the ticket names) and
   compare them with `## Done when`: centring, clipping, overlap with the top bar / banner slot, scroll, contrast,
   text readable. No screenshots = not done: send the designer back to take them (`npm run e2e:shell` or the
   ticket's audit script). Every mismatch goes back as rework with the shot path and what is wrong. Write
   `Opus shot check: OK (<paths>)` or the findings into the ticket's `## Result`.`
5. `.opencode/agents/orchestrator.md:73` (step 5) -> `When reviewer returns VERDICT: APPROVE, targeted QA is green
   and (designer tickets) step 4b passed:`

## Done when

- `git diff .opencode/agents/orchestrator.md` shows Steps 1-5 and nothing else; permissions unchanged.
- The next designer ticket (T-0541) closes with an `Opus shot check:` line in its `## Result`.

## QA

```bash
uv run pytest -q tests/test_tickets.py
git diff .opencode/agents/orchestrator.md
```

## Out of scope

- Any other agent file (`designer.md`, `reviewer.md` keep their default models; the model is passed per call).
- `AGENTS.md` harness paragraph (it already says almost everything runs on Muse Ember).
- Any application code.

## Result

- Steps 1-5 applied verbatim to `.opencode/agents/orchestrator.md` by the orchestrator with the user's explicit
  grant (2026-12-14; the edit tool is denied by the agent's own permissions, applied via a Python text replace).
  Step 4b sits after the step 4 bullets, before step 5. Permissions block unchanged.
- QA: `uv run pytest -q tests/test_tickets.py` 6 passed; `git diff .opencode/agents/orchestrator.md` = 5 hunks only.
