---
id: T-0414
title: PAX rules record the user's 2026-12-12 decisions on ten conflicting points
status: done
owner: scribe
scope: rules
created: 2026-12-12
---

## Goal

The Rules browser shows, for ten PAX points where the carried-over ruling and the PAX card text disagreed, the
rule the user decided on 2026-12-12 - so the tests (T-0415) and the code agree with what players read.

## Context

- Format: `docs/rules_pax/README.md:22-65`. Point ids are POSITIONAL (`<file>/<slug>/<index>`, `:57-59`):
  **rewrite each point in place, never delete or insert**, or every later id in that section shifts.
- A rewritten point becomes class `[U]` with `src` = `card <category>/<id>; user 2026-12-12` (keep the existing
  `ticket` token if there is one; drop the `tirules` token when the point no longer follows that ruling).
- Style: humanizer register, short plain sentences, no dashes (`README.md:41-45`).
- User decisions 2026-12-12 (card texts quoted in the director session; all from `assets/data/**/black_spectrum.json`
  or `absol.json`):

| Point | File:line | New rule (meaning to keep, wording yours) |
|---|---|---|
| `C_leaders/dannel-of-the-tenth/7` | `docs/rules_pax/C_leaders.md:118-119` | Mallice is a legendary planet, so infantry cannot be committed to it (card: "non-home, non-legendary planets"). |
| `C_leaders/t-ro/5` | `docs/rules_pax/C_leaders.md:372-374` | Infantry has no component limit, so T'ro always places 2 infantry and never takes them from the board. |
| `C_units/moll-terminus/6` | `docs/rules_pax/C_units.md:163-164` | Under PAX, Direct Hit names ground forces, so a mech that uses SUSTAIN DAMAGE can be destroyed by it. |
| `C_units/valkyrie-exoskeleton/3` | `docs/rules_pax/C_units.md:198-199` | Same as the row above. |
| `C_technology/lazax-gate-folding/1` | `docs/rules_pax/C_technology.md:459` | The PAX card has no wormhole clause, so other players gain no DSC, retreat or Dimensional Splicer use from it. |
| `C_technology/bioplasmosis/2` | `docs/rules_pax/C_technology.md:370` | The PAX ACTION moves ground forces and structures, so it can move a Letani Behemoth (removing and placing is not transport). |
| `C_technology/spatial-conduit-cylinders/1` | `docs/rules_pax/C_technology.md:448` | Align with the PAX reading already at `:454` (no unit needed in the activated system; usable after any player's activation). Class `[C]`, `src` `card technologies/bsp_scc; ticket T-0390` - not a user decision. |
| `C_action_cards/tactical-bombardment/3` | `docs/rules_pax/C_action_cards.md:156` | Each hit exhausts 1 ready planet of another player in the system; the player of the card chooses which planets. |
| `C_action_cards/tactical-bombardment/5` | `docs/rules_pax/C_action_cards.md:160` | The card's player assigns each hit to a planet, and that choice is binding: the owner exhausts exactly those planets (the owner chooses nothing). |
| `C_agendas/economic-equality/1` | `docs/rules_pax/C_agendas.md:220` | Under PAX the For outcome gives no trade goods, so it opens no Pillage window. |

- `C_agendas/emergency-session/6` (`C_agendas.md:669`) stays as written - the user confirmed it; code follows in T-0416.
- Also update `docs/rules/R53.md` if it restates the Tactical Bombardment chooser (grep "Tactical Bombardment").

## Steps

1. `docs/rules_pax/C_leaders.md`, `docs/rules_pax/C_units.md`, `docs/rules_pax/C_technology.md`,
   `docs/rules_pax/C_action_cards.md`, `docs/rules_pax/C_agendas.md` - rewrite the ten points in place as above.
2. `docs/rules/R53.md` - only if it states the old Tactical Bombardment chooser.
3. Do not touch tests or `tests/pax_rulings_status.json`.

## Done when

- Ten points rewritten in place; no point count change in any section; guards green.

## QA

```bash
uv run pytest -q tests/test_pax_ruling_coverage.py tests/test_tickets.py
uv run python -m tests.rulings C_units
```

## Out of scope

- Tests (T-0415), code (T-0416), any other point.

## Result

Rewrote the ten points in place with the user's 2026-12-12 decisions. No point was inserted or deleted, so no
later id shifted. Nine points are now class `[U]` with `user 2026-12-12` in `src` (the two Tactical Bombardment
points keep their `ticket T-0115` token). `C_technology/spatial-conduit-cylinders/1` is now class `[C]` with
`src` `card technologies/bsp_scc; ticket T-0390`, aligned with the PAX reading already in that section.

Files changed:

- `docs/rules_pax/C_leaders.md`: `dannel-of-the-tenth/7`, `t-ro/5`.
- `docs/rules_pax/C_units.md`: `moll-terminus/6`, `valkyrie-exoskeleton/3`.
- `docs/rules_pax/C_technology.md`: `lazax-gate-folding/1`, `bioplasmosis/2`, `spatial-conduit-cylinders/1`.
- `docs/rules_pax/C_action_cards.md`: `tactical-bombardment/3`, `tactical-bombardment/5`.
- `docs/rules_pax/C_agendas.md`: `economic-equality/1`.
- `docs/rules/R53.md`: the Tactical Bombardment entry no longer says the planet's owner assigns the hits. It
  now says the player of the card chooses, the choice is binding, and the owner chooses nothing (user decision
  2026-12-12).

QA run as specified, both green:

```text
uv run pytest -q tests/test_pax_ruling_coverage.py tests/test_tickets.py
11 passed in 1.62s

uv run python -m tests.rulings C_units
exit 0 (preview printed)
```

No test file, `tests/pax_rulings_status.json`, or code was touched.
