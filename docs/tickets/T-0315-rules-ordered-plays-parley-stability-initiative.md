---
id: T-0315
title: Rules summaries - plays in a protective pause resolve in rule order; Parley returns all committed units; Political Stability initiative
status: done
owner: scribe
scope: rules
created: 2026-12-10
---

## Goal

Our rule summaries record three user decisions of 2026-12-10 before any code changes: (1) cards played during one
protective pause are collected and resolved after it in the rules' order, one at a time, with a new pause after each;
(2) Parley returns every unit committed to that planet during this invasion; (3) a Political Stability holder keeps
the initiative of their lowest kept strategy card.

## Context

- Ruling for (1): `docs/rules_tirules/R_abilities.md:36` (action phase: initiative order beginning with the active
  player), `:37` (strategy / agenda phase: speaker, then clockwise), `:69-73` (one ability at a time, every other
  player gets a chance between two resolutions, Alice #1 / Bob #1 / Cheng #1 / Alice #2 ..., the window closes when
  everyone has consecutively declined, a player who declined may come back only if someone else resolved), `:74`
  (status phase: initiative order). Engine order helper: `src/core/triggers.py:117-141` `resolution_order`; offer
  queue precedent `docs/rules/R54.md:30` (54.7) and `:99-101` (54.16).
- Today (to be replaced): the first click resolves at once (`src/core/action_cards.py:176-213`,
  `src/core/promissory_play.py:512-566`, `src/core/faction_components.py:769-800`).
- User decision (1) in detail: during a protective pause every player plays as today (drag from hand, note, component
  button); the play is **queued privately** (others do not see it, not even a count, until it resolves - 43.4, no
  hand leak); the card stays reserved and cannot be used elsewhere. When the pause ends, the engine resolves the
  queued plays in the order of `R_abilities.md` (one per player per pass, interleaved). After each resolution a new
  protective pause opens for the same window (others may respond); a queued play that is no longer legal returns to
  hand with a private notice; when the window itself is gone (e.g. Skilled Retreat ended the combat) the rest of the
  queue returns to hand. A Sabotage hold (53.6) still follows each resolved action card. Plays outside a protective
  pause are unchanged.
- Ruling for (2): card `assets/data/action_cards/action_cards.json:668-669` ("Return the committed units to the space
  area"), `docs/rules_tirules/C_action_cards.md` Parley lines (one planet; returned units cannot land elsewhere this
  action). Today `docs/rules/R53.md:243` says "⚠ 'Committed units' = last commitment to that planet" - replace with the
  user decision: all units committed to that planet during this invasion that are still there.
- (3): `docs/rules_tirules/R_initiative_order.md:13-14` and `C_action_cards.md:384-388`; no ruling names the holder's
  place. User decision: the holder's initiative is their lowest kept card (what `src/core/initiative_zero.py:40-45`
  already does). Record it next to the Political Stability entry `docs/rules/R53.md:331` as a user decision (not
  `⚠️ ASSUMPTION`).
- T-0310 also edits `R53.md` / `R54.md`: run after it is committed.

## Steps

1. `docs/rules/R54.md` - new subsection **54.17 Ordered resolution of plays in a protective pause** with the decision
   above, the ruling lines, and what stays unchanged (plays outside a pause; Sabotage hold after each action card;
   bluff auto-pass and Pass in every new pause).
2. `docs/rules/R53.md:243` - Parley: all units committed to that planet this invasion; drop the ⚠.
3. `docs/rules/R53.md:331` - Political Stability: initiative = lowest kept card, user decision 2026-12-10, with the
   two ruling lines.

## Done when

- R54 54.17 exists and cites `R_abilities.md:36-37, 69-74`; R53 has no ⚠ on Parley; the Political Stability entry
  states the initiative decision.

## QA

```bash
uv run pytest -q tests/test_ruling_coverage.py tests/test_tickets.py
uv run python -m src.audit
```

## Out of scope

- Code and tests (T-0316, T-0317, T-0318); trailer files.

## Result

Docs wording only; no code or tests changed.

- `docs/rules/R54.md`: new **54.17 Ordered resolution of plays in a protective pause** (user decision 2026-12-10) — plays during a pause are queued privately (reserved, invisible to others incl. count, per 43.4) and resolve after it one at a time in `R_abilities.md:36-37,69-74` order (action: initiative from the active player; strategy/agenda: speaker clockwise; status: initiative; interleaved, window closes on consecutive declines, a declined player returns only after another resolution); a new protective pause opens after each resolution; a play no longer legal (or the rest of the queue when the window is gone) returns to hand with a private notice; plays outside a pause, the Sabotage hold after each action card (53.6), and bluff auto-pass / "Pass" in every new pause are unchanged.
- `docs/rules/R53.md` Parley entry: dropped the ⚠ "last commitment" reading; ✅ user decision (2026-12-10) — all units committed to that planet during this invasion that are still there are returned.
- `docs/rules/R53.md` Political Stability entry: ✅ user decision (2026-12-10) — the holder's initiative is their lowest kept card; recorded next to the entry with `R_initiative_order.md:13-14` and `C_action_cards.md:384-388` (no ruling names the holder's place; not an `⚠️ ASSUMPTION`).

QA (exact commands from ## QA; run as two sequential commands — this shell has no `&&`):

```bash
uv run pytest -q tests/test_ruling_coverage.py tests/test_tickets.py
# Pytest: 16 passed in 3.20s (exit 0)
uv run python -m src.audit
# Wynik: OK (same ostrzeżenia lub czysto) (exit 0)
```
