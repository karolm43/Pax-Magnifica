| key | verdict | text clause | code (file:line) | note |
|---|---|---|---|---|
| units:mahact_infantry2 | match | "capture it and gain 1 commodity or convert 1 of your commodities to a trade good" | src/core/hooks/factions/mahact.py:599-606 | captured count added to infantry_ii_on_card at :600 then per-unit commodity picks at :606; PAX turn-start placement and readied-on-gain hooks at :609-621; destinations text-parsed at src/core/hooks/technologies_passive.py:347-399 |
