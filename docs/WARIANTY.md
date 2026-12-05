# Game Content Sets: Official and PAX 1.0

How a game picks its cards. There are exactly **two content sets** (user decision 2026-12-05):

- `official` — the enabled sources (base game, Prophecy of Kings, the Codexes, Thunder's Edge), no overlay.
- `pax-1.0` — the official game with a hand-picked list of Absol and Black Spectrum cards.

The eight player-facing variant modules (`absol_*`, `bsp_*`) are gone. Rules source:
`docs/rules/R67.md`; the chosen card list lives in `assets/config/pax.json`, logic in
`src/core/variants.py`.

## How It Works

- **One switch per game.** `/game/new` takes `pax: bool` and `pax_shard_copies: int` (1-3,
  default 3). The choice is stored in `GameState.decks.content_set`; it never changes during a
  game and is saved with it.
- **Per-game data registry.** `StaticDataRegistry(content_set=...)` overlays the PAX card list
  on the enabled sources. `AppContext.registry` returns the current game's registry (built once
  per content set) and attaches it to hooks. `official` = pure official data.
- **In-place errata.** A PAX entry with `homebrewReplacesID` (or a target from the manifest's
  `replaces` map) overwrites the official component's content: text, numbers, prerequisites,
  ability. The component **keeps its official id**, so faction techs, prerequisites, unit
  stats, decks and player hands immediately use the new version. References inside PAX data
  (e.g. `requiredTechId: "bsp_inf2"`) are remapped to official ids (`inf2`).
- **New components.** PAX entries without a replacement target enter under their own ids
  (the Absol agendas, the 4 Absol-only relics, Plenary Orbital and Tyrant's Lament).
- **Own decks.** `pax.json.decks.agenda` is the full 60-card Absol agenda deck;
  `pax.json.decks.relic` is the 27-card PAX relic deck. Every other deck keeps the official
  composition because its changed cards are replaced in place. The relic deck lists one Shard
  of the Throne; `pax_shard_copies - 1` extra copies are appended when the deck is built
  (`core/objectives.deck_card_ids`, `core/relics.ensure_relic_deck`).
- **No module ordering.** The PAX manifest is a single list, so two sets patching the same
  component cannot happen. Where two sources offer the same card, the manifest names one entry.

## Manifest (`assets/config/pax.json`)

```json
{
  "version": "1.0",
  "shard_copies": {"default": 3, "min": 1, "max": 3},
  "cards": {
    "technologies": {"bsp_st": "black_spectrum"},
    "relics": {"absol_nanoforge": "absol"}
  },
  "replaces": {
    "action_cards": {"bsp_bribery": "bribery"}
  },
  "decks": {
    "agenda": ["absol_affirmation"],
    "relic": ["codex", "dominusorb"]
  }
}
```

- `cards[category][id] = source` — the exact entries that enter PAX. The `source` must match the
  entry's `source` field in `assets/data/<category>/`.
- `replaces[category][id] = official id` — only for entries whose data has no
  `homebrewReplacesID` (Black Spectrum action cards and explorations, the Absol Quantumcore).
- `decks[type] = [ids]` — an explicit full deck composition. Only `agenda` and `relic` use it.
- `shard_copies` — allowed copy count; the API/model enforces it.

The card list was generated once from the `**Wybór:**` decisions in
`docs/plans/pax-karty.md`; the parser was a throwaway and is not committed. From now on the
manifest is the source of truth for *which* cards are in PAX; card texts and numbers always come
from `assets/data`.

## Mechanics of an Errata'd Component

Hooks are bound to component id (`covers="technologies:st"` or the hook source).

- When PAX replaces a component, **official hooks for it are disabled**
  (`rules_hooks.variant_active`, `effect_for`, `inputs_for`, `ability_for`). The old mechanic
  does not run under the new text.
- PAX hooks run instead: the same decorator with `variant="<source>"`:
  ```python
  @register(POINT_PRODUCTION_COST, HookSource(SOURCE_TECHNOLOGY, "st"), HookKind.MODIFY,
            covers="technologies:st", variant="black_spectrum")
  def bsp_sarween(state, player_id, ctx): ...

  @register_effect("action_cards:bribery", variant="black_spectrum")
  def bsp_bribery(state, registry, player_id, params): ...
  ```
  Same for `on_event(..., variant=...)`, `register_effect_inputs`, `register_ability`.
- Without a PAX hook the component is manual tracking, like any unscripted card. T-0077 adds
  effect inheritance so a PAX card can reuse the official action.

## Text in UI

- Backend: `/api/public/game/{id}/variant-data` returns entries modified and added by the
  game's content set (`entries`), badges (`badges`), and explicit decks (`decks`).
- Frontend: `entities/lookup/variantData.ts` overlays errata onto its static data. T-0080
  replaces the old variant list with the PAX switch.

## Recipe: Changing the PAX List

1. Decide the card in `docs/plans/pax-karty.md` (user decision) and record the rule in
   `docs/rules/R67.md`.
2. Add the entry id and its source to `pax.json.cards`. If the data lacks `homebrewReplacesID`
   and the card should replace an official one, add `pax.json.replaces`.
3. If the card changes a deck's composition, update `pax.json.decks` (otherwise the official
   deck keeps the official id and picks up the new text automatically).
4. Composition test in `tests/test_pax_content_set.py`; mechanics in `core/hooks/` plus
   `tests/rulings_general/` as usual.
5. Restart the backend (the manifest is cached per process).

## Limitations

- Card images: errata removes the official `imageURL` (it would show old text). The UI shows
  text instead.
- **Alliance notes:** the 10 Black Spectrum Alliance versions still share one official id
  (`<color>_an`), so PAX currently shows one version for every colour. The per-faction choice is
  T-0076.
- **Effect inheritance:** until T-0077 a replaced card cannot reuse the official effect; its
  official hook is off and the card is manual tracking.
- A card outside the engine's model (e.g. "Resolution" in the BSP Agenda Pack) is not in PAX.
- Old saves created with the removed modules are refused with a clear error; they are not
  migrated (user decision 2026-12-05).
