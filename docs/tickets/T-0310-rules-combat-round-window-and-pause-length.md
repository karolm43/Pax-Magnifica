---
id: T-0310
title: Rules summaries - start-of-round window before AFB, protective pauses before rolls, one pause length (10 s)
status: done
owner: scribe
scope: rules
created: 2026-12-10
---

## Goal

Our rule summaries say what the user decided on 2026-12-10, before any code changes: (1) the "start of a combat
round" window follows the ruling (in round 1 it is the same window as "start of combat", before Anti-Fighter Barrage;
in later rounds it comes before Announce Retreats); (2) the windows that a die roll closes get the protective pause;
(3) every reaction window has one length, 10 s by default, with the bluff auto-pass (random private moment) and a
"Pass" button.

## Context

- Ruling: `docs/rules_tirules/R_space_combat.md:11-12` ("before combat" = immediately before the AFB step; "During
  the first round of a combat, 'start of combat' and 'start of combat round' effects occur during the same timing
  window"), `:15-21` (round order: AFB in round 1 -> Announce Retreats, defender first -> Roll -> Assign -> Retreat),
  `:48-49` (start-of-space-combat abilities resolve before the AFB step). `R_abilities.md:29-30`, `:72` (a window
  closes only when every player has consecutively declined).
- Our summaries that disagree: `docs/rules/R53.md:264` ("start of round (ROLL step)") and `:267` ("start of round
  (ROLL step; end of previous round is the same moment) - user decision (2026-11-15 audit)"). User decision
  2026-12-10 replaces the ROLL-step placement with the ruling; keep the "end of the previous round = start of the
  next" part (`R53.md:267`, still `⚠️ ASSUMPTION`, no ruling, not changed).
- Pause length is stated three ways in one chapter: `docs/rules/R54.md:46` "10 s", `:49` "default 4 s", `:55`
  "default 20 s". Code: `src/core/game_state.py:1875` `reaction_window_seconds = 20`; UI new-game default
  `frontend/src/state/appStore.ts:90` = 20. User decision 2026-12-10: 10 s, with the bluff auto-pass (54.13,
  `R54.md:74-77`) and the Pass button. New UI games already start with Quick windows on and an 8 s bluff range
  (`R54.md:75`, `:77`); keep that.
- Windows to list as paused (they get the pause in T-0312; T-0307 adds agenda start and the strategy-card return):
  start of combat / start of combat round / before the AFB roll (one window in round 1), after a combat roll (Fire
  Team; Scramble Frequency after AFB from T-0301), end of a combat round at the end of combat (Emergency Repairs),
  start of an invasion (Bunker), after units are committed (Parley, Ghost Squad). Cards: `mb1-4`, `s_retreat1-4`,
  `emergency`, `f_prototype`, `reveal_prototype`, `fire_team`, `waylay`, `bunker`, `ghost_squad`, `parley`
  (`docs/audit/2026-12-09/ACTION_CARD_WINDOWS.md:66-105`).
- PAX Ghost Squad (`assets/data/action_cards/black_spectrum.json:69-70`) says "After **a player** commits units";
  `R_abilities.md:65` lets "a player" include the player resolving it. Record that the PAX card also reacts to the
  holder's own commit (code in T-0313); `docs/rules_pax/C_action_cards.md:86-103` is the PAX ruling file.
- T-0300 and T-0307 also edit `docs/rules/R53.md` / `R54.md`; this ticket runs after both are committed.

## Steps

1. `docs/rules/R53.md:264-267` - restate the combat windows by the ruling: round 1 = one window for start of combat,
   start of combat round and "before AFB", before the AFB step; rounds 2+ = start of combat round before Announce
   Retreats; ground combat = before the roll. Cite `R_space_combat.md:11-12`, `:48`. Mark the 2026-11-15 placement as
   replaced by the user decision of 2026-12-10.
2. `docs/rules/R54.md:46-50` - one number: pause length = the host setting, default **10 s** (user decision
   2026-12-10); fix `:49` ("default 4 s") and `:55` ("default 20 s"); add the new paused windows to the list at
   `:47`; say the bluff auto-pass (54.13) and "Pass" apply to them.
3. `docs/rules/R43.md:120-126` - one line: the 54.10 narrowing now also covers the windows a die roll closes
   (`R43.md:143-148`, "say before rolling").
4. `docs/rules_pax/C_action_cards.md:86-103` - one line: the PAX Ghost Squad reacts to any player's commit, the
   holder's own included (`R_abilities.md:65`).

## Done when

- No R section places the start-of-round window in the ROLL step; R54 states one default length (10 s).
- Every paused window above is listed in `R54.md` 54.10 with its cards.
- `uv run python -m tests.rulings C_action_cards` and `tests/test_ruling_coverage.py` stay green.

## QA

```bash
uv run pytest -q tests/test_ruling_coverage.py tests/test_tickets.py
uv run python -m tests.rulings C_action_cards
uv run python -m src.audit
```

## Out of scope

- Code and tests (T-0311, T-0312, T-0313, T-0314).
- Open assumptions not decided by the user: two hand cards in one window resolve by click order (no responder order),
  Fire Team closing when the opponent assigns, Parley "last commitment", Bunker duration, Emergency Repairs
  "end of round = start of next".
- Trailer files.

## Result

- `docs/rules/R53.md` §53.5.c: start of combat / start of combat round / before AFB restated as one window in
  round 1 before the AFB step (`R_space_combat.md:11-12`, `:15-21`, `:48`); later rounds start before Announce
  Retreats; ground combat starts before the roll. The 2026-11-15 ROLL-step placement is marked replaced by the
  user decision of 2026-12-10, in the window list and in the `emergency` bullet (its "end of previous round is
  the same moment" part kept, marked `⚠️ ASSUMPTION`, no ruling).
- `docs/rules/R54.md` 54.10/54.11: one pause length — host setting, default 10 s (user decision 2026-12-10);
  the old "default 4 s" and "default 20 s" statements fixed. The paused-windows list in 54.10 now also lists the
  windows a die roll closes, with their cards: start of combat / start of combat round / before the AFB roll
  (`mb1`–`mb4`, `s_retreat1`–`s_retreat4`, `f_prototype`, `reveal_prototype`, `waylay`), after a combat roll
  (`fire_team`; `scramble` after AFB), end of a combat round at the end of combat (`emergency`), start of an
  invasion (`bunker`), after units are committed (`parley`, `ghost_squad`); the bluff auto-pass (54.13) and the
  "Pass" button apply to them too.
- `docs/rules/R43.md` §43.4 point 4: one line — the 54.10 narrowing now also covers the windows a die roll closes
  ("say before rolling"); the same implementation sentence's default aligned to 10 s (user decision 2026-12-10).
- `docs/rules_pax/C_action_cards.md` Ghost Squad: one line — the PAX card reacts to any player's commit,
  the holder's own included (`R_abilities.md:65`, "a player" includes the resolving player).

QA (docs wording only; no code or tests touched):

```bash
uv run pytest -q tests/test_ruling_coverage.py tests/test_tickets.py
uv run python -m tests.rulings C_action_cards
uv run python -m src.audit
```

- `tests/test_ruling_coverage.py` + `tests/test_tickets.py`: 16 passed.
- `tests.rulings C_action_cards`: printed the C_action_cards rulings contract, exit OK (chained into audit).
- `src.audit`: `Wynik: OK` (unresolved references: none; components without a rules note: 0).
