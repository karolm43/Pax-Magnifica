| key | verdict | text clause | code (file:line) | note |
| --- | --- | --- | --- | --- |
| explores:kel2 | match | "Gain 2 command tokens." | src/core/exploration_frontier.py:121 "return _tokens_options(state, ex, 2)"; src/core/exploration_frontier.py:127 "return _gain_tokens(state, ex, 2, param) + ".""; src/core/exploration_frontier.py:98 "command_tokens.gain_from_reinforcements(state, ex.player_id, {pool: gain})" | Gains 2 command tokens in the chosen pool, capped only by tokens left in reinforcements (line 93). |
