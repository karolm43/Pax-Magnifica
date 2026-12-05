# PAX foundation audit

Read-only audit before PAX stages P2-P7 (T-0093). Answers one question for every PAX card
category: **where does the official behaviour live, does the PAX gate cover that path, where do
the numbers come from, and can a PAX game silently run official logic under PAX text?**

- Date: 2026-12-05. Tree state: `src/core/objective_progress.py`, `objective_payment.py`,
  `hooks/factions/jolnar.py`, `src/audit/pax_coverage.py`, `variants.py` already contain the
  **uncommitted T-0092** diff; T-0091 (Alliance) is also in flight. Line numbers are from this
  tree. T-0092 fixes only the 11 numbers-only objectives + E-Res Siphons; T-0091 owns the
  Alliance note.
- Method: built a live PAX registry (`StaticDataRegistry(content_set=variants.PAX)`), bound it to
  `rules_hooks`, and compared every runtime registry/table against `registry.variant_replaced`.
  No repo file was written except this one and the ticket.
- Gate primitives: `variants.overlay` / `merge` / `target` (`src/core/variants.py:461-561`),
  `variant_replaced` filled at `src/core/variants.py:496-516`;
  `rules_hooks.replaced_by` (`src/core/rules_hooks.py:923-927`), `variant_active`
  (`:1022-1033`), `effect_for` (`:880-898`), `inputs_for` (`:865-877`), `ability_for`
  (`:835-856`), `inherits_official` (`:956-969`), `variant_delta_registered` (`:930-953`);
  `pax.json.inherit_official` is **empty** (`assets/config/pax.json:419`).

## 0. Gate evidence (live PAX registry)

| Fact | Value |
|---|---|
| Components replaced in place (`variant_replaced`) | **242** — agendas 50, technologies 46, public objectives 27, leaders 22, units 19, secret objectives 18, relics 16, promissory notes 16, action cards 12, explores 8, genericcards 5, breakthroughs 3 |
| `_SOURCE_CATEGORY` (`src/core/rules_hooks.py:910-920`) | `technology`, `relic`, `leader`, `breakthrough`, `promissory`, `agenda`, `unit`, `planet`, `event`. **No action cards, no objectives, no exploration, no genericcards.** |
| Official hooks whose component key is a replaced id | 218, **all inactive** under `variant_active` |
| Official hooks that belong to a replaced card but are still **active** | 1: `unlocks:muaatcommander` (see L2) |
| Official `_EFFECTS` / `_INPUTS` / tech `_ABILITIES` entries present for replaced keys | 42 / 25 / 2 — unreachable through `effect_for` / `inputs_for` / `ability_for` (no `inherit_official`, no variant registration) |
| Variant effects / variant hooks registered | 0 / 1 (the T-0092 E-Res Siphons hook) |
| Replaced leaders with an official unlock path | 15: 9 id-keyed predicates, 5 shared-text predicates, 1 event hook |

The gate is sound **where it is called**. The rest of this document is the list of paths that
never call it.

## 1. Matrix

Legend for **Gate**: `Y` = every official behaviour of this category goes through
`variant_active` / `effect_for` / `inputs_for` / `ability_for`; `N` = at least one behaviour path
never consults the gate; `P` = gated for the main path, partial for a named side path.

