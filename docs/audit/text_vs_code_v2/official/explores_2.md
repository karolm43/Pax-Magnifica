| key | verdict | text clause | code (file:line) | note |
| --- | --- | --- | --- | --- |
| explores:cm1 | match | "If you have at least 1 mech on this planet, or if you remove 1 infantry from this planet, gain 1 trade good." | src/core/exploration.py:656 | "_hazard_apply(state, ex, cur, option, param, _reward_trade_good)"; options (lines 571-587) require a mech (mechs > 0) or removal of 1 infantry (line 613), and _reward_trade_good gains 1 TG (line 637). |
