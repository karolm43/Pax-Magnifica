| key | verdict | text clause | code (file:line) | note |
|---|---|---|---|---|
| technologies:dt2 | match | "Up to 13 fighters in this system do not count against your ships' capacity" | src/core/hooks/factions/cabal.py:152-160 | gravity rift and no-roll hooks registered for DOCK_II in both variants at :152-160; fighter capacity taken from ability text at :148; home treatment BLACK_SPECTRUM at :163-169; PRODUCTION 8 from unit data |
| units:cabal_spacedock2 | match | "Up to 13 fighters in this system do not count against your ships' capacity" | src/core/hooks/factions/cabal.py:172 | declare_data_driven('units:cabal_spacedock2', variant=BLACK_SPECTRUM); gravity and home hooks cover technologies:dt2 at :157-169 for this unit |