| Category | Official behaviour attached by | Gate | Numbers source | Other consumers | Risk |
|---|---|---|---|---|---|
| **Public objectives** | Evaluator table `_PROGRESS` (`objective_progress.py:756-787`), threshold table `THRESHOLDS` (`:46-64`), spend kind sets (`objective_payment.py:34-38`), event offers (`objective_events.py:46-49`) | **N** — no objective module reads `variant_replaced`; `variant_replaced` does contain `public_objectives:*`, but nothing queries it (`objective_progress.py:77-87,794-807`; `objective_payment.py:63-87`) | 11 from card text via `card_amounts` (T-0092); **19 other PAX objectives still change a digit and keep the official table/constant** (`THRESHOLDS`, `_DYP_SHIPS`, `_DICTATE_LAWS`, `fc`) | Progress bar/`progressThreshold` and 422 score check (`api/web_objectives.py:50-54,148`; `objectives.py:407,426,548`), payment (`objective_payment.py:63-69`), bot (`engine/evaluate.py:35-45`), `api/web_points.py:213` | **HIGH** |
| **Secret objectives** | Same evaluator table + event-offer hooks (`objective_events.py:402-430`) | **N** | Same; `btv/dyp/sar/uf` event conditions use official constants/conditions | Secret offers, status panel, bot | **HIGH** |
| **Technologies incl. unit upgrades** | Hooks keyed by `SOURCE_TECHNOLOGY` (`hooks/technologies_*.py`), `register_ability` (`_ABILITIES`), `register_effect` (`technologies:<id>`), unit stats from data; upgrade stats data-driven (`hooks/technologies.py:43`) | **P** — hooks/getters Y; `tech_effects.TECH_CONTEXTS` (`tech_effects.py:33-73`) and `agenda_phase.PREDICTIVE_VOTES` (`agenda_phase.py:413-414`) ignore replacement; `_DATA_DRIVEN`/`covered_components` misreport (`rules_hooks.py:1105-1109`) | Data (`TechnologyDef` text/requirements/cost) except the two core paths below | `web_players.py:497` (`techEffects`), `technology_abilities.py:56-74`, `space_cannon.py:803-813` | **MEDIUM** |
| **Units / mechs** | Stats from `assets` + `resolve_unit_variant`; ability hooks keyed `SOURCE_UNIT`; some `declare_data_driven`/`declare_player_option` (`hooks/factions/arborec.py:187`, `yin.py:240`) | **Y** for stats + hooks; `covered_components` can still mark a replaced passive unit "implemented" (UI only) | Data (`UnitDef` stats); constants inside gated hooks | `web_player_units.py:94-96`, `combat.resolve_unit_variant` | **LOW** |
| **Leaders (agents/commanders/heroes, incl. unlock)** | Ability hooks/effects keyed `leaders:<id>` (gated); unlock predicates `register_unlock(id)` (`leaders.py:54-63,130-139`) and event `unlocks:<id>` hooks (`leaders.py:142-146`); `faction_components` blockers/window uses/hold responses (`faction_components.py:59-68`); cooperative pulls (`cooperative.py:113-114`) | **N** for unlock + those side registries; Y for ability hooks/effects | Data text; hardcoded unlock constants (`ghost.py:92-98,657-664`; `l1z1x.py:85,454-465`; `sol.py:71,323-327`; `muaat.py:494-507`) | `leaders.refresh_unlocks` on every commit (`step_settle.py:92,99,106,117`), `faction_components.form.can_claim_unlock` (`faction_components.py:420-425`), `available_now`, cooperative requests, bot legal moves | **HIGH** |
| **Breakthroughs** | State only in `breakthrough.py`; abilities in faction hooks keyed `SOURCE_BREAKTHROUGH` | **Y** | Data text; constants inside gated hooks | `faction_components.form`, `technology.breakthrough` view | **LOW** |
| **Promissory notes** | `register_effect`/hooks keyed `promissory_notes:<template>` (gated); reaction conditions `_CONDITIONS` (`promissory_play.py:62-71,261-283`); action blockers `_ACTION_BLOCKERS` (`:78-89`) | **P** — effect Y; condition registrations are not gated and still run during playability validation | Data text | `promissory_play.playability` (`:293-322`), `reaction_pause`, `faction_notes` own ids (`pax.json:403-418`) | **MEDIUM** (Alliance = T-0091) |
| **Action cards** | `register_effect`/`register_effect_inputs` keyed `action_cards:<id>` (gated); reaction window from data text (`reaction_cards`); no official hooks active for replaced cards | **Y** | Data text; constants inside gated hooks | `action_cards.playability` (`:99-172`), `card_inputs` (`:50-76`), reaction offers, bot | **LOW** |
| **Exploration** | `_INSTANT_APPLY` keyed by **card name** (`exploration.py:609-619,961`), `card.resolution` branch (`:949-962`); DMZ attach branch keyed `attachment_id == "dmz"` (`:631-655,995`) | **N** as a category; the PAX exploration cards miss by name (manual), but DMZ does not | Data text; instant-handler constants (not reached for `(1)` names) + DMZ branch | `exploration.resolve`, `planet_stats.is_demilitarized` (`planet_stats.py:49-54`), UI | **MEDIUM** |
| **Plot cards (`genericcards`)** | Firmament/Obsidian faction hooks keyed by hardcoded plot ids (`firmament.py:110`), **without `covers`** (`:403-438,441-565,568-650`); no category in `_SOURCE_CATEGORY` | **N** — every official plot effect stays active | Hardcoded in the hooks (`firmament.py:132-133` and effect bodies) | `plots.plot_deck/plot_text` (`plots.py:24-42`), `Plot.tsx`, Firmament abilities | **HIGH** |
| **Agendas** | Hooks keyed `SOURCE_AGENDA` / `covers=agendas:<id>` (gated); `covert` is a core rule (`agenda_phase.py:96-97,886-916`); riders register `agenda_riders` (`reactions_agenda.py:641-649`) | **P** — hooks Y; `covert` core rule and `agenda_riders.register` are not gated | Data text + target; constants inside gated hooks | `agenda_phase`, `web_agenda`, `agenda_riders`, UI | **LOW/MEDIUM** |
| **Relics** | Hooks/effects keyed `relics:<id>` (gated); blockers/agent/passive registries `relic_actions._BLOCKERS`, `declare_agent_relic`, `relics.on_lost`, `relic_planets.register` | **P** — effect Y; blockers/agent/lost/planet registries are not gated | Data text; constants inside gated hooks | `relic_actions`, `relic_cards`, `relics_passive` | **MEDIUM** |

## 2. Silent official-logic paths (file:line)

Ordered by severity. "Official" below means a code/table path that does not consult
`variant_replaced` / `variant_active`.

### O1. Objectives: 41 of 45 PAX objectives still use an official evaluator [HIGH]

