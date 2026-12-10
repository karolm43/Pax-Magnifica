# official/saar_2 - text vs code (T-0285, batch 3)

| key | verdict | text clause | code (file:line) | note |
|---|---|---|---|---|
| `units:saar_spacedock2` | match | "This unit is placed in a space area instead of on a planet. This unit can move and retreat as if it were a ship. If this unit is blockaded, it is destroyed." | `src/core/hooks/factions/saar.py:165` | the unit id registers nothing of its own; the ability is keyed on the space-dock base type in the cited file (`POINT_UNITS_FLOATING_STRUCTURE` permit, blockade destruction on arrival/at combat end at :196-:220), so both Floating Factory versions are covered; the 20 tests listed are shared with `units:saar_spacedock`. |
