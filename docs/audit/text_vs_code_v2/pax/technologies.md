| key | verdict | text clause | code (file:line) | note |
|---|---|---|---|---|
| technologies:gls | match | "apply +1 to the result of each die roll; hits produced by those units must be assigned to non-fighter ships, if able" | src/core/space_cannon.py:904 | gls_bonus = 1 if exhaust_gls and the PAX version is active; assignment to non-fighters enforced under the gls pending context; planetary-shield sustain hook variant=PAX returns True at src/core/hooks/technologies_pax.py:242-251 |
