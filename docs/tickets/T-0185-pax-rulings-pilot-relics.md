---
id: T-0185
title: PAX rulings pilot - relics and relic units
status: done
owner: rulings
scope: rules
created: 2026-12-07
---

## Goal

A PAX game has written rulings for every PAX relic, including the relic units Tyrant's Lament and Plenary
Orbital, the same way an official game has tirules. Pilot of the PAX rulings corpus: DeepSeek drafts, the
orchestrator reviews the `[B]`/`[C?]` points, the user answers the open questions.

## Context

- Format and classes: `docs/rules_pax/README.md` (read first, follow exactly).
- PAX relic data: `assets/data/relics/` (PAX entries; compare each with its official entry), chosen cards in
  `assets/config/pax.json` (`relics` sections), relic units in `assets/data/units/` (`tyrantslament`,
  `plenaryorbital`). Coverage rows: `docs/PAX_COVERAGE.md` (relics).
- Official rulings: `docs/rules_tirules/C_relics.md`, plus whatever the relics touch (`C_units.md`,
  `C_action_cards.md`, `R_*` movement/anomalies/combat/production files, `F_*` of factions that interact).
- Our summaries: `docs/rules/R67.md` (PAX), the R sections the relics cite.
- Decisions already made (cite as `ticket`): T-0176 and T-0177 (Tyrant's Lament / Plenary Orbital: not affected
  by action cards = not a target and no card-made hits; Plenary vs cards on its planet; "opponent" outside
  combat = any other player; Tyrant ignores every anomaly and its owner's faction abilities and technologies,
  not leaders/breakthroughs). Also `docs/handoff/ACTIVE.md` section B "Decisions".
- User example of the kind of interaction wanted (2026-12-07): the Obsidian player cannot pick Tyrant's Lament
  as the target of a plot that destroys ships. Check it against the Obsidian plot texts and the immunity text;
  it becomes `[A]`/`[B]`/`[C?]` like any other point.

## Steps

1. Inventory: list every PAX relic (and relic unit) with its change class vs the official card (identical /
   numbers / addition / changed / new).
2. For each card write `docs/rules_pax/C_relics.md` points:
   - carry every official `C_relics.md` ruling of that card that still applies as `[A]`; drop (and say why, in
     one line under the card) the ones the PAX text makes void;
   - `[B]` for analogies;
   - `[C?]` for interactions with other components: targeting (action cards, plots, faction abilities, leaders,
     agendas), destruction/capture/removal, movement and anomalies, combat rolls and hits, production and
     capacity, elimination, ownership transfer. Search the PAX and official data for components that could hit
     each relic — do not stop at the obvious ones.
3. `## Open questions` at the end, numbered, each naming its `[C?]` points.
4. `## Result` in this ticket: counts per class, cards covered, and the list of `[C?]` points that contradict
   the current code if you noticed any (file:line), without fixing anything.

## Done when

- Every PAX relic and both relic units have a heading; every point has class + resolvable `src`.
- `[C?]` points are explicit, never written as facts.

## QA

```bash
uv run pytest -q tests/test_tickets.py
uv run python -m tests.rulings C_relics
```

## Out of scope

- Any code or test change, `docs/rules_tirules/**`, `docs/rules/**` (report R-section conflicts in `## Result`).
- Other PAX component types (later areas).


## Result

Status: `review`. Pilot draft of the PAX rulings corpus: only `docs/rules_pax/C_relics.md` was written (plus this
status and section). No code, test, `docs/rules_tirules/**` or `docs/rules/**` change.

### Counts

