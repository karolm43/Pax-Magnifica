# pax/agendas_13 - text vs code v2 (T-0328)

| key | verdict | text clause | code (file:line) | note |
| --- | --- | --- | --- | --- |
| agendas:plowshares | match | "For: Each player removes half of their infantry on each planet they control, rounding down. Each player gains trade goods equal to the number of their infantry removed. The player who cast the most votes For may explore every planet from which their infantry were removed. Against: The player who cast the most votes Against places 1 infantry from their reinforcements on each planet they control." | `src/core/hooks/agendas_pax.py:299` | Per planet the removal is `count // 2`, rounding down (`:351-352`); 1 trade good per removed infantry is accumulated and paid (`:371-377`); the top "For" voter explores every planet they lost infantry from (`:378-389`). Against: the top "Against" voter places 1 infantry on each controlled planet (`:402-415`). |
