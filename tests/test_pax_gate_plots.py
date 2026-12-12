"""The PAX gate for the Firmament/Obsidian plot cards (T-0099, R67 §67.8 point 7).

The five Black Spectrum plots replace the official ones in place (``genericcards:<id>`` in
``registry.variant_replaced``). Under PAX no official plot effect runs - the card is inert until
its own stage ticket registers a ``variant="black_spectrum"`` version. An official game keeps the
existing behaviour, and Marionettes (the ability that reads control tokens on plots) is not a plot
effect and keeps working in both.
"""

from __future__ import annotations

import inspect
from collections.abc import Iterator
from typing import Any

import pytest

from src.core import (
    economy,
    plots,
    rules_hooks,
    strategic_action,
    technology,
    triggers,
    variants,
)
from src.core.game_events import GameEvent, Moment
from src.core.game_state import GameState, Phase, PlayerState, SystemState, WindowType
from src.core.hooks.factions import firmament as fm
from src.core.registry import StaticDataRegistry
from tests.test_pax_ruling_coverage import pax_ruling

PLOT_CARDS = (fm.ASSAIL, fm.ENERVATE, fm.EXTRACT, fm.SEETHE, fm.SIPHON)
# Plots whose PAX clauses are coded (T-0115, Seethe T-0112): they have PAX registrations next to
# the official hooks.
PAX_CODED = (fm.ASSAIL, fm.ENERVATE, fm.EXTRACT, fm.SEETHE, fm.SIPHON)

# Every Firmament/Obsidian hook that implements a plot's own text: function name -> plot id.
# A new plot hook must be added here with its ``covers="genericcards:<plot>"`` (the second guard
# below also fails when its source touches a plot id without that covers).
PLOT_HOOKS = {
    "enervate_free": fm.ENERVATE,
    "enervate_leadership": fm.ENERVATE,
    "siphon": fm.SIPHON,
    "seethe_reveal": fm.SEETHE,
    "seethe_status": fm.SEETHE,
    "seethe_destroy": fm.SEETHE,
    "assail": fm.ASSAIL,
    "extract_reveal": fm.EXTRACT,
    "extract_gain": fm.EXTRACT,
}
# Ability hooks that mention a plot id while revealing it; the plot's text is not theirs.
PLOT_AWARE_SHARED = {"blades_orchestra"}

HOME, LODOR, JORD, WELLON = "104", "101", "105", "106"


@pytest.fixture(scope="module")
def official() -> StaticDataRegistry:
    return StaticDataRegistry()


@pytest.fixture(scope="module")
def pax() -> StaticDataRegistry:
    return StaticDataRegistry(content_set=variants.PAX)


@pytest.fixture(autouse=True)
def _bound(official: StaticDataRegistry) -> Iterator[None]:
    """Each test starts on the official registry; a PAX test binds its own explicitly."""
    rules_hooks.bind_registry(official)
    yield
    rules_hooks.bind_registry(official)


def _state(registry: StaticDataRegistry) -> GameState:
    """p1 = Firmament (home 104), p2 = Sol (home 105, also owns Lodor), p3 = Hacan."""
    p1 = PlayerState(player_id="p1", color="purple", faction="firmament", home_position=HOME,
                     controlled_planets=["cronos", "tallin"], strategy_cards=[4])
    p2 = PlayerState(player_id="p2", color="blue", faction="sol", home_position=JORD,
                     controlled_planets=["jord", "lodor"], strategy_cards=[1])
    p3 = PlayerState(player_id="p3", color="green", faction="hacan", home_position=WELLON,
                     controlled_planets=["wellon"], strategy_cards=[2])
    tiles = {HOME: "96a", LODOR: "26", JORD: "01", WELLON: "19"}
    systems = {p: SystemState(position=p, system_id=tile) for p, tile in tiles.items()}
    systems[HOME].planet_owners = {"cronos": "p1", "tallin": "p1"}
    systems[HOME].planet_units = {"cronos": {"p1": {"infantry": 1}}}
    systems[LODOR].planet_owners = {"lodor": "p2"}
    systems[LODOR].planet_units = {"lodor": {"p2": {"infantry": 3, "pds": 1}}}
    systems[JORD].planet_owners = {"jord": "p2"}
    systems[JORD].planet_units = {"jord": {"p2": {"infantry": 2}}}
    systems[WELLON].planet_owners = {"wellon": "p3"}
    systems[WELLON].planet_units = {"wellon": {"p3": {"infantry": 1}}}
    state = GameState(
        phase=Phase.ACTION, active_player_id="p1", speaker_id="p1",
        seating_order=["p1", "p2", "p3"], players={"p1": p1, "p2": p2, "p3": p3},
        systems=systems, round_number=2,
    )
    for player in state.players.values():
        player.cc_reinf = 8
    plots.deal_hand(state, registry, "p1")
    return state


