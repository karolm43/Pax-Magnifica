---
id: T-0123
title: Code 12 Absol agendas (directives and revotes)
status: review
owner: builder
scope: backend
created: 2026-12-05
---

## Goal

In a PAX game these 12 Absol agendas resolve by their Absol text, every outcome tested, while an official game is
unchanged: Arms Reduction, Clandestine Operations, Classified Document Leak, Ixthian Artifact, Judicial Abolishment,
Mutiny, New Constitution, Miscount Disclosed, Regulated Conscription, Prophecy of Ixth, Publicize Weapon Schematics,
Conventions of War.

## Context

- Depends on T-0122 (top voter, exhaust strategy card, notes in vote order). Read its `## Context` (deck, gate,
  `variant=` under the official id, gap policy, M1 reading) and `## Result`.
- Cards (official id → Absol core): arms_reduction (all dreadnoughts + half cruisers destroyed for TG; top "For" +1
  strategy token; top "Against" unit upgrade + dreadnought / 2 cruisers); cladenstine (top "For" +2 tokens and
  speaker, each takes 1 token from the left neighbour; Against fleet −1, exhaust Politics); classified (a secret
  becomes public, top voter scores it or draws 2 action cards); artifact (die 7-10 research 2, 1-6 wipe the Mecatol
  system + 3 units adjacent — physical d10 via `dice.record_table_roll`); abolishment (6 influence to discard a law;
  Against reveals a law from the bottom); mutiny (For: exhaust Politics, speaker, +1 VP to "For"; Against: −1 VP,
  notes to the speaker); constitution (discard laws, speaker, revote the bottom law; Against notes to "For");
  miscount (revote the elected law, top voter +1 vote per player); conscription (1 TG per industrial planet; 1
  fighter / infantry per cost); prophecy (fighter prerequisites ignored, +1 combat, hits to non-fighters, discard
  under 2 fighters); schematics (ignore prerequisites of the elected upgrade, it loses SUSTAIN DAMAGE, top voter
  gains it — combo with PAX unit upgrades, plan ch. 11; official ruling `C_agendas.md:270` kept where not
  contradicted); conventions (1 TG per cultural planet, no bombardment of cultural planets; Against discards action
  cards + a note).
- Rules `docs/rules/R67.md` §67.8, `R51.md`; rulings `C_agendas.md`, `R_agenda_phase.md` (`:16` step 3 ends the
  phase). Official hooks in `src/core/hooks/agendas_*.py`.
- **Gap policy (user decision 2026-12-05):** text silent ⇒ closest official ruling, record in `## Decisions for
  review`. A card with no reasonable analogue stays `text-only`.
- Kit `tests/pax_kit.py`; Activity; bot uses the same offers.

## Steps

1. `src/core/hooks/agendas_*.py` — `variant=` registrations; any missing primitive (revote) in `agenda_phase.py`.
2. `tests/test_pax_agendas_1.py` (new) — one `PaxCardCase` per card, every outcome.
3. R51 PAX notes.

## Done when

- The 12 cards `coded`; official agenda tests green.

## QA

During the batch:

```bash
uv run pytest -q tests/test_pax_agendas_1.py tests/test_pax_agendas_0.py tests/test_agenda_phase.py tests/test_pax_literal_guard.py
```

Once at the end:

```bash
uv run pytest -q -n auto --dist worksteal --ignore=tests/engine
uv run ruff check src tests
uv run mypy src tests
uv run python -m src.audit.pax_coverage --write
```

Night lanes as in T-0117. Never push.

## Out of scope

- Ministers and Political Secret (T-0124), laws with tokens (T-0125), heavy cards (T-0126), frontend.

## Decisions for review

1. **Top voter for a non-player outcome (new selector `RESOLVED`).** Classified Document Leak,
   Miscount Disclosed and Publicize Weapon Schematics read "the player who cast the most votes for
   [the elected objective / law / technology]". The elected thing is not a player, so
   `TopVoterQuery(RESOLVED)` names the outcome being resolved (the existing `ELECTED` selector maps
   only to an elected player). The speaker still breaks ties (R67 67.7); the question label uses the
   component's name from the catalog.
