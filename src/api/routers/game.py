"""Router gry: stan, mapa, web-data, frakcje, nowa gra, wczytanie mapy, setup gracza."""

from __future__ import annotations

import copy
import random
from typing import cast

from fastapi import APIRouter, Depends, HTTPException, Request

from src import config
from src.api import lobby_draft
from src.api.actor import HostOnly, identity_of, seatless_viewer, viewer_player
from src.api.context import AppContext, get_ctx
from src.api.pax_status import annotate_variant_payload
from src.api.routers.network import _ensure_game_not_started
from src.api.schemas import (
    EngineConfigInfo,
    FactionBriefingDTO,
    FactionInfo,
    MapSeatsView,
    MapSeatView,
    MapStringRequest,
    MapView,
    NewGamePlayer,
    NewGameRequest,
    PlayerHandResponse,
    SetupPlayerRequest,
    StartingUnit,
    StateEnvelope,
)
from src.api.serializers import AUTO_SLOT_ORDER, build_map_view
from src.api.web_data import build_web_data
from src.core import actor as actor_rules
from src.core import (
    faction_briefing,
    faction_support,
    objective_events,
    rules_hooks,
    strategy_phase,
    variants,
)
from src.core.faction_setup import parse_starting_fleet
from src.core.game_state import Phase
from src.core.map_string import (
    build_grid_from_map_string,
    map_seats,
    mecatol_system_id,
    unknown_tiles,
)
from src.core.milty_draft import assemble_map_string
from src.core.milty_draft import result as milty_result
from src.core.milty_draft import speaker_seat as milty_speaker_seat
from src.core.models import FactionDef
from src.core.new_game import (
    DEFAULT_MAP_STRING,
    NewGameOptions,
    apply_resolved_player,
    available_colors,
    create_game,
    reject_unknown_tiles,
    setup_home_tiles,
    validate_home_position,
)
from src.core.player_colors import canonical_color
from src.core.positions import ordered_positions
from src.core.registry import StaticDataRegistry
from src.core.setup_service import (
    PlayerSetupInput,
    resolve_players,
)

router = APIRouter()


@router.get("/state", response_model=StateEnvelope)
def get_state(ctx: AppContext = Depends(get_ctx)) -> StateEnvelope:
    return ctx.service.envelope()


@router.get("/map", response_model=MapView)
def get_map(ctx: AppContext = Depends(get_ctx)) -> MapView:
    return build_map_view(ctx.current_grid, ctx.registry, ctx.service.current_state())


@router.get("/api/public/game/{game_id}/events")
def get_game_events(game_id: str) -> list[dict[str, object]]:
    """Log zdarzeń AsyncTI4 — nie produkujemy go (mamy własną historię)."""
    return []


@router.get("/api/public/game/{game_id}/variant-data")
def get_variant_data(game_id: str, ctx: AppContext = Depends(get_ctx)) -> dict[str, object]:
    """Dane komponentów zmienionych/dodanych przez moduły wariantów bieżącej gry (dla UI).

    ``entries``: {kategoria: {id: surowy wpis}} - erraty (oficjalne id, nowa treść) i nowe
    komponenty. Front nakłada je na swoje statyczne dane (``entities/lookup/variantData``).
    Publiczne: to dane statyczne kart, nie stan gry. Każdy wpis PAX dostaje ``pax_status``
    (T-0078: "coded" / "inherits-official" / "text-only"); gra oficjalna go nie ma.
    This route sizes the repeated relic deck from THIS game's setting: ``decks.relic`` holds
    ``pax_shard_copies`` Shard slots and ``relic_copies`` maps them to display-only copy ids
    (``absol_shardofthethrone1..N``) for the Components view (T-0243).
    """
    del game_id
    state = ctx.service.current_state()
    payload = variants.ui_payload(ctx.registry, state.decks.pax_shard_copies)
    return annotate_variant_payload(ctx.registry, payload)


