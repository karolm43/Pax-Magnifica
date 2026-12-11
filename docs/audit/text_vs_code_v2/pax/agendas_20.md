# pax/agendas_20 - text vs code v2 (T-0328)

| key | verdict | text clause | code (file:line) | note |
| --- | --- | --- | --- | --- |
| agendas:standardization | match | "The elected player places command tokens from their reinforcements until they have 3 tokens in their tactic pool, 3 tokens in their fleet pool, and 2 tokens in their strategy pool. They return any excess tokens to their reinforcements, then the other player who cast the most votes for the elected player gives them 1 promissory note from their hand." | `src/core/hooks/agendas_pax.py:207` | Token setting is the shared implementation with pools 3 / 3 / 2 (`src/core/hooks/agendas_directives.py:1157-1186`, pool targets at `:90`), excess returned to reinforcements; only then is 1 note queued from the other top voter to the elected player (`agendas_pax.py:210-212`). |
