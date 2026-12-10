# official/keleresa - text vs code (T-0285, batch 2)

| key | verdict | text clause | code (file:line) | note |
| --- | --- | --- | --- | --- |
| promissory_notes:ridera | match | "You cannot vote on this agenda. Predict aloud an outcome ... If your prediction is correct, draw 1 action card and gain 2 trade goods. Then, return this card to the Keleres player." | src/core/hooks/factions/keleres.py:1004 | Prediction plus `agenda_phase.block_voter` (no vote); the note goes faceup until the payout (1015). Packet does not quote `settle`: confirmed outside packet at keleres.py:1018-1032 - on a correct prediction draws `RIDER_ACTION_CARDS` (1) and gains `RIDER_TRADE_GOODS` (2) (keleres.py:125-126), then returns the note; it settles after the agenda effect (1045-1047, ruling 2), and a voided/stale agenda returns the note. |
