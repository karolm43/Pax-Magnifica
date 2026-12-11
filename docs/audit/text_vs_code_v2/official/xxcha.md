| key | verdict | text clause | code (file:line) | note |
|---|---|---|---|---|
| units:xxcha_flagship | match | "You may use this unit's SPACE CANNON against ships that are in adjacent systems" | src/core/hooks/factions/xxcha.py:898 | "rules_hooks.declare_data_driven(f\"units:{FLAGSHIP}\", f\"units:{MECH}\")" at :898; deepSpaceCannon true in data at assets/data/units/pok.json:1340, read by space cannon at src/core/space_cannon.py:239 "deep = unit.deep_space_cannon" |
| units:xxcha_mech | match | "You may use this unit's SPACE CANNON against ships that are in adjacent systems" | src/core/hooks/factions/xxcha.py:898 | Data-driven declaration at :898; deepSpaceCannon true at assets/data/units/pok.json:1360; space cannon reads it at src/core/space_cannon.py:239 |