- `objective_progress.progress` dispatches `_PROGRESS[objective_id]` with no replacement check
  (`objective_progress.py:794-807`); `_PROGRESS` holds 41 of the 45 PAX ids
  (`objective_progress.py:756-787`). `evaluate` then compares that value with `threshold`
  (`:818-830`).
- `threshold` returns `THRESHOLDS[...]` for every objective except the 11 text-driven ones
  (`objective_progress.py:77-87`, table `:46-64`). `fc` is computed as
  `max(len(state.players) - 1, 1)` (`:85-86`).
- The PAX text changes the *condition*, not only a number, for 14 of these ids (script diff of
  `assets/data/public_objectives/black_spectrum.json` vs `pok.json`; change classes in
  `docs/PAX_COVERAGE.md:71-97`): `btgk`, `control_borderlands`, `deep_space`, `develop`, `eh`,
  `engineer_marvel`, `fwm`, `gamf`, `hrm`, `lsc`, `mlp`, `outer_rim`, `subdue`,
  `vast_territories`. Example: `deep_space` still runs `_p_no_planet_systems`
  (`objective_progress.py:774`), `develop`/`revolutionize` run `_p_unit_upgrades` (`:762`),
  `sai` runs `_p_legendary_planet` (`:580`, one planet) although the PAX text asks for 2 outside
  the home system (`assets/data/secret_objectives/black_spectrum.json:96`), `sb` runs
  `_p_notes_in_play` (`:596`, any note) vs 2 different players (`:105`), `te` runs
  `_p_next_to_home` (`:638`, any ship) vs 3 non-fighter ships (`:114`), `fc` runs
  `_p_neighbours` (`:752`) vs the 2-non-neighbour clause (`:33`).
- `objective_payment.spend_kind` picks the spend resource from hardcoded sets
  (`objective_payment.py:34-38,72-87`); all 10 PAX spend objectives are numbers-only, so the
  kind happens to match, but the table is ungated and will break the first time a PAX objective
  changes what it spends.
- Scoring 422, status panel, progress meter and bot all go through the same evaluator:
  `objectives.py:407,426,548`; `api/web_objectives.py:50-54,148`; `api/web_points.py:213`;
  `engine/evaluate.py:35-45`.
- **Numbers:** 30 of 45 PAX objectives change at least one digit. T-0092 reads 11 of them from
  card text (`src/core/card_amounts.py:21-33`); the other **19** read a table/constant:
  `ans, become_legend, command_armada, diversify, dp, expand_borders, intimidate,
  make_history, master_science, mtm, raise_fleet, revolutionize, sai, sb, te` from
  `THRESHOLDS` (values in the diff above; e.g. `become_legend` 4 vs PAX 5,
  `command_armada` 8 vs 9, `expand_borders` 6 vs 7, `revolutionize` 3 vs 2); `fc` from
  `:85-86`; `dyp` from `_DYP_SHIPS = 3`
  (`objective_events.py:54`) vs PAX 5. `btv`/`uf` have no threshold at all, but their event
  offers ignore the PAX clauses (next bullet).

### O2. Secret objectives: event offers use official conditions [HIGH]

`objective_events.EVENT_OBJECTIVES` (`objective_events.py:46-49`) and `on_combat_end`
(`:402-430`) offer PAX secrets under the official condition:

- `btv` offered on "win a combat in an anomaly" (`:414-415`), PAX adds "space combat against a
  player + 3 ground forces in space"
  (`assets/data/secret_objectives/black_spectrum.json:132`).
- `uf` offered for a flagship win (`:423-430`), PAX adds "3 or more fighters in the active
  system" (`assets/data/secret_objectives/black_spectrum.json:159`).
- `dyp` uses `_DYP_SHIPS = 3` (`:54,409`) vs PAX 5
  (`assets/data/secret_objectives/black_spectrum.json:141`).
- `sar` offered for "loser has the most VP" (`:420-422`), PAX adds "and more than you"
  (`assets/data/secret_objectives/black_spectrum.json:150`).
- `dp` is both `_PROGRESS["dp"]` (`objective_progress.py:786`, counts 3 laws) and an event
  objective; PAX requires a "For" outcome of the third-or-later law
  (`assets/data/secret_objectives/black_spectrum.json:123`).

There is no `variant_replaced` check anywhere in `objective_events.py`.

### L1. Leaders: id-keyed unlock predicates still run [HIGH]

- `register_unlock(leader_id)` stores the predicate by official leader id
  (`leaders.py:41,54-63`); `unlock_predicate` returns it without consulting the content set
  (`leaders.py:130-139`), and `refresh_unlocks` runs it after every commit
  (`leaders.py:175-193`; `src/core/step_settle.py:92,99,106,117`).
- 9 replaced leaders have such a predicate: `arboreccommander` (`arborec.py:416`),
  `argentcommander` (`argent.py:453`), `ghostcommander` (`ghost.py:657`),
  `l1z1xcommander` (`l1z1x.py:454`), `letnevcommander` (`letnev.py:455`),
  `mentakcommander` (`mentak.py:488`), `solcommander` (`sol.py:323`),
  `winnucommander` (`winnu.py:481`), `xxchacommander` (`xxcha.py:506`).
