| key | verdict | text clause | code (file:line) | note |
|---|---|---|---|---|
| breakthroughs:cabalbt | match | "move up to 2 ingress tokens into systems that contain gravity rifts. Apply +1 to the MOVE value of each of your ships that start their movement in The Fracture" | src/core/hooks/factions/cabal.py:86 | "_INGRESS_MOVES = 2  # \"move up to 2 ingress tokens\""; move bonus at :626-632 "return 1 if fracture.is_fracture_position(str(ctx.get(\"from\") or \"\")) else 0"; no-roll permit returns True at :519-525 |
| leaders:cabalcommander | match | "Up to 2 of those units do not count against your PRODUCTION limit" | src/core/hooks/factions/cabal.py:84 | "_FREE_SMALL = 2  # That Which Molds Flesh: \"Up to 2 of those units\""; hook returns it at :411 "return _FREE_SMALL" |
