# pax/agendas_16 - text vs code v2 (T-0328)

| key | verdict | text clause | code (file:line) | note |
| --- | --- | --- | --- | --- |
| agendas:regulations | match | "For: The player who cast the most votes For places 1 of their control tokens on this card. A player whose control token is on this card can have a maximum of 5 of their command tokens in their fleet pool. All other players can have a maximum of 4 of their command tokens in their fleet pool. Against: The player who cast the most votes Against places 2 command tokens from their reinforcements in their fleet pool." | `src/core/hooks/agendas_pax_3.py:581` | Token placed by the top "For" voter and every fleet pool trimmed to its new cap (`:581-593`); caps 5 / 4 are read from the card text (`src/core/card_amounts.py:312-315`) and applied as the fleet-pool cap (`agendas_pax_3.py:596-608`). Against: the top "Against" voter places the text's 2 tokens in the fleet pool (`:611-622`). |
