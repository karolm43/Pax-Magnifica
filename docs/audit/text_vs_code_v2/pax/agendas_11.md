# pax/agendas_11 - text vs code v2 (T-0328)

| key | verdict | text clause | code (file:line) | note |
| --- | --- | --- | --- | --- |
| agendas:economic_equality | match | "Each player returns all their trade goods to the supply. All players have a commodity value of 3. The player that cast the most votes For replenishes their commodities. Against: The player who cast the most votes Against gains a number of trade goods equal to their current number of trade goods. For every 3 trade goods they gain this way, all other players lose 1 trade good, if able." | `src/core/hooks/agendas_pax.py:423` | For: every player returns all trade goods and is capped to the pinned commodity value (`:429-432`), pinned 3 at `:106` / `:468-472`, top "For" voter replenishes (`:433-435`). Against: top "Against" voter gains their current trade-good count, every other player loses `gained // 3` if able (`:440-458`). |
