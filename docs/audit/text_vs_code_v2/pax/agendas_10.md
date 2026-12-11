# pax/agendas_10 - text vs code v2 (T-0328)

| key | verdict | text clause | code (file:line) | note |
| --- | --- | --- | --- | --- |
| agendas:disarmament | match | "Remove each ground force on the elected planet; the player who controls that planet gains 1 trade good for each infantry removed and 2 trade goods for each mech removed. The other player who cast the most votes for the elected planet gives the owner of the elected planet 1 promissory note from their hand." | `src/core/hooks/agendas_pax.py:220` | Each owner's ground forces are removed (`:249-272`); trade goods are `infantry + 2 x mech` paid to the planet owner (`:277-279`); the other top voter for the planet is read before removal and queued 1 note to the owner (`:238-242`, `:280-281`). |
