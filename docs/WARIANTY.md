# Game Content Sets: Official and PAX 1.0

How a game picks its cards. There are exactly **two content sets** (user decision 2026-12-05):

- `official` — the enabled sources (base game, Prophecy of Kings, the Codexes, Thunder's Edge), no overlay.
- `pax-1.0` — the official game with a hand-picked list of Absol, Black Spectrum and Sigma cards.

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
  (the Absol agendas, the 4 Absol-only relics, Plenary Orbital, Tyrant's Lament and the Sigma
  card The Forgotten).
- **Own decks.** `pax.json.decks.agenda` is the full 60-card Absol agenda deck;
  `pax.json.decks.relic` is the 28-card PAX relic deck (Absol, Black Spectrum, official and the
  Sigma card The Forgotten). Every other deck keeps the official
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
  "inherit_official": {
    "action_cards": ["bsp_bribery"]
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
- `inherit_official[category] = [card ids]` — errata that **keep the official effect** and add
  only their difference (R67.8). Without the flag a replaced card's official hooks/effects are
  off and the card is manual until its PAX version is coded; with the flag the official code
  stays active and the `variant=...` registrations run after it as a delta. Only the ids listed
  in the same category's `cards` are allowed.
- `decks[type] = [ids]` — an explicit full deck composition. Only `agenda` and `relic` use it.
- `shard_copies` — allowed copy count; the API/model enforces it.

The card list was generated once from the `**Wybór:**` decisions in
`docs/plans/pax-karty.md`; the parser was a throwaway and is not committed. From now on the
manifest is the source of truth for *which* cards are in PAX; card texts and numbers always come
from `assets/data`.

## Mechanics of an Errata'd Component

Hooks are bound to component id (`covers="technologies:st"` or the hook source).

- When PAX replaces a component, **official hooks for it are disabled by default**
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
- Without a PAX hook the component is manual tracking, like any unscripted card.

### Numbers-only errata (read from the card text)

An erratum that only changes numbers ("Spend 10" -> "Spend 14") needs no table and no delta:
`core/card_amounts.py` reads the amount from the card text of the active content set, so the same
engine code enforces the official and the PAX number. The eleven PAX spend/control objectives and
E-Res Siphons work this way in every mechanism (`threshold`, payment, web-data progress, Imperial,
the bot). Do not add `inherit_official` for them - official hook plus delta would add both amounts.
Keep the rule in `core/` and the numbers in `assets/`.

### Inheriting the official effect (`inherit_official`)

Most PAX cards keep the official text and add a condition or an effect. Do not write those from
scratch: list the card id in `pax.json.inherit_official[category]` and register only the
difference.

- `rules_hooks.variant_active` keeps the official hook (and every official effect/inputs/ability)
  active for that component; the PAX registration with `variant="<source>"` runs **after** it -
  official first, delta second (`hooks_at` sorts versions within a hook kind).
- Effects are composed in that order (`effect_for` runs the official effect, then the delta).
  Input forms are concatenated; a delta field with the same `key` replaces the official one.
- A delta registered as `kind=REPLACE` never runs when the official `REPLACE` succeeds first:
  `triggers.fire` returns as soon as a replace happens, so a PAX REPLACE delta of the same
  component is dead. Put the difference in TRIGGER/MODIFY, or do not inherit.
- "Official before delta" is the order inside ONE player's `hooks_at`; across players the normal
  resolution order decides, so another player's hook can run before your official one.
- A card without the flag behaves as before: the official version is off, only the PAX
  registration runs (and with none, the card is manual).
- An official game never sees the delta: no component is replaced, so only official hooks are
  active.

Example - the PAX Sarween Tools keeps the official PRODUCTION discount and adds one more:

```json
"inherit_official": {"technologies": ["bsp_st"]}
```

```python
@register(POINT_PRODUCTION_COST, HookSource(SOURCE_TECHNOLOGY, "st"), HookKind.MODIFY,
          covers="technologies:st", variant="black_spectrum")
def bsp_sarween_extra(state, player_id, ctx):
    return -2 if ctx.get("uses_space_dock") else 0  # only the difference
```

`effect_for`, `inputs_for` and `ability_for` decide by the component key the errata overwrote in
place (`technologies:st`, not the asset id `bsp_st`).

### Testing a PAX card (R67 §67.8, `tests/pax_kit.py`)

Every stage ticket proves its card with one `PaxCardCase`: the kit runs the same seed, the same
real map (`core/state_grid`) and the same setup once in an official game and once in a PAX game.
`tests/conftest.py` provides the session `pax_registry` fixture; the root `conftest.py` provides
`registry` (official). `run_pax_case` asserts: both expectations, the official registry has NO PAX
registration for the key, the PAX registration exists in ANY variant-aware registry
(`variants.pax_registered`), `pax_component_status == "coded"`, every named mechanism runs, a
visible act left an Activity entry with the real commit label, and the two runs differ (unless
`same_in_both=True`). The global registry binding is restored after each half.

`PaxCardCase` fields: `component_key` (`"<category>:<id>"`); `setup(state, registry) -> state |
None`; `act(game) -> state | None` (mutate `game.state`, return a pure state, or drive
`game.client` - never both); `expect_official(run)` / `expect_pax(run)`; `label` (the real
endpoint commit label of a state-level act, e.g. `tactical:activate:102`; an API act gets it from
the server); `outcome(run)` (the value the kit compares between the halves; default: Activity
facts) or `same_in_both=True`; `mechanisms` (point-7 mechanisms the card touches - each is
exercised); `visible=False` only for a purely internal change.

`PaxRun` fields: `game` (`PaxGame`: `state`, `registry`, `grid`, `now`, `client`), `before`,
`after`, `label`, `entry` (the derived `Activity` or `None`), `facts`. Helpers:
`playability(game, player_id="p1")`, `faction_form(game, player_id, kind, component)`,
`pending_offer_labels(game, player_id=None)`, `bot_legal_moves(game, player_id="p1",
reactions=False)`, `web_data(game)`, `objective_value(game, player_id, objective_id)`. A case for
a card with no PAX registration fails with `UnregisteredPaxCardError` - code the card first.

```python
from src.core import triggers
from src.core.game_events import GameEvent, Moment
from tests.pax_kit import PaxCardCase, PaxRun, run_pax_case

def setup(state, _registry):
    state.players["p1"].technologies = ["ers"]
    state.players["p1"].trade_goods = 3
    state.systems["102"].space_units = {"p1": {"cruiser": 1}}

def act(game):
    triggers.fire(game.state, GameEvent.SYSTEM_ACTIVATED, Moment.AFTER,
                  subject="p2", ctx={"player": "p2", "position": "102"})

def tg(run: PaxRun, amount: int) -> None:
    assert run.after.players["p1"].trade_goods == amount

def test_e_res_siphons(registry, pax_registry):
    run_pax_case(
        PaxCardCase(
            component_key="technologies:ers",        # the official id PAX replaced
            label="tactical:activate:102",           # the endpoint's real commit label
            setup=setup,
            act=act,
            expect_official=lambda run: tg(run, 7),  # official card unchanged: +4
            expect_pax=lambda run: tg(run, 6),       # PAX card: +3
            outcome=lambda run: run.after.players["p1"].trade_goods,
            mechanisms=("web-data", "bot-legal-moves"),
        ),
        official=registry, pax=pax_registry,
    )
```

The worked examples (E-Res Siphons state-level and through a real POST, Centralize Galactic
Trade 10 -> 14) are in `tests/test_pax_kit.py`.

## Text in UI

- Backend: `/api/public/game/{id}/variant-data` returns entries modified and added by the
  game's content set (`entries`), badges (`badges`), and explicit decks (`decks`).
  `decks.relic` is sized by the game's `pax_shard_copies`; `relic_copies` is display-only and
  maps the repeated relic (`shard`) to one id per physical copy
  (`absol_shardofthethrone1..N`), so the Components view shows each copy with its own name and
  lore (T-0243). It is present only when the game has a repeated relic; the game state keeps
  the single `shard` id. The stateless `/api/public/variant-data/{content_set}` route serves
  the manifest-default copies.
- Frontend: `entities/lookup/variantData.ts` overlays errata onto its static data. T-0080
  replaces the old variant list with the PAX switch.

## Recipe: Changing the PAX List

1. Decide the card in `docs/plans/pax-karty.md` (user decision) and record the rule in
   `docs/rules/R67.md`.
2. Add the entry id and its source to `pax.json.cards`. If the data lacks `homebrewReplacesID`
   and the card should replace an official one, add `pax.json.replaces`.
3. If the card keeps the official effect and only adds a condition/effect, code the delta
   (`variant="<source>"`) FIRST, then add its id to `pax.json.inherit_official[category]` in the
   same change. The flag turns the official effect back on; a flagged card with no delta would
   play as the official card, which R67.8 forbids.
4. If the card changes a deck's composition, update `pax.json.decks` (otherwise the official
   deck keeps the official id and picks up the new text automatically).
5. Composition test in `tests/test_pax_content_set.py`; mechanics in `core/hooks/` plus
   `tests/rulings_general/` as usual.
6. Restart the backend (the manifest is cached per process).

## Limitations

- Card images: errata removes the official `imageURL` (it would show old text). The UI shows
  text instead.
- **Alliance notes:** in PAX every faction keeps the official `<color>_an` Alliance and its
  official effect (the holder may use the owner's commander ability; the note returns under the
  official conditions). The ten Black Spectrum `bsp_<faction>_alliance` texts repeat the BSP
  commander abilities, so they are reminders, not cards, and are never dealt (R67.6).
- **Effect inheritance:** a replaced card keeps the official effect only when its id is in
  `pax.json.inherit_official`; otherwise its official hook is off and the card is manual
  tracking.
- A card outside the engine's model (e.g. "Resolution" in the BSP Agenda Pack) is not in PAX.
- Old saves created with the removed modules are refused with a clear error; they are not
  migrated (user decision 2026-12-05).
