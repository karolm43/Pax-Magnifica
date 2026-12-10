# pax/action_cards_2 - text vs code (T-0285, batch 4)

| key | verdict | text clause | code (file:line) | note |
| --- | --- | --- | --- | --- |
| action_cards:deadly_plot | match | "If you voted for or predicted another outcome, discard the agenda instead ... Then, exhaust all of your planets." | `src/core/hooks/reactions_agenda.py:1021` | Requires a pending outcome the player did not back, `void_agenda`, then every controlled planet exhausted. |
| action_cards:decoy | match | "Remove up to 2 of your ground forces from the game board and place them on a planet you control in the active system." | `src/core/hooks/reactions_tactical.py:585` | 1..`_DECOY_MAX` ground forces, each source checked for availability, moved by `transfer_units` (damaged mechs stay damaged). |
| action_cards:dh1 | match | "Destroy that unit." | `src/core/hooks/reactions_combat.py:1369` | The chosen unit must be one that used SUSTAIN DAMAGE; exactly that copy is destroyed. |
| action_cards:dh2 | match | "Destroy that unit." | `src/core/hooks/reactions_combat.py:1369` | Same shared effect (`DIRECT_HIT = ("dh1", "dh2", "dh3", "dh4")`). |
| action_cards:dh3 | match | "Destroy that unit." | `src/core/hooks/reactions_combat.py:1369` | Same shared effect. |
| action_cards:dh4 | match | "Destroy that unit." | `src/core/hooks/reactions_combat.py:1369` | Same shared effect. |
| action_cards:diplo_rider | match | "You cannot vote on this agenda. Predict aloud an outcome ... Each other player places a command token from their reinforcements in that system." | `src/core/hooks/reactions_agenda.py:630` | Shared rider shell (prediction stored, then `block_voter`); the "choose 1 system, others place a token" reward is `_diplo_reward`, not printed in the packet. |
| action_cards:disable | match | "Your opponents' PDS units lose PLANETARY SHIELD and SPACE CANNON during this invasion." | `src/core/hooks/reactions_invasion.py:543` | Attacker-only, `Duration.INVASION` effect plus a PERMIT on `POINT_PDS_DISABLED`; bombardment is reopened. |
| action_cards:disgrace | match | "That player must choose a different strategy card instead, if able." | `src/core/hooks/reactions_stop.py:152` | Undoes the just-made pick when needed and records the forbidden strategy card for the phase. |
| action_cards:distinguished | match | "Cast 5 additional votes for that outcome." | `src/core/hooks/reactions_agenda.py:955` | `agenda_phase.add_votes(..., _DISTINGUISHED_VOTES)`; the 5 is a constant not expanded in the packet. |
| action_cards:divert_funding | match | "Return a non-unit upgrade, non-faction technology that you own to your technology deck. Then, research another technology." | `src/core/hooks/action_cards_economy.py:121` | Return target limited to `returnable_techs`, an empty research pool raises, then `return_technology` + `research_offer.begin` with the allowed list excluding the returned card. |
| action_cards:dp1 | match | "Choose another player; that player must give you 1 promissory note from their hand." | `src/core/hooks/reactions_agenda.py:763` | Target limited to other players holding notes and not yet targeted this agenda; the note is chosen by the target through a mandatory offer. |
| action_cards:dp2 | match | "Choose another player; that player must give you 1 promissory note from their hand." | `src/core/hooks/reactions_agenda.py:763` | Same shared effect (`_DIPLOMATIC_PRESSURE = ("dp1", "dp2", "dp3", "dp4")`). |
| action_cards:dp3 | match | "Choose another player; that player must give you 1 promissory note from their hand." | `src/core/hooks/reactions_agenda.py:763` | Same shared effect. |
| action_cards:dp4 | match | "Choose another player; that player must give you 1 promissory note from their hand." | `src/core/hooks/reactions_agenda.py:763` | Same shared effect. |
