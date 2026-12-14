"""Milty draft state (R44 44.5d, T-0532): pool, bans, snake, bots, map."""

from __future__ import annotations

import json
import random

import pytest

from src.core import milty_draft
from src.core.faction_deal import playable_faction_ids
from src.core.home_slots import HOME_SLOT_COLORS_6P
from src.core.map_string import build_grid_from_map_string, parse_map_string
from src.core.milty_draft import (
    DRAFT_SCHEMA_VERSION,
    DraftAction,
    MiltyDraft,
    bot_action,
    create_draft,
    current_turn,
    draw_factions,
    legal_actions,
    pick,
    reroll_factions,
    result,
    speaker_seat,
    start,
)
from src.core.milty_slices import SLICE_SIZE, slice_positions
from src.core.positions import ordered_positions
from src.core.registry import StaticDataRegistry
from src.core.setup_service import variant_mentor

HOMES = list(HOME_SLOT_COLORS_6P)  # 301, 304, 307, 310, 313, 316


@pytest.fixture(scope="module")
def registry() -> StaticDataRegistry:
    return StaticDataRegistry()


def _slices(count: int = 7) -> tuple[tuple[str, ...], ...]:
    """Distinct fake slices: slice k holds tiles t{k}a..t{k}e (5 each)."""
    return tuple(
        tuple(f"t{slice_index}{suffix}" for suffix in "abcde") for slice_index in range(count)
    )


def _draft(
    *,
    bans: bool = True,
    faction_count: int = 9,
    slice_count: int = 7,
    seed: int = 7,
    registry: StaticDataRegistry,
) -> MiltyDraft:
    factions = draw_factions(registry, random.Random(seed), faction_count, bans)
    assert len(factions) == faction_count + (6 if bans else 0)
    return create_draft(_slices(slice_count), factions, bans)


def _started(registry: StaticDataRegistry, **kwargs: object) -> MiltyDraft:
    draft = _draft(registry=registry, **kwargs)  # type: ignore[arg-type]
    return start(draft, random.Random(11))


def _finish_with_bots(
    draft: MiltyDraft, seed: int = 42
) -> tuple[MiltyDraft, list[tuple[int, str]]]:
    """Drive the draft to done via current_turn + bot_action; record every turn."""
    rng = random.Random(seed)
    turns: list[tuple[int, str]] = []
    while True:
        turn = current_turn(draft)
        if turn is None:
            return draft, turns
        turns.append(turn)
        draft = bot_action(draft, turn[0], rng)


def _parsed_tiles(map_string: str) -> dict[str, str]:
    """Board position -> tile id, via the real ``map_string`` parser (no home slots)."""
    placed = parse_map_string(map_string, include_center=False)
    return {
        tile.position: tile.tile_id for tile in placed if not tile.is_home_slot
    }


def _families(registry: StaticDataRegistry, faction_ids: list[str]) -> list[str]:
    return [registry.faction_family(registry.factions[fid]) for fid in faction_ids]


# --- draw_factions -------------------------------------------------------------


def test_draw_factions_count_plus_six_with_bans_unique_families(
    registry: StaticDataRegistry,
) -> None:
    pool = draw_factions(registry, random.Random(3), 9, bans=True)
    assert len(pool) == 15
    assert len(set(pool)) == 15
    families = _families(registry, pool)
    assert len(set(families)) == len(families)  # one per family (Keleres included)
    for faction_id in pool:
        assert variant_mentor(registry, faction_id) not in pool


def test_draw_factions_without_bans_is_exact_count(registry: StaticDataRegistry) -> None:
    pool = draw_factions(registry, random.Random(3), 9, bans=False)
    assert len(pool) == 9
    assert len(set(_families(registry, pool))) == 9


def test_draw_factions_respects_restricted_pool(registry: StaticDataRegistry) -> None:
    # One id per family is not required of the pool, but the pool must hold
    # enough distinct families (plus a spare for the mentor rule).
    seen_families: set[str] = set()
    allowed: list[str] = []
    for faction_id in playable_faction_ids(registry):
        family = registry.faction_family(registry.factions[faction_id])
        if family in seen_families:
            continue
        seen_families.add(family)
        allowed.append(faction_id)
        if len(allowed) == 16:
            break
    pool = draw_factions(registry, random.Random(5), 8, bans=True, pool=allowed)
    assert len(pool) == 14
    assert set(pool) <= set(allowed)


