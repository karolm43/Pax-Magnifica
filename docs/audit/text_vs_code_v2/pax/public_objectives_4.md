| key | verdict | text clause | code (file:line) | note |
|---|---|---|---|---|
| public_objectives:master_science | match | "Control more readied planets than the combined total of 2 of your neighbors" | src/core/objective_progress.py:1568-1570 | fixed threshold 1 at :1569; progress is mine minus the two weakest neighbours' readied totals (_pax_master_science), so >=1 iff mine exceeds that pair sum |
| public_objectives:monument | match | "Spend 10 resources" | src/core/objective_progress.py:149-157 | TEXT_AMOUNT_OBJECTIVES member (src/core/card_amounts.py:26), threshold read from card text (10) at :157; progress _p_resources at :1632 |
| public_objectives:revolutionize | match | "Have more neighbors than each 2 of your neighbors" | src/core/objective_progress.py:1575-1577 | _TEXT_AMOUNT_THRESHOLD bound to the card-text number (2) at :1719-1722; progress _pax_revolutionize calls _beats_n_neighbours(_p_neighbours, 2) capped at 2 |
| public_objectives:sway_council | match | "Spend 10 influence" | src/core/objective_progress.py:149-157 | TEXT_AMOUNT_OBJECTIVES member (src/core/card_amounts.py:26), threshold read from card text (10) at :157; progress _p_influence at :1633 |
