| key | verdict | text clause | code (file:line) | note |
| --- | --- | --- | --- | --- |
| explores:fb1 | match | "You may gain 1 commodity, or you may spend 1 trade good or 1 commodity to draw 1 action card." | src/core/exploration.py:726 | "_opts_functioning_base" offers Gain 1 commodity (capped by _gap, line 720) plus spend-1-TG / spend-1-commodity options (lines 700-716); _apply_pay spends 1 (lines 771-775) then draws 1 action card (line 777). |
