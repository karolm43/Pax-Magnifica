---
id: T-0419
title: "After an agenda is revealed" window closes once voting has started, even if the first voter could not vote
status: done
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

## Result

Changed files (only the ticket's in-scope list; T-0418's parallel changes in the tree untouched):

- `src/core/hooks/reactions_agenda.py` - new `_reveal_window_open(state, agenda)` used by
  `agenda_windows` instead of the `not votes and not abstained` proxy. Signal: window closed when
  anyone voted/abstained, or (non-executive) a `blocked` voter in vote order has `passed=True`.
  `passed` is reset for everyone when a card opens (`_clear_round_of_voting`) and set only by an
  actual vote/abstain - including the PAX unable pass (T-0413) - while pre-filled `blocked`
  (`phase_blocked`/cannot-vote at open) and card-blocked voters (rider, Assassinate via
  `block_voter`) keep `passed=False`. Deliberately not the `current_voter != first voter` signal:
  it would also close the window after a rider/Assassinate blocks the first voter and when the
  first voter is pre-blocked, before any vote is cast. Executive Order keeps the old proxy
  (`passed` carries action-phase meaning there; noted in the docstring).
- `tests/test_reactions_agenda.py` - `test_reveal_window_closes_after_pax_unable_first_voter_passes`
  (PAX content set, first voter p3 planetless: veto + imp_rider playable before, neither after p3's
  unable pass lands in `blocked`) and control
  `test_reveal_window_open_with_prefilled_blocked_before_anyone_acts` (speaker `p2` and first voter
  `p3` each pre-filled blocked via `phase_blocked`: window still open, nobody acted yet).
- `tests/factions/test_flows_absol.py` -
  `test_ag6_discretionary_asn_two_holders_each_get_offer_after_menu`: both players hold ASN and
  produce at home during Discretionary Spending; no ASN offer while the chain is open; afterwards
  exactly one ASN offer per holder, pending offers created in voting order, each excluding the
  holder's home system and offering their spare system. `keleres.py` untouched - the test passes
  against T-0412's deferral as-is (one initial failure was a bug in the new test's intermediate
  assert on the last menu player, fixed in the test).

QA (exact ticket commands):

- `uv run pytest -q tests/test_reactions_agenda.py tests/test_reaction_pause.py tests/factions/test_flows_absol.py tests/test_agenda_phase.py`
  -> `186 passed in 76.44s`
- `uv run ruff check src/core/hooks/reactions_agenda.py` -> no issues
- `uv run mypy src/core/hooks/reactions_agenda.py` -> no issues
- Skipped: full suite (ticket says none); supplementary `ruff`/`mypy` on the two changed test files
  also clean. Official-game behaviour unchanged: the pre-existing reveal-window tests
  (`test_okna_po_ujawnieniu_zamykaja_sie_po_pierwszej_decyzji`, assassin/hack/veto cases) are in the
  green run above.

### Anti-vacuity

Reveal test, production hunk temporarily reverted by edit (helper's last line replaced with
`return True  # TEMP-REVERT`), then restored:

- Reverted: `test_reveal_window_closes_after_pax_unable_first_voter_passes` FAILED at
  `assert not _playable(after, registry, "p1", "veto")` (`AssertionError: assert not True`,
  `tests/test_reactions_agenda.py:168`); the pre-filled-blocked control passed (it guards against a
  naive `not blocked` fix, so it must pass both before and after). Same failure captured pre-fix.
- Restored: both tests pass (`2 passed`); full QA above green.

ASN test: no production change backs it (verification of existing behaviour), and it passed on the
first corrected run before any production edit - recorded here instead of a revert cycle. No open
questions.

Reviewer follow-up (nits applied, QA re-run below in the session report): the new docstring/header
text in `reactions_agenda.py` translated to English, Executive branch comment now names the residual
case (PAX unable pass under an Executive Order leaves the window open, `passed` unset there), and
the ASN flow test's intermediate assert also checks the other holder has no offer while the chain
is open.
