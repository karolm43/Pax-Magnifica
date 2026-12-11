# official/explores_68 - text vs code v2 (T-0328)

| key | verdict | text clause | code (file:line) | note |
| --- | --- | --- | --- | --- |
| explores:warfare | match | "This planet has a red technology specialty; if this planet already has a technology specialty, this planet's resource and influence values are each increased by 1 instead." | src/core/planet_stats.py:80 | If the planet already has a specialty, the attachment is swapped to the warfarestat variant (+1/+1, assets attachments.json:136); otherwise planet_stats adds the specialty (160-161). Asset specialty is "warfare" (attachments.json:132), the red tree name used across planet data. |
