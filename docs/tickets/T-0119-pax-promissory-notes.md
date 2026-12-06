---
id: T-0119
title: Code the 15 PAX promissory notes
status: open
owner: builder
scope: backend
created: 2026-12-05
---

## Goal

In a PAX game the 15 Black Spectrum promissory notes pop up for their holder at the PAX window, resolve by the PAX
text and return as the text says, for the player and the bot, while an official game is unchanged: Antivirus,
Creuss IFF, Fires of the Gashlai, Gift of Prescience, Malevolency, Military Support, Political Favor, Promise of
Protection, Ragh's Call, Spy Net, Strike Wing Ambuscade, Support for the Throne, Tekklar Legion, Trade Convoys,
War Funding.

## Context

- Cards: bsp_antivirus, bsp_iff, bsp_fires, bsp_gift, bsp_malevolency, bsp_ms, bsp_favor, bsp_pop, bsp_ragh,
  bsp_spynet, bsp_ambuscade, `<color>_bsp_sftt`, bsp_tekklar, bsp_convoys, bsp_war_funding. Text
  `assets/data/promissory_notes/black_spectrum.json:3-151`; mapping `assets/config/pax.json:148-165`.
- Gate: a note without a `variant=` registration is inert (`promissory_play.py:295`); `inherit_official` empty.
- **Shared mechanics first:** (a) variant window override for notes — timing is parsed from the first clause
  (`promissory_play.py:281-289`), which gives `bsp_gift` the wrong window; `_ANY_SUBJECT` (~52) is not
  variant-scoped; (b) note control tokens for Support for the Throne (`game_state.py:800` stores ids only) — token
  after Score Objectives, 1 VP per token, all lost on activation / elimination; (c) combat-round action-card ban
  (`action_cards.py:95`, `Duration.COMBAT_ROUND` `game_events.py:52`) — Antivirus; (d) "ignore all prerequisites of
  one technology" allowance (`technology.py:417,505` count per skip) — Fires; (e) production-time reduction prompt
  before cost (`production.py:1341` vs window `:1365`) — Trade Convoys; (f) produce 1 ship outside an active system
  (`production.py:314`) — Political Favor; (g) relocate your own space dock (Ragh's Call); forced opponent ship
  removal + same-type placement (Promise of Protection).
- Rulings report (2026-12-05), reuse per note: antivirus `nekro.py:899,913,927` (`F_nekro.md:45-53`); iff
  `ghost.py:461,259,283,272` (`F_creuss.md:24-31`); fires `muaat.py:608` (`F_muaat.md:13-16`); gift
  `naalu.py:135,161,170,173` (`F_naalu.md:25-27`, Class C combo T-0107 `naalu.py:132`); malevolency
  `firmament.py:1298-1343` (`F_firmament.md:31-33`, back to the revealer's hand, `R67.md:172`); ms
  `sol.py:369-391`, `strategic_action.py:178,713`; favor `xxcha.py:273`, prediction `keleres.py:1019-1035`; pop
  `mentak.py:335` (`:229` gated off by T-0107); ragh `saar.py:794-819`; spynet `yssaril.py:659-684`,
  `SPY_NET_PICK` (~85; exactly 2 shown, 1 taken, 1 discarded); ambuscade `argent.py:479-511`; sftt
  `promissory_generic.py:105,117-157`, `objectives.py:341,345` (`C_promissory_notes` support-for-the-throne/1-8.1,
  `R67.md:122` D1; Class C combo Winnu Imperator `winnu.py:646-650`); tekklar `sardakk.py:247-272`; convoys
  `hacan.py:136,162`, `production.py:1365`; war_funding `letnev.py:334-362`.
- Rules `docs/rules/R67.md` §67.8; rulings `docs/rules_tirules/C_promissory_notes.md` + the F_ files above.
- **Gap policy (user decision 2026-12-05):** text silent ⇒ closest official ruling, record in `## Decisions for
  review`. Report's open readings and fallbacks: sftt which copy / mutual exchange (support-for-the-throne/7, 7.1);
  convoys commodity cap applies (official commodity rules), reduction before orders; ragh — structure limits apply,
  the player picks the dock; fires — only a real research (not gaining without research); antivirus — the holder's
  own cards are unaffected; gift — holder is highest initiative ⇒ `F_naalu.md:27`; pop — no cruiser/destroyer on
  the board ⇒ nothing happens. **User decision 2026-12-06:** Support for the Throne vs VP lost to Absol agendas —
  a VP lost to an agenda is a plain VP loss and never touches the tokens on Support for the Throne; when the note is
  later returned, its holder still loses VP equal to the tokens on it. A card with no reasonable analogue stays
  `text-only`.
- Every note pops up automatically (`AGENTS.md` "Every player-usable component"), Activity entries, API flow in
  `tests/factions/test_flows_<faction>.py` (guard `test_flow_coverage.py`). Kit `tests/pax_kit.py`.

## Steps

1. `src/core/promissory_play.py` — variant window override; note control tokens; the other shared mechanics in
   their central modules.
2. Faction hooks / `promissory_generic.py` — PAX registrations for the 15 notes.
3. `tests/test_pax_promissory_notes.py` (new) — one `PaxCardCase` per note; flows.
4. R67 PAX entries.

## Done when

- Coded notes show `coded`; official promissory tests green.

## QA

During the batch:

```bash
uv run pytest -q tests/test_pax_promissory_notes.py tests/test_promissory_play.py tests/factions -k "nekro or ghost or muaat or naalu or firmament or sol or xxcha or mentak or saar or yssaril or argent or sardakk or hacan or letnev" tests/test_pax_literal_guard.py
```

Once at the end:

```bash
uv run pytest -q -n auto --dist worksteal --ignore=tests/engine
uv run ruff check src tests
uv run mypy src tests
uv run python -m src.audit.pax_coverage --write
```

Night lanes as in T-0117 (shared faction files: leave files with foreign hunks uncommitted, list them). Never push.

## Out of scope

- Absol's Political Secret (agenda batch), the Alliance notes (reminders, T-0117), frontend.

## Decisions for review
