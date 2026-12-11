| key | verdict | text clause | code (file:line) | note |
|---|---|---|---|---|
| planets:thundersedge | match | "Gain your breakthrough when you gain this card if you do not already have it. You may exhaust this card at the end of your turn to perform an action" | src/core/hooks/planets_legendary.py:871 | Gain on control_gained at :871-881 "expeditions.gain_breakthrough(state, registry, grid_from_state(state, registry), player_id)"; gain_breakthrough no-ops when already owned at src/core/expeditions.py:174-176; extra action at :884-899 "turn_flow.begin_bonus_action(state, pid)" |
