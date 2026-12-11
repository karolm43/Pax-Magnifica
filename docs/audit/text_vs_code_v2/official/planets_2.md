| key | verdict | text clause | code (file:line) | note |
|---|---|---|---|---|
| planets:emelpar | match | "You may exhaust this card at the end of your turn to ready another component that isn't a strategy card" | src/core/hooks/planets_legendary.py:431 | Guard "Choose an exhausted component that is not a strategy card ('target')" at :431-432; targets are exhausted planets/techs/relics/legendaries/leaders/breakthrough at :353-369; exhaust at end of turn via _register_timed wrapper at :132-133 |
