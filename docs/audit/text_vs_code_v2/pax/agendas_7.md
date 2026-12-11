# pax/agendas_7 - text vs code v2 (T-0328)

| key | verdict | text clause | code (file:line) | note |
| --- | --- | --- | --- | --- |
| agendas:committee | match | "The elected player gains this card and gives each other player who voted for them 1 promissory note from their hand (in order of most votes to least), if able. Before players vote on an agenda that requires a player to be elected, the owner of this card may discard this card to choose the player to be elected. Players do not vote on that agenda. The owner of this card is considered to have cast the most votes for the resolved outcome." | `src/core/hooks/agendas_pax_3.py:431` | Notes queued 1 per voter in ranked vote order (`:431-438`, one note per receiver in `src/core/agenda_tally.py:436-456`). Owner's discard-to-elect offer before a player-election vote (`:441-468`); resolution removes the law, elects without a vote and sets `deemed_top` to the owner (`:474-475`). |