def _obsidian(registry: StaticDataRegistry, *placed: tuple[str, str]) -> GameState:
    """The Obsidian (p1) with ``placed`` plot cards revealed; control tokens name the puppets."""
    state = _state(registry)
    for plot, token in placed:
        plots.place(state, "p1", plot, token)
    state.players["p1"].faction = fm.OBSIDIAN
    plots.reveal_all(state, "p1")
    state.pending_offers = []
    state.pending_window = None
    return state


def _offers(state: GameState, player_id: str, label: str) -> list[Any]:
    return [o for o in triggers.offers_for(state, player_id) if label in o.label]


def _fire_ability(state: GameState, ability: str, puppet: str) -> None:
    triggers.fire(
        state, GameEvent.FACTION_ABILITY_USED, Moment.AFTER, subject="p1",
        ctx={"player": "p1", "ability": ability, "target": "p1", "puppet": puppet},
    )


def _flip(state: GameState, registry: StaticDataRegistry) -> GameState:
    """Puppets of the Blade: the Firmament becomes The Obsidian (fires The Blade's Orchestra)."""
    work = state.clone()
    fn = rules_hooks.effect_for(f"abilities:{fm.PUPPETS}")
    assert fn is not None
    fn(work, registry, "p1", {})
    return work


# --- The gate ----------------------------------------------------------------------------------


@pytest.mark.parametrize("plot", PLOT_CARDS)
def test_every_official_plot_hook_is_gated_by_its_generic_card(
    official: StaticDataRegistry, pax: StaticDataRegistry, plot: str
) -> None:
    key = f"genericcards:{plot}"
    hooks = [hook for hook in rules_hooks.all_hooks() if hook.covers == key]
    official_hooks = [hook for hook in hooks if hook.variant is None]
    assert official_hooks, key
    rules_hooks.bind_registry(official)
    assert all(rules_hooks.variant_active(hook) for hook in official_hooks)
    rules_hooks.bind_registry(pax)
    assert not any(rules_hooks.variant_active(hook) for hook in official_hooks)
    if plot in PAX_CODED:
        pax_hooks = [hook for hook in hooks if hook.variant is not None]
        assert pax_hooks, key
        assert all(rules_hooks.variant_active(hook) for hook in pax_hooks)
    else:
        assert [hook for hook in hooks if hook.variant is not None] == []


def test_plot_hooks_pin_their_generic_card_covers() -> None:
    """Pin the whole set: every plot hook carries exactly its plot's ``genericcards:`` key."""
    hooks = {
        hook.fn.__name__: hook
        for hook in rules_hooks.all_hooks()
        if hook.fn.__module__ == fm.__name__
    }
    for name, plot in PLOT_HOOKS.items():
        assert name in hooks, name
        assert hooks[name].covers == f"genericcards:{plot}", name


def test_no_firmament_hook_touching_a_plot_escapes_the_gate() -> None:
    """A new Firmament/Obsidian hook that reads a plot id without ``covers`` fails here."""
    tokens = ["ENERVATE", "SIPHON", "SEETHE", "ASSAIL", "EXTRACT"]
    tokens += [f'"{plot}"' for plot in PLOT_CARDS]
    for hook in rules_hooks.all_hooks():
        if hook.fn.__module__ != fm.__name__ or hook.fn.__name__ in PLOT_AWARE_SHARED:
            continue
        source = inspect.getsource(hook.fn)
        if not any(token in source for token in tokens):
            continue
        assert (hook.covers or "").startswith("genericcards:"), hook.fn.__name__