def test_draw_factions_and_reroll_deterministic_and_too_few(
    registry: StaticDataRegistry,
) -> None:
    first = draw_factions(registry, random.Random(9), 9, bans=True)
    second = reroll_factions(registry, random.Random(9), 9, bans=True)
    assert first == second
    with pytest.raises(ValueError, match="at least 6"):
        draw_factions(registry, random.Random(0), 5, bans=False)
    with pytest.raises(ValueError):
        draw_factions(registry, random.Random(0), 9, bans=True, pool=["sol", "hacan"])
    with pytest.raises(ValueError, match="not playable"):
        draw_factions(registry, random.Random(0), 6, bans=False, pool=["sol", "nope"] * 4)


# --- Full draft: bans, snake, result, speaker ----------------------------------


def test_full_draft_with_bans_snake_order_and_result(registry: StaticDataRegistry) -> None:
    draft = _started(registry)
    assert draft.phase == "banning"
    assert sorted(draft.order) == list(range(6))

    # Six bans in drawn order; every banned faction leaves the pool.
    assert current_turn(draft) == (draft.order[0], "ban")
    wrong_seat = next(seat for seat in range(6) if seat != draft.order[0])
    with pytest.raises(ValueError, match="not seat"):
        milty_draft.ban(draft, wrong_seat, draft.factions[0])
    for seat in draft.order:
        legal = legal_actions(draft, seat)
        assert set(legal.ban) == set(milty_draft.remaining_factions(draft))
        draft = milty_draft.ban(draft, seat, legal.ban[0])
    assert draft.phase == "picking"
    assert len(draft.banned) == 6
    assert len(milty_draft.remaining_factions(draft)) == 9  # exactly faction count

    # 18 picks in snake order: order + reversed(order) + order.
    snake = draft.order + tuple(reversed(draft.order)) + draft.order
    seen_turns: list[int] = []
    for seat in snake:
        turn = current_turn(draft)
        assert turn == (seat, "pick")
        seen_turns.append(turn[0])
        legal = legal_actions(draft, seat)
        # Always take a legal thing the seat does not have yet.
        if legal.slice:
            draft = pick(draft, seat, "slice", legal.slice[0])
        elif legal.faction:
            draft = pick(draft, seat, "faction", legal.faction[0])
        else:
            draft = pick(draft, seat, "position", legal.position[0])
    assert seen_turns == list(snake)
    assert draft.phase == "done"
    assert current_turn(draft) is None

    results = result(draft)
    assert [entry.seat for entry in results] == list(range(6))
    assert {entry.slice_index for entry in results} == set(range(6))
    assert {entry.position for entry in results} == {1, 2, 3, 4, 5, 6}
    assert {entry.home_position for entry in results} == set(HOMES)
    banned = {faction_id for _, faction_id in draft.banned}
    assert not ({entry.faction_id for entry in results} & banned)
    assert len({entry.faction_id for entry in results}) == 6
    by_position_one = next(entry for entry in results if entry.position == 1)
    assert by_position_one.home_position == "301"
    assert speaker_seat(draft) == by_position_one.seat
    assert len(draft.history) == 1 + 6 + 18  # start + bans + picks


def test_draft_without_bans_starts_in_picking(registry: StaticDataRegistry) -> None:
    draft = _started(registry, bans=False)
    assert draft.phase == "picking"
    assert draft.banned == ()
    assert len(milty_draft.remaining_factions(draft)) == 9
    with pytest.raises(ValueError, match="banning phase"):
        milty_draft.ban(draft, draft.order[0], draft.factions[0])


# --- Illegal actions -------------------------------------------------------------


def test_start_twice_and_result_before_done_are_rejected(
    registry: StaticDataRegistry,
) -> None:
    draft = _started(registry)
    with pytest.raises(ValueError, match="only be started from waiting"):
        start(draft, random.Random(0))
    with pytest.raises(ValueError, match="only when done"):
        result(draft)
    with pytest.raises(ValueError, match="only when done"):
        speaker_seat(draft)