- Three replaced leaders have a different PAX unlock text, so the official path is wrong:
  `ghostcommander` official "alpha or beta wormholes" vs PAX "non-delta wormholes"
  (`ghost.py:657-664`, `assets/data/leaders/black_spectrum.json:132`); `l1z1xcommander`
  official "4 dreadnoughts on the board" vs PAX "dreadnoughts in 4 systems"
  (`l1z1x.py:85,454-465`, data `:156`); `muaatcommander` official event "Produce a war sun"
  vs PAX "Have 2 war suns on the board" (`muaat.py:494-507`, data `:96`). R67 records the same
  debt (`docs/rules/R67.md:152-154`, called out as Muaat/Creuss/L1Z1X).
- `faction_components.form` hides the manual unlock button exactly when a predicate exists
  (`faction_components.py:420-425`), so the operator cannot fall back.

### L2. Leaders: `unlocks:` namespace bypasses the gate [HIGH]

`variant_active` keys a hook by `hook_component_key` (`rules_hooks.py:1014-1019`). A hook with
`covers="unlocks:<leader>"` has key `unlocks:...`, which is never in `variant_replaced`, so
`replaced_by` returns `None` and the official hook is **active** (`rules_hooks.py:1022-1033`).
Live case: `magmus_unlock` (`muaat.py:499-507`) still unlocks on "produce a war sun" in PAX.
The same `unlocks:` key is also used by `declare_core_rule(f"unlocks:{COMMANDER}")`
(`crimson.py:925`, `ralnel.py:805`); any future event hook registered under that key would
inherit the same hole.

### L3. Leaders: side registries keyed by official id are not gated [HIGH/MEDIUM]

All of these are registered at import and looked up by key, with no variant check:

- `faction_components._BLOCKERS` (`faction_components.py:59,345-369`): `leaders:xxchaagent`
  official Ggrocuto Rinn blocker (`xxcha.py:448-452`) still rejects PAX Ggrocuto (mostly new).
- `faction_components._WINDOW_USES` (`faction_components.py:62,330-333,449-462`):
  `leaders:sardakkhero` (`sardakk.py:516`) and `technologies:it` (`xxcha.py:322-336`) still use
  the official window. `it` also registers `_HOLD_RESPONSES` (`xxcha.py:322`, `holds=True`;
  `faction_components.py:65`), so the official "cancel an action card" response is offered even
  though PAX Instruction Training changed the cost.
- `cooperative.register_pull_component` / `register_pull` (`cooperative.py:113-114`) keeps
  official request routes for 8 replaced leaders: `ghostagent` (`ghost.py:423`),
  `l1z1xagent` (`l1z1x.py:359`), `letnevagent` (`letnev.py:420`), `mentakagent`
  (`mentak.py:466`), `sardakkagent` (`sardakk.py:304`), `solagent` (`sol.py:288`),
  `winnuhero` (`winnu.py:519`), `xxchaagent` (`xxcha.py:443`).
- `faction_components.playability` sets `playable=True` after an official window check even when
  `effect_for` is `None` (`faction_components.py:452-462`), so the UI shows a PAX card as
  "available now" for an official reason.

### P1. Plot cards: all five Black Spectrum plots run the official Firmament logic [HIGH]

`pax.json.cards.genericcards` lists `bsp_assail`, `bsp_enervate`, `bsp_extract`, `bsp_seethe`,
`bsp_siphon` (`assets/config/pax.json:120-126`); they replace the official plot ids in place
(`assets/data/genericcards/black_spectrum_firmament_plots.json:7,15,23,31,39`). The official
behaviour is hardcoded in faction hooks by plot id (`firmament.py:110`) and those hooks have
**no `covers`**:

- Enervate: `enervate_free` covers only `abilities:marionettes` (`firmament.py:403-411`);
  `enervate_leadership` has no covers at all (`:414-420`).
- Siphon: `@on_event(COMMODITIES_GAINED)` (`firmament.py:430-438`).
- Seethe: reveal and status hooks (`firmament.py:471-496,533-565`).
- Assail: `@register(POINT_ROLL_VS_PLAYER)` (`firmament.py:571-575`).
- Extract: reveal/gain hooks (`firmament.py:578-650`), with `_EXTRACT_COST = 4`
  (`firmament.py:132`).

`_SOURCE_CATEGORY` has no `genericcards` entry and there is no plot registry, so
`variant_active` cannot fire. PAX changes are material (capture instead of destroy, return a
technology then gain it, take a relic on reveal, a strategic action on reveal, a destroy-half
clause) — the official effects are not even subsets.

### T1. Technology: `Predictive Intelligence` votes are hardcoded +3 [MEDIUM]

