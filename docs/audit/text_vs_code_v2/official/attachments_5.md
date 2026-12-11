| key | verdict | text clause | code (file:line) | note |
|---|---|---|---|---|
| attachments:nanoforge | match | "(the catalog carries no text for this component)" | src/core/planet_stats.py:150 | Data effect: assets/data/attachments/attachments.json:66-68 resourcesModifier 2, influenceModifier 2, isLegendary true; planet_stats applies modifiers at :150-151 "resources += attachment.resources_modifier" / "influence += attachment.influence_modifier"; attach action at src/core/hooks/relics_actions.py:408 "exploration.attach_to_planet(state, planet, \"nanoforge\")" |
