| key | verdict | text clause | code (file:line) | note |
|---|---|---|---|---|
| units:mahact_infantry | match | "After this unit is destroyed, gain 1 commodity or convert 1 of your commodities to a trade good" | src/core/hooks/factions/mahact.py:494 | Convert path "economy.convert_commodities_to_trade_goods(state, player_id, 1)" at :505; gain path "economy.gain_commodities(state, player_id, 1)" at :508; one pick per destroyed unit via _legionnaire_picks at :466 |