def test_pax_plot_module_pins_its_covers_and_variant() -> None:
    """Every hook of ``firmament_pax`` carries its plot's ``genericcards:`` key and the variant."""
    from src.core.hooks import firmament_pax as pax

    hooks = [hook for hook in rules_hooks.all_hooks() if hook.fn.__module__ == pax.__name__]
    assert hooks
    for hook in hooks:
        assert hook.variant == variants.BLACK_SPECTRUM, hook.fn.__name__
        covers = hook.covers or ""
        assert covers.startswith("genericcards:"), hook.fn.__name__
        assert covers.removeprefix("genericcards:") in PLOT_CARDS, hook.fn.__name__


def test_non_plot_firmament_ability_stays_active_in_pax(pax: StaticDataRegistry) -> None:
    rules_hooks.bind_registry(pax)
    state = _state(pax)
    hooks = rules_hooks.hooks_at(rules_hooks.POINT_OBJECTIVES_FOREIGN_SECRETS, state, "p1")
    assert any(hook.covers == f"abilities:{fm.PLOTS_WITHIN}" for hook in hooks)


def test_a_black_spectrum_plot_registration_would_be_active_in_pax(
    official: StaticDataRegistry, pax: StaticDataRegistry
) -> None:
    """A stage ticket registers its PAX plot under ``genericcards:<id>`` + ``variant``."""
    key = f"genericcards:{fm.SEETHE}"
    with rules_hooks.temporary_hooks():
        @rules_hooks.on_event(
            GameEvent.FACTION_ABILITY_USED,
            Moment.AFTER,
            rules_hooks.HookSource(rules_hooks.SOURCE_FACTION, fm.OBSIDIAN),
            covers=key,
            variant="black_spectrum",
        )
        def _pax_seethe(_state: GameState, _player: str, _ctx: Any) -> None:
            return None

        hook = next(
            h for h in rules_hooks.all_hooks()
            if h.variant == "black_spectrum" and h.covers == key
        )
        rules_hooks.bind_registry(pax)
        assert rules_hooks.variant_active(hook) is True
        rules_hooks.bind_registry(official)
        assert rules_hooks.variant_active(hook) is False


# --- The Blade's Orchestra reaches the reveal hook of the plot version in play -----------------


@pytest.mark.parametrize(
    ("plot", "label"), [(fm.SEETHE, "Seethe"), (fm.EXTRACT, "Extract")]
)
def test_blades_orchestra_triggers_the_reveal_hook_of_the_plot_in_play(
    official: StaticDataRegistry,
    pax: StaticDataRegistry,
    plot: str,
    label: str,
) -> None:
    """The Orchestra is shared: it must reach the active reveal hook, not gate the caller.

    Seethe (T-0112) and Extract (T-0115) are coded for PAX: the offer appears in both versions
    and the difference is in the resolved effect (Seethe destroys officially, captures under PAX;
    Extract returns the puppeted technology before the Obsidian gains it).
    """
    for registry in (official, pax):
        rules_hooks.bind_registry(registry)
        state = _state(registry)
        state.players["p2"].technologies = ["gd"]
        plots.place(state, "p1", plot, "p2")
        flipped = _flip(state, registry)  # pending_offers are left in place on purpose
        offers = _offers(flipped, "p1", label)
        assert offers
        params = {"planet": "lodor"} if plot == fm.SEETHE else {"technology": "gd"}
        flipped = triggers.accept_offer(flipped, "p1", offers[0].id, params)
        if plot == fm.SEETHE:
            units = flipped.systems[LODOR].planet_units.get("lodor", {}).get("p2", {})
            if registry.content_set == variants.PAX:
                assert not units.get("infantry")  # captured
                assert units.get("pds") == 1  # a structure stays
                assert flipped.players["p1"].captured_tokens.get("infantry") == 3
            else:
                assert not units  # destroyed
        else:
            assert "gd" in flipped.players["p1"].technologies
            if registry.content_set == variants.PAX:
                assert "gd" not in flipped.players["p2"].technologies
            else:
                assert "gd" in flipped.players["p2"].technologies