`agenda_phase.PREDICTIVE_INTELLIGENCE = "pi"` / `PREDICTIVE_VOTES = 3`
(`agenda_phase.py:413-414`), used in `predictive_ready` and `votes += PREDICTIVE_VOTES`
(`:417-424,582,605`). PAX `bsp_pi` replaces `pi` in place (`pax.json:283`) and changes the
ability to "1 vote per structure" (diff of `assets/data/technologies/pok.json` vs
`black_spectrum.json`), but a PAX game still adds +3 votes. The API exposes the value as well
(`api/web_agenda.py:214-215`).

### T2. Technology: `Graviton Laser System` core rule [MEDIUM]

`space_cannon.GLS = "gls"` (`space_cannon.py:55`) and the `exhaust_gls` parameter implement the
official assignment rule (`:769-813,963`). PAX `bsp_gls` keeps that clause but adds "+1 to each
die roll" and "PLANETARY SHIELD units gain SUSTAIN DAMAGE"
(`assets/data/technologies/black_spectrum.json:154`), neither of which exists in the core path.
No `variant_replaced` check.

### T3. Technology/UI: official window table [LOW/MEDIUM]

`tech_effects.TECH_CONTEXTS` (`tech_effects.py:33-73`) is keyed by official tech id and shipped
to the UI (`api/web_players.py:497`); 22 replaced techs are listed (e.g. `pa`, `pi`, `st`,
`da`, `md`, `sar`, `gls`). The indicator text is the PAX text, but the highlighted window and
"ready/exhausted" flag come from the official table. `covered_components()` also counts
official `_EFFECTS` for replaced components (`rules_hooks.py:1105-1109`), so
`faction_components.form` can mark a passive PAX leader/unit as `implemented`
(`faction_components.py:396-397`) even though its hooks are off.

### E1. Exploration: DMZ still resolves the official attach effect [MEDIUM]

`_apply_attach` is the data-driven "Attach" branch (`exploration.py:949-953,631-655`) but its
DMZ special case is keyed by `card.attachment_id == "dmz"` (`:636,995`) and moves every ground
force to orbit + removes structures. PAX DMZ says "remove units and place them on another planet
you control; ground forces may instead be placed in the space area"
(`assets/data/explores/black_spectrum.json:34`), while the official text is "return all
structures ... return all ground forces to space" (`assets/data/explores/explores.json:71`).
The ongoing restriction `planet_stats.is_demilitarized` is the same in both texts and is fine
(`planet_stats.py:49-54`).
The other 7 PAX exploration cards are safe only by accident: `_INSTANT_APPLY` is keyed by
**name** (`exploration.py:609-619,961`) and the PAX names carry "(1)"-style suffixes
(`assets/data/explores/black_spectrum.json:4,40`), so the official handlers miss and the card is
manual. A future rename without the suffix would silently re-enable the official handler.

### N1. Promissory notes: ungated condition registrations [MEDIUM]

`promissory_play._CONDITIONS` is keyed by note template (`promissory_play.py:62-71`) and is
called during playability even when `effect_for` is `None` (`:261-283,325-351`). 11 PAX-replaced
notes have an official condition registered, e.g. `antivirus` (`nekro.py:889`), `ambuscade`
(`argent.py:479`), `favor` (`xxcha.py:273`), `gift` (`naalu.py:150`), `iff` (`ghost.py:461`),
`malevolency` (`firmament.py:1296`), `ms` (`sol.py:369`), `ragh` (`saar.py:794`), `spynet`
(`yssaril.py:659`), `tekklar` (`sardakk.py:247`), `war_funding` (`letnev.py:334`). The official
condition can refuse or accept a PAX note whose text no longer matches. `_ACTION_BLOCKERS`
(`promissory_play.py:78-89`) has `fires`, but PAX Fires is no longer an ACTION card
(`assets/data/promissory_notes/black_spectrum.json:48-53`), so that one is currently
unreachable.

### R1. Relics: ungated blocker / agent / on-lost registrations [MEDIUM]

- `relic_actions._BLOCKERS` and `_AGENT_RELICS` (`relic_actions.py:29,49`): `titanprototype`
  (PAX `absol_jr`, `replaces` in `pax.json:347-349`) keeps the official blocker
  (`relics_actions.py:463-474`) and the "agent relic" declaration (`:463`). The official effect
  itself is gated off (`register_effect("relics:titanprototype")`, `:533`), so the card is
  manual but its validation is official.
- `relics._ON_LOST` (`relics.py:27`) still runs `shard` (-1 VP, `relics_passive.py:83-86`) and
  `dynamiscore` (`relics_passive.py:171-174`). PAX keeps the Shard VP clause but changes the
  Dynamis Core text (`assets/data/relics/absol.json:12-18`), so the official on-lost cap still
  applies.
- `relic_planets.register("thetriad")` (`relics_combat.py:196`) is keyed by official id; no PAX
  replacement today, so no live bug.

### A1. Agendas: core rule and rider registration [LOW/MEDIUM]

