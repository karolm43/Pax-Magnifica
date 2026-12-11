| key | verdict | text clause | code (file:line) | note |
| --- | --- | --- | --- | --- |
| explores:majent | match | "Gain 1 command token and 3 trade goods." | src/core/exploration_frontier.py:230 ""major entropic field": _entropic(1, 3)"; src/core/exploration_frontier.py:111 "summary = _gain_tokens(state, ex, amount_tokens, param)"; src/core/exploration_frontier.py:112 "economy.gain_trade_goods(state, ex.player_id, trade_goods)" | Registered as 1 command token and 3 trade goods; the token gain is capped only by reinforcements (line 93). |
