# official/explores - text vs code (T-0285, batch 2)

| key | verdict | text clause | code (file:line) | note |
| --- | --- | --- | --- | --- |
| explores:aw1 | match | "You may gain 2 commodities, or you may convert up to 2 of your commodities to trade goods." | src/core/exploration.py:659 | Packet has no code (declared core rule, id at hooks/explores.py:27). Confirmed outside packet: `_opts_warehouses`/`_apply_warehouses` - gain 2 (commodity cap) or convert 1..min(2, held). |
| explores:aw2 | match | same as aw1 | src/core/exploration.py:659 | Same handler by card name; id at hooks/explores.py:27. |
| explores:aw3 | match | same as aw1 | src/core/exploration.py:659 | Same handler by card name. |
| explores:aw4 | match | same as aw1 | src/core/exploration.py:659 | Same handler by card name. |
| explores:biotic | match | "This planet has a green technology specialty; if this planet already has a technology specialty, this planet's resource and influence values are each increased by 1 instead." | src/core/planet_stats.py:149 | Packet has no code. Confirmed: attachment with `techSpeciality` adds the specialty, else +1/+1 (149-161); attachment data `biotic` in assets/data/attachments/attachments.json:4-6. |
| explores:cm1 | match | "If you have at least 1 mech on this planet, or if you remove 1 infantry from this planet, gain 1 trade good." | src/core/exploration.py:596 | Packet has no code. Confirmed: `_opts_hazard_plain` (mech or remove 1 infantry) + `_apply_core_mine` -> `_reward_trade_good` (653, 634). |
| explores:cm2 | match | same as cm1 | src/core/exploration.py:596 | Same handler by card name. |
| explores:cm3 | match | same as cm1 | src/core/exploration.py:596 | Same handler by card name. |
| explores:crf1 | match | "ACTION: Purge 3 of your cultural relic fragments to gain 1 relic." | src/core/relic_forge.py:27 | Packet has no code. Confirmed: count/type/reward parsed from the card text by `_ACTION` regex; `forge` purges and draws `rule.relics`; empty deck still purges (ruling 1); eliminated fragments discarded (`relic_fragments.discard_all`). |
| explores:crf2 | match | same as crf1 | src/core/relic_forge.py:27 | Same handler; kind must be uniform and wildcards allowed (`validate`, 122-150). |
| explores:crf3 | match | same as crf1 | src/core/relic_forge.py:27 | Same handler. |
| explores:crf4 | match | same as crf1 | src/core/relic_forge.py:27 | Same handler. |
| explores:crf5 | match | same as crf1 | src/core/relic_forge.py:27 | Same handler. |
| explores:crf6 | match | same as crf1 | src/core/relic_forge.py:27 | Same handler. |
| explores:crf7 | match | same as crf1 | src/core/relic_forge.py:27 | Same handler. |
| explores:crf8 | match | same as crf1 | src/core/relic_forge.py:27 | Same handler. |
| explores:crf9 | match | same as crf1 | src/core/relic_forge.py:27 | Same handler. |
| explores:cybernetic | match | "This planet has a yellow technology specialty; if this planet already has a technology specialty, ... +1 instead." | src/core/planet_stats.py:149 | Packet has no code. Confirmed as `biotic`; attachment data `cybernetic` in attachments.json:19-21. |
| explores:dmz | match | "Return all structures ... to your reinforcements. Then, return all ground forces ... to the space area. Attach: Units cannot be committed to, produced on, or placed on this planet." | src/core/exploration.py:949 | Packet has no code. Confirmed: `_apply_attach` - ground forces to space, structures/non-space units removed (963-980); the placement/production ban lives in strategy_cards/common.py:89 and planet_stats (`is_demilitarized`), cited in the packet but not quoted. |
| explores:ds | match | "This planet's resource value is increased by 2 and its influence value is increased by 1." | src/core/planet_stats.py:149 | Packet has no code. Confirmed: attachment modifiers from data, `resourcesModifier: 2`, `influenceModifier: 1` (assets/data/attachments/attachments.json:40-45), applied at planet_stats.py:150-151. |
| explores:dv1 | match | "Draw 1 secret objective." | src/core/exploration_frontier.py:167 | Packet has no code. Confirmed: `_derelict_options`/`_derelict_apply`; over-limit ruling (three scored secrets -> draw then shuffle back) implemented at 174-189. |
| explores:dv2 | match | same as dv1 | src/core/exploration_frontier.py:167 | Same handler by card name. |
| explores:dw | match | "Draw 1 relic." | src/core/exploration_frontier.py:143 | Packet has no code. Confirmed: `_dead_world_options`/`_apply` draws one relic. |
| explores:ed1 | match | "ACTION: You may spend 6 resource and purge this card to research 1 technology." | src/core/hooks/frontier_cards.py:43 | `_COST` not quoted; resolved at frontier_cards.py:43 (`= 6`). `_action` requires 6 resources available (ruling 1), purges the card, opens the research window (68-78). |
| explores:ed2 | match | same as ed1 | src/core/hooks/frontier_cards.py:43 | Same registration loop over `ENIGMATIC_DEVICE_IDS = ("ed1","ed2")` (42, 103-104). |
| explores:ent | match | "Gain 1 command token and 2 trade goods." | src/core/exploration_frontier.py:228 | Packet has no code. Confirmed: `_entropic(1, 2)` -> 1 token + 2 TG. |
| explores:exp1 | match | "If you have at least 1 mech ... or if you remove 1 infantry ..., ready this planet." | src/core/exploration.py:596 | Packet has no code. Confirmed: `_opts_hazard_plain` + `_apply_expedition` -> `_reward_ready` (647, 627). |
| explores:exp2 | match | same as exp1 | src/core/exploration.py:596 | Same handler by card name. |
| explores:exp3 | match | same as exp1 | src/core/exploration.py:596 | Same handler by card name. |
| explores:fb1 | match | "You may gain 1 commodity, or you may spend 1 trade good or 1 commodity to draw 1 action card." | src/core/exploration.py:726 | Packet has no code. Confirmed: `_opts_functioning_base` + `_apply_pay` (`gain`, `draw_tg`, `draw_commodity`). |
| explores:fb2 | match | same as fb1 | src/core/exploration.py:726 | Same handler by card name. |
| explores:fb3 | match | same as fb1 | src/core/exploration.py:726 | Same handler by card name. |
| explores:fb4 | match | same as fb1 | src/core/exploration.py:726 | Same handler by card name. |
| explores:frln1 | match | "You may produce 1 unit in this system; you may spend influence as if it were resources to produce this unit." | src/core/exploration.py:438 | Packet has no code. Confirmed: `ProductionGrant(units=1, influence_as_resources=True)`. |
| explores:frln2 | match | same as frln1 | src/core/exploration.py:438 | Same handler by card name. |
| explores:frln3 | match | same as frln1 | src/core/exploration.py:438 | Same handler by card name. |
| explores:gamma | match | "Place a gamma wormhole token in this system. Then, purge this card." | src/core/exploration.py:1079 | Packet has no code. Confirmed: `_apply_token` gamma branch - adds "GAMMA" to `system.wormhole_tokens` and purges the card (entropic scar: token returns, card purged). |
| explores:gw | match | same as gamma | src/core/exploration.py:1079 | Same branch: card `gw` also carries `attachmentId: "gamma"` (assets/data/explores/explores.json:57-64). |
| explores:hrf1 | match | "ACTION: Purge 3 of your hazardous relic fragments to gain 1 relic." | src/core/relic_forge.py:27 | Packet has no code. Same handler as the cultural fragments, kind from the card text. |
| explores:hrf2 | match | same as hrf1 | src/core/relic_forge.py:27 | Same handler. |
| explores:hrf3 | match | same as hrf1 | src/core/relic_forge.py:27 | Same handler. |
| explores:hrf4 | match | same as hrf1 | src/core/relic_forge.py:27 | Same handler. |
| explores:hrf5 | match | same as hrf1 | src/core/relic_forge.py:27 | Same handler. |
| explores:hrf6 | match | same as hrf1 | src/core/relic_forge.py:27 | Same handler. |
| explores:hrf7 | match | same as hrf1 | src/core/relic_forge.py:27 | Same handler. |
| explores:ion | match | "Place the ion storm token in this system with either side faceup. Then, place this card in the common play area." | src/core/exploration.py:1108 | Packet has no code. Confirmed: token side from the player's `param`, card into `decks.common_play_area`; the end-of-substep flip lives in core/ion_storm.py (declared in hooks/frontier_cards.py:40), not quoted in the packet. |
| explores:irf1 | match | "ACTION: Purge 3 of your industrial relic fragments to gain 1 relic." | src/core/relic_forge.py:27 | Packet has no code. Same handler as the cultural fragments. |
| explores:irf2 | match | same as irf1 | src/core/relic_forge.py:27 | Same handler. |
| explores:irf3 | match | same as irf1 | src/core/relic_forge.py:27 | Same handler. |
| explores:irf4 | match | same as irf1 | src/core/relic_forge.py:27 | Same handler. |
| explores:irf5 | match | same as irf1 | src/core/relic_forge.py:27 | Same handler. |
| explores:kel1 | match | "Gain 2 command tokens." | src/core/exploration_frontier.py:118 | Packet has no code. Confirmed: `_keleres_options`/`_keleres_apply` -> `_gain_tokens(..., 2, pool)`. |
| explores:kel2 | match | same as kel1 | src/core/exploration_frontier.py:118 | Same handler by card name. |
| explores:lc1 | match | "Draw 2 action cards." | src/core/exploration_frontier.py:130 | Packet has no code. Confirmed: `_lost_crew_apply` -> `draw_action_cards(state, pid, 2)`. |
| explores:lc2 | match | same as lc1 | src/core/exploration_frontier.py:130 | Same handler by card name. |
| explores:lf1 | match | "You may gain 1 commodity, or you may spend 1 trade good or 1 commodity to place 1 mech from your reinforcements on this planet." | src/core/exploration.py:740 | Packet has no code. Confirmed: `_opts_fabricators` + `_apply_pay` -> `board_reinforcements.place_unit(..., "mech")`, with the empty-reinforcements board source (ruling 2). |
| explores:lf2 | match | same as lf1 | src/core/exploration.py:740 | Same handler by card name. |
| explores:lf3 | match | same as lf1 | src/core/exploration.py:740 | Same handler by card name. |
