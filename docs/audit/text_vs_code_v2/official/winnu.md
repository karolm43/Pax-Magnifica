| key | verdict | text clause | code (file:line) | note |
|---|---|---|---|---|
| abilities:reclamation | match | "You may place 1 PDS and 1 space dock from your reinforcements on Mecatol Rex" | src/core/hooks/factions/winnu.py:222 | Both-placeable options are only pairs: "oi.option(f\"{pv}+{dv}\", f\"{pl} and {dl}\")" at :223-227; docstring at :211 "Reclamation places BOTH structures, so it is never a choice of one (user 2026-12-09)"; single option only when the other structure cannot be placed at all at :228-229 |
