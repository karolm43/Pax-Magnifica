---
id: T-0222
title: PAX Confusing Legal Text - new card text, treated as the player who cast the most votes
status: open
owner: builder
scope: backend
created: 2026-12-08
---

## Goal

The PAX Confusing Legal Text gets the user's new text. Its player is treated as the player who cast the most votes
for the outcome being resolved; the previous top voter is ranked right after them; an elected player may hand the
election to another player. The card does something real every time it can be played.

## Context

- User decision 2026-12-08 (final), new card text (replaces `assets/data/action_cards/black_spectrum.json:61`):
  window "When an agenda outcome would be resolved:"; text
  "You may choose to be treated as the player who cast the most votes for that outcome, if able. The player who
  previously had the most votes is treated as having the most votes after you. If you are the elected player, you
  may also choose 1 player to become the elected player instead."
- Ties for "most votes" follow the normal rule: the speaker decides among the tied players; with no votes for
  the resolved outcome the speaker counts as the top voter (`docs/rules/R67.md:194-195`,
  `docs/rules_pax/SOURCE_absol_faq.md:59-60`).
- Engine today: proponent/dissenter roles in `src/core/agenda_tally.py:160-215` (`roles`, `declare_role`,
  `_with_declared_role`), card hook `src/core/hooks/reactions_agenda.py:1155-1229`. Night audit: the role clause is
  dead today (a declared player who did not vote for that outcome is ignored, `agenda_tally.py:213`).
- Rulings to rewrite: `docs/rules_pax/C_action_cards.md` `## Confusing Legal Text` (:49-51, the `[U]` at :49
  becomes the new `[U]` with `user 2026-12-08`), `docs/rules/R67.md:130` (D7) and `:192`.
- Who "is able": decide from the new text only; anything the text does not settle ⇒ stop, `blocked`, question.

## Steps

1. `assets/data/action_cards/black_spectrum.json` — the new window and text (only this entry).
2. `src/core/agenda_tally.py` + `src/core/hooks/reactions_agenda.py` — one role: "treated as the top voter for
   this outcome"; the previous top voter ranks second for every later "most votes" check of this agenda; the
   elected-player clause unchanged. Remove the dissenter/proponent split if nothing else uses it.
3. Docs: `C_action_cards.md`, `R67.md` as above; `tests/pax_rulings_status.json` statuses.
4. Tests: unit tests for the rank swap (incl. a player who voted for another outcome or did not vote), a tie
   decided by the speaker, the elected-player hand-over; API flow in `tests/factions/test_flows_absol.py` (or the
   flow file that holds the card today); Activity line in `tests/test_activity.py` (append only).

## Done when

- Playing the card makes its player the top voter for the resolved outcome in every later check; the old top
  voter is second. The card is offered only when it can change something.
- Tests green; `tests/test_pax_ruling_coverage.py`, `tests/factions/test_flow_coverage.py` green.

## QA

```bash
uv run pytest -q tests/test_pax_action_cards.py tests/test_agenda_tally.py tests/factions/test_flows_absol.py tests/test_activity.py tests/test_pax_ruling_coverage.py tests/factions/test_flow_coverage.py tests/test_tickets.py
uv run pytest -q tests/engine/test_legal_windows.py
uv run ruff check src/core/agenda_tally.py src/core/hooks/reactions_agenda.py
uv run mypy src/core/agenda_tally.py src/core/hooks/reactions_agenda.py
```

## Out of scope

- Other action cards, `agenda_phase.py` beyond what the role needs, `frontend/**` (the card text reaches the UI
  from the data).
