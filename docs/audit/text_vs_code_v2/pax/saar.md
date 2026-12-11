| key | verdict | text clause | code (file:line) | note |
|---|---|---|---|---|
| technologies:ffac2 | match | "During your turn, you may treat this space dock and your planets in this system as if they were in your home system" | src/core/hooks/factions/saar.py:179-186 | home hook gated variant=BLACK_SPECTRUM at :179-180 returning dock_home_planets at :186; floating registration for both variants at :173-176; consumer treated_home_planets returns empty unless the player is active (src/core/board_graph.py:314-315); PRODUCTION 8 from unit data (declare_data_driven at :189) |
