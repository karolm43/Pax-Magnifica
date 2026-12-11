| key | verdict | text clause | code (file:line) | note |
|---|---|---|---|---|
| public_objectives:trade_routes | match | "Spend 7 trade goods" | src/core/objective_progress.py:149-157 | TEXT_AMOUNT_OBJECTIVES member (src/core/card_amounts.py:26), threshold read from card text (7) at :157; progress _p_trade_goods at :1638 |
| public_objectives:vast_reserves | match | "Spend 9 influence, 9 resources, and 9 trade goods" | src/core/objective_progress.py:149-157 | TEXT_AMOUNT_OBJECTIVES member (src/core/card_amounts.py:26) and MIXED at src/core/card_amounts.py:41; threshold_from_text sums 9+9+9 at :157; progress _p_spend_both at :1639 |
