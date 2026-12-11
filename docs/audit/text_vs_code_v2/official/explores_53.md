# official/explores_53 - text vs code v2 (T-0328)

| key | verdict | text clause | code (file:line) | note |
| --- | --- | --- | --- | --- |
| explores:mo2 | match | "You may place 1 infantry from your reinforcements on this planet." | src/core/exploration.py:409 | Same handler by card name "mercenary outfit" (registered 786/797); _apply_mercenary places 1 infantry, Skip offered (388-401). |
