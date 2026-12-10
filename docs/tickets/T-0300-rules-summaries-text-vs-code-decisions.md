---
id: T-0300
title: Rules summaries follow the card text - Reclamation, end-of-round hero purge, Incursion, Scramble on AFB, board sources in space
status: done
owner: scribe
scope: rules
created: 2026-12-09
---

## Goal

Our rule summaries say what the cards and the user's decisions of 2026-12-09 say, before any code changes:
Reclamation places both structures, heroes that say "at the end of that game round, purge this card" stay in play
until then, Incursion flips one breach, Scramble also covers Anti-Fighter Barrage, and a unit missing from
reinforcements may be taken from any system without the player's command token, including a structure in a
space area.

## Context

- User decisions 2026-12-09 (final): (1) Reclamation places BOTH 1 PDS and 1 space dock, never one by choice; a
  structure missing from reinforcements is taken, as for every placement, from a system without the player's
  command token; if there is none, that structure is not placed and the other still is. (2) Card text beats our
  summaries. (3) No known gaps are left: Scramble must work on AFB, the hero purge follows the card.
- Text-vs-code review that found these: `docs/audit/text_vs_code/SUMMARY.md` (T-0285).
- Card texts (authority for wording): Reclamation `assets/data/abilities/base.json:235`; Ahk-Syl Siven
  `assets/data/leaders/pok.json:1222`; Darktalon Treilla `assets/data/leaders/pok.json:1100`; Incursion
  `assets/data/abilities/te_abilities.json:68`; Scramble Frequency `assets/data/action_cards/action_cards.json:1264-1266`
  ("After another player makes a BOMBARDMENT, SPACE CANNON, or ANTI-FIGHTER BARRAGE roll: That player rerolls all
  of their dice.").
- Rulings: `docs/rules_tirules/R_component_limitations.md:18` ("any system that does not contain one of their
  command tokens"; "Abilities cannot force a player to remove and place a unit in this manner");
  `docs/rules_tirules/F_winnu.md:10`; `docs/rules_tirules/F_nomad.md:79-82`; `docs/rules_tirules/F_letnev.md:60`;
  `docs/rules_tirules/F_rebellion.md:16-17` (only the status-phase removal says "any or all");
  `docs/rules_tirules/C_action_cards.md:488-490`.
- Lines to fix:
  - `docs/rules/R62.md:90` Reclamation - "both / PDS only / dock only" has no source.
  - `docs/rules/R62.md:30` Darktalon Treilla - "purged on use (card never returns anyway)".
  - `docs/rules/R62.md:316` Ahk-Syl Siven - "`✅ VERIFIED` ... purged on use".
  - `docs/rules/R62.md:451` Incursion - `⚠️ ASSUMPTION` "picks which of them to flip".
  - `docs/rules/R53.md:245` Scramble - "⚠ MISSING: Anti-Fighter Barrage resolves with no pause".
  - `docs/rules/R62.md:43` Agnlan Oln - lists the Scramble windows without AFB.
  - `docs/rules/R63.md:20` board sources - no "missing everywhere => not placed" consequence, no space areas.
- Code today (for the summary text only, do not edit): `src/core/strategy_cards/common.py:129` drops the space
  zone from structure board sources; `src/core/leaders.py:324-356` deferred purge via
  `on_event(..., purges_leader=...)`.

## Steps

1. `docs/rules/R62.md:90` - Reclamation: both structures are placed together; no single-structure choice
   (`✅ User decision (2026-12-09)`); a structure missing from reinforcements comes from a planet or space area in a
   system without the Winnu command token; with no such source that structure is skipped and the other is still
   placed; the offer is skipped only when neither can be placed. Reclaimer (`:91`) stays "PDS or space dock".
2. `docs/rules/R62.md:30` and `:316` - Darktalon Treilla and Ahk-Syl Siven: the card stays in play near the board
   until the end of that game round and is purged then (card text, `✅ User decision (2026-12-09)`: card text wins);
   it cannot be used twice meanwhile. Remove "purged on use" and the `✅ VERIFIED` claim.
3. `docs/rules/R62.md:451` - Incursion: one breach per activation ("that breach"); with several breaches in the
   system the player picks which one; remove the `⚠️ ASSUMPTION`. Keep the status-phase "any or all" removal.
4. `docs/rules/R53.md:245` and `docs/rules/R62.md:43` - Scramble also opens after an AFB roll that produced hits and
   before those hits are assigned; it rerolls all of that player's AFB dice, hits recomputed (Waylay still applies).
   A roll with no hits opens no Scramble window (same as Space Cannon and Bombardment today - rerolling a miss can
   only help the roller). Remove "⚠ MISSING".
5. `docs/rules/R63.md:20` - add: the board source is any system without the player's command token, planets and
   space areas alike (`R_component_limitations.md:18`); a unit missing from reinforcements and from every legal
   board source is not placed and the rest of the ability resolves ("abilities cannot force").

## Done when

- The seven lines above state the card text and the decisions; no "PDS only / dock only", no "purged on use", no
  `⚠️ ASSUMPTION` on Incursion, no "⚠ MISSING" on Scramble.
- `uv run python -m tests.rulings winnu`, `nomad`, `letnev`, `F_rebellion`, `C_action_cards` run clean (report only,
  no new debt).

## QA

```bash
uv run python -m tests.rulings winnu
uv run python -m tests.rulings nomad
uv run python -m tests.rulings letnev
uv run python -m tests.rulings C_action_cards
uv run pytest -q tests/test_tickets.py tests/test_ruling_coverage.py
```

## Out of scope

- Any code or test (T-0301..T-0305 do the code).
- `docs/rules_tirules/**` (authority, unchanged).

## Result

### Changed files

- `docs/rules/R62.md`
  - `:30` **Darktalon Treilla** — the card stays near the board until the end of that game round and the
    round-end hook purges it then (card text, `✅ User decision (2026-12-09)`); while it is in play its own
    effect is the marker, so a second use is refused (`leaders._use_reason`). "purged on use (card never
    returns anyway)" is gone. ⚠ Status kept honest: the OFFICIAL card still purges on use
    (`leaders.usage_cost`); `on_event(..., purges_leader=...)` is registered for the PAX variant only.
  - `:43` **Agnlan Oln** — the Scramble windows now read "Space Cannon Offense/Defense, Bombardment,
    Anti-Fighter Barrage" (the AFB sentence further down the line already described the offer).
  - `:90` **Reclamation** — BOTH structures are placed together, no single-structure choice; a structure
    missing from reinforcements comes from a planet or a space area in a system without a Winnu command
    token; with no such source that structure is not placed and the other still is; the offer is skipped
    only when neither can be placed. "both / PDS only / dock only" is gone.
  - `:316` **Ahk-Syl Siven** — same end-of-round purge wording as Darktalon; the `✅ VERIFIED` claim that
    the card is "purged on use" is removed, replaced by the same ⚠ status note (the official Nomad hero
    still goes through `nomad.time_warp` "purged on use" / `leaders.usage_cost`).
  - `:451` **Incursion** — card text quoted ("you may flip that breach"); ONE breach per activation, the
    player picks which one when the system holds several; the `⚠️ ASSUMPTION` is gone. Status-phase
    removal keeps "any or all" (incursion/2), now marked as that removal only.
- `docs/rules/R53.md:245` **Scramble Frequency** — condition is a Bombardment / Space Cannon Offense /
  Defense / **Anti-Fighter Barrage** roll that produced hits and waits for hit assignment; card text
  quoted from `assets`; AFB rerolls all of the roller's AFB dice with hits recomputed (Waylay still
  applies); a roll with no hits opens no window (`✅ User decision (2026-12-09)`). "⚠ MISSING ... Scramble
  does not cover AFB" is gone.