# --- Marionettes (not a plot effect) -----------------------------------------------------------


def test_marionettes_still_puppets_revealed_plots_in_pax(pax: StaticDataRegistry) -> None:
    rules_hooks.bind_registry(pax)
    state = _obsidian(pax, (fm.ASSAIL, "p2"))
    plots.add_token(state, "p1", 1, "p3")
    assert fm.puppeted(state, "p1", fm.ASSAIL) == ["p2", "p3"]


# --- Enervate ----------------------------------------------------------------------------------


def test_enervate_secondary_and_leadership_follow_the_version_in_play(
    official: StaticDataRegistry, pax: StaticDataRegistry
) -> None:
    from src.core.strategy_cards import leadership

    for registry, active in ((official, True), (pax, True)):
        rules_hooks.bind_registry(registry)
        state = _obsidian(registry, (fm.ENERVATE, "p2"))
        state.active_player_id = "p2"
        assert strategic_action.secondary_without_token(state, "p1", 4) is active
        assert leadership.as_primary(state, "p1") is active


def _pass_secondaries(
    state: GameState, registry: StaticDataRegistry
) -> GameState:
    """Every responder in the open strategy secondary window passes."""
    while (
        state.pending_window is not None
        and state.pending_window.window_type is WindowType.STRATEGY_SECONDARY
    ):
        responder = state.pending_window.current_responder
        assert responder is not None
        state = strategic_action.resolve_secondary(
            state, registry, responder, execute=False
        )
    return state


def _accept_enervate_order(state: GameState, puppet: str) -> GameState:
    """The Obsidian's Enervate order decision: which puppeted player acts next."""
    offer = next(o for o in _offers(state, "p1", "who acts next") if o.mandatory)
    return triggers.accept_offer(state, "p1", offer.id, {"puppet": puppet})


def _enervate_state(registry: StaticDataRegistry) -> GameState:
    """The Obsidian with Enervate revealed for p2 (Leadership 1) and p3 (Imperial 8)."""
    state = _obsidian(registry, (fm.ENERVATE, "p2"))
    plots.add_token(state, "p1", 1, "p3")
    state.players["p1"].strategy_cards = []
    state.players["p2"].strategy_cards = [1]
    state.players["p3"].strategy_cards = [8]
    triggers.fire(
        state, GameEvent.FACTION_IN_PLAY, Moment.AFTER, subject="p1",
        ctx={"player": "p1", "previous": "firmament"},
    )
    # Two puppeted players: the Obsidian picks p2 first (token order is only the option list).
    state = _accept_enervate_order(state, "p2")
    offer = next(o for o in _offers(state, "p1", "Enervate") if o.mandatory)
    return triggers.accept_offer(state, "p1", offer.id, {"initiative": 1})


def _accept_enervate(state: GameState, initiative: int) -> GameState:
    """The Obsidian's Enervate decision: the puppeted player's readied card to perform."""
    offer = next(o for o in _offers(state, "p1", "Enervate") if o.mandatory)
    return triggers.accept_offer(state, "p1", offer.id, {"initiative": initiative})


