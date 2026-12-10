# pax/keleresx - text vs code (T-0285, batch 6)

| key | verdict | text clause | code (file:line) | note |
| --- | --- | --- | --- | --- |
| `promissory_notes:riderx` | match | "You cannot vote on this agenda. Predict aloud an outcome of this agenda. If your prediction is correct, draw 1 action card and gain 2 trade goods. Then, return this card to the Keleres player." | `src/core/hooks/factions/keleres.py:1004` `rider`: stores the prediction, `place_in_play`, `agenda_phase.block_voter`; payout in `settle` (`keleres.py:1026-1028`); `keleres.py:1034`/`1037` return on void/stale | Same shared maker as `ridera`/`riderm`. The payout lines are not quoted in the packet; read in the cited file to confirm: `RIDER_ACTION_CARDS = 1`, `RIDER_TRADE_GOODS = 2` (`keleres.py:125-126`); settled after the agenda effect (ruling 2). |
