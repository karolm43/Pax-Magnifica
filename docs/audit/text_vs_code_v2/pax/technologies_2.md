| key | verdict | text clause | code (file:line) | note |
|---|---|---|---|---|
| technologies:ie | match | "for every 2 of your structures on the game board, you may place 1 of the produced units in adjacent systems that contain your units" | src/core/production.py:1354 | allowance is player_structures // 2 when the PAX clause applies; ACTION effect spends 1 strategy token, exhausts the card and gains 1 token in the home system at src/core/hooks/technologies_pax.py:1391-1402 |