def test_enervate_resolves_one_borrowed_action_per_puppeted_player(
    pax: StaticDataRegistry,
) -> None:
    """F_firmament Plot cards 4: the reveal resolves once for every puppeted player; the next
    action starts when the previous secondary window closes (never two primaries at once)."""
    from src.core.hooks import firmament_pax

    rules_hooks.bind_registry(pax)
    state = _enervate_state(pax)
    assert state.pending_strategy is not None
    assert (state.pending_strategy.owner_id, state.pending_strategy.initiative) == ("p1", 1)
    assert state.players["p2"].exhausted_strategy_cards == [1]
    state = strategic_action.submit_primary_step(
        state, pax, "p1", {"planets": [], "trade_goods": 0}
    )
    state = strategic_action.submit_primary_step(
        state, pax, "p1", {"tactical": 3}
    )
    assert state.pending_window is not None
    state = _pass_secondaries(state, pax)
    # The close of the first borrowed action asked for the second puppeted player's card.
    assert state.players["p3"].exhausted_strategy_cards == []
    assert state.pending_strategy is None
    state = _accept_enervate(state, 8)
    assert state.players["p3"].exhausted_strategy_cards == [8]
    assert state.pending_strategy is not None
    assert state.pending_strategy.initiative == 8
    assert any(e.key == firmament_pax.ENERVATE_QUEUE for e in state.active_effects)
    state = strategic_action.submit_primary_step(state, pax, "p1", {"objective": None})
    state = _pass_secondaries(state, pax)
    assert not any(e.key == firmament_pax.ENERVATE_QUEUE for e in state.active_effects)
    notes = [
        note for note in state.ability_notes
        if note.get("component") == f"abilities:{fm.MARIONETTES}"
        and "Enervate: performs" in str(note.get("detail") or "")
    ]
    assert len(notes) == 2, notes
    # The order choice itself is a feed note too (only the two-player pick was asked).
    choices = [
        note["detail"] for note in state.ability_notes
        if str(note.get("detail") or "").startswith("Enervate: chooses")
    ]
    assert choices == ["Enervate: chooses Blue to act next"], choices


def test_enervate_skips_a_puppet_without_a_readied_card(pax: StaticDataRegistry) -> None:
    """A puppeted player with no readied strategy card has no action to perform."""
    rules_hooks.bind_registry(pax)
    state = _obsidian(pax, (fm.ENERVATE, "p2"))
    plots.add_token(state, "p1", 1, "p3")
    state.players["p2"].strategy_cards = [1]
    state.players["p3"].strategy_cards = [8]
    state.players["p3"].exhausted_strategy_cards = [8]
    triggers.fire(
        state, GameEvent.FACTION_IN_PLAY, Moment.AFTER, subject="p1",
        ctx={"player": "p1", "previous": "firmament"},
    )
    offer = next(o for o in _offers(state, "p1", "Enervate") if o.mandatory)
    state = triggers.accept_offer(state, "p1", offer.id, {"initiative": 1})
    assert state.pending_strategy is not None and state.pending_strategy.initiative == 1
    state = strategic_action.submit_primary_step(
        state, pax, "p1", {"planets": [], "trade_goods": 0}
    )
    state = strategic_action.submit_primary_step(
        state, pax, "p1", {"tactical": 3}
    )
    state = _pass_secondaries(state, pax)
    assert state.pending_strategy is None
    from src.core.hooks import firmament_pax

    assert not any(e.key == firmament_pax.ENERVATE_QUEUE for e in state.active_effects)


