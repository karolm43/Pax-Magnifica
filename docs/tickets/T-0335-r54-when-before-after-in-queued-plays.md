---
id: T-0335
title: R54 §54.17: resolve all "when" plays before "after" plays in the queued-plays order
status: done
owner: scribe
scope: rules
created: 2026-12-11
---

## Goal

Our rules summary states the complete resolution order for plays queued in one protective pause:
every "when" play resolves before every "after" play, and only within one moment does the
phase order apply — so a Veto queued in the merged agenda pause can never lose to a rider queued
by an earlier player in speaker order.

## Context

- Rulings check 2026-12-11 (director session): the authority is
  `docs/rules_tirules/R_abilities.md` — `:14` and `:62` ("when" effects take priority over
  "after" effects), `:36-37` phase order, `:69-74` interleaving/decline/comeback.
  `docs/rules/R54.md:106-110` (§54.17, from T-0315) currently lists only the phase order and
  drops the moment priority; `R54.md:8` (§54.2) already states when-before-after.
- Why it bites: the agenda pause merges both moments (`src/core/reaction_pause.py:52-54`), and
  playing any AFTER card closes the WHEN window
  (`src/core/hooks/reactions_agenda.py:153-158`, `src/core/agenda_phase.py:142-151`). Under pure
  phase order, a rider queued by P2 would resolve before a Veto queued by P3 and make the Veto
  illegal — deterministic and wrong.
- Engine precedent for the merged pause: `src/core/agenda_phase.py:142-151` +
  `src/core/hooks/reactions_agenda.py:153-158`; phase order helper
  `src/core/triggers.py:117-141` stays the within-moment order.
- Minor wording (C3 from the same check): `docs/rules/R54.md:69` calls the revealed-agenda
  when/after windows "a single pause", next to §54.7b "one window at a time" (`R54.md:30`) — true
  of the code, but the merged pause needs its inner order stated explicitly.
- Labelling to verify while editing (user decisions, not tirules rules — rulings check §4):
  pre-declared pass (`R54.md:64`), conditional pre-pass as the implementation of the comeback
  rule (`R54.md:76` vs `R_abilities.md:73`), engine auto-pass and the Quick-windows reveal
  trade-off (`R54.md:56`, `:68`), queued play returning to hand when illegal (`R54.md:109`).
  Each must read as a recorded user decision where it is not a ruling.
- T-0316 (queued plays code) is blocked on this ticket: it must not be coded against the old
  §54.17 text.
- A6 closed by user decision 2026-12-11: one pending queued play per player at a time. A player's
  second card is submitted only in a later pause, after their first card resolved and the other
  players reacted (`R_abilities.md:70-71` interleave) — never pre-committed blind in the same
  pause. §54.17 must say this beside the ordering rule.

## Steps

1. `docs/rules/R54.md` §54.17 (`:106-110`) — state the full order: all "when" plays first, then
   all "after" plays; within one moment, `resolution_order` (action: from the active player;
   strategy/agenda: speaker clockwise; status: initiative), citing `R_abilities.md:14`, `:36-37`,
   `:62`, `:69-74`, plus the A6 sentence (one pending queued play per player; a second card is
   queued only in a later pause after the first resolved). Keep the existing sentences on
   re-pause after each resolution and on illegal queued plays returning to hand.
2. `docs/rules/R54.md:69` — add the sentence that the merged agenda pause resolves WHEN plays
   before AFTER plays (§54.17), so the single-pause wording no longer contradicts §54.7b.
3. `docs/rules/R54.md` §54.11–§54.13 area — confirm each item listed in Context reads as a user
   decision (2026-12-10/11) rather than a ruling; adjust labels only where missing, change no
   behaviour text.

## Done when

- §54.17 states moment priority (WHEN > AFTER) before phase order, with the `R_abilities.md`
  citations; the Veto-vs-rider example resolves WHEN-first on the page.
- The merged agenda pause wording at `:69` points at that inner order.
- Guard: `tests/test_ruling_coverage.py` and `tests/test_tickets.py` stay green; the rulings
  preview for the topic prints no contradiction.

## QA

```bash
uv run python -m tests.rulings R_abilities
uv run pytest -q tests/test_ruling_coverage.py tests/test_tickets.py
uv run python -m src.audit
```

## Out of scope

- Any code change, including T-0316's queue implementation (it consumes this text afterwards).
- The sabotage status-notes fix (T-0336). (A6 is decided — see Context; T-0316 was amended to
  match, this ticket only records it in §54.17.)
- Rewriting other R54 sections beyond the labelling check in step 3.

## Result

### Changes (`docs/rules/R54.md` only; no code)

- §54.17 source line now cites `R_abilities.md:14,36-37,62,69-74`. The "Resolved in rule order
  after the pause" bullet states the full order as two passes by moment — every "when" play before
  every "after" play (`:14`, `:62`) — with the phase order (`resolution_order`) applying only
  within one moment (action: initiative from the active player, `:36`, `:69-71`; strategy/agenda:
  speaker then clockwise, `:37`; status: initiative, `:74`). Added the Veto-vs-rider example: a
  Veto (WHEN) queued by a later player in speaker order still resolves before a rider (AFTER)
  queued by an earlier player, so phase order cannot make the Veto illegal first. The interleave /
  decline / comeback sentences (`:70`, `:72`, `:73`) and the re-pause and illegal-queued-play
  return-to-hand sentences are kept.
- §54.17 "Queued privately" bullet now carries A6: one pending queued play per player at a time
  (user decision 2026-12-11, labelled not a ruling); a second card is submitted only in a later
  pause, after the first resolved and the other players reacted (`:70-71` interleave).
- §54.12, "No whens" / "No afters" bullet (`:69`): the merged agenda pause now points at its inner
  order — WHEN plays resolve before AFTER plays (§54.17) — beside §54.7b "one window at a time".

### Labelling check (§54.11–§54.13, labels only where missing; no behaviour text changed)

- Adjustment made: the §54.13 "Unless something changes" bullet now ends with an explicit label —
  user-decision implementation of the comeback rule (`R_abilities.md:73`), not itself a ruling.
  It was the one listed item whose bullet did not make that distinction at the point of use.
- Confirmed already labelled, left unchanged: pre-declared pass (§54.12 header, user decision
  2026-11-18, plus the ✅ footers at `:70` and `:72`); engine auto-pass (§54.11 header, user
  decision 2026-11-16, plus ✅ at `:61`); Quick-windows reveal trade-off (§54.12 header and the
  "conscious host choice" wording in the bullet itself); queued play returning to hand when illegal
  (§54.17 header, user decision 2026-12-10).

### QA (this session)

```bash
uv run python -m tests.rulings R_abilities
# prints the R_abilities contract (rules-reference/14 = when-before-after priority,
# notes/2 = all when before any after); no contradiction with the new §54.17 text

uv run pytest -q tests/test_ruling_coverage.py tests/test_tickets.py
# 16 passed

uv run python -m src.audit
# Wynik: OK (same ostrzeżenia lub czysto)
```

No code touched (T-0316 consumes this text afterwards); no commit made by this session.