- **27 card headings**: the 20 PAX relics (the two relic units, Plenary Orbital and Tyrant's Lament, included)
  and the 7 official relics PAX keeps unchanged.
- **123 points**: **40 `[A]`**, **5 `[B]`**, **78 `[C?]`**; no `[C]` or `[U]` yet (nothing reviewed).
- **15 open questions**, each naming its `[C?]` points.
- Every point has a `src`; a checker resolved all of them (asset entry, tirules file + `##` heading, R section,
  ticket), 0 problems.

### Cards covered and change class vs the official card

From the diff in `docs/PAX_COVERAGE.md` (relics table), confirmed against the two asset entries:

| PAX entry | Official id | Change class |
|---|---|---|
| Dominus Orb | `dominusorb` | addition (+1 move), reworded timing |
| Dynamis Core | `dynamiscore` | addition (double printed commodity value, max 10) |
| Heart of Ixth | `heartofixth` | addition (ready at end of your turn) |
| JR-XS455-0 | `titanprototype` | changed (planet instead of player, TG per structure) |
| Lightrail Ordnance | `lightrailordnance` | addition (purge to destroy a dock and all ships) |
| Luxarch Treatise | - | new |
| Maw of Worlds | `mawofworlds` | addition ("would exhaust" clause), changed (prerequisites as a price) |
| Nano-Forge | `nanoforge` | addition (legendary ability card, RECONSTRUCTION MATRIX) |
| Plenary Orbital | - | new (relic + unit) |
| Quantumcore | `quantumcore` | new effect (replaces the official card entirely) |
| Scepter of Emelpar | `emelpar` | addition (ACTION: ready the strategy card) |
| Shard of the Throne (x3) | `shard` | addition (+2 votes, one copy per transfer) |
| Stellar Converter | `stellarconverter` | changed (contains or adjacent, legendary legal), addition (supernova) |
| The Codex | `codex` | addition (end-of-turn discard and draw) |
| The Crown of Emphidia | `emphidia` | changed (active system, no exhaust, start of status phase) |
| The Crown of Thalnos | `thalnos` | new effect (dice on the card) |
| The Obsidian | `obsidian` | identical reprint |
| The Prophet's Tears | `prophetstears` | changed ("would research or faction ability"), addition (ACTION) |
| The Syncretone | - | new |
| Tyrant's Lament | - | new (relic + unit) |
| Book of Latvinia, Circlet of the Void, Metali Void Armaments, Metali Void Shielding, Neuraloop, The Silver Flame, The Triad | same | official, unchanged |

### `[C?]` points that contradict the current code (not fixed, out of scope)

1. **Assail can pick the Tyrant** - `src/core/hooks/firmament_pax.py:117-124` offers every non-fighter ship type,
   `tyrantslament` included, because there is no immunity filter. This matches the plot text but contradicts the
   user's example in this ticket (open question 1).
2. **The Crown of Thalnos capacity** - `src/core/hooks/relics_pax_b.py:535-543` uses the whole capacity report,
   so space-dock capacity can add dice, while the card says "capacity of your ships".
3. **The Crown of Thalnos combats** - `src/core/hooks/relics_pax_b.py:546-554` fires only in space combat; the
   card says "at the start of combat".
4. **The Prophet's Tears ACTION** - `src/core/hooks/relics_actions.py:846` and `:868-873` grant two technologies
   with no prerequisites and no cost, which no ruling supports.
5. **Neuraloop and the relic units** - `src/core/hooks/relics_events.py:230-231` with
   `src/core/relics.py:246-259` purges the card only; the unit stays on the board.
6. **Siphon and the relic units** - `src/core/hooks/firmament_pax.py:458` transfers the card only, while
   `src/core/relics.py:243` still fires the "gained" event, so the Quantumcore technology and the Shard victory
   point follow the card but the unit does not.
7. **The Obsidian and Neuraloop** - `src/core/hooks/relics_events.py:219-240` has no secret-objective discard for
   the four-objective case; the official ruling is unimplemented (already recorded in `docs/rules/R59.md:30`).
8. **Lightrail Ordnance purge** - `src/core/hooks/relics_pax_b.py:618-624` declares the "at any time" purge clause
   partial; there is no route.
9. **Maw of Worlds "would exhaust"** - `src/core/hooks/relics_pax_b.py:252-257` declares it partial; no decision
   window.

### R-section conflicts and unsourced R claims

- `docs/rules/R59.md:47` states the Prophet's Tears ACTION is "free, no prerequisites" as if it were the rule;
  no tirules heading says so (the card itself does not say it). Recorded as `[C?]` + open question 7.
- `docs/rules/R59.md:60` says the Plenary "counts as a space dock, so `capacity` reads it like any dock", while
  `docs/rules_tirules/C_units.md#Space Dock` says a space dock **does not have a capacity value**. The data
  (`capacityValue: 8`) is read as the fighter allowance; the R sentence should say "fighter allowance", not
  "capacity".
- Conflict between a ruling and the PAX card text (not an R bug): `docs/rules_tirules/C_relics.md#Nano-Forge` says
  the attached planet "can no longer be chosen by effects that require a non-legendary planet, such as the
  *Stellar Converter* relic", but the PAX Stellar Converter (`assets/data/relics/absol.json:113`) may target
  legendary planets. Authority order puts the card text first; the point is `[C?]` and open question 8.
- `docs/rules/R67.md` 67.11a is consistent with `docs/rules_tirules/` and with T-0176; nothing to fix there.

### QA

```bash
uv run pytest -q tests/test_tickets.py      # 3 passed
uv run python -m tests.rulings C_relics     # printed the official contract; the PAX-only cards have no rows yet
```

Extra check run in this session (not part of the ticket QA): a script walked all 123 `src` values and resolved
every card entry, tirules heading, R section and ticket - 0 problems.

### Notes

- The user's example (the Obsidian player cannot pick Tyrant's Lament for a ship-destroying plot) is written as
  `[C?]` under Tyrant's Lament: the Assail plot is not an action card, so on the printed texts it *can* choose the
  Tyrant; open question 1 asks for the decision.
