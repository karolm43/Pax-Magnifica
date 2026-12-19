# Domain Docs: Custodian Engine

How engineering skills should consume this repository's domain and rules documentation when exploring or designing changes.

## Before exploring, read these (targeted)

- **`AGENTS.md`**: architectural invariants, central points (`core/`), layer boundaries, frontend conventions, and QA commands.
- **`docs/ARCHITEKTURA_KODU.md`**: backend/frontend layers, hooks, and card-implementation recipe (§3a).
- **`docs/UI_DECISIONS.md`**: UI interaction rules (map clicks, technology overlay, step trail, auto-spend limits).
- **`docs/rules/R<NN>.md`** & **`docs/rules_tirules/` (`C_*`, `F_*`, `R_*`)**: Twilight Imperium 4 rules authority. `docs/rules_tirules/` overrides `docs/rules/R<NN>.md` on conflict; card stats/text come from `assets/`.
- **`GLOSSARY.md`** / **`docs/adr/`** (if created via `/domain-modeling`): proceed silently if absent.

Never read `docs/RULES.md`, `docs/archive/PROGRESS_ARCHIWUM.md`, `docs/OKNA_CZASOWE.md`, or `docs/rules_tirules/tirules.json` in full — grep or read targeted line ranges.

## Use canonical vocabulary

- Use exact Twilight Imperium 4 component, faction, phase, and timing-window names from `assets/` and `docs/rules_tirules/`.
- In code and specs, match `AGENTS.md` central-point names (`core/rules_hooks.py`, `StaticDataRegistry`, `state_service.py`, `activity.py`).
