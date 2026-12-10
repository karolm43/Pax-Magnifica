# official/bastion_rulings - text vs code (T-0285, batch 1)

| key | verdict | text clause | code (file:line) | note |
|---|---|---|---|---|
| "Ordinian - 4X41D \"Hyperion\" VI (Legendary Planet)" (ruling section, no component) | unclear | ruling section "(empty section)" | - | ruling-only packet: the section is empty and matches no component; no code is quoted, so there is nothing to compare. |
| "4X41C \"Helios\" (Unit)" (ruling section, no component) | unclear | "The planet's resource value is increased by two with Helios II, not three; the bonuses of Helios I and Helios II do not stack." | - | ruling-only packet: no code is quoted for this section. The non-stacking rule does appear in the `units:bastion_spacedock` effect (`bastion.py:494`: `if HELIOS2 in ... technologies: return 0`), but that line belongs to a component in `bastion.md`, not to this section. |
