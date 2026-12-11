| key | verdict | text clause | code (file:line) | note |
|---|---|---|---|---|
| units:yin_mech | match | "spend 2 additional influence to instead replace 1 mech with 1 mech" | src/core/hooks/factions/yin.py:198-204 | discount, infantry and mech amounts read from card text (src/core/card_amounts.py:502-510 patterns) and applied at :199-203, discount only when a Moyin's Ashes is on the combat planet (:177-181, :198-199); PAX version gate at :168-174 |
