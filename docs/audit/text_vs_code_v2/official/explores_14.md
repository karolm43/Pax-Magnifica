| key | verdict | text clause | code (file:line) | note |
| --- | --- | --- | --- | --- |
| explores:cybernetic | match | "This planet has a yellow technology specialty; if this planet already has a technology specialty, this planet's resource and influence values are each increased by 1 instead." | src/core/planet_stats.py:80 | "if has_specialty:" swaps the attachment to the "cyberneticstat" variant (+1/+1 in assets); otherwise line 161 adds the yellow/cybernetic specialty from asset techSpeciality. |
