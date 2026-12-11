# official/explores_52 - text vs code v2 (T-0328)

| key | verdict | text clause | code (file:line) | note |
| --- | --- | --- | --- | --- |
| explores:mo1 | match | "You may place 1 infantry from your reinforcements on this planet." | src/core/exploration.py:409 | _apply_mercenary places 1 infantry via _add_unit; options (388-401) offer the placement or Skip, gated on reinforcements. |