@pax_ruling("F_firmament/enervate/4")
def test_enervate_obsidian_chooses_the_order_of_borrowed_actions(
    pax: StaticDataRegistry,
) -> None:
    """F_firmament Enervate 4 (user 2026-12-12): with several puppeted players the Obsidian
    chooses who performs a strategic action next, one at a time; the last remaining player
    starts with no order prompt. The bot enumerates every option of the order form."""
    from src.core import offers as core_offers
    from src.engine.legal import offer_param_variants

    rules_hooks.bind_registry(pax)
    state = _obsidian(pax, (fm.ENERVATE, "p2"))
    plots.add_token(state, "p1", 1, "p3")
    state.players["p4"] = PlayerState(
        player_id="p4", color="red", faction="xxtcha", home_position="102",
        controlled_planets=[], strategy_cards=[8],
    )
    state.seating_order = [*state.seating_order, "p4"]
    plots.add_token(state, "p1", 1, "p4")
    state.players["p1"].strategy_cards = []
    state.players["p2"].strategy_cards = [1]
    state.players["p3"].strategy_cards = [8]
    triggers.fire(
        state, GameEvent.FACTION_IN_PLAY, Moment.AFTER, subject="p1",
        ctx={"player": "p1", "previous": "firmament"},
    )
    # No borrowed primary starts on token order: the Obsidian must choose among all three.
    assert state.pending_strategy is None
    order_offer = next(o for o in _offers(state, "p1", "who acts next") if o.mandatory)
    inputs = core_offers.offer_view(state, pax, order_offer)["inputs"]
    assert [option["value"] for option in inputs[0]["options"]] == ["p2", "p3", "p4"]
    # The bot answers the input: every puppeted player is one enumerated variant.
    assert {"puppet": "p4"} in offer_param_variants(inputs, state=state, registry=pax, pid="p1")
    # Pick the LAST token first: p4 (Imperial) performs, the others wait unexhausted.
    state = _accept_enervate_order(state, "p4")
    assert any(
        note.get("detail") == "Enervate: chooses Red to act next"
        for note in state.ability_notes
    ), state.ability_notes
    state = _accept_enervate(state, 8)
    assert state.pending_strategy is not None
    assert state.pending_strategy.initiative == 8
    assert state.players["p4"].exhausted_strategy_cards == [8]
    assert state.players["p2"].exhausted_strategy_cards == []
    assert state.players["p3"].exhausted_strategy_cards == []
    state = strategic_action.submit_primary_step(state, pax, "p1", {"objective": None})
    state = _pass_secondaries(state, pax)
    # p4's secondary window closed: the Obsidian chooses between the two still waiting.
    assert state.pending_strategy is None
    order_offer = next(o for o in _offers(state, "p1", "who acts next") if o.mandatory)
    inputs = core_offers.offer_view(state, pax, order_offer)["inputs"]
    assert [option["value"] for option in inputs[0]["options"]] == ["p2", "p3"]
    state = _accept_enervate_order(state, "p3")
    state = _accept_enervate(state, 8)
    assert state.players["p3"].exhausted_strategy_cards == [8]
    state = strategic_action.submit_primary_step(state, pax, "p1", {"objective": None})
    state = _pass_secondaries(state, pax)
    # One puppeted player left: no order prompt, p2's card choice comes straight away.
    assert not _offers(state, "p1", "who acts next")
    assert state.pending_strategy is None
    state = _accept_enervate(state, 1)
    assert state.players["p2"].exhausted_strategy_cards == [1]
    assert state.pending_strategy is not None
    assert state.pending_strategy.initiative == 1


# --- Siphon ------------------------------------------------------------------------------------


def test_siphon_copies_commodity_gains_in_both_versions(
    official: StaticDataRegistry, pax: StaticDataRegistry
) -> None:
    for registry, active in ((official, True), (pax, True)):
        rules_hooks.bind_registry(registry)
        state = _obsidian(registry, (fm.SIPHON, "p2"))
        state.players["p2"].commodity_value = 4
        before = state.players["p1"].trade_goods
        economy.replenish_commodities(state, "p2")
        gained = state.players["p2"].commodities
        assert gained == 4
        expected = before + gained if active else before
        assert state.players["p1"].trade_goods == expected


# --- Seethe ------------------------------------------------------------------------------------


def test_seethe_reveal_destroys_or_captures_by_version(
    official: StaticDataRegistry, pax: StaticDataRegistry
) -> None:
    """Official Seethe destroys every unit; the PAX card captures the capturable ones."""
    for registry in (official, pax):
        rules_hooks.bind_registry(registry)
        state = _obsidian(registry, (fm.SEETHE, "p2"))
        _fire_ability(state, fm.SEETHE_REVEAL, "p2")
        offers = _offers(state, "p1", "Seethe")
        assert offers
        state = triggers.accept_offer(state, "p1", offers[0].id, {"planet": "lodor"})
        units = state.systems[LODOR].planet_units.get("lodor", {})
        if registry.content_set == variants.PAX:
            assert not units.get("p2", {}).get("infantry")  # captured, not destroyed
            assert units.get("p2", {}).get("pds") == 1  # structures are not capturable
            assert state.players["p1"].captured_tokens.get("infantry") == 3
        else:
            assert not units  # everything destroyed, structures included


