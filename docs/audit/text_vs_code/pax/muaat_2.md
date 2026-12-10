# pax/muaat_2 - text vs code (T-0285, batch 7)

| key | verdict | text clause | code (file:line) | note |
| --- | --- | --- | --- | --- |
| units:muaat_warsun2 | unclear | "During an action, you may assign a hit to this unit to treat 1 system other than the Mecatol Rex system that contains your flagship as if it were a supernova for the duration of that action." | `src/core/hooks/factions/muaat.py:78` - `PROTOTYPE_WAR_SUN_UNIT = "muaat_warsun2"` | Packet carries no function body for this id, only the constant; no code line to compare against the two clauses ("lose PLANETARY SHIELD", supernova offer). The three named tests suggest the offer exists, but the packet does not quote the rule that implements it. |