`COVERT_LEGISLATION = "covert"` drives the hidden-agenda branch in `agenda_phase`
(`agenda_phase.py:96-97,886-916`); PAX `absol_covert` is "official text + addition", so the
shared part is correct today but the addition is not implemented. `agenda_riders.register`
(`agenda_riders.py:44-51`, called at `reactions_agenda.py:641-649`) keeps the rider entry for
`action_cards:const_rider`; the effect itself is gated off, so no effect can create the queued
prediction, but the registry entry is ungated and would leak if a manual effect ever wrote it.

### C1. Coverage/status reports the opposite of what runs [MEDIUM]

`variants.pax_component_status` (`variants.py:888-916`) returns `text-only` for a replaced card
unless a variant registration exists or it is one of the 11 public objectives
(`_numbers_from_card_text`, `:918-926`). That is correct for the *hook* layer but wrong for the
paths above: the report says "manual tracking" for plots, 19 objectives, leaders with official
unlock, DMZ, etc., while official code is live. `docs/PAX_COVERAGE.md:29-34` currently shows
`coded 12 / text-only 232` after the T-0092 regeneration; only the 11 text-amount objectives +
E-Res moved, so the report is accurate for the hook/delta layer and still wrong for the paths
above.

## 3. Numbers ledger (hardcoded official values that reach PAX cards)

| Location | Values | PAX ids affected |
|---|---|---|
| `objective_progress.py:46-64` `THRESHOLDS` | 50+ constants | 15 of the 19 changed-number objectives: `ans, become_legend, command_armada, diversify, dp, expand_borders, intimidate, make_history, master_science, mtm, raise_fleet, revolutionize, sai, sb, te` |
| `objective_progress.py:85-86` `fc` | `players - 1` (min 1) | `fc` (PAX also needs 2 non-neighbour neighbours) |
| `objective_events.py:54-55` | `_DYP_SHIPS = 3`, `_DICTATE_LAWS = 3` | `dyp` (PAX 5), `dp` (PAX "For outcome, third law") |
| `agenda_phase.py:413-414` | `PREDICTIVE_VOTES = 3` | `pi` (PAX per-structure vote) |
| `space_cannon.py:55,769-813` | `gls` + `exhaust_gls` semantics | `gls` (PAX adds +1 and SUSTAIN on PLANETARY SHIELD) |
| `hooks/factions/firmament.py:132-133` + plot bodies | `_EXTRACT_COST = 4`, `_MALEVOLENCY_COST = 1`, destroy/capture semantics | all 5 PAX plots |
| `hooks/factions/l1z1x.py:85` | `_COMMANDER_DREADNOUGHTS = 4` | `l1z1xcommander` unlock |
| `hooks/factions/ghost.py:92-98` | `_LINKED = ("ALPHA","BETA")`, `_COMMANDER_SYSTEMS = 3` | `ghostcommander` unlock |
| `hooks/factions/sol.py:71` | `_COMMANDER_RESOURCES = 12` | `solcommander` unlock (matches PAX text) |
| `hooks/factions/muaat.py:494-507` | "produce a war sun" | `muaatcommander` unlock |
| `exploration.py:477,500` etc. | warehouse 2 / convert 2 | not reached under the `(1)` names, but name-keyed and fragile |

**Good pattern already in the tree:** `src/core/card_amounts.py` reads 11 objective amounts and
the E-Res Siphons gain from the active registry text (`card_amounts.py:56-107`), and
`objective_progress.threshold` / `objective_payment.spend_goal` take the registry
(`objective_progress.py:77-87`; `objective_payment.py:63-69`). That is the model for the rule
"a PAX card's number comes from its data".

**Data-driven numbers that are already safe:** unit/mech stats (`resolve_unit_variant`),
technology requirements/cost/text, leader ability/unlock text (except the predicate code),
agenda target/text, relic text, action-card text. None of these is duplicated in Python for the
PAX cards except the cases above.

## 4. Other consumers

- **Web-data producers:** `api/web_objectives.py:50-54,148` sends the official threshold and
  progress to the objectives panel; `api/web_points.py:213` does the same for point rows;
  `api/web_players.py:497` ships `tech_effects.active_techs` (official windows);
  `api/pax_status.py:23-38` annotates `pax_status` from `pax_component_status`.
- **Bot (`src/engine/`):** the engine builds a per-content-set registry
  (`engine/compute.py:245-263`), so data/text are PAX, but its objective value function calls
  `core.objective_progress.evaluate` (`engine/evaluate.py:21,35-45`) and therefore plans and
  scores with the official evaluator/threshold. `engine/legal_social.py:340-347` builds
  "another player decides" keys from all hooks, including official ones.
- **Frontend:** text and stats are overlaid per category through `withVariant` /
  `withVariantList` (`frontend/src/entities/lookup/variantData.ts`; usages in
  `entities/lookup/{tech,units,leaders,relics,agendas,actionCards,publicObjectives,
  secretObjectives,promissoryNotes,explorations,breakthroughs}.ts`, `Plot.tsx:15-17`,
  `cardPoolBrowser.ts:64-223`). I found no per-card **behaviour** branch keyed by id in
  `frontend/src`; the objective progress/threshold and the tech window indicators are rendered
  from the backend values above, so the frontend inherits their errors rather than duplicating
  them. `activeDecks.ts:4-310` still holds the official deck id lists; PAX keeps official
  objective compositions, so those lists match today, but a future PAX deck re-composition must
  come from `/variant-data` (`variantDeck`) rather than these constants.

