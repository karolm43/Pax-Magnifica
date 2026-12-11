# pax/agendas_15 - text vs code v2 (T-0328)

| key | verdict | text clause | code (file:line) | note |
| --- | --- | --- | --- | --- |
| agendas:redistribution | match | "Remove each unit on the elected planet. The player who controls that planet places the removed units on 1 or more planets they control in their home system, if able, then chooses one other player with the fewest victory points; that player may place 3 infantry from their reinforcements on the elected planet." | `src/core/hooks/agendas_pax.py:628` | Every unit on the planet is removed, ground forces through the destruction point (`:661-695`); placements are picked per removed unit on the controller's home planets, so a stack may split over 1 or more planets (`:512-538`, `:561-580`); candidates are the fewest-VP players other than the controller (`:490-492`); the chosen player may place 3 infantry (`:108`, `:610-625`). |