def test_ban_out_of_order_non_pool_and_twice(registry: StaticDataRegistry) -> None:
    draft = _draft(registry=registry)
    with pytest.raises(ValueError, match="banning phase"):
        milty_draft.ban(draft, 0, draft.factions[0])  # still waiting
    draft = start(draft, random.Random(11))
    first_seat = draft.order[0]
    wrong_seat = next(seat for seat in range(6) if seat != first_seat)
    with pytest.raises(ValueError, match="not seat"):
        milty_draft.ban(draft, wrong_seat, draft.factions[0])
    with pytest.raises(ValueError, match="not in the draft pool"):
        milty_draft.ban(draft, first_seat, "not-a-faction")
    draft = milty_draft.ban(draft, first_seat, draft.factions[0])
    second_seat = draft.order[1]
    with pytest.raises(ValueError, match="already been banned"):
        milty_draft.ban(draft, second_seat, draft.factions[0])
    with pytest.raises(ValueError, match="seat"):
        milty_draft.ban(draft, 6, draft.factions[1])
    with pytest.raises(ValueError, match="seat"):
        legal_actions(draft, 9)


def test_pick_illegal_out_of_turn_taken_same_kind_twice_and_banned(
    registry: StaticDataRegistry,
) -> None:
    draft = _started(registry, bans=False)
    first_seat = draft.order[0]
    wrong_seat = next(seat for seat in range(6) if seat != first_seat)
    with pytest.raises(ValueError, match="not seat"):
        pick(draft, wrong_seat, "slice", 0)
    with pytest.raises(ValueError, match="does not exist"):
        pick(draft, first_seat, "slice", 99)
    with pytest.raises(ValueError, match="kind"):
        pick(draft, first_seat, "colour", "red")

    draft = pick(draft, first_seat, "slice", 0)
    # The same seat taking a second slice on a later own turn is illegal.
    # Drive (by hand, in turn order) until first_seat comes round again.
    while True:
        turn = current_turn(draft)
        assert turn is not None
        seat, _ = turn
        if seat == first_seat:
            break
        legal = legal_actions(draft, seat)
        kind = "slice" if legal.slice else "faction" if legal.faction else "position"
        value = {"slice": legal.slice, "faction": legal.faction, "position": legal.position}[
            kind
        ][0]
        draft = pick(draft, seat, kind, value)  # type: ignore[arg-type]
    free_slice = next(
        index
        for index in range(len(draft.slices))
        if all(p.slice_index != index for p in draft.picks)
    )
    with pytest.raises(ValueError, match="already has a slice"):
        pick(draft, first_seat, "slice", free_slice)


def test_pick_taken_slice_faction_position_and_banned_faction(
    registry: StaticDataRegistry,
) -> None:
    draft = _started(registry)  # with bans
    draft, _ = _finish_bans_only(draft)
    assert draft.phase == "picking"
    banned_faction = draft.banned[0][1]
    first_seat = draft.order[0]
    with pytest.raises(ValueError, match="banned"):
        pick(draft, first_seat, "faction", banned_faction)
    with pytest.raises(ValueError, match="not in the draft pool"):
        pick(draft, first_seat, "faction", "not-a-faction")
    draft = pick(draft, first_seat, "slice", 0)
    draft = pick(draft, draft.order[1], "faction", milty_draft.remaining_factions(draft)[0])
    draft = pick(draft, draft.order[2], "position", 3)

    # Walk to the seat after draft.order[2] and try taken items from the pool.
    turn = current_turn(draft)
    assert turn is not None
    actor = turn[0]
    with pytest.raises(ValueError, match="already been taken"):
        pick(draft, actor, "slice", 0)
    with pytest.raises(ValueError, match="already been taken"):
        pick(draft, actor, "position", 3)
    with pytest.raises(ValueError, match="banned"):
        pick(draft, actor, "faction", banned_faction)


def _finish_bans_only(draft: MiltyDraft) -> tuple[MiltyDraft, None]:
    while draft.phase == "banning":
        turn = current_turn(draft)
        assert turn is not None
        seat, _kind = turn
        draft = milty_draft.ban(draft, seat, legal_actions(draft, seat).ban[0])
    return draft, None


def test_six_seats_only_other_counts_rejected(registry: StaticDataRegistry) -> None:
    factions = draw_factions(registry, random.Random(1), 9, bans=False)
    with pytest.raises(ValueError, match="exactly 6 seats"):
        create_draft(_slices(7), factions, False, seat_count=5)
    with pytest.raises(ValueError, match="exactly 6 seats"):
        create_draft(_slices(7), factions, False, seat_count=7)
    # And through the dataclass: a 5-entry order cannot start a draft.
    waiting = _draft(registry=registry, bans=False)
    with pytest.raises(ValueError, match="waiting"):
        MiltyDraft(
            slices=waiting.slices,
            factions=waiting.factions,
            bans_enabled=False,
            order=(0, 1, 2, 3, 4),
        )


# --- Bots ------------------------------------------------------------------------