- `docs/rules/R63.md:14-18` — new bullet in §63.1: a board source is any system without the player's
  command token, planets and space areas alike (`R_component_limitations`); a unit missing from
  reinforcements with no legal board source anywhere is not placed while the rest of the ability
  resolves ("abilities cannot force ...").

No code, test, `docs/rules_tirules/**`, `docs/PROGRESS.md` or `QUEUE.md` file was touched. Card wording was
quoted only from the `assets` lines the ticket cites (base.json:235, leaders/pok.json:1100 and :1222,
te_abilities.json:68, action_cards.json:1264-1266).

### QA

```bash
uv run python -m tests.rulings winnu
# exit 0, 47 lines, no errors. Reclamation section:
#   F_winnu/reclamation/1  Placing the structure will occur after the **Production** step. If the Winnu player
#                          places a Space Dock, they cannot produce out of it during the same action.
#   abilities:reclamation#1  After you resolve a tactical action during which you gained control of Mecatol Rex:
#                          You may place 1 PDS and 1 space dock from your reinforcements on Mecatol Rex.
uv run python -m tests.rulings nomad
# exit 0, 81 lines, no errors. Hero section:
#   F_nomad/ahksyl-siven-probability-matrix/1  The game round ends after the agenda phase (or the status phase
#                          if the custodians token is yet to be removed from Mecatol Rex).
#   F_nomad/ahksyl-siven-probability-matrix/2  The Memoria may transport ground forces from systems containing one
#                          of the Nomad player's command tokens while the ability of Ahk–Syl Siven is active.
#   leaders:nomadhero#3  At the end of that game round, purge this card.
uv run python -m tests.rulings letnev
# exit 0, 57 lines, no errors. F_letnev/darktalon-treilla-dark-matter-affinity has no ruling line (empty
# section in the source); the card's own lines:
#   leaders:letnevhero#1  ACTION: Place this card near the game board;
#   leaders:letnevhero#3  At the end of that game round, purge this card.
uv run python -m tests.rulings C_action_cards
# exit 0, 291 lines, no errors. The card this ticket touches:
#   C_action_cards/scramble-frequency/1  *Scramble Frequency* rerolls all of the dice rolled for that ability,
#                          including dice rolled against different planets.
uv run pytest -q tests/test_tickets.py tests/test_ruling_coverage.py
# 16 passed in 3.24s
```

The three faction previews are report-only (they print the rulings contract, no assertions); the guard
run after them is the assertion.

### Skipped checks

- Full backend suite, `ruff`, `mypy`, frontend QA: no code, no `src/`, no `frontend/` change.
- `tests/rulings F_rebellion`: not in this ticket's QA list. It is report-only as well, and the Incursion
  lines it prints (`F_rebellion/incursion/*`) are unchanged by a summary edit.

### Open questions

- None for the wording. One follow-up for the code tickets: the ⚠ status notes on Darktalon Treilla and
  Ahk-Syl Siven must be deleted together with the round-end purge hook that makes them false - the
  summaries already state the rule, only the engine lags.
