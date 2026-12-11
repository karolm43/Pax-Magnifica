| key | verdict | text clause | code (file:line) | note |
|---|---|---|---|---|
| technologies:st | match | "reduce the combined cost of the produced units by 1 for each of your space docks on a planet in home systems" | src/core/production.py:1492-1498 | sarween_discount returns sarween_home_docks in a PAX game at :1496-1498; exhaust eligibility requires a home-system dock production at :1480-1489; base -1 clause at src/core/hooks/technologies.py:171 |