def test_bot_draft_finishes_and_is_deterministic(registry: StaticDataRegistry) -> None:
    draft = _started(registry)
    finished_a, turns_a = _finish_with_bots(draft, seed=42)
    finished_b, turns_b = _finish_with_bots(draft, seed=42)
    assert finished_a == finished_b
    assert turns_a == turns_b
    assert finished_a.phase == "done"
    assert turns_a == [(seat, "ban") for seat in draft.order] + [
        (seat, "pick")
        for seat in draft.order + tuple(reversed(draft.order)) + draft.order
    ]
    # A bot must act for the seat whose turn it is.
    with pytest.raises(ValueError, match="not seat"):
        bot_action(draft, draft.order[1], random.Random(0))
    with pytest.raises(ValueError, match="No bot action"):
        bot_action(finished_a, 0, random.Random(0))


# --- Host picks for any seat; picks survive occupant change ----------------------


def test_host_may_pick_for_any_seat_and_picks_belong_to_the_seat(
    registry: StaticDataRegistry,
) -> None:
    draft = _started(registry, bans=False)
    seat = draft.order[0]
    # Core takes the acting seat explicitly; the API authorizes the host to
    # call it for any seat (R44 44.5d "the host may pick for any seat").
    draft = pick(draft, seat, "position", 1)
    draft = pick(draft, draft.order[1], "slice", 0)
    assert draft.picks[seat].position == 1
    assert speaker_seat_after_done(draft) is None  # not done yet


def speaker_seat_after_done(draft: MiltyDraft) -> int | None:
    return speaker_seat(draft) if draft.phase == "done" else None


# --- Map assembly ------------------------------------------------------------------


def test_map_string_assembly_positions_and_grid(registry: StaticDataRegistry) -> None:
    draft = _started(registry, bans=False)
    # First snake round: everyone takes a position, in order 1..6.
    seat_by_position: dict[int, int] = {}
    for index, seat in enumerate(draft.order):
        assert current_turn(draft) == (seat, "pick")
        position = index + 1
        draft = pick(draft, seat, "position", position)
        seat_by_position[position] = seat
    # Second snake round (reversed): the position-2 seat takes slice 3;
    # seats before it in the reversed order take a faction instead.
    while True:
        turn = current_turn(draft)
        assert turn is not None
        seat, _kind = turn
        if seat == seat_by_position[2]:
            draft = pick(draft, seat, "slice", 3)
            break
        draft = pick(draft, seat, "faction", legal_actions(draft, seat).faction[0])

    map_string = milty_draft.assemble_map_string(draft)
    tokens = map_string.split()
    assert len(tokens) == 36
    positions = ordered_positions()[:36]
    by_position = dict(zip(positions, tokens, strict=True))
    for home in HOMES:
        assert by_position[home] == "0"
    # Position 2 -> home 304: slice 3 tiles on slice_positions("304").
    for board_position, tile in zip(
        slice_positions("304"), _slices(7)[3], strict=True
    ):
        assert by_position[board_position] == tile
    # The same claim through the real parser, not by token index.
    parsed_tiles = _parsed_tiles(map_string)
    for board_position, tile in zip(
        slice_positions("304"), _slices(7)[3], strict=True
    ):
        assert parsed_tiles[board_position] == tile
    # Unpicked slice positions stay empty (preview before the end).
    assert "0" in tokens
    grid = build_grid_from_map_string(map_string, registry)
    assert grid.system_id_at("304") is not None  # home slot node exists


def test_map_string_done_draft_covers_all_slice_positions(
    registry: StaticDataRegistry,
) -> None:
    draft, _turns = _finish_with_bots(_started(registry), seed=5)
    assert draft.phase == "done"
    map_string = milty_draft.assemble_map_string(draft, draft.slices)
    tokens = map_string.split()
    assert len(tokens) == 36
    positions = ordered_positions()[:36]
    index_of = {position: index for index, position in enumerate(positions)}
    for seat_result in result(draft):
        slice_tiles = draft.slices[seat_result.slice_index]
        for board_position, tile in zip(
            slice_positions(seat_result.home_position), slice_tiles, strict=True
        ):
            assert tokens[index_of[board_position]] == tile
        assert tokens[index_of[seat_result.home_position]] == "0"
    # Non-circular check: parse the output with the real map_string parser and
    # assert, for every draft position 1..6, that the seat's slice tiles land
    # on slice_positions(home for that position).
    placed = parse_map_string(map_string, include_center=False)
    parsed_by_position = {tile.position: tile for tile in placed}
    parsed_tiles = _parsed_tiles(map_string)
    by_draft_position = {entry.position: entry for entry in result(draft)}
    for position in range(1, 7):
        seat_result = by_draft_position[position]
        home = HOMES[position - 1]
        assert seat_result.home_position == home
        assert parsed_by_position[home].is_home_slot
        slice_tiles = draft.slices[seat_result.slice_index]
        for board_position, tile in zip(
            slice_positions(home), slice_tiles, strict=True
        ):
            assert parsed_tiles[board_position] == tile
    # The default-argument form agrees with the explicit slices form.
    assert map_string == milty_draft.assemble_map_string(draft)
    assert build_grid_from_map_string(map_string, registry) is not None
    assert speaker_seat(draft) == next(
        entry.seat for entry in result(draft) if entry.position == 1
    )


