# pax/agendas_6 - text vs code v2 (T-0328)

| key | verdict | text clause | code (file:line) | note |
| --- | --- | --- | --- | --- |
| agendas:cladenstine | match | "For: The player who cast the most votes For gains 2 command tokens and takes the speaker token. Then, each player removes 1 command token from the command sheet of the player to their left and returns it to that player's reinforcements. Against: Each player removes 1 command token from their fleet pool. Exhaust the Politics strategy card." | `src/core/hooks/agendas_pax_1.py:778` | Top "For" voter takes the speaker token, then the split-2-tokens follow-up (`:778-784`, `:708-712`); the left-neighbour removal chain asks each player to pick a pool of the player on their left (`:715-735`, applied `:748-772`, player to the left at `:227`). Against removes 1 fleet token per player and exhausts Politics (`:805-810`). |
