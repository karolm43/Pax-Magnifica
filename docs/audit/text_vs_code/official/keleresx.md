# official/keleresx - text vs code (T-0285, batch 2)

| key | verdict | text clause | code (file:line) | note |
| --- | --- | --- | --- | --- |
| promissory_notes:riderx | match | "You cannot vote on this agenda. Predict aloud an outcome ... If your prediction is correct, draw 1 action card and gain 2 trade goods. Then, return this card to the Keleres player." | src/core/hooks/factions/keleres.py:1004 | Same factory as `ridera`/`riderm` (`RIDERS = ("ridera", "riderm", "riderx")`, keleres.py:97). Prediction + `block_voter`. Packet does not quote `settle`: confirmed outside packet at keleres.py:1018-1032 - correct prediction draws `RIDER_ACTION_CARDS` (1) and gains `RIDER_TRADE_GOODS` (2) (keleres.py:125-126), then returns the note after the agenda effect; a voided/stale agenda returns it. |