2. **Arms Reduction Against is one optional effect.** "May research 1 unit upgrade technology, then
   place 1 dreadnought or 2 cruisers" is read as one "may": the placement offer follows a research
   answer, and a voter with no unit upgrade in their deck gets no offer (nothing to research, so no
   "then"). The placement needs a system that contains only their units (at least one of their
   ships in space) and ships left in reinforcements.
3. **Arms Reduction For** pays 2 TG per dreadnought and 1 per cruiser actually destroyed (2 / 1
   from the card text), rounds the cruiser count **up** and lets each player pick which cruisers
   die (only the count matters for the TG). The top "For" token comes from the reinforcements
   (`command_tokens.gain_from_reinforcements`), so a player with an empty reserve gets nothing.
4. **Clandestine Operations For**: "the player to their left" = the next seat clockwise
   (`seating_order`); the **removing** player picks which pool of that neighbour to take from (the
   card names no pool, the official ruling reads a removal as any pools). "Gains 2 command tokens"
   is the player's split (an offer with the six distributions, filtered by their reserve). The
   speaker token moves before the removals.
5. **Classified Document Leak**: the top voter scores the objective through the normal
   `objectives.score_public` (`ignore_phase=True`, automatic payment); every failure — requirements
   not met, home planets not controlled, or the objective's **original owner** (C_agendas
   classified-document-leaks/4) — draws 2 action cards. The law keeps the official retire-on-discard
   ruling (text silent, ruling kept).
6. **Ixthian Artifact Against** attaches the card to Mecatol Rex
   (`exploration.attach_to_planet` + a global effect that keeps the VP hooks owned). The controller
   gains the point at resolution; losing control costs 1 VP (the control-lost event, the Styx
   pattern); gaining control again pays 1 VP to the new controller (the text's "the player who
   controls Mecatol Rex gains 1"). The roll threshold is 7 (official 6) and still goes through the
   physical table roll (`dice.record_table_roll`).
7. **Judicial Abolishment** becomes a Law. For is a repeating start-of-agenda-phase offer of the
   **speaker** (only when they can pay 6 influence and a law is in play); Against reveals from the
   bottom until a law, puts it into play with the outcome the top "Against" voter picks among that
   law's possible outcomes, and then resolves that law's outcome effect once with the top voter as
   the "speaker" of that resolution. ⚠ The non-law cards revealed on the way go back to the bottom
   of the deck shuffled among themselves (the text is silent here; only New Constitution says
   "shuffle back").
8. **Mutiny**: "the speaker" in the unanimous clause is read after the token moved (the top "For"
   voter). The Against note is one note per "For" voter to the speaker ("must", but a hand with no
   note gives nothing); "the other player who cast the most votes Against" excludes the speaker.
9. **New Constitution**: the revealed law is **not** in play while it is voted on — the revote
   decides whether it enters play (`agenda_phase.schedule_revote(..., new_law=True)`, a marker
   effect, so the Miscount rule "the elected law remains in play" stays untouched). Against: each
   "Against" / abstaining player chooses both the receiver (a "For" voter) and the note; skipped
   when their hand has no promissory note.
10. **Miscount Disclosed** stores the elected law in an effect for the top voter
    (`agenda.vote_modifier` adds 1 vote per player only when the agenda being voted on is that law)
    and drops the effect when that law resolves. The "no laws in play ⇒ discard and reveal another"
    text is read by the existing reveal path from the card text.
11. **Regulated Conscription / Conventions of War**: the "other player with the most industrial /
    cultural planets" is the most such planets excluding the giver, ties in speaker order. The
    deferred exhaust is scheduled per player (GAME scope) and applied at the **next** strategy
    phase start, then removed. The production rule is the same `production.units_per_cost` point the
    official card uses.
12. **Prophecy of Ixth**: the law's value is its **owner**; returning it to the common play area
    sets the value to `"for"` (a law in play, no player owner). Prerequisites of **fighter** unit
    upgrades are ignored while the owner holds it; the hit-redirection uses the existing
    `combat.hits_to_non_fighters` point (the L1Z1X flagship pattern), active only while the owner's
    fighters are in the combat system.
13. **Publicize Weapon Schematics** elects an owned non-faction unit upgrade: a new election kind
    (`owned_unit_upgrade`) so the reveal path can also apply the card's own "no eligible technology
    ⇒ discard and reveal another" text. The elected technology is the law's value; the SUSTAIN
    DAMAGE loss and the prerequisite ignore apply to that unit type for every player; the top
    voter's "gain a unit upgrade of that type" is optional and ignores prerequisites ("gain",
    R_technology).

