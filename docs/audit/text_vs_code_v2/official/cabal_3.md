| key | verdict | text clause | code (file:line) | note |
|---|---|---|---|---|
| units:cabal_spacedock | match | "This system is a gravity rift; your ships do not roll for this gravity rift. Up to 6 fighters in this system do not count against your ships' capacity" | src/core/hooks/factions/cabal.py:144 | Hook "map.gravity_rifts (forbid)" returns dock positions at :151 "return set(_dock_positions(state, player_id))"; fighter capacity exception is parsed from ability text by capacity code per docstring at :147-148 |
