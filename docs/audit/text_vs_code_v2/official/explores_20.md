| key | verdict | text clause | code (file:line) | note |
| --- | --- | --- | --- | --- |
| explores:exp1 | match | "If you have at least 1 mech on this planet, or if you remove 1 infantry from this planet, ready this planet." | src/core/exploration.py:650 | "_hazard_apply(state, ex, cur, option, param, _reward_ready)"; _reward_ready calls exhaust.ready_planets for the explored planet (line 630), with the same mech-or-remove-1-infantry options as cm1. |
