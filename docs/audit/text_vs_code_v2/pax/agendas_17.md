# pax/agendas_17 - text vs code v2 (T-0328)

| key | verdict | text clause | code (file:line) | note |
| --- | --- | --- | --- | --- |
| agendas:sanctions | match | "For: The player who cast the most votes For places 1 of their control tokens on this card. A player whose control token is on this card can have a maximum of 5 action cards in their hand. All other players can have a maximum of 3 action cards in their hand. Against: The player who cast the most votes Against draws 5 action cards." | `src/core/hooks/agendas_pax_3.py:540` | Token placed by the top "For" voter (`:540-544`); hand limits 5 / 3 are read from the card text and applied by token holding (`:554-562`, `src/core/card_amounts.py:306-309`); a player immune to hand limits is exempt (`:558-559`). Against: the top "Against" voter draws the text's 5 action cards (`:565-573`). |
