---
id: T-0420
title: Rules summaries record the 2026-12-12 decisions - solo pauses close at once, unpayable secondaries are skipped
status: done
owner: scribe
scope: rules
created: 2026-12-12
---

## Goal

Two user decisions of 2026-12-12 (session comparing our flow with tionline.app) get written into our rules
summaries before any code changes, so T-0421 and T-0422 implement a documented rule:
(1) in a game with exactly one human seat, reaction windows do not bluff; (2) a player who cannot pay for a
strategy-card secondary is not asked; the engine records the reason and moves on.

## Context

- User decision 2026-12-12 (1), verbatim intent: "In a game with one human, a pause closes immediately when I
  have nothing to play." The bluff (54.13) only protects the bots' hands from that single human, and bots do not
  read timing. The fixed length (54.11) still applies when quick windows are OFF (host choice). In a
  multiplayer game (2+ human seats) nothing changes.
- `docs/rules/R54.md:63-72` (54.12 quick windows, incl. the leak caveat at `:68`), `:74-77` (54.13 bluff).
- User decision 2026-12-12 (2): skip a secondary prompt the player cannot use, show the reason in Activity.
  The `rulings` check (session 2026-12-12) found no ruling that requires asking an unpayable player
  (`docs/rules_tirules/R_strategic_action.md:10-12`: "may resolve", "had an opportunity"), but many waivers and
  mid-window grants exist, so the skip is conservative. Scope decided by the director:
  - Evaluated when the queue REACHES the respondent, never at window open (mid-window grants: Winnu
    Acquiescence Ω `F_winnu.md:20`, Naalu Mindsieve `F_naalu.md:106-109`, Mahact Jae Mir Kan `F_mahact.md:41-44`,
    Scepter of Emelpar `C_relics.md:103-108`, earlier respondents' effects `F_vuilraith.md:70`).
  - Only the TOKEN side is checked: the player has no way to pay the strategy token from PUBLIC information
    (pool, Scepter, Jae Mir Kan, Hacan Masters of Trade, minister laws, Archon's Gift, any `no_cost` grant
    already in the window). A private grant (Acquiescence Ω in a hand) is "maybe": while Winnu performs the
    strategic action and Acquiescence Ω is not in Winnu's own hand or play area, no token-less non-Winnu
    respondent is skipped (skipping or asking must not reveal a hidden note).
  - Never skipped: Leadership (no token; its `<3` influence follow stays legal, `R30.md:116-119`), Trade-chosen
    players (free + mandatory, `R30.md:68-70`), Strategize (`R53.md:135` `must_resolve`), Perfect Synthesis
    windows (`R62.md:220`), Galactic Crisis Pact (`R51.md:347-353`), and resource shortfalls of any card
    (Technology 4 resources can be funded by a deal; Jol-Nar Brilliant, Sucaban, Minister of Sciences change it).
  - A queued "Follow" (R30.md:228-234) from a player who is unpayable when reached is skipped the same way; the
    note says so. A queued "Don't follow" keeps its current behaviour.
  - The skip is public: "<player> cannot use the secondary of <card>: no command token in the strategy pool".
    Token pools are public board state.
- Files: `docs/rules/R54.md`, `docs/rules/R30.md` (30.1 at `:7`, queued decisions at `:228-234`).

## Steps

1. `docs/rules/R54.md` - add to 54.13 (after `:77`) a `✅ User decision (2026-12-12)` bullet: with exactly one
   human seat (`ControlType.HUMAN`) the bluff schedule is off for protective pauses AND Sabotage holds; engine
   auto-passes land at once, so a window where the human has nothing closes immediately; with quick windows OFF
   the fixed length still applies; 2+ human seats unchanged. Note the accepted leak (the human learns no bot reacted).
2. `docs/rules/R30.md` - add a subsection after 30.1 (or at the end of the 30.1 block) "Unpayable respondents are
   skipped (user decision 2026-12-12)" with the full scope list from Context, each item citing its source line.
   State the exact Activity wording.
3. `docs/rules/R30.md` - in the same subsection add one line: Galactic Crisis Pact exclusivity is a known
   conflict (`docs/rules_pax/C_agendas.md:274` vs `docs/rules/R51.md:352-353`) left for a separate ticket; this
   decision does not touch it.

## Done when

- R54 54.13 and R30 carry the two decisions with sources; no other rules text changes.
- `uv run pytest -q tests/test_tickets.py` stays green.

## QA

```bash
uv run pytest -q tests/test_tickets.py tests/test_ruling_coverage.py
```

## Out of scope

- Any code. The Crisis Pact conflict. Transactions during a secondary window (not decided; the skip avoids it
  by never skipping on resources).

## Result

Recorded both 2026-12-12 user decisions in the rules summaries; no code or tests touched.

Changed files:
- `docs/rules/R54.md` — 54.13 gains a user-decision bullet: with exactly one human seat the bluff schedule
  is off for protective pauses and Sabotage holds, engine auto-passes land at once, a window where the
  human has nothing closes immediately, quick windows OFF keeps the fixed 54.11 length, 2+ human seats
  unchanged; the accepted leak (the human learns no bot reacted) is noted.
- `docs/rules/R30.md` — new 30.1a "Unpayable respondents are skipped (user decision 2026-12-12)": evaluated
  when the queue reaches the respondent, only the token side from public information (private Acquiescence
  Ω stays "maybe"), the never-skipped list (Leadership, Trade-chosen, Strategize, Perfect Synthesis,
  Galactic Crisis Pact, resource shortfalls), queued "Follow" handling, the exact public Activity wording,
  and the Crisis Pact exclusivity conflict left untouched for a separate ticket. Each item cites its
  source line from Context.

QA: `uv run pytest -q tests/test_tickets.py tests/test_ruling_coverage.py` — 16 passed.
