# pax/agendas_21 - text vs code v2 (T-0328)

| key | verdict | text clause | code (file:line) | note |
| --- | --- | --- | --- | --- |
| agendas:unconventional | match | "For: Each player who voted For draws 2 action cards. Each player who voted Against gains 1 command token. Against: Each player who voted Against or abstained discards their action cards. The player that cast the most votes For chooses one strategy card to become exhausted." | `src/core/hooks/agendas_pax_5.py:181` | For voters draw the text's 2 action cards (`:181-190`, amount via `card_amounts.law_draw_amount`); Against voters gain 1 token from reinforcements into a pool of their choice (`:193-224`). Against outcome: Against voters and abstainers discard their whole hand (`:227-238`) and the top "For" voter chooses a strategy card to exhaust (`:259-273`; top-voter query bound at `:165-167`). |