@router.get("/api/public/variant-data/{content_set}")
def get_variant_data_for_content_set(
    content_set: str, ctx: AppContext = Depends(get_ctx)
) -> dict[str, object]:
    """Variant data of a content set, available without a running game of that set.

    The payload is the same one the game-scoped route serves (``variants``, ``badges``,
    ``entries``, ``decks``, with ``pax_status`` on PAX entries), so the main-menu Components
    library and the faction picker can show PAX texts before a PAX game exists.

    Read-only, public static card data - no actor. The registry is looked up/built for the
    content set only; the registry of the game in memory is left untouched. An unknown
    content set raises ``VariantConfigError`` (a ``ValueError``) -> HTTP 422.
    """
    try:
        registry = ctx.registry_for(content_set)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return annotate_variant_payload(registry)


@router.get("/api/public/game/{game_id}/web-data")
def get_web_data(
    request: Request,
    game_id: str,
    viewing_player: str | None = None,
    ctx: AppContext = Depends(get_ctx),
) -> dict[str, object]:
    """Dokument ``PlayerDataResponse`` dla frontendu ti4_web (viewer planszy).

    Opcjonalny query param ``viewing_player`` wyznacza perspektywę dokumentu (R6.6);
    without it a local game shows its only person's side, else the active player's.
    Nieudane ustalenie viewera lub nieznany viewer →
    ``ValueError`` z warstwy ``core``/serializacji, mapowany na HTTP 422.

    Gra sieciowa (RULES.md 44.2/44.3): parametr jest ignorowany — perspektywa to miejsce z tokenu,
    a dokument buduje się z projekcji ścisłej (``project_strict``).
    """
    strict = not identity_of(request).sees_everything
    viewing_player = viewer_player(request, viewing_player)
    state = ctx.service.current_state()
    try:
        doc = build_web_data(
            ctx.current_grid,
            ctx.registry,
            state,
            game_name=game_id,
            viewing_player=viewing_player,
            now=ctx.service.now(),
            strict=strict,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    # Na kogo czeka gra (jawne; pasek „Your move / Waiting for X" w sieci, RULES.md 44.5).
    doc["awaiting"] = [
        {
            "playerId": pid,
            "name": state.players[pid].display_name or state.players[pid].faction or pid,
            "faction": state.players[pid].faction,
            "color": state.players[pid].color,
            "reason": reason,
        }
        for pid, reason in actor_rules.awaiting(state)
    ]
    return doc


@router.get("/api/game/{game_id}/hand", response_model=PlayerHandResponse)
def get_player_hand(
    request: Request,
    game_id: str,
    player: str | None = None,
    ctx: AppContext = Depends(get_ctx),
) -> PlayerHandResponse:
    """Prywatna ręka gracza (karty akcji / tajne cele / promissory notes) z ID.

    Tryb solo/lokalny: operator widzi wszystko (God-Mode), więc endpoint zwraca
    JAWNIE identyfikatory kart — w odróżnieniu od web-data, które cudze ręce
    redaguje do samych liczników (R6.1). Query param ``player`` wskazuje gracza
    (``player_id``); brak → AKTYWNY gracz. To zasila „pasek ręki" na mapie
    (styl stołu) oraz zakładkę gracza.

    Zwraca puste listy, gdy nie da się ustalić gracza (np. przed startem gry) —
    panel ręki pokazuje wtedy po prostu pustą rękę zamiast błędu.
    """
    player = viewer_player(request, player)  # RULES.md 44.3
    state = ctx.service.current_state()
    # A seatless network viewer (spectator) gets no hand at all — never the
    # active player's. The active-player fallback is local/host mode only.
    player_id = player or (None if seatless_viewer(request) else state.active_player_id)
    target = state.players.get(player_id) if player_id else None
    if target is None:
        return PlayerHandResponse()
    return PlayerHandResponse(
        actionCards=list(target.private.action_cards),
        secretObjectives=list(target.private.secret_objectives),
        promissoryNotes=list(target.private.promissory_notes),
        agendaPeek=list(target.private.agenda_peek),
        agendaPeekBottom=list(target.private.agenda_peek_bottom),
        revealedSecrets={k: list(v) for k, v in target.private.revealed_secrets.items()},
        claimableObjectives=objective_events.claimable(state, ctx.registry, target.player_id),
    )


def _faction_starting_units(faction: FactionDef) -> list[StartingUnit]:
    """Flota startowa frakcji jako lista pozycji (liczba + typ) z pełnymi nazwami w UI.

    Używa tego samego parsera co setup (``parse_starting_fleet``), więc kody floty
    (``cv``/``dd``/...) są rozwiązywane w jednym miejscu. Przy niepoprawnym stringu
    (teoretycznie — dane są spójne) zwraca pustą listę, by nie wywalić listy frakcji.
    """
    if not faction.starting_fleet:
        return []
    try:
        entries = parse_starting_fleet(faction.starting_fleet, faction.home_planets)
    except ValueError:
        return []
    return [
        StartingUnit(
            base_type=entry.base_type,
            count=entry.count,
            placement=str(entry.placement),
        )
        for entry in entries
    ]


def _faction_breakthrough_id(
    faction_id: str, registry: StaticDataRegistry
) -> str | None:
    """Identyfikator przełomu (breakthrough) frakcji lub None — dopasowanie po ``faction``."""
    breakthrough = registry.breakthrough_for_faction(faction_id)
    return breakthrough.id if breakthrough is not None else None


def _faction_info(f: FactionDef, registry: StaticDataRegistry) -> FactionInfo:
    """Buduje ``FactionInfo`` (pola bogate do faction summary) ze statycznego rejestru."""
    return FactionInfo(
        id=f.id,
        name=f.name,
        source=f.source,
        home_system=f.home_system,
        home_planets=list(f.home_planets),
        starting_fleet=f.starting_fleet,
        preferred_colours=list(f.preferred_colours),
        starting_tech_options=list(f.starting_tech_options),
        starting_tech_amount=f.starting_tech_amount,
        # Pola bogate do faction summary (identyfikatory ze statycznego rejestru).
        starting_tech=list(f.starting_tech),
        abilities=list(f.abilities),
        faction_tech=list(f.faction_tech),
        leaders=list(f.leaders),
        units=list(f.units),
        promissory_notes=list(f.promissory_notes),
        commodities=f.commodities,
        complexity=f.complexity,
        quotes=list(f.quotes),
        information=f.information,
        breakthrough=_faction_breakthrough_id(f.id, registry),
        starting_units=_faction_starting_units(f),
        implemented=faction_support.is_implemented(f.id),
    )


@router.get("/factions", response_model=list[FactionInfo])
def get_factions(ctx: AppContext = Depends(get_ctx)) -> list[FactionInfo]:
    return [
        _faction_info(f, ctx.registry)
        for f in sorted(ctx.registry.factions.values(), key=lambda x: x.name)
        # Pomijamy placeholdery systemowe (Neutral/Lazax) — nie są grywalne.
        if f.is_playable
    ]


@router.get("/factions/{faction_id}", response_model=FactionInfo)
def get_faction(
    faction_id: str, ctx: AppContext = Depends(get_ctx)
) -> FactionInfo:
    """Pełne dane JEDNEJ frakcji po id — także NIEGRYWALNEJ (np. Obsidian).

    `/factions` zwraca tylko grywalne (pula wyboru). Ten endpoint dociąga detal
    dowolnej frakcji z rejestru na żądanie — używane dla edge-case'u Firmament →
    Obsidian: Obsidian nie jest wybieralny przy setupie, ale gracz może podejrzeć
    jego komponenty (wchodzi do gry przez akcję Firmamentu). Placeholdery systemowe
    (pusty home / brak liderów) odrzucamy — nie mają czego pokazać.
    """
    faction = ctx.registry.factions.get(faction_id)
    if faction is None or (not faction.home_system and not faction.leaders):
        raise HTTPException(status_code=404, detail="That faction is not known.")
    return _faction_info(faction, ctx.registry)


@router.get("/factions/{faction_id}/briefing", response_model=FactionBriefingDTO)
def get_faction_briefing(
    faction_id: str, ctx: AppContext = Depends(get_ctx)
) -> FactionBriefingDTO:
    """Faction briefing (``docs/briefing/<faction_id>.md``) as structured data.

    Read-only static data - no actor. An unknown faction or a missing briefing both
    answer 404 with the same message. A Keleres variant falls back to
    ``<short_name lower>.md`` (``keleres.md``).
    """
    faction = ctx.registry.factions.get(faction_id)
    if faction is None:
        raise HTTPException(status_code=404, detail="No briefing for that faction yet.")
    briefing = faction_briefing.load_briefing(
        config.BRIEFING_DIR, faction_id, faction.short_name
    )
    if briefing is None:
        raise HTTPException(status_code=404, detail="No briefing for that faction yet.")
    return FactionBriefingDTO.from_core(briefing)


@router.get("/engine/config", response_model=EngineConfigInfo)
def get_engine_config(ctx: AppContext = Depends(get_ctx)) -> EngineConfigInfo:
    """Konfiguracja silnika dla setupu (dozwolony zbiór poziomów trudności bota).

    Front pobiera zbiór trudności STĄD zamiast trzymać własną kopię — wartości
    pochodzą z ``engine_config.json`` przez ``StaticDataRegistry`` (R10.2,
    docs/RULES.md 36). Lista jest posortowana dla deterministycznej prezentacji.
    """
    return EngineConfigInfo(
        valid_difficulties=sorted(ctx.registry.valid_difficulties()),
        valid_personalities=sorted(ctx.registry.valid_personalities()),
        seats=[position for position, _color in AUTO_SLOT_ORDER],
        default_map_string=DEFAULT_MAP_STRING,
        center_system_id=mecatol_system_id(ctx.registry),
    )


@router.get("/map/seats", response_model=MapSeatsView)
def get_map_seats(map_string: str, ctx: AppContext = Depends(get_ctx)) -> MapSeatsView:
    """Podgląd map stringa dla kreatora: miejsca graczy (z frakcją domu) i nieznane kafelki."""
    try:
        seats = map_seats(map_string, ctx.registry)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return MapSeatsView(
        seats=[MapSeatView(position=s.position, faction_id=s.faction_id) for s in seats],
        unknown_tiles=unknown_tiles(map_string, ctx.registry),
    )


@router.post("/map/load", dependencies=[HostOnly], response_model=MapView)
async def post_load_map(
    request: MapStringRequest, ctx: AppContext = Depends(get_ctx)
) -> MapView:
    try:
        grid = build_grid_from_map_string(
            request.map_string, ctx.registry, include_center=request.include_center
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    if not grid.positions:
        raise HTTPException(
            status_code=422,
            detail="The map string produced no known system (check IDs and sources).",
        )
    reject_unknown_tiles(request.map_string, ctx.registry)
    ctx.set_map(grid)
    await ctx.broadcast_map()
    return build_map_view(grid, ctx.registry, ctx.service.current_state())


@router.post("/setup/player", dependencies=[HostOnly], response_model=MapView)
async def post_setup_player(
    request: SetupPlayerRequest, ctx: AppContext = Depends(get_ctx)
) -> MapView:
    """Setup pojedynczego gracza na wskazanym slocie domowym.

    Walidacja konfiguracji (nazwa, kolor, frakcja, trudność, technologie) jest
    delegowana do ``resolve_players`` z jednoelementową listą — ten sam kontrakt
    co ``/game/new`` (R8.5: ``faction_id=None`` → losowa frakcja). ``ValueError``
    z walidacji → ``HTTPException(422)``. ``home_position`` jest wymagany w tym
    kontrakcie i walidowany względem grida (R14.4).
    """
    current = ctx.service.current_state()
    # Kolory już zajęte przez rozstawionych graczy — wykluczamy je z puli, żeby
    # auto-dobór w ``resolve_players`` nie powielił koloru istniejącego gracza.
    used_colors = {
        canonical_color(p.color) for p in current.players.values() if p.color is not None
    }
    request.color = canonical_color(request.color)
    available = [c for c in available_colors() if c not in used_colors]
    try:
        # SetupPlayerRequest spełnia PlayerSetupInput strukturalnie; jego pola
        # ``color``/``home_position`` są węższe (str zamiast str|None), co mypy
        # traktuje jak niezgodność atrybutu mutowalnego protokołu — rzutujemy
        # jawnie na protokół (duck typing jest poprawny w czasie działania).
        resolved_list = resolve_players(
            [cast("PlayerSetupInput", request)],
            ctx.registry,
            available_colors=available,
            max_players=len(AUTO_SLOT_ORDER),
            valid_difficulties=ctx.registry.valid_difficulties(),
            valid_personalities=ctx.registry.valid_personalities(),
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    resolved = resolved_list[0]
    faction = ctx.registry.factions[resolved.faction_id]

    # Pracujemy na KOPII siatki: `current_grid` jest cache'owaną kopią per seq, a zmiana mapy
    # wolno wejść tylko razem z udanym commitem stanu (H10).
    grid = ctx.current_grid.copy()
    # R14.4: pozycja domowa musi istnieć na mapie i nie może być zajęta przez
    # innego już rozstawionego gracza (home_position z ich PlayerState).
    taken_homes = {
        p.home_position
        for pid, p in current.players.items()
        if pid != resolved.player_id and p.home_position is not None
    }
    validate_home_position(grid, request.home_position, resolved.player_id, taken_homes)

    # Najpierw połóż kafelki domowe (ustala, gdzie trafią jednostki — off-board dla
    # Ghost/Crimson), zbierając zajęte rogi z już rozstawionych graczy.
    taken_corners = {p for p in grid.positions if p in {"tr", "br", "bl", "tl"}}
    unit_position, unit_system_id = setup_home_tiles(
        grid, faction, request.home_position, ctx.registry, taken_corners
    )
    grid.build_edges()
    new_state = apply_resolved_player(
        current,
        resolved,
        faction,
        home_position=request.home_position,
        unit_position=unit_position,
        unit_system_id=unit_system_id,
    )

    # Utrzymaj kolejność miejsc (RULES.md 24): dopisz nowego gracza na koniec
    # stołu. Pierwszy gracz zostaje mówcą. W fazie strategii zaktualizuj, kto
    # wybiera (mówca, gdy jeszcze nikt nie wybierał).
    if resolved.player_id not in new_state.seating_order:
        new_state.seating_order = [*new_state.seating_order, resolved.player_id]
    if new_state.speaker_id is None:
        strategy_phase.set_speaker(new_state, new_state.seating_order[0])
    if new_state.phase is Phase.STRATEGY:
        new_state.active_player_id = strategy_phase.next_strategy_picker(new_state)
    ctx.service.commit_many(
        [(new_state, f"setup:{resolved.faction_id}")], meta=ctx.map_meta(grid)
    )
    # Mapa wchodzi razem ze stanem (jedna transakcja): nieudany setup nie zmienia ani stanu,
    # ani mapy; dopiero teraz siatka staje się bieżąca.
    ctx.current_grid = grid

    await ctx.service.broadcast()
    await ctx.broadcast_map()
    return build_map_view(ctx.current_grid, ctx.registry, ctx.service.current_state())


@router.post("/game/new", dependencies=[HostOnly], response_model=MapView)
async def post_new_game(
    request: NewGameRequest, ctx: AppContext = Depends(get_ctx)
) -> MapView:
    """Tworzy nową grę w jednym kroku: reset stanu + mapa + setup graczy.

    Cała assembly (mapa, gracze, kafelki domowe, talie, mówca) żyje w
    ``core.new_game.create_game`` — ten sam kod uruchamia arena botów. Endpoint
    rozwiązuje moduły wariantów, seeduje RNG, mapuje ``ValueError`` z core na
    ``HTTPException(422)`` (z komunikatem wskazującym pole i gracza, R11.4) i commituje
    wynik jako nową partię. ``ValueError`` z walidacji → ``HTTPException(422)``.

    A running game with other people in it is never replaced: 409. A new lobby
    (``/lobby/open``) or the end of the game opens the way again; a solo game is free.
    """
    if ctx.seats.shared and ctx.service.current_state().winner_id is None:
        _ensure_game_not_started(ctx, "The game at this table has already started.")
    # Milty lobby (T-0534): the completed draft decides the map, every seat's
    # faction and home position, and the speaker (position 1); those request
    # fields are ignored, while colours/names/control still come from the
    # request players (in lobby slot order). Other lobby settings (VP target,
    # clock, undo policy) stay the request's, as today.
    lobby = ctx.seats.draft_view()
    is_milty = lobby is not None and lobby.get("lobbyType") == "milty"
    milty_players: list[NewGamePlayer] | None = None
    milty_map_string: str | None = None
    milty_speaker_index: int | None = None
    milty_pax: object = False
    try:
        if is_milty and lobby is not None:
            draft_obj = lobby_draft.milty_draft_of(lobby)
            if draft_obj is None or draft_obj.phase != "done":
                raise ValueError("The Milty draft is not complete yet.")
            seat_results = milty_result(draft_obj)
            if len(request.players) != len(seat_results):
                raise ValueError(
                    f"A Milty game needs {len(seat_results)} players, "
                    f"got {len(request.players)}."
                )
            milty_map_string = assemble_map_string(draft_obj)
            milty_players = copy.deepcopy(request.players)
            for player, seat_result in zip(milty_players, seat_results, strict=True):
                player.faction_id = seat_result.faction_id
                player.home_position = seat_result.home_position
            # ``create_game`` takes the speaker as an index into the seating
            # order, which runs clockwise from the FIRST request player
            # (``home_slots.seating_by_seats`` rotates to them), not from 301.
            rank = {position: i for i, position in enumerate(ordered_positions())}
            clockwise = sorted(
                (r.home_position for r in seat_results), key=lambda p: rank.get(p, 999)
            )
            start = clockwise.index(seat_results[0].home_position)
            seating_homes = clockwise[start:] + clockwise[:start]
            speaker_home = seat_results[milty_speaker_seat(draft_obj)].home_position
            milty_speaker_index = seating_homes.index(speaker_home)
            milty_config = lobby_draft.milty_config_of(lobby)
            milty_pax = milty_config.get("pax", lobby.get("pax"))
        # Content set (core/variants.py, docs/WARIANTY.md): official or PAX 1.0. The whole
        # setup runs on the registry with the selected card list overlaid. A Milty lobby
        # runs on the registry its draft was generated from (its fixed PAX choice).
        content_set = (
            (variants.PAX if milty_pax else variants.OFFICIAL)
            if is_milty
            else (variants.PAX if request.pax else variants.OFFICIAL)
        )
        registry = ctx.registry_for(content_set)
        variants.check_decks(registry)
        # ``create_game`` starts on this registry; bind it first so no setup lookup can fall
        # back to the previous game's hooks.
        rules_hooks.bind_registry(registry)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    # One setup RNG: seeded when the request carries a seed (reproducible games), else entropy.
    setup_rng = random.Random(request.seed)
    options = NewGameOptions(
        players=milty_players if milty_players is not None else request.players,
        map_string=milty_map_string if milty_map_string is not None else request.map_string,
        random_map=False if is_milty else request.random_map,
        include_center=request.include_center,
        content_set=content_set,
        pax_shard_copies=request.pax_shard_copies,
        chess_clock=(
            None
            if request.chess_clock is None
            else (
                request.chess_clock.total_minutes,
                request.chess_clock.increment_seconds,
            )
        ),
        board_edge_ring=request.board_edge_ring,
        vps_to_win=request.vps_to_win,
        speaker_index=milty_speaker_index if is_milty else request.speaker_index,
        undo_policy=request.undo_policy,
        # RULES.md 65.9: the live game's bot seats get full control when the engine config says so.
        # This is the server's effective config (``--bot-autonomy`` included), NOT the per-variant
        # registry: that one reloads ``engine_config.json`` and would lose the command line.
        bot_autonomy=ctx.bot_config.autonomy,
    )
    try:
        # Draw-two start guard (T-0511 attempt 2): with a lobby deal live, a
        # human seat that has not picked one of its offers blocks the start
        # instead of silently drawing a random faction at setup.
        draft = ctx.seats.draft_view()
        if draft is not None and not is_milty:
            lobby_draft.check_draw_two_picks(
                draft, [player.faction_id for player in request.players]
            )
        new_state, grid = create_game(registry, options, setup_rng)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    # Nowa gra = nowy plik zapisu (poprzednia partia zostaje, RULES.md 44.4), a stan i mapa
    # wchodzą do niego w jednej transakcji — nieudany start nie psuje bieżącej partii.
    ctx.start_new_save(new_state, label="game:new", grid=grid)
    # The lobby lifecycle locks once its game is created (T-0512 attempt 2):
    # join/chat/draft edits answer 409 until the host opens a fresh lobby.
    ctx.seats.mark_game_started()
    await ctx.service.broadcast()
    await ctx.broadcast_map()
    return build_map_view(grid, ctx.registry, ctx.service.current_state())