- The 7 official relics needed no new ruling; their sections only carry the official ones and the PAX-unit
  interactions (Neuraloop, Metalivoid, Silver Flame, Triad).
- `[C?]` points are not coded on purpose (`docs/rules_pax/README.md`, Coverage).

## Orchestrator review (2026-12-07)

Checked against the PAX card texts in `assets/data/relics/absol.json`, `bsp*.json`, `assets/data/units/`
(`tyrantslament`, `plenaryorbital`) and `genericcards` (`bsp_assail`, `bsp_siphon`). Pilot quality: format and
sources good; 7 of 78 `[C?]` needed a correction (below), ~10 belong to the user, the rest the card text decides.

Apply (rulings agent, mechanical):

1. **Becomes `[C]`** (card text decides; keep the sentence, add `ticket T-0185` to `src`): every `[C?]` under
   Dominus Orb, Heart of Ixth, JR-XS455-0, Luxarch Treatise (fleet pool after purge; +2 for the Tyrant), Maw of Worlds (count = prerequisites;
   Triad), Nano-Forge (Stellar Converter; RECONSTRUCTION MATRIX), Scepter of Emelpar (both), Shard of the Throne
   (one copy), Stellar Converter (all three), The Codex (both), The Crown of Emphidia (all four), The Crown of
   Thalnos (Tyrant hits; Shields Holding), The Syncretone (exhaust as planet; Qanoj; anomalies), Tyrant's Lament
   (immunity scope, anomalies, owner techs, not a flagship, opponent's Assault Cannon, Ixthian Artifact,
   Wormhole Research / Nexus Sovereignty, Cabal hero capture, Devour, DEPLOY once, owner's Scuttle, fleet pool and
   blocking, Plenary exemption), Plenary Orbital (fleet-pool exemption, Colonial Redistribution, Quantumcore may
   destroy it, DEPLOY once, deploy into enemy ships = blockaded, PRODUCTION not reduced), Lightrail Ordnance
   (Plenary is a dock; purge may destroy the Plenary and the Tyrant), Quantumcore (returned units cannot recommit;
   any structure), Metali Void Armaments, Metali Void Shielding, The Silver Flame, The Triad.
2. **Corrections** (rewrite, then `[C]`):
   - Dynamis Core: the purge is the **cost**, paid first; the amount uses the printed value, so the order does
     not change it. Drop "gained before the purge".
   - The Syncretone purge: the clause lets ships move **through** systems with other players' ships; entering the
     active system that contains them is legal as always (it starts a combat). Drop "does not allow ending
     movement in such a system".
   - The Prophet's Tears ACTION: "Research 2 technologies" is normal research, so prerequisites apply; the card
     is still in the play area until "then purge", so its own first clause may ignore 1 prerequisite (or draw 1
     action card) for **each** of the two researches. Code contradicts (`relics_actions.py:846`, `:868-873`) -
     fix ticket. `docs/rules/R59.md:47` is wrong ("free, no prerequisites") - fix.
   - The Crown of Thalnos capacity: "capacity of your ships" = ships only; a space dock (Plenary included) is not a
     ship and adds no dice. Code contradicts (`relics_pax_b.py:535-543`) - fix ticket.
   - Luxarch Treatise activation: activating always places a token from the tactic pool in the system
     (`R_active_system`), so the system then holds two of the player's tokens. Drop "card notes say" (no source).
   - Plenary Orbital vs war sun: the unit has no PLANETARY SHIELD in its data/text - delete the point.
   - Lightrail "at any time has no route" and Maw "would exhaust has no window" are implementation gaps, not
     rulings: move them to a `## Implementation gaps` list at the end of the file.
   - `docs/rules/R59.md:60`: "capacity" → "fighter allowance (a space dock has no capacity value)".
