# official/explores_65 - text vs code v2 (T-0328)

| key | verdict | text clause | code (file:line) | note |
| --- | --- | --- | --- | --- |
| explores:vfs1 | match | "If you have at least 1 mech on this planet, or if you remove 1 infantry from this planet, gain 1 command token." | src/core/exploration.py:641 | _apply_volatile -> _hazard_apply with _reward_command_token (623: gain 1 command token); options offer mech present (575) or remove 1 infantry (582, removed at 613). |
