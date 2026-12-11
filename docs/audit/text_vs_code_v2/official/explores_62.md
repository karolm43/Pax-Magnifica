# official/explores_62 - text vs code v2 (T-0328)

| key | verdict | text clause | code (file:line) | note |
| --- | --- | --- | --- | --- |
| explores:urf1 | match | "The card counts as a relic fragment of any type." | src/core/relic_forge.py:55 | fragment_rule sets wildcard=True when the any-type text matches (31, 55); wildcards fill any kind in _pick (63) and validate (139-144 requires at least one typed fragment, per ruling). |