3. **Stay `[C?]`, go to the user** (open questions rewritten to these, numbered):
   Q1 Assail vs Tyrant's Lament (the user's example; the plot is not an action card and the immunity names only
   the owner's faction abilities, so by text the Firmament/Obsidian player CAN pick it; also: is the Tyrant its
   own "ship type"?). Q2 Neuraloop purging the Plenary/Tyrant card - does the unit leave the board? Q3 Siphon
   taking a relic: counts as "gain" (Quantumcore tech, Shard VP, Obsidian draw follow the card)? and for the
   Plenary/Tyrant card - does the unit change owner? Q4 The Obsidian taken by Siphon - the extra secret.
   Q5 The Crown of Thalnos in ground combat ("at the start of combat", no "space"). Q6 Quantumcore moving the
   Plenary Orbital off its planet. Q7 Nano-Forge "take the corresponding legendary planet ability card" - there is
   no such card in the data: drop the clause or create the card? Q8 Luxarch Treatise "next to the game board" -
   out of reach of Neuraloop.

### Review applied

Applied 2026-12-07. `docs/rules_pax/C_relics.md` now has **120 points**: **40 `[A]`**, **5 `[B]`**, **64 `[C]`**,
**11 `[C?]`**. The 11 `[C?]` are exactly the points named by Q1-Q8; the two engine-less clauses sit in
`## Implementation gaps`; the war-sun point is deleted. `docs/rules/R59.md:47` (normal research, prerequisites apply)
and `docs/rules/R59.md:60` ("fighter allowance", a space dock has no capacity value) fixed as instructed.

### User answers

Answered 2026-12-07 and applied to `docs/rules_pax/C_relics.md` (no `[C?]` point left; `## Open questions` says
"None open.").

- **Q1 + Q3** - plots are printed on the faction sheet, so they count as faction abilities for both relic units;
  Assail cannot choose Tyrant's Lament and Siphon cannot take either relic card. Taking another relic with Siphon is
  losing/gaining it (Shard VP moves, the Quantumcore technology follows the card, the Obsidian draw goes to the
  taker) - recorded as `[C]` (orchestrator, follows from Q4).
- **Q2** - purging the Plenary Orbital or Tyrant's Lament card removes the unit from the board too.
- **Q4** - The Obsidian leaving play: discard 1 unscored secret objective when over the limit; scored objectives are
  never discarded and no VP is lost; all scored = nothing happens.
- **Q5** - The Crown of Thalnos works in space combat only.
- **Q6** - Quantumcore may move the Plenary Orbital; the card re-attaches and the destination must satisfy the
  DEPLOY conditions (non-home, not Mecatol Rex, no space dock).
- **Q7** - the Nano-Forge "legendary planet ability card" is RECONSTRUCTION MATRIX, printed on the card itself;
  there is nothing to take.
- **Q8** - a Luxarch Treatise placed next to the game board is out of the play area.
- **Extra decision** - the Plenary Orbital is also not affected by opponents' faction abilities, plots included
  (Assail, Siphon, any other plot); the owner's own faction abilities and technologies do affect it normally. First
  `[U]` under Plenary Orbital; the Plenary `[C]` points were re-read against it.
