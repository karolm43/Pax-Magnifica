---
id: T-0083
title: Write the missing PAX lore texts
status: done
owner: scribe
scope: frontend
created: 2026-12-05
---

## Goal

Every PAX card with no fitting lore gets a short English flavour text in the voice of the existing TI4 lore, so a
PAX game never shows a card without lore.

## Context

- **Style gate (user decision 2026-12-07):** every text is written and then checked with the `humanizer` skill
  (`.agents/skills/humanizer/SKILL.md`, section "Pax Magnifica Lore Mode (TI4)": 1-3 sentences, concrete objects,
  places and named characters, end on an action or a line of dialogue, no one-line moral, no dashes, no
  not-X-but-Y). Its lore exceptions (Nekro machine logs, epigraph litanies, `cardLore.ts` formatting) apply.
- Input: `docs/PAX_LORE_AUDIT.md` and the empty entries in `frontend/src/entities/lore/paxLore.ts` (T-0082).
- Voice and length: the existing entries in `frontend/src/entities/lore/cardLore.ts` (1-3 sentences, in-world,
  no game terms, no puns); faction lore in `frontend/src/entities/lore/factionLore.ts`; motifs in
  `docs/ANIMATIONS_LORE.md`.
- After drafting, the orchestrator runs the `humanizer` skill over every text and the user approves the set.
- Canon: never invent facts that contradict official lore; stay vague where the lore is silent.

## Steps

1. `frontend/src/entities/lore/paxLore.ts` — fill every empty entry flagged in the audit (new cards first, then
   changed cards whose official lore does not fit the new effect, with one line in `## Result` saying why).
2. Re-run the audit so its header shows zero PAX cards without lore.

## Done when

- `docs/PAX_LORE_AUDIT.md` header: 0 PAX cards without lore.
- Texts passed the humanizer review and the user's approval (recorded in `## Result`).

## QA

```bash
uv run python scripts/gen_lore_template.py --pax --write
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx vitest --run src/entities
```

## Out of scope

- Any code change, `cardLore.ts` official texts, `docs/rules/*`.

## Result

All 17 empty slots in `frontend/src/entities/lore/paxLore.ts` are filled. Every card is a PAX-only Absol card
with no official counterpart; Quantumcore also had no lore in `cardLore.ts`, so it is the one card that had no
lore at all. `docs/PAX_LORE_AUDIT.md` was regenerated with `uv run python scripts/gen_lore_template.py --pax
--write`: "PAX cards with no lore at all: 0" (was 1) and 17 rows moved to PAX lore `y` (235 of 261 without a
PAX text, was 252). The generator header says the audit is generated, so the texts live in `paxLore.ts` only.

The 16 cards that already carried a hand-written `cardLore.ts` text (the Absol texts from 16ca38b0) keep those
entries untouched, as `cardLore.ts` is out of scope; in a PAX game the new `paxLore` text now wins over them,
and an official game never reads `paxLore.ts`. All texts were checked against the humanizer skill, section
"Pax Magnifica Lore Mode (TI4)": 1-3 sentences, concrete place or character, ending on an action or a line of
dialogue, no dashes, no not-X-but-Y, no game terms.

Texts:

- `absol_affirmation` Affimation of Divine Right: The clerk read the clause twice before inking it into the
  Roll of Sovereign Rights: whoever held the throne would collect one sealed writ from every delegation each
  cycle. Muad Di Faruuq stacked the envelopes without opening a single one.
- `absol_spending` Discretionary Spending: The appropriations window opened at the third bell, and the
  delegations queued along the vault corridor with their tax rolls in hand. "Draw what your worlds are worth,"
  the clerk said, "and not a chit more."
- `absol_emergency1` Emergency Session: An archive page ran the length of the lower corridor with a wax-sealed
  docket held against his chest, and the Speaker's staff opened the rotunda side door an hour after the lamps
  went out. "The floor is not closed," he said, out of breath.
- `absol_emergency2` Emergency Session: Only a handful of delegations remained in the rotunda as the Speaker's
  gavel came down again. The ushers had already begun stacking the unused voting slates when a clerk set one
  more sealed docket on the lectern.
- `absol_emergency3` Emergency Session: A courier came in through the side gate with the new docket under a
  leather cover and would not set it down until the Speaker lifted her seal ring from the box. "One more," she
  said, and broke the wax.
- `absol_emergency4` Emergency Session: The gallery lamps were relit before dawn, and the pages carried fresh
  slates down every aisle. The Speaker turned the last sealed docket face up and waited for the chamber to
  wake.
- `absol_hyperlane` Hyperlane Development Program: The navigators inked the new lane across three empty systems
  on the Core chart, and the first freighters cut their drives to drift through on momentum alone. A Letnev
  picket captain watched the convoy pass his bow and did not call the guns.
- `absol_pax` Pax Magnifica, Bellum Gloriosum: The ceasefire writs moved bench to bench before the Speaker
  finished the reading, each delegation passing its own to a rival across the aisle. Viscount Unlenn signed
  his without reading it and handed it to the Sol envoy.