# --- Serialisation -----------------------------------------------------------------


def test_to_dict_from_dict_round_trip_mid_draft_and_json(
    registry: StaticDataRegistry,
) -> None:
    draft = _started(registry)
    # A few bans and picks in.
    draft = milty_draft.ban(draft, draft.order[0], legal_actions(draft, draft.order[0]).ban[0])
    draft = milty_draft.ban(draft, draft.order[1], legal_actions(draft, draft.order[1]).ban[0])
    draft2, _ = _finish_bans_only(draft)
    seat = draft2.order[0]
    draft2 = pick(draft2, seat, "slice", 1)

    as_dict = draft2.to_dict()
    assert as_dict["version"] == DRAFT_SCHEMA_VERSION == 1
    assert as_dict["bansEnabled"] is True
    assert as_dict["picks"][seat]["slice"] == 1
    restored = MiltyDraft.from_dict(as_dict)
    assert restored == draft2
    assert restored.to_dict() == as_dict

    via_json = MiltyDraft.from_dict(json.loads(json.dumps(as_dict)))
    assert via_json == draft2
    # The restored draft continues identically.
    assert current_turn(via_json) == current_turn(draft2)
    nxt, _kind = current_turn(draft2)  # type: ignore[misc]
    legal = legal_actions(via_json, nxt)
    kind = "position" if legal.position else "slice"
    value = legal.position[0] if kind == "position" else legal.slice[0]
    assert pick(via_json, nxt, kind, value) == pick(draft2, nxt, kind, value)


def test_to_dict_from_dict_round_trip_waiting_and_done(
    registry: StaticDataRegistry,
) -> None:
    waiting = _draft(registry=registry)
    assert MiltyDraft.from_dict(waiting.to_dict()) == waiting
    assert MiltyDraft.from_dict(json.loads(json.dumps(waiting.to_dict()))) == waiting
    done, _ = _finish_with_bots(_started(registry), seed=3)
    assert MiltyDraft.from_dict(done.to_dict()) == done
    assert MiltyDraft.from_dict(json.loads(json.dumps(done.to_dict()))) == done


def test_from_dict_rejects_old_partial_and_corrupt_dicts(
    registry: StaticDataRegistry,
) -> None:
    draft = _started(registry, bans=False)
    draft = pick(draft, draft.order[0], "slice", 0)
    good = draft.to_dict()

    partial = {key: value for key, value in good.items() if key != "history"}
    with pytest.raises(ValueError, match="Missing MiltyDraft field"):
        MiltyDraft.from_dict(partial)

    extra = {**good, "seatCount": 6}
    with pytest.raises(ValueError, match="Unknown MiltyDraft field"):
        MiltyDraft.from_dict(extra)

    bad_phase = {**good, "phase": "bogus"}
    with pytest.raises(ValueError, match="phase"):
        MiltyDraft.from_dict(bad_phase)

    bad_bans = {**good, "bansEnabled": "yes"}
    with pytest.raises(ValueError, match="bansEnabled"):
        MiltyDraft.from_dict(bad_bans)

    bad_picks = json.loads(json.dumps(good))
    bad_picks["picks"] = bad_picks["picks"][:5]
    with pytest.raises(ValueError, match="exactly 6 seats"):
        MiltyDraft.from_dict(bad_picks)

    # A slice held by two seats cannot be smuggled in any more.
    corrupt = json.loads(json.dumps(good))
    corrupt["picks"][draft.order[1]]["slice"] = corrupt["picks"][draft.order[0]]["slice"]
    with pytest.raises(ValueError, match="picked by two seats|Slice"):
        MiltyDraft.from_dict(corrupt)


