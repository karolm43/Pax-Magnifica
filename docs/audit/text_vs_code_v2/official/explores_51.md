# official/explores_51 - text vs code v2 (T-0328)

| key | verdict | text clause | code (file:line) | note |
| --- | --- | --- | --- | --- |
| explores:minent | match | "Gain 1 command token and 1 trade good." | src/core/exploration_frontier.py:231 | "minor entropic field": _entropic(1, 1); apply gains 1 token (111) and economy.gain_trade_goods(..., trade_goods) (112). |
