# pax/attachments - text vs code (T-0285, batch 5)

| key | verdict | text clause | code (file:line) | note |
| --- | --- | --- | --- | --- |
| `attachments:biotic` | unclear | - | `src/core/hooks/explores.py:45` `"biotic", # Biotic Research Facility` | The packet states "(the catalog carries no text for this component)" and no ruling names it, so there is no text clause to compare; the id only appears in the exploration tech-group map. |
| `attachments:cybernetic` | unclear | - | `src/core/hooks/explores.py:46` `"cybernetic", # Cybernetic Research Facility` | Same: no card text and no ruling in the packet, only the exploration tech-group entry. |
| `attachments:dmz` | unclear | - | `src/core/planet_stats.py:49` `DMZ_ATTACHMENT = "dmz"`; `src/core/exploration.py:959` `if card.attachment_id != "dmz":` | No card text in the packet. The id is used in exploration/production checks (blocking placement), but with no text clause no verdict can be given. |
| `attachments:helios2` | unclear | - | `src/core/hooks/factions/bastion.py:84` `HELIOS2 = "helios2"` | No card text and no ruling in the packet; only the Bastion constant mentions it. |
| `attachments:nanoforge` | unclear | - | `src/core/hooks/relics_events.py:191` `if "nanoforge" in state.planet_attachments.get(planet, []):` | No card text in the packet. The relic attach/purge flow is visible, but without the card text nothing can be checked. |
| `attachments:propulsion` | unclear | - | `src/core/hooks/explores.py:50` `"propulsion", # Propulsion Research Facility` | No card text, no ruling and no test names it; only the exploration tech-group entry. |
| `attachments:titanshero` | unclear | - | `src/core/hooks/factions/titans.py:63` `HERO = "titanshero"` | No card text, no ruling and no test names it; only the leader constant. |
| `attachments:tombofemphidia` | unclear | - | `src/core/hooks/relics_events.py:40` `_TOMB_ATTACHMENT = "tombofemphidia" # attachment "Tomb of Emphidia" (tekst karty)` | No card text in the packet and no test names it; only the attachment constant. |
| `attachments:warfare` | unclear | - | `src/core/hooks/explores.py:54` `"warfare", # Warfare Research Facility` | No card text and no ruling in the packet; only the exploration tech-group entry. |