- Counts now: **124 points** - **40 `[A]`**, **5 `[B]`**, **67 `[C]`**, **12 `[U]`**, **0 `[C?]`**.
- Contradictions with the current code become fix tickets: Assail/Siphon targeting, card-purge vs unit, Obsidian
  over-limit discard, Quantumcore destination conditions, Plenary faction-ability filter, Luxarch card still in the
  play area (reported in the `rulings` agent's reply).

### Absol FAQ pass

New source: `docs/rules_pax/SOURCE_absol_faq.md` (Absol LRR changes + FAQ, cited as `absol-faq <heading>`; an
Absol FAQ answer is `[A]` and outranks `[B]`/`[C]`/`[U]`). The transcript now has a scope note (PAX takes from
Absol only the agendas, relics + relic units, Political Secret and the Quantumcore technology) and the Absol
technology / Discordant Stars sections are deleted, per user decision 2026-12-07.

`C_relics.md` changes (130 points: **51 `[A]`**, 5 `[B]`, 62 `[C]`, 12 `[U]`):

- New `## Relics (general)`: `[A]` an exhausted relic still uses non-exhaust abilities; `[A]` 73.4 relic units are
  in addition to normal units.
- Dominus Orb `[A]`: the +1 move still applies when the purge ability is used (card purged last).
- Luxarch Treatise: the `[C]` "two tokens in the system" is replaced by `[A]` - the token is spent and goes to
  reinforcements (absol-faq Luxarch Treatise; 5.2a).
- Maw of Worlds `[A]`: cannot stand in for an already exhausted technology or legendary planet ability.
- Plenary Orbital `[A]`: a separate, additional space dock; existing docks do not interact with it.
- Quantumcore `[A]`: not a faction technology (no Valefar copy, not in the Nekro deck); one technology that is
  red and yellow.
- Scepter of Emelpar `[C]` -> `[A]`: its own exhaust ability pays the ACTION's token cost.
- Shard of the Throne `[C]` -> `[A]`: only 1 Shard moves.
- The Prophet's Tears `[C]` -> `[A]`: the card is purged before the research, so the passive does not apply and
  the two researches are normal research.
- Tyrant's Lament `[C]` -> `[A]`: not a flagship but an untyped ship; the four flagship objectives and flagship
  abilities do not apply. The Assail `[U]` now also cites the untyped-ship fact.

New `docs/rules_pax/R_absol_rules.md` (20 points: 19 `[A]`, 1 `[C?]`): LRR 3.4/3.4a, 5.2a, 7.1a, 8.3a,
8.14a-c, 8.16a-b, 8.18a-b, 8.23, 73.4, 81.6a, 84.1d, 84.2b and the four general Agenda Phase FAQ answers, each
section naming the Absol component it serves.

`docs/rules/R59.md:47` rewritten: the ACTION purges before research; normal research, prerequisites apply, the
passive ignores no prerequisite and draws no card.

**Conflicts with earlier decisions (FAQ wins; the T-0185 decisions are void):**

- `T-0185` review item 2 on The Prophet's Tears (the passive may ignore a prerequisite / draw a card for each of
  the two researches) is contradicted by `absol-faq The Prophet's Tears`.
- `T-0185` review item 2 on Luxarch Treatise ("activating always places a token in the system") is contradicted by
  `absol-faq Luxarch Treatise` and `absol-faq 5 Active System` 5.2a.

**Engine gaps for `R_absol_rules.md` (missing or contradicted):**

- 7.1a - not applicable: no Absol agenda entry has the Resolution type (`assets/data/agendas/absol.json`, all 60
  Law/Directive); open question in the new file.
- 8.23 - missing: `src/core/exhaust.py:79-103` exhausts a strategy card but never returns its trade goods to the
  supply; `strategy_card_tg` is only written in `src/core/strategy_phase.py:354-355,450-468`.
- 81.6a - missing for the common play area: exhaustion is per player (`src/core/exhaust.py:79-116`) and the status
  phase readies only the player's own cards (`src/core/status_phase.py:457-463`).
- 84.1d - not representable: a pool card has no exhausted state (`src/core/exhaust.py:94-103`); the strategic
  action check reads only the player's list (`src/core/strategic_action.py:397`).
- 84.2b - contradicted: `src/core/strategy_phase.py:446-452` places a trade good on every unchosen card with no
  exhaustion check.
- 8.14c - partial: with no votes the speaker decides (`src/core/agenda_phase.py:801-803`, `:1084-1097`), but the
  speaker is not recorded as the outcome's top voter; `deemed_top_voter` is set only by one Absol card
  (`src/core/agenda_phase.py:1577-1596`).
- 8.18b - missing: when nobody voted for the other outcome the hooks skip instead of letting the speaker act
  (`src/core/hooks/agendas_pax.py:184-186`, `:200-202`).

R67 records only the Emergency Session extra agendas and the tie-to-speaker rule (docs/rules/R67.md:611-620); the other Absol LRR changes had no R67 entry before this pass.

Implemented, no ticket: 3.4/3.4a (`src/core/turn_flow.py:501-509`), 5.2a (`src/core/tactical.py:123-139`), 8.3a
(`src/core/agenda_phase.py:176-179,1217-1229,1379-1388`), 8.14a/b and 8.16a/b (`src/core/agenda_phase.py:473,957-980,1273`),
8.18a (`src/core/agenda_tally.py:216-288`), 73.4 (`src/core/unit_catalog.py:105-106`).