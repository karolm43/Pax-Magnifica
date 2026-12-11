# official/explores_61 - text vs code v2 (T-0328)

| key | verdict | text clause | code (file:line) | note |
| --- | --- | --- | --- | --- |
| explores:toe | match | "This planet's influence value is increased by 1. If the player who has the 'Crown of Emphidia' relic has control of this planet, they can use that relic to gain 1 VP." | src/core/planet_stats.py:151 | influence += attachment.influence_modifier; asset tombofemphidia has influenceModifier 1 (attachments.json:122). Second clause: src/core/hooks/relics_events.py:134 awards 1 VP (purge 133) when the holder controls the Tomb planet (_controls_tomb 111-116, hook 119-128). |