## 5. Categories already safe

"Safe" below means **the official hook/effect/inputs/ability code is off in PAX** (verified on
the live registry: 218/218 official hooks on replaced keys inactive; 0 variant effects; only the
T-0092 E-Res hook registered). It does **not** cover the side paths listed in §2.

| Category | Why safe | Remaining caveat |
|---|---|---|
| **Action cards (12 replaced)** | every official effect/inputs goes through `effect_for` / `inputs_for`; no official hook on a replaced action-card key is active; reaction windows come from the PAX text | none found |
| **Breakthroughs (3)** | behaviour is state-only + `SOURCE_BREAKTHROUGH` hooks; all inactive | none found |
| **Units/mechs (19)** | stats come from the PAX entry; ability hooks `SOURCE_UNIT` inactive | `covered_components` UI mislabel only |
| **Technologies (46)** | hooks, `_ABILITIES`, `register_effect` all gated | `tech_effects`, `pi`, `gls`, coverage status |
| **Agendas (50 replaced + 7 new)** | agenda hooks are keyed by `covers=agendas:<id>` and inactive; new ids have no code (manual); text/target/deck from data | `covert` core rule; rider registry entry |
| **Relics (16 replaced + 4 new + 7 official)** | effect/hook layer gated; new ids manual; official-deck relics are choice O | titan blocker/agent, dynamis/shard on-lost |
| **Leaders (22)** | ability hooks/effects gated | unlock + side registries (§L1-L3) |
| **Promissory notes (16 replaced + 10 own-id Alliances)** | effect/hook layer gated; own-id notes have no effect (manual) | conditions (§N1); Alliance = T-0091 |

## 6. Proposal: what one foundation fix must do

Goal: **for a replaced card, no official evaluator, table, registry, handler or core branch may
run in a PAX game unless it is a declared variant registration (or `inherit_official`).** The
fix must make that statement executable, not documentary.

### F1. One gate, callable from non-hook code — **S**

- Add `variants.component_source(registry, category, id)` (or reuse `rules_hooks.replaced_by`)
  and a `variants.is_replaced(registry, key)` for every `ComponentCategory`, including
  `action_cards`, `public_objectives`, `secret_objectives`, `explores`, `genericcards`.
- Add the missing categories to a map used by non-hook code; do not rely on
  `_SOURCE_CATEGORY` (`rules_hooks.py:910-920`), which exists only for hook sources.
- Acceptance: a unit test asks `is_replaced` for one id of each category and gets the source.

### F2. Gate every side registry at lookup time — **M**

- `leaders.unlock_predicate` / `has_event_unlock` (`leaders.py:130-146`): skip an id-keyed
  predicate and an `unlocks:<id>` hook when `leaders:<id>` is replaced; expose the PAX unlock
  predicate as a variant registration (`register_unlock(..., variant=...)`).
- `faction_components._BLOCKERS/_WINDOW_USES/_HOLD_RESPONSES/_STANDING_WINDOWS`
  (`faction_components.py:59-68`), `cooperative` pulls (`cooperative.py:113-114`),
  `promissory_play._CONDITIONS/_ACTION_BLOCKERS` (`promissory_play.py:62-89`),
  `relic_actions._BLOCKERS/_AGENT_RELICS` (`relic_actions.py:29-49`), `relics._ON_LOST`
  (`relics.py:27`), `relic_planets._VALUES` (`relic_planets.py:22`), `agenda_riders.register`
  (`agenda_riders.py:44-51`) must all resolve through one `active_for(registry, key, variant)`
  helper: an official entry is skipped when the key is replaced; a variant entry needs
  `variant=<source>`.
- Acceptance: a parametrised test iterates the live registries and asserts no entry for a
  replaced key is reachable in PAX unless registered with a variant.

### F3. Objective variant mechanism — **L**

- Registries for evaluator, threshold/payment kind and event offers keyed
  `(source, "<category>:<id>")`, mirroring `_VARIANT_EFFECTS`; the official entry is ignored
  when `public_objectives:<id>` / `secret_objectives:<id>` is replaced.
- Default for a replaced objective with no PAX registration: **manual** (`progress` returns
  `None`, `threshold` 0, scoring needs the operator, payment disabled), matching the existing
  `MANUAL_OBJECTIVES` escape hatch (`objective_progress.py:789-807`).
- Move the PAX event conditions/numbers into registrations: `btv`, `dp`, `dyp`, `sar`, `uf`
  (`objective_events.py:46-55,402-430`); keep `card_amounts` for the text-driven numbers and
  extend it (or the PAX objective registration) for the other 19.
- Acceptance: each PAX objective either has a variant evaluator or reports `manual`; no PAX
  objective returns the official threshold/progress in a PAX registry; official registry is
  unchanged (guard test).

### F4. Plot registry — **M**

