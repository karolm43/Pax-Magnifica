# pax/agendas_22 - text vs code v2 (T-0328)

| key | verdict | text clause | code (file:line) | note |
| --- | --- | --- | --- | --- |
| agendas:warrant | match | "The non-elected player who cast the most votes for the elected player places 1 of their control tokens on this card. The elected player gains this card and draws 2 secret objectives. The owner of this card plays with their secret objectives revealed. When the owner of this card would discard a secret objective, a player whose control token is on this card may take that secret objective instead." | `src/core/hooks/agendas_pax_3.py:842` | Elected player draws the text's 2 secret objectives revealed (`:845-847`, count via `card_amounts.law_secret_objectives`); the other top voter places the control token (`:848-850`); on a would-discard the token holders are offered the objective instead of it returning to the deck (`:874-894`). |
