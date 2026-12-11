| key | verdict | text clause | code (file:line) | note |
|---|---|---|---|---|
| technologies:pi | match | "cast 1 additional vote for each of your structures on the game board. Then, if the outcome you voted for is resolved, ready this card" | src/core/agenda_phase.py:650-652 | predictive_votes returns structure_count when the official version is not active at :650-652 and requires at least 1 structure at :674-676; card readied when vote.outcome equals the resolved outcome at :1169-1171 |