- Move the five plot effects to a `plots`/`genericcards` registry keyed
  `genericcards:<id>` with `variant=` support, or add `covers=f"genericcards:{id}"` to every
  plot hook (Enervate's two hooks, Siphon, Seethe reveal/status, Assail, Extract reveal/gain).
- Register the Black Spectrum versions only under `variant="black_spectrum"`.
- Acceptance: with a PAX registry every plot effect on a replaced id is inactive unless the
  variant registration exists; a live test with each of the 5 ids.

### F5. Numbers-from-data rule — **M**

- No numeric literal for a PAX card outside `assets/config`/`assets/data`. Add a guard test that
  walks `pax.json` and, for every replaced card, checks that the accessor used by the mechanism
  (threshold, evaluator constant, plot cost, unlock predicate, tech effect) reads the PAX entry.
- Fix the 19 objectives in F3; move `PREDICTIVE_VOTES` (`agenda_phase.py:413-414`) and the
  GLS branch (`space_cannon.py:55,769-813`) to a variant/data source; move `_DYP_SHIPS` and
  `_DICTATE_LAWS` out of `objective_events.py:54-55` into the registrations.
- Acceptance: the guard fails if a new constant is added for a replaced id.

### F6. Catalogue-wide guard test — **M**

One parametrised test over `registry.variant_replaced`:

1. every official hook whose `hook_component_key` is a replaced key is `variant_active == False`;
2. `effect_for` / `inputs_for` / `ability_for` return `None` or a variant registration;
3. every registry in F2 has no reachable entry for a replaced key without a variant;
4. `objective_progress._PROGRESS` / `THRESHOLDS` / `SPEND_OBJECTIVES`, `objective_events`,
   `exploration._INSTANT_APPLY` and `tech_effects.TECH_CONTEXTS` have no live entry for a
   replaced id without a variant/manual declaration;
5. `pax_component_status` may return `coded` only when (1)-(4) hold.

This is the test that stops the next `E-Res`/`Plot`/`unlocks:`-style leak.

### F7. Truthful coverage/UI status — **S**

- `covered_components()` (`rules_hooks.py:1105-1109`) must take the registry and exclude
  official entries for replaced components, or `component_status(registry, key)` must.
- `pax_component_status` (`variants.py:888-916`) must report `text-only` only when no official
  path is live; otherwise a distinct `official-live` value or `text-only` plus a warning.
- `faction_components.form` (`faction_components.py:396-397`) and `tech_effects` must use it.
- Acceptance: `docs/PAX_COVERAGE.md` generated from a PAX registry marks every §2 path, not
  `text-only`.

### F8. `inherit_official` rollout — **L, stage tickets**

`pax.json.inherit_official` is empty (`pax.json:419`). Cards that keep most of the official text
(`st`, `sdn`, `amd`, `gd`, `gls`, `so2`, ...) currently lose the shared official part
because no variant delta and no flag exist. The foundation fix only needs to provide the gate;
each card's delta/flag belongs to its P4-P7 stage ticket (R67.8 recipe in `docs/WARIANTY.md`).
This is the mirror risk: "PAX text with no logic", not "official logic under PAX text".

### Suggested split

F1 + F2 + F6 + F7 are the core "gate" ticket (S+M+M+S, ~1 block). F3 is the objectives ticket
(L, must land before P3 stage work). F4 is the plots ticket (M, before P5/P6). F5 is the
numbers guard (M) and can ship with F6. F8 is per-card work and stays in the stage tickets.

## 7. Safe to rely on now / open questions

- **Safe for stage tickets to assume:** action cards, breakthroughs, unit stats, and the
  effect/hook layer of technologies, leaders, notes, agendas and relics are off for replaced
  ids (live registry check above). Any ticket that only adds a `variant=` registration and a
  data-driven number can proceed without waiting for the foundation fix.
- **Not safe until the foundation fix:** public/secret objective scoring, payment and bot value;
  leader auto-unlock; plot effects; DMZ resolution; promissory-note playability validation.
- **T-0091 (Alliance):** not audited here; `pax.json.faction_notes` (`:403-418`) and
  `promissory_play.faction_note_id` (`variants.py:736-759`) are the relevant code. R67.6
  (`docs/rules/R67.md:140-156`) is the source; the 10 own-id notes have no effect today.
- **T-0092:** in flight; fixes the 11 numbers-only objectives + E-Res. This audit counts those
  as "being fixed" and lists the other 19 objective numbers as foundation work.
- **`docs/PAX_COVERAGE.md`:** generated file; regenerate after any status change. After the
  T-0092 regeneration it shows `coded 12 / text-only 232` (`:29-34`), counting hook/delta/data
  registrations only; it does not yet flag the non-hook paths in §2.
- **Open question for the orchestrator:** whether "manual" is an acceptable PAX fallback during
  P2-P7. R67.8 point 7 (`docs/rules/R67.md:189-195`) says the PAX version is never played before
  PAX 1.0 is finished, so no interim manual fallback is needed — that argues for F3's
  default-manual to be temporary and for every PAX card to get a variant registration before
  play.
