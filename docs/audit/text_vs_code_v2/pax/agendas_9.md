# pax/agendas_9 - text vs code v2 (T-0328)

| key | verdict | text clause | code (file:line) | note |
| --- | --- | --- | --- | --- |
| agendas:crisis | match | "Each player may resolve the secondary ability of the elected strategy card without spending a command token; command tokens placed by the ability are placed from a player's reinforcements, instead. The player who cast the most votes for the elected strategy card may choose to spend a token from their strategy pool in order to resolve the primary ability, instead." | `src/core/hooks/agendas_pax_2.py:700` | Free-secondary window for every player at zero token cost (`src/core/hooks/agendas_directives.py:662-679`, reused at `agendas_pax_2.py:707`); the top voter for the elected card is recorded (`:708-719`) and, if they did not follow the secondary, offered the primary for 1 strategy-pool token to spend instead (`:776-836`). |