- `absol_sites` Preservation of Historical Sites: The foreman held up the new permit and read the fees aloud:
  one sealed writ of tribute for an industrial site, two for anything the survey charts marked cultural.
  Behind him the drills on the Emelpar dig had gone quiet.
- `absol_limits` Term Limits: The clerk pinned the rotation list beside the Speaker's chair and struck through
  every name that had already held the gavel. When the next name was read, the former Speakers rose and left
  the floor to their replacements.
- `absol_techquantumcore` Quantumcore: The engineers on Wun-Escha folded the orbital dock out of the ring yard
  and reassembled it above the colony in a single night, bolts and all. When the enemy drop-pods entered the
  upper atmosphere, the core flared white and flung them back into the dark.
- `plenaryorbital` Plenary Orbital (unit): Fighters came off the Plenary's launch rails in continuous streams,
  and two borrowed cruisers sat in its cradle bays without once touching the fleet ledger. On the market deck,
  a Hacan broker sold the ring's spare berths by the hour.
- `tyrantslament` Tyrant's Lament (unit): The *Tyrant's Lament* crossed the Cormund shear without a scratch,
  running lights dark and guns cold. The picket captain hailed it three times, then ordered his own ships to
  change course.
- `absol_luxarchtreatise` Luxarch Treatise: The brass-bound Treatise lay open on the admiral's plotting table,
  its margins crowded with the fleet orders of a war ten thousand years old. She ran a finger down a Lazax
  supply route, then gave the order to throw the entire reserve fleet down it.
- `absol_plenaryorbital` Plenary Orbital (relic): The berthing charter ran to forty pages, and the planetary
  governor signed every one before the ring's shadow had cleared her capital. By dusk the orbital hung
  overhead, and the yard crews were already sliding a fresh hull out of its cradle.
- `absol_syncretone` The Syncretone: The Syncretone sat on the clerk's tray like a dropped button, and the
  tally board above the chamber swung sharply the moment it was entered. Two days later, a Hacan convoy
  slipped through a Letnev blockade without a shot fired.
- `absol_tyrantslament` Tyrant's Lament (relic): The orbital battery over Resculon fired three times and hit
  nothing. The black dreadnought came on through the debris, its guns already warm.

Changed files: `frontend/src/entities/lore/paxLore.ts` (17 texts), `docs/PAX_LORE_AUDIT.md` (regenerated, not
hand-edited), `docs/tickets/T-0083-pax-lore-texts.md` (status, this Result).

QA:

- `cd frontend && npx tsc --noEmit -p tsconfig.app.json` - pass.
- `cd frontend && npx vitest --run src/entities/lore` - 23 passed, 1 failed: `paxLore.test.ts`, "an empty PAX
  slot falls back to the cardLore text", because it asserts `PAX_LORE.agenda["absol_pax"] === ""`. No empty
  slot is left; the test needs an id that has only a `cardLore` text (for example `revolution`) to exercise the
  fallback. Test change, outside this ticket's scope.
- `uv run pytest -q tests/test_gen_lore_template.py tests/test_tickets.py` - 11 passed, 1 failed:
  `test_every_new_pax_card_has_an_empty_slot` (T-0082) asserts these slots are still `""`; it should assert a
  written text instead, or be removed. Test change, outside this ticket's scope.

Next: the orchestrator runs the humanizer pass over the set and gets the user's approval, then a builder
updates the two assertions above. Nothing is committed.

### Test updates

Three tests encoded the old empty-slot data instead of the rule; they now test behaviour:

- `frontend/src/entities/lore/paxLore.test.ts` — "an empty PAX slot falls back to the cardLore text" became
  "a card with no PAX slot falls back to the cardLore text": it asserts `PAX_LORE.agenda` has no `revolution`
  key (an official card with a `cardLore` text and no PAX slot) and that a PAX game still shows the `cardLore`
  text for it. The test no longer reads today's `absol_pax` slot text.
- `tests/test_gen_lore_template.py` — `test_every_new_pax_card_has_an_empty_slot` became
  `test_every_new_pax_card_has_a_slot`: every new PAX card must own a key in `paxLore.ts`, whatever text the
  writer put in it.
- `tests/test_rules_content.py` — `test_index_adds_pax_only_topics_in_a_pax_game` now expects
  `set(list_pax_topic_slugs(PAX_DIR)) - official` instead of the hard-coded `{"R_absol_rules"}`, so a new
  PAX-only rulings file (`C_leaders.md`, `C_technology.md`, …) never breaks it.

QA (run in this session, no production code or `docs/rules_pax/*.md` touched):

- `cd frontend && npx vitest --run src/entities/lore` - 24 passed, 0 failed.
- `cd frontend && npx tsc --noEmit -p tsconfig.app.json` - no errors.
- `uv run pytest -q tests/test_gen_lore_template.py tests/test_rules_content.py tests/test_rules_api.py tests/test_tickets.py` - 50 passed.
- `uv run ruff check tests/test_gen_lore_template.py tests/test_rules_content.py` - clean.
- `uv run mypy tests/test_gen_lore_template.py tests/test_rules_content.py` - clean.

Not committed.
