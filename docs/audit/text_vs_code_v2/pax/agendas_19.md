# pax/agendas_19 - text vs code v2 (T-0328)

| key | verdict | text clause | code (file:line) | note |
| --- | --- | --- | --- | --- |
| agendas:seed_empire | match | "For: The player with the most victory points (speaker breaks ties) gains the speaker token and 1 victory point, then gives 1 promissory note to each other player who voted For (in order of most to least votes), if able. Against: The player with the least victory points (speaker breaks ties) gains 1 victory point, draws 3 action cards, and adds 1 command token from their reinforcements to each of their tactic, fleet, and strategy pools." | `src/core/hooks/agendas_pax.py:937` | A VP tie goes to the speaker's choice (`:938-963`); For applies speaker token + 1 VP + notes in ranked vote order to each other "For" voter (`:917-926`); Against applies 1 VP, 3 action cards (`:107`, `:928`) and 1 reinforcement token to each of the three pools (`:932-934`). |
