---
id: T-0114
title: Code the 14 PAX faction technologies
status: review
owner: builder
scope: backend
created: 2026-12-05
---

## Goal

In a PAX game the Black Spectrum faction technologies work by their PAX text, offers popping up for the player and
the bot, while an official game is unchanged: Bioplasmosis (Arborec), Production Biomes (Hacan), Yin Spinner and
Impulse Core (Yin), Instinct Training (Xxcha), L4 Disruptors (Letnev), Inheritance Systems (L1Z1X), Spatial
Conduit Cylinders (Jol-Nar), Lazax Gate Folding and Hegemonic Trade Policy (Winnu), Valkyrie Particle Weave
(Sardakk N'orr), Magmus Reactor (Muaat), Dimensional Splicer (Creuss), Aerie Hololattice (Argent).

## Context

- Cards: bsp_bio, bsp_pm, bsp_yso, bsp_ic, bsp_it, bsp_l4, bsp_is, bsp_scc, bsp_lgf, bsp_htp, bsp_vpw, bsp_mr,
  bsp_ds, bsp_ah. Text: `assets/data/technologies/black_spectrum.json` vs the official files.
- Baseline and registration API as in T-0110 `## Context` (`inherit_official` empty; `variant=` registration;
  `tech_effects.register_contexts(..., variant="black_spectrum")` or no window).
- Rulings report (2026-12-05) — work in this order:
  - A, re-registration only: pm (`hacan.py:259-279`; 3 TG, no strategy token), it (`xxcha.py:301-346`; no strategy
    token), htp (`winnu.py:385-416`; text identical ⇒ inherit with empty delta).
  - B, official + one delta on an existing hook: yso (`yin.py:419-478` + commodities as resources when researching,
    `payment.commodities_as_trade_goods` `rules_hooks.py:83`, `economy.py:170-191`); is (`l1z1x.py:286-297`,
    `technology.py:727` `grant_technology`, `PLANET_CONTROL_GAINED`); vpw (`sardakk.py:157-158`,
    `battle_rerolls.py:117`; clause 1 = re-timed G'hom Sek'kus, `F_norr.md:36-52`, `invasion.commit_from_planets`
    `invasion.py:167`); mr (`muaat.py:249-281` + commodity after placing units in/adjacent to a supernova,
    `unit.placed`).
  - C, new mechanics: l4 (new effect, `payment.trade_goods_spent` `rules_hooks.py:487`); ic (`yin.py:378-416`;
    hits into an adjacent system outside combat — no hook today, `battle.py:255` needs `ActiveCombat`); scc
    (`jolnar.py:226-258`; `movement.unit_extra_adjacent` `rules_hooks.py:451`); lgf (`winnu.py:310-350`;
    `movement.extra_adjacent` + ACTION resolving an invasion, custodians token); ah (`argent.py:226-242`,
    `movement.passage_blocked`, `movement.ignore_own_command_token` `rules_hooks.py:191`); ds (`ghost.py:304-409`;
    `ceil(wormholes/2)` hits, `board_graph.wormholes_at`); bio (`arborec.py:248-260`; production cost −1 via
    `production.cost`, ACTION moves ground forces and structures, `movement.structures_transported`).
- Rulings that the PAX text overrides (write a PAX note in R62 for the card, §67.8 point 1): `F_creuss.md:36` (one
  hit) vs PAX ds; `F_jol_nar.md:37-39` vs PAX scc (per-unit adjacency, any activation); `F_winnu.md:35` (no
  Mecatol ⇒ no ACTION) — PAX lgf text is silent ⇒ the official ruling stays unless the PAX text contradicts it;
  `F_arborec.md:30` (Letani Behemoth cannot move) — keep it for bio; the PAX mech is a later batch.
- Class C combos (T-0107) next to this batch: Scepter of Emelpar + PAX Magmus (`planets_legendary.py:427`,
  `F_muaat.md:46`) and Winnu Imperator breakthrough vs `*_sftt` (`winnu.py:646-650`) — test both or record why not.
- **Gap policy (user decision 2026-12-05):** text silent ⇒ closest official rule / ruling of the official card,
  record in `## Decisions for review` (open from the report: l4 per payment vs per TG pair and opponent-caused
  spends; scc which units; lgf token "not held", where the infantry land; bio per order vs per system; ic who
  assigns the hits and SUSTAIN; ds who picks per hit; ah how "unless you allow it" is asked — use the existing
  allow/deny offer pattern if one exists, otherwise ask per move; is "gain" does not remove the tech from its owner,
  unit upgrades excluded unless the text includes them). A card with no reasonable analogue: leave it `text-only`,
  explain in `## Result`, finish the rest.
- Every player choice is an offer for the player and the bot; Activity entry; API scenario in
  `tests/factions/test_flows_<faction>.py` for each faction touched (guard `test_flow_coverage.py`). Kit
  `tests/pax_kit.py`.

## Steps

1. Group A, then B, then C in `src/core/hooks/factions/*.py` (+ the named core hook points only where missing).
2. `src/core/tech_effects.py` — PAX contexts.
3. `tests/test_pax_tech_faction.py` (new) — one `PaxCardCase` per card; flow scenarios per faction.
4. `docs/rules/R62.md` PAX notes.

## Done when

- The coded cards show `coded`; every coded card has a `PaxCardCase`; official faction tests green.

## QA

During the batch:

```bash
uv run pytest -q tests/test_pax_tech_faction.py tests/factions -k "arborec or hacan or yin or xxcha or letnev or l1z1x or jolnar or winnu or sardakk or muaat or ghost or argent" tests/test_pax_literal_guard.py
```

Once at the end:

```bash
uv run pytest -q -n auto --dist worksteal --ignore=tests/engine
uv run ruff check src tests
uv run mypy src tests
uv run python -m src.audit.pax_coverage --write
```

Night lanes as in T-0110: commit only this ticket's files, not `docs/PAX_COVERAGE.md`; never push.

## Out of scope

- Generic techs (T-0110/T-0111), capture (T-0112), docks (T-0113), mechs, leaders, frontend.

## Decisions for review
- **l4**: the text says "2 or more trade goods" without saying per payment. Read as ONE spend (a payment of 4 trade goods is one spend, two spends of 1+1 give nothing). Only trade goods paid as a COST trigger it (`economy.spend_trade_goods`, `taken=True` = a gift in a transaction is not a spend); commodities spent as trade goods do not count. New PERSISTENT point `payment.trade_goods_paid` (the existing `payment.trade_goods_spent` is asked of the commodity LENDER only, so it could not serve).
- **scc**: the PAX wording "treat each of your unit as if they were adjacent to systems that contain your structures" is read as: a system with the owner's units is adjacent to every system with the owner's structures (not: the active system is adjacent to everything). It may be used after ANY player's activation (text), even though only the owner's own movement uses the adjacency.
- **lgf**: "place 1 more if you don't have custodians token" is read (user decision 2026-12-06) as "the Winnu player does not hold the token": 2 infantry when the Winnu hold it, 3 when the token is still on Mecatol Rex OR another player holds it (the holder is read before the removal below hands the token over; the numbers come from the card text). With the token still on Mecatol the ACTION still has to remove it (6 influence, R 52) before committing; the PAX text drops only the control requirement (F_winnu 2.1).
- **bio**: "a path of adjacent systems containing your units" uses the movement adjacency layer (`board_graph.neighbors_for_player`), so wormholes count as adjacency. The ACTION moves structures and ground forces alike but never to a space area; control is recomputed on every touched planet.
- **ic**: the hits are assigned by the target player (normal hit-assignment rule: the owner of the hit units assigns), constrained to non-fighter ships while such ships can take them; SUSTAIN DAMAGE is theirs. "Then, you may produce a number of infantry in your home system" is read as a FREE placement from reinforcements (Arborec Mitosis / Yin Spinner reading of "produce"), on one planet the player controls in the home system, up to the number of destroyed ships. A production grant would need PRODUCTION and resources the text does not mention.
- **ds**: "Assign these hits to your opponent's ships" is read (user decision 2026-12-06, replaces the "untyped, opponent assigns" reading) as: the Creuss player assigns each hit to an exact opponent ship, as on the official card (one `targetN` choice per hit; the official assignment path `_assign_splicer_hit` / `battle.add_start_hits(chooser=...)` is shared). SUSTAIN DAMAGE stays the hit unit owner's choice in the ASSIGN step. Known limit of the shared machinery: `hit_targets` keeps one entry per victim, so hits on different ship types merge into one typed requirement (the defender picks within those types).
- **ah**: "unless you allow it" uses the existing allow/deny offer pattern (`SYSTEM_ACTIVATED` after another player's activation, one allow per mover per tactical action, `technologies:ah:pax_allow`), modelled on PAX Sai Seravus. The move-out clause is a PERMIT on `movement.ignore_own_command_token` whose context now carries the source system (the hook checks that THAT system has both a structure and a token).
- **is**: "gain 1 non-faction technology owned by that player" GAINS a copy (never removes it from the owner) and excludes unit upgrades (the text does not include them). The window is `Planet Control Gained` WHEN, before L1Z1X Assimilate replaces the structures; the answer therefore reads the planet's previous controller from the window context, not the live structures.
- **mr**: the commodity clause is offered once per action (a production places its orders in several `UNIT_PLACED` calls, and the clause is "after you place 1 or more units"). Two separate placements in one action still give one commodity.
- **vpw**: clause 1 reuses the G'hom Sek'kus source set (planets in the active system and adjacent systems without the owner's command token), destinations = planets in the active system, and adds the same rift roll; the card is NOT exhausted (the text has no exhaust). The window is open during the invasion's Commit Ground Forces step after the first commit.
- **yso**: "spend resources to research" is gated by a payment purpose (`spend_scope.research`, set by `technology.pay_research` and by the research form), so Yin commodities never become trade goods in another payment. Only the standard research payments are covered; research forms of action cards that build their inputs without `research_view` get no toggle (no card gap).
- **outside-combat hits**: the engine has no general "hits outside a combat" window; IC uses the Sh'val path (`combat_units` / `plan_losses` / `apply_losses`), DS uses the start-of-combat hits. Both are real assignment paths (SUSTAIN DAMAGE windows included).

## Result

Status `review`. This commit (`git log -1 --stat` on the T-0114 message) holds the whole block. All 14 cards are `coded` (`variants.pax_component_status` for each `technologies:<id>` in the PAX registry).

Changed files (all were clean before this block):

- `src/core/hooks/factions/arborec.py` (bio: cost hook + ACTION), `argent.py` (ah: allow offer, block, move-out), `ghost.py` (ds), `hacan.py` (pm), `jolnar.py` (scc), `l1z1x.py` (is), `letnev.py` (l4), `muaat.py` (mr), `sardakk.py` (vpw), `winnu.py` (lgf, htp), `xxcha.py` (it), `yin.py` (yso, ic).
- `src/core/hooks/technologies_pax.py` (window badges for the 14).
- `src/core/rules_hooks.py` (new PERSISTENT point `payment.trade_goods_paid`), `src/core/economy.py` (runs it for the spender), `src/core/spend_scope.py` (payment purpose `research`), `src/core/technology.py` (research payment in that scope), `src/core/strategy_cards/technology.py` (research form commodities), `src/core/movement.py` + `src/core/movement_paths.py` (the ignore-own-CC permit now carries the source system).
- `tests/test_pax_tech_faction.py` (new: 14 `PaxCardCase`s), `tests/factions/test_flows_argent.py`, `test_flows_l1z1x.py`, `test_flows_muaat.py`, `test_flows_winnu.py` (`@covers` for the four components the flow guard requires), `tests/test_pax_literal_guard.py` (`_T0114` table merged over `_ALLOWED` - the shared file keeps the other lane's entries), `docs/rules/R62.md` (§62.31).

QA (run in this session):

- `uv run pytest -q tests/test_pax_tech_faction.py` - 14 passed.
- Batch command from the ticket (`tests/test_pax_tech_faction.py tests/factions -k "arborec or ... or argent" tests/test_pax_literal_guard.py`) - 734 passed, 1083 deselected. NOTE: the `-k` filter deselects every test of the literal guard, so it is run separately.
- `uv run pytest -q tests/test_pax_literal_guard.py` - 12 passed.
- `uv run pytest -q tests/factions/test_flow_coverage.py` with the four flow files - passed (52 passed together with the cases).
- `uv run ruff check` on all changed files - clean.
- `uv run mypy` on the changed source files and the new test - clean.

Skipped / not run:

- The full non-engine suite, `ruff check src tests` and `mypy src tests`: another lane was editing the tree at the time (its new modules failed to import mid-write), so only the targeted runs above were made.
- No frontend change (no new Activity fact), so no frontend QA.
- Flow scenarios were added only for the four components `test_flow_coverage.py` demands (ah/is/mr/lgf); the other cards' player-visible paths are the `PaxCardCase`s (see the decisions).


### Review fixes

Round after the review of commit `5a3d1445` (13 findings) plus two user decisions of 2026-12-06 (see "Decisions for review": lgf, ds).

- **l4**: a gift is not a spend: `economy.spend_trade_goods(..., spent=False)` from `give_to_player`; numbers from the card text (`card_amounts.technology_amount`); Activity note on the gain.
- **htp**: PAX card has no exhaust: `hegemonic_trade_policy_pax` (no `exhaust_technology`, no readiness check), badge `exhausts=False`.
- **lgf**: extra infantry whenever the Winnu do not hold the Custodians token (holder read before the removal); counts from the card text.
- **ds**: the Creuss player assigns every hit (`target1..N` choices, shared `_assign_splicer_hit` with the official card, `chooser=player`).
- **bio**: movement adjacency (`neighbors_for_player`), central `unit_ops.transfer_units`, mechs included.
- **is**: answer owners = live foreign-structure owners + previous controller + coexisting players.
- **mr**: once-per-action marker scoped to the tactical action (turn outside one) instead of `actions_this_turn`; Activity note.
- **ic**: ship limit from the card text. **pm**: both numbers from the card text.
- **ah** (movement): `route_cargo` evaluates the ignore-own-token permit per route position.
- Hook points `POINT_CAPACITY_SYSTEM_BONUS` and `POINT_TACTICAL_ACTIVATE_OWN_TOKEN_NORMAL` (already in HEAD) stay; no new point was added.
- Tests: `tests/test_pax_tech_faction.py` (htp no exhaust, L4 gift, Scepter + Magmus, Imperator + `*_sftt`, Magmus per action, bio mech/structure, lgf three token states, ds assignment by the Creuss player); API flows in `test_flows_{arborec,hacan,xxcha,jolnar,yin,ghost,sardakk,winnu}.py`; `_T0114` table of `tests/test_pax_literal_guard.py` updated. The flows for pm/vpw/htp carry no `@covers` (those cards are not "interactive components" for `test_flow_coverage.py`, which rejects unknown keys).
- QA run in this session: `uv run pytest -q tests/test_pax_tech_faction.py tests/factions -k "arborec or ... or argent"` 743 passed; `tests/test_pax_tech_faction.py` 21 passed; `ruff check src tests` clean; `mypy src tests` clean (776 files); `tests/test_activity.py`, `tests/test_transaction*.py`, `tests/factions/test_flow_coverage.py` green; full non-engine suite: 8461 passed, 5 failed, ALL five caused by uncommitted T-0125 work in the shared tree (`law_tokens.py`, `agendas_pax_3.py`, agenda files: literal guard classification of law ids, hardcoded-data glob, settle label `agenda:law-token:`, `regulations` text parse, absol deck) - none touches a T-0114 file or entry. The literal guard has no T-0114 problem left.
- Open: `battle.hit_targets` keeps one entry per victim, so Splicer hits on different ship types merge into one typed requirement (the defender picks within those types); same-ship hits are exact.