## Result

### Changed files
- New: `src/core/hooks/agendas_pax_1.py` (the twelve Absol cards, `variant=absol`),
  `tests/test_pax_agendas_1.py` (12 `PaxCardCase`s + 16 direct tests, one per outcome).
- `src/core/agenda_tally.py` (`RESOLVED` selector + the question label reads the elected
  component's name), `src/core/agenda_phase.py` (`owned_unit_upgrade` election kind,
  `schedule_revote(..., new_law=True)` and its marker effect in `continue_agenda`),
  `src/core/card_draw.py` (`return_agendas_to_bottom`), `src/core/hooks/agendas_common.py`
  (`fire_followup`), `src/core/hooks/__init__.py` (module registration).
- Docs: `docs/rules/R51.md` (new §51.8 and the index line about the batches).
- `tests/test_pax_literal_guard.py`: `_ALLOWED` block for the new module — **not committed**
  (the file already carries other lanes' hunks).

### QA (run in this session)
- Batch: `uv run pytest -q tests/test_pax_agendas_1.py tests/test_pax_agendas_0.py
  tests/test_agenda_phase.py tests/test_pax_literal_guard.py` — **72 passed**.
- Official agenda files and the new primitives: `tests/test_agenda_tally.py`,
  `tests/test_agenda_effects.py`, `tests/test_agendas_smoke.py`, `tests/test_agenda_deck_variants.py`,
  `tests/test_reactions_agenda.py`, `tests/test_transaction_agenda.py`, `tests/test_central_points.py`,
  `tests/test_ruling_coverage.py` — green. Also `tests/test_activity.py`,
  `tests/test_pax_catalogue_guard.py`, `tests/test_pax_gate_notes_relics_agendas.py`,
  `tests/test_pax_errata_inherit.py`, `tests/test_variants.py`, `tests/test_timing_emissions.py`,
  `tests/test_rules_links*.py`, `tests/test_docs_numbering.py` — green.
- Full: `uv run pytest -q -n auto --dist worksteal --ignore=tests/engine` — **8270 passed,
  112 skipped, 1 failed**: `test_settle_label_classification` (`reaction_settings.py` label, another
  lane's change, declared out of scope in the ticket).
- `uv run ruff check src tests` — green. `uv run mypy src tests` — green (766 files).
- `uv run python -m src.audit.pax_coverage --write` — the twelve cards report `coded`;
  `docs/PAX_COVERAGE.md` regenerated but **not committed** (the orchestrator owns it).
- Skipped: `tests/engine/` (bot/parity simulation, untouched) and the frontend checks (backend-only
  ticket). No new route, so no server-restart note.

### Commit / lane notes
- Committed locally with only this ticket's files; nothing pushed.
- Left uncommitted: `tests/test_pax_literal_guard.py` (foreign hunks + this ticket's block),
  `docs/PAX_COVERAGE.md` (generated).
- `src/core/hooks/agendas_pax.py` (T-0122) is untouched; the new module reuses
  `agenda_tally` / `agendas_common` instead of copying helpers, and the official Ixthian research /
  losses steps are re-registered (not copied) for the Absol version.

### Open questions
- Arms Reduction Against: is "may research …, then place …" really one "may" (no research ⇒ no
  placement), or should the placement stand alone?
- Judicial Abolishment Against: the text is silent about the non-law cards revealed while looking
  for a law; they currently go back to the bottom of the deck shuffled among themselves.
- Prophecy of Ixth "common play area" is modelled as the law in play whose value is not a player
  (`"for"`); a future law-token/attachment model (T-0125) may want an explicit seat value.

