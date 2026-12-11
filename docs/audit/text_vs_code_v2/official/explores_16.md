| key | verdict | text clause | code (file:line) | note |
| --- | --- | --- | --- | --- |
| explores:dv1 | match | "Draw 1 secret objective." | src/core/exploration_frontier.py:196 | "secret_objectives.draw(state, ex.player_id, param)" draws 1; the over-limit branch (lines 174-189) forces returning one, and the drawn card is shuffled back at secret_objectives.py:124-127 (append back then shuffle), matching the three-scored ruling. |
