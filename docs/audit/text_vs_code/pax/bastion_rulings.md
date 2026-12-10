# pax/bastion_rulings - text vs code (T-0285, batch 5)

| key | verdict | text clause | code (file:line) | note |
| --- | --- | --- | --- | --- |
| `(rulings without a component - 2 sections)` | unclear | "The planet's resource value is increased by two with Helios II, not three; the bonuses of Helios I and Helios II do not stack." | `src/core/hooks/factions/bastion.py:494` `helios_one()` `if HELIOS2 in state.players[player_id].technologies: return 0`; `:506` `helios_two()` -> `_HELIOS[HELIOS2]` (`= 2`) | Neither section matched a component heading, so this packet has no card text of its own. Read against the `bastion` packet's quoted code the +2 and the no-stacking both hold, but this packet offers nothing to check. The other section ("Ordinian - 4X41D "Hyperion" VI (Legendary Planet)") is empty. |
