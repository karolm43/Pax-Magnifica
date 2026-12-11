| key | verdict | text clause | code (file:line) | note |
|---|---|---|---|---|
| action_cards:arch_expedition | match | "Reveal the top 3 cards of an exploration deck that matches a planet you control; gain any relic fragments that you reveal and discard the rest" | src/core/hooks/action_cards_economy.py:48 "_REVEAL = 3"; effect at :71 passes _REVEAL to exploration.reveal_fragments | Deck must be in targets.matching_decks (traits of controlled planets), validated at :58-59; reveal_fragments gains fragment-resolution cards and discards the rest (src/core/exploration.py:286) |