def test_seethe_status_infantry_destroy_is_off_in_pax(
    official: StaticDataRegistry, pax: StaticDataRegistry
) -> None:
    for registry, active in ((official, True), (pax, False)):
        rules_hooks.bind_registry(registry)
        state = _obsidian(registry, (fm.SEETHE, "p2"))
        triggers.fire(state, GameEvent.PHASE, Moment.START, ctx={"phase": "status"})
        offers = _offers(state, "p1", "Seethe")
        if active:
            assert offers
            state = triggers.accept_offer(state, "p1", offers[0].id,
                                          {"unit": f"{JORD}|jord"})
            assert state.systems[JORD].planet_units["jord"]["p2"]["infantry"] == 1
        else:
            assert offers == []
            assert state.systems[JORD].planet_units["jord"]["p2"]["infantry"] == 2


# --- Assail ------------------------------------------------------------------------------------


def test_assail_modifier_follows_the_version_in_play(
    official: StaticDataRegistry, pax: StaticDataRegistry
) -> None:
    for registry, active in ((official, True), (pax, True)):
        rules_hooks.bind_registry(registry)
        state = _obsidian(registry, (fm.ASSAIL, "p2"))
        expected = 1 if active else 0
        for kind in ("combat", "afb", "space_cannon", "bombardment"):
            assert rules_hooks.roll_vs(state, "p1", "p2", kind) == expected


def test_assail_turn_start_copies_the_chosen_puppet_flagship(
    pax: StaticDataRegistry,
) -> None:
    """F_firmament Assail 3: at the start of the turn the Obsidian's flagship borrows the text
    ability of 1 puppeted player's flagship until the end of that turn."""
    rules_hooks.bind_registry(pax)
    state = _obsidian(pax, (fm.ASSAIL, "p2"))
    state.players["p2"].faction = "mentak"  # Fourth Moon: other ships cannot use SUSTAIN DAMAGE
    state.systems[LODOR].space_units = {"p1": {"flagship": 1}, "p2": {"flagship": 1}}
    ctx = {"position": LODOR, "zone": "space"}
    assert not rules_hooks.permits(rules_hooks.POINT_COMBAT_SUSTAIN_DENIED, state, "p1", ctx)
    triggers.fire(state, GameEvent.TURN, Moment.START, subject="p1", ctx={"player": "p1"})
    offers = _offers(state, "p1", "Assail: copy")
    assert offers and not offers[0].mandatory, "the copy is optional"
    hook = rules_hooks.hook_by_seq(offers[0].hook_seq)
    assert hook is not None and hook.inputs is not None
    inputs = hook.inputs(state, pax, "p1", offers[0].ctx)
    values = [
        option["value"] for item in inputs if item["key"] == "puppet"
        for option in item["options"]
    ]
    assert values == ["p2"]
    state = triggers.accept_offer(state, "p1", offers[0].id, {"puppet": "p2"})
    assert rules_hooks.HookSource(
        rules_hooks.SOURCE_UNIT, "mentak_flagship"
    ) in rules_hooks.owned_sources(state, "p1")
    assert rules_hooks.permits(rules_hooks.POINT_COMBAT_SUSTAIN_DENIED, state, "p1", ctx)
    # "until the end of that turn": the borrow expires with the turn.
    triggers.fire(state, GameEvent.TURN, Moment.END, subject="p1", ctx={"player": "p1"})
    assert not rules_hooks.permits(rules_hooks.POINT_COMBAT_SUSTAIN_DENIED, state, "p1", ctx)


