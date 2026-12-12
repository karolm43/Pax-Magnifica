---
id: T-0419
title: "After an agenda is revealed" window closes once voting has started, even if the first voter could not vote
status: open
owner: builder
scope: backend
created: 2026-12-12
---

## Goal

Cards played "when/after an agenda is revealed" are offered only before the first voter acts. Since T-0413 a PAX
player who cannot vote goes to `blocked` instead of `abstained`, so the engine may still think "nobody has voted
yet" and keep the reveal window open after voting has begun. Also prove that two Agency Supply Network holders who
both produced during Discretionary Spending each get their own offer after the menu.

## Context

- Proxy: `src/core/hooks/reactions_agenda.py:153` - `agenda.step is VOTE and not agenda.votes and not
  agenda.abstained` decides "still at the reveal moment". `agenda.blocked` is NOT a safe extra condition on its
  own: it is pre-filled at vote start from `phase_blocked` (`src/core/agenda_phase.py:1503-1505`). Use a signal
  that means "the first voter in order has acted" (e.g. compare `agenda_phase.current_voter(state)` with the first
  voter in vote order, or a dedicated flag set by the first vote/abstain/blocked pass - prefer an existing field).
- Ruling for the window timing: `docs/rules_tirules/R_agenda_phase.md` (grep "revealed") and `docs/rules/R51.md`.
- ASN: `src/core/hooks/factions/keleres.py:450-509`, deferral added by T-0412 (`e8707302`); flow tests in
  `tests/factions/test_flows_absol.py`.
- Write the test first; if the window already closes correctly, keep the test and change no code.

## Steps

1. `tests/test_reaction_pause.py` or `tests/test_reactions_agenda.py` - PAX game, first voter unable to vote passes:
   the AGENDA_REVEALED when/after windows are no longer offered. Plus a control: speaker-blocked-from-start
   (pre-filled `blocked`) still sees the reveal window before anyone acts.
2. `src/core/hooks/reactions_agenda.py` - fix the proxy only if step 1 fails.
3. `tests/factions/test_flows_absol.py` - two ASN holders both produce during Discretionary Spending; after the menu
   each gets one ASN offer, in order, excluding their own units that produced.

## Done when

- Both new tests green; reveal window behaviour for the official game unchanged.

## QA

```bash
uv run pytest -q tests/test_reactions_agenda.py tests/test_reaction_pause.py tests/factions/test_flows_absol.py tests/test_agenda_phase.py
uv run ruff check src/core/hooks/reactions_agenda.py
uv run mypy src/core/hooks/reactions_agenda.py
```

## Out of scope

- `src/core/activity.py` (T-0418); `src/core/hooks/factions/keleres.py` unless the ASN test fails (then report
  first).
