| key | verdict | text clause | code (file:line) | note |
|---|---|---|---|---|
| planets:primor | match | "You may exhaust this card at the end of your turn to place up to 2 infantry from your reinforcements on any planet you control" | src/core/hooks/planets_legendary.py:70 | "_INFANTRY_MAX = 2  # \"up to 2 infantry\""; count 1..2 on one controlled planet at :327-329 "unit_ops.place_units(state, system_of_planet(state, planet), planet, pid, \"infantry\", count)" |