def test_assail_never_offers_a_puppet_flagship_without_a_text_ability(
    pax: StaticDataRegistry,
) -> None:
    """F_firmament Assail 3: a puppeted flagship without an ability gives nothing - it is not a
    legal choice, and with no other flagship the offer does not appear at all."""
    rules_hooks.bind_registry(pax)
    state = _obsidian(pax, (fm.ASSAIL, "p2"))
    state.players["p2"].faction = "saar"  # the Saar flagship prints no ability
    state.systems[LODOR].space_units = {"p1": {"flagship": 1}, "p2": {"flagship": 1}}
    triggers.fire(state, GameEvent.TURN, Moment.START, subject="p1", ctx={"player": "p1"})
    assert _offers(state, "p1", "Assail: copy") == []
    # A second puppet whose flagship has a printed ability is the only option.
    plots.add_token(state, "p1", 1, "p3")
    state.players["p3"].faction = "mentak"
    triggers.fire(state, GameEvent.TURN, Moment.START, subject="p1", ctx={"player": "p1"})
    offers = _offers(state, "p1", "Assail: copy")
    assert offers
    hook = rules_hooks.hook_by_seq(offers[0].hook_seq)
    assert hook is not None and hook.inputs is not None
    inputs = hook.inputs(state, pax, "p1", offers[0].ctx)
    options = [option for item in inputs if item["key"] == "puppet" for option in item["options"]]
    assert [option["value"] for option in options] == ["p3"]
    with pytest.raises(ValueError, match="valid option"):
        triggers.accept_offer(state, "p1", offers[0].id, {"puppet": "p2"})


# --- Extract -----------------------------------------------------------------------------------


def test_extract_reveal_returns_the_technology_in_pax(
    official: StaticDataRegistry, pax: StaticDataRegistry
) -> None:
    for registry, active in ((official, True), (pax, True)):
        rules_hooks.bind_registry(registry)
        state = _obsidian(registry, (fm.EXTRACT, "p2"))
        state.players["p2"].technologies = ["gd"]
        _fire_ability(state, fm.EXTRACT_REVEAL, "p2")
        offers = _offers(state, "p1", "Extract")
        if active:
            assert offers
            state = triggers.accept_offer(state, "p1", offers[0].id, {"technology": "gd"})
            assert "gd" in state.players["p1"].technologies
            keeps = registry.content_set != variants.PAX
            assert ("gd" in state.players["p2"].technologies) is keeps
        else:
            assert offers == []
            assert "gd" not in state.players["p1"].technologies


def test_extract_never_offers_a_unit_upgrade(
    official: StaticDataRegistry, pax: StaticDataRegistry
) -> None:
    """"Non-unit upgrade": the Obsidian names a technology with a colour (F_firmament Extract 1)."""
    del official  # the PAX registry drives the clause
    rules_hooks.bind_registry(pax)
    state = _obsidian(pax, (fm.EXTRACT, "p2"))
    state.players["p2"].technologies = ["gd", "nm", "dd2"]  # two colours + a unit upgrade
    _fire_ability(state, fm.EXTRACT_REVEAL, "p2")
    offers = _offers(state, "p1", "Extract")
    assert offers
    hook = rules_hooks.hook_by_seq(offers[0].hook_seq)
    assert hook is not None and hook.inputs is not None
    inputs = hook.inputs(state, pax, "p1", offers[0].ctx)
    values = [
        option["value"] for item in inputs if item["key"] == "technology"
        for option in item["options"]
    ]
    assert values == ["gd", "nm"]
    assert "dd2" not in values
    with pytest.raises(ValueError, match="valid option"):
        triggers.accept_offer(state, "p1", offers[0].id, {"technology": "dd2"})


def test_extract_charges_four_in_both_versions(
    official: StaticDataRegistry, pax: StaticDataRegistry
) -> None:
    for registry, active in ((official, True), (pax, True)):
        rules_hooks.bind_registry(registry)
        state = _obsidian(registry, (fm.EXTRACT, "p2"))
        state.players["p1"].trade_goods = 4
        technology.grant_technology(state, "p2", "nm")
        offers = _offers(state, "p1", "Extract: gain")
        if active:
            assert offers
            state = triggers.accept_offer(state, "p1", offers[0].id,
                                          {"planets": [], "trade_goods": 4})
            assert "nm" in state.players["p1"].technologies
            assert state.players["p1"].trade_goods == 0
        else:
            assert offers == []
            assert "nm" not in state.players["p1"].technologies
            assert state.players["p1"].trade_goods == 4
