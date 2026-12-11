# official/explores_58 - text vs code v2 (T-0328)

| key | verdict | text clause | code (file:line) | note |
| --- | --- | --- | --- | --- |
| explores:propulsion | match | "This planet has a blue technology specialty; if this planet already has a technology specialty, this planet's resource and influence values are each increased by 1 instead." | src/core/planet_stats.py:80 | If the planet already has a specialty, the attachment is swapped to the propulsionstat variant (+1/+1, assets attachments.json:87); otherwise planet_stats adds the specialty (160-161). Asset specialty is "propulsion" (attachments.json:83), the blue tree name used across planet data. |