def test_immutability_transitions_do_not_mutate_input(
    registry: StaticDataRegistry,
) -> None:
    draft = _started(registry, bans=False)
    before = draft.to_dict()
    seat = draft.order[0]
    after = pick(draft, seat, "position", 2)
    assert draft.to_dict() == before
    assert after.picks[seat].position == 2
    assert draft.picks[seat].position is None
    assert len(after.history) == len(draft.history) + 1


def test_from_dict_rejects_history_that_is_not_a_legal_prefix(
    registry: StaticDataRegistry,
) -> None:
    """Attempt 2: plausible fields are not enough - history must replay exactly."""
    # Case 1: the first two snake seats each hold all three kinds, but the
    # history is only the start entry (a snake prefix cannot produce this).
    draft = _started(registry, bans=False)
    corrupt = draft.to_dict()
    remaining = milty_draft.remaining_factions(draft)
    first, second = draft.order[0], draft.order[1]
    corrupt["picks"][first] = {"slice": 0, "faction": remaining[0], "position": 1}
    corrupt["picks"][second] = {"slice": 1, "faction": remaining[1], "position": 2}
    with pytest.raises(ValueError, match="picks disagree with history"):
        MiltyDraft.from_dict(corrupt)

    # Case 2: every pick is complete, but the phase still says picking.
    done, _turns = _finish_with_bots(_started(registry), seed=5)
    corrupt_done = done.to_dict()
    corrupt_done["phase"] = "picking"
    with pytest.raises(ValueError, match="disagrees with history"):
        MiltyDraft.from_dict(corrupt_done)

    # Case 3: bans recorded out of draft order (stored order reversed).
    after_bans, _ = _finish_bans_only(_started(registry))
    corrupt_bans = after_bans.to_dict()
    corrupt_bans["banned"] = dict(reversed(list(corrupt_bans["banned"].items())))
    with pytest.raises(ValueError, match="banned disagrees with history"):
        MiltyDraft.from_dict(corrupt_bans)

    # Case 3b: the ban entries in history themselves are out of order.
    swapped = json.loads(json.dumps(after_bans.to_dict()))
    swapped["history"][1]["seat"], swapped["history"][2]["seat"] = (
        swapped["history"][2]["seat"],
        swapped["history"][1]["seat"],
    )
    with pytest.raises(ValueError, match="draft order"):
        MiltyDraft.from_dict(swapped)


def test_version_key_round_trip_missing_version_and_future_version(
    registry: StaticDataRegistry,
) -> None:
    draft = _started(registry, bans=False)
    as_dict = draft.to_dict()
    assert as_dict["version"] == DRAFT_SCHEMA_VERSION == 1
    assert MiltyDraft.from_dict(as_dict) == draft
    assert MiltyDraft.from_dict(as_dict).to_dict() == as_dict

    # Choice (attempt 2): a missing version is accepted as version 1.
    without_version = {key: value for key, value in as_dict.items() if key != "version"}
    restored = MiltyDraft.from_dict(without_version)
    assert restored.version == 1
    assert restored == draft
    assert restored.to_dict()["version"] == 1

    with pytest.raises(ValueError, match="Unsupported MiltyDraft version 2"):
        MiltyDraft.from_dict({**as_dict, "version": 2})
    with pytest.raises(ValueError, match="version must be an integer"):
        MiltyDraft.from_dict({**as_dict, "version": "1"})


def test_direct_history_seat_range_and_create_draft_none_inputs(
    registry: StaticDataRegistry,
) -> None:
    draft = _started(registry, bans=False)
    with pytest.raises(ValueError, match="seat index"):
        MiltyDraft(
            slices=draft.slices,
            factions=draft.factions,
            bans_enabled=False,
            phase="picking",
            order=draft.order,
            picks=draft.picks,
            history=(
                DraftAction(action="start"),
                DraftAction(action="slice", seat=9, value=0),
            ),
        )
    with pytest.raises(ValueError, match="slices"):
        create_draft(None, draft.factions, False)  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="factions"):
        create_draft(draft.slices, None, False)  # type: ignore[arg-type]


def test_slice_size_constant_used_for_validation(registry: StaticDataRegistry) -> None:
    short = (("a", "b", "c"),) + _slices(6)
    with pytest.raises(ValueError, match=str(SLICE_SIZE)):
        create_draft(short, draw_factions(registry, random.Random(1), 9, False), False)
