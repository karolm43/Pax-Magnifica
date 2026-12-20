"""Okna reakcji o stałej długości + auto-pas silnika (RULES.md 54.11).

Wspólna mechanika pauzy ochronnej (``core/reaction_pause.py``, 54.10) i okna Sabotage
(``core/card_hold.py``, 53.6):

* **Stała długość.** Okno trwa zawsze ``GameState.reaction_window_seconds`` (ustawia host) plus
  ewentualne „More time”. Pasy go NIE skracają - długość to jedyny sygnał widoczny dla innych,
  więc nie może zależeć od treści rąk (43.4).
* **Auto-pas.** Silnik zna ręce, więc przy otwarciu okna pasuje za uprawnionych, którzy nie mają
  karty reakcji zagrywalnej teraz, za botów i za graczy z „Skip all reactions”. Lista pasów jest
  prywatna (``visibility.redact_reaction_windows``).
* **„More time”.** Każdy uprawniony (także ten, za którego silnik spasował) może raz na okno
  przedłużyć je o ``WAIT_EXTENSION_SECONDS`` - prośba nic nie mówi o ręce.
* **Bluff auto-pass (RULES.md 54.13).** With "Quick windows" and a bluff range > 0 every engine
  auto-pass "lands" at a random, PRIVATE moment of the window (``auto_pass_at``, drawn from the
  engine's secret seed). A window where everyone has passed closes at the latest of those
  moments (``closes_after``, private too) - never at 0.0 s, so an early close looks the same as
  players who considered a reaction and let it go. The public ``seconds`` never shrinks; clients
  probe ``release`` and the server decides.

Moduł jest czysty: czas (``now``) podaje wołający, funkcje zwracają nowy stan albo mutują
przekazany klon (opisane w docstringach).
"""

from __future__ import annotations

import hashlib
import secrets
from collections.abc import Iterable
from typing import Any, Protocol

from src.core import bot_seat, reaction_prefs
from src.core.components import ComponentCategory
from src.core.game_state import GameState
from src.core.messages import UNKNOWN_PLAYER_MESSAGE
from src.core.registry import StaticDataRegistry

DEFAULT_SECONDS = 10  # user decision 2026-12-10 (was 20 by 2026-11-27, before that 5)
# A strategic action declaration gets its own shorter pause (user decision 2026-12-05): the card
# is already public and Coup d'Etat is the only common answer, so 20 s would stall every turn.
DEFAULT_STRATEGY_SECONDS = 8
MIN_SECONDS = 2
MAX_SECONDS = 60
WAIT_EXTENSION_SECONDS = 10
# Bluff auto-pass range (``GameState.reaction_jitter_seconds``): the latest moment an engine
# auto-pass may land. Capped by the window length itself.
MAX_JITTER_SECONDS = float(MAX_SECONDS)
# ⚠️ ASSUMPTION (54.13 a): an engine auto-pass lands between 25% and 100% of the bluff range -
# never at 0.0 s, which would tell everyone the player held nothing.
BLUFF_MIN_FRACTION = 0.25
# Default bluff range for NEW games (Settings → Reaction windows). ⚠️ ASSUMPTION (54.13 b).
DEFAULT_BLUFF_SECONDS = 8.0


class TimedWindow(Protocol):
    """Wspólny kształt ``ReactionPause`` i ``HeldPlay`` (pola czasu i pasów)."""

    opened_at: float
    seconds: float
    eligible: list[str]
    passed: list[str]
    extended_by: list[str]
    involved: list[str]
    auto_pass_at: dict[str, float]
    closes_after: float | None


def window_seconds(state: GameState) -> int:
    """Długość nowego okna reakcji w s (ustawienie hosta, przycięte do zakresu)."""
    return max(MIN_SECONDS, min(MAX_SECONDS, int(state.reaction_window_seconds)))


def strategy_window_seconds(state: GameState) -> int:
    """Length of the pause after a strategic action announcement in s (host setting)."""
    return max(MIN_SECONDS, min(MAX_SECONDS, int(state.strategy_reaction_seconds)))


def configure(state: GameState, seconds: int) -> GameState:
    """Host ustawia długość okien reakcji (nowy stan; trwające okno zachowuje swoją długość).

    Raises:
        ValueError: Wartość poza zakresem ``MIN_SECONDS``..``MAX_SECONDS``.
    """
    if not MIN_SECONDS <= seconds <= MAX_SECONDS:
        raise ValueError(
            f"Reaction window must be between {MIN_SECONDS} and {MAX_SECONDS} seconds."
        )
    new_state = state.clone()
    new_state.reaction_window_seconds = int(seconds)
    return new_state


def configure_strategy(state: GameState, seconds: int) -> GameState:
    """Host sets the length of the strategy-card pause (new state).

    Raises:
        ValueError: Value outside ``MIN_SECONDS``..``MAX_SECONDS``.
    """
    if not MIN_SECONDS <= seconds <= MAX_SECONDS:
        raise ValueError(
            f"Strategy-card pause must be between {MIN_SECONDS} and {MAX_SECONDS} seconds."
        )
    new_state = state.clone()
    new_state.strategy_reaction_seconds = int(seconds)
    return new_state


def expired(window: TimedWindow, now: float) -> bool:
    """Czy minął stały czas okna (z przedłużeniami) albo prywatny moment wczesnego zamknięcia
    (bluff auto-pass, 54.13)."""
    limit = float(window.seconds)
    if window.closes_after is not None:
        limit = min(limit, float(window.closes_after))
    return now - window.opened_at >= limit


def has_playable_reaction(
    state: GameState,
    registry: StaticDataRegistry,
    player_id: str,
    skip_moments: frozenset[str] = frozenset(),
) -> bool:
    """Czy gracz może TERAZ zareagować (prywatne - tylko dla silnika): karta reakcji z ręki,
    notka-reakcja z ręki albo komponent frakcji z oknem użycia (Quash, Instinct Training -
    RULES.md 62.9).

    ``skip_moments``: momenty, na które gracz z góry spasował („No whens” / „No afters”, 54.12) -
    karta pasująca WYŁĄCZNIE do okien z tymi momentami się nie liczy.
    """
    # lokalnie: moduły kart i komponentów importują moduły okien
    from src.core import action_cards, promissory_play, reaction_cards

    prefs = state.players[player_id].private.reaction_prefs

    def card_counts(card_id: str) -> bool:
        if not skip_moments:
            return True
        windows = reaction_cards.matching_windows(state, registry, player_id, card_id)
        return any(w.moment.value not in skip_moments for w in windows)

    def note_counts(template: str) -> bool:
        if not skip_moments:
            return True
        moments = promissory_play.reaction_moments(registry, template)
        return any(m not in skip_moments for m in moments)

    # Wyciszone karty (54.12) nie liczą się jako „ma kartę” - auto-pas jak bez karty.
    if any(
        entry["reaction"] and entry["playable"]
        and not reaction_prefs.is_card_muted(
            prefs, card_name(registry, ComponentCategory.ACTION_CARD, entry["card_id"])
        )
        and card_counts(entry["card_id"])
        for entry in action_cards.playability(state, registry, player_id)
    ):
        return True
    # ⚠️ ZAŁOŻENIE (54.12 d): komponent frakcji z oknem użycia liczy się mimo połowicznej
    # deklaracji (moment komponentu nie jest tu znany) - gracz zostanie zapytany.
    if window_component_users(state, registry, [player_id], respect_mutes=True):
        return True
    return any(
        row["reaction"] and row["playable"]
        and not reaction_prefs.is_card_muted(
            prefs, card_name(registry, ComponentCategory.PROMISSORY_NOTE, row["template"])
        )
        and note_counts(row["template"])
        for row in promissory_play.playability(state, registry, player_id)
    )


def card_name(registry: StaticDataRegistry, category: ComponentCategory, card_id: str) -> str:
    """Nazwa karty z assetów (klucz wyciszenia - wszystkie kopie, np. ``sabo1``..``sabo4``)."""
    card = registry.catalog.get(category, card_id)
    return (card.name if card is not None else None) or card_id


def window_component_users(
    state: GameState,
    registry: StaticDataRegistry,
    player_ids: Iterable[str],
    *,
    respect_mutes: bool = False,
) -> list[str]:
    """Gracze z komponentem frakcji, którego mogą użyć TERAZ w chwilowym oknie (jawne: zdolność,
    technologia, żetony; bez okien trwających całą fazę - ``standing``).

    ``respect_mutes``: pomija komponenty/agentów wyciszonych przez gracza (54.12). Wyciszenia są
    PRYWATNE, więc tylko auto-pas silnika ich używa - lista uprawnionych (jawna) zostaje pełna.
    """
    from src.core import faction_components  # lokalnie: importuje moduły okien

    ids = list(player_ids)
    users = {
        row["player_id"]
        for row in faction_components.available_now(state, registry, ids)
        if not row["standing"]
        and not (
            respect_mutes
            and reaction_prefs.is_component_muted(
                state,
                row["player_id"],
                faction_components.effect_key(row["kind"], row["component_id"]),
            )
        )
    }
    return [pid for pid in ids if pid in users]


def skips_automatically(
    state: GameState,
    player_id: str,
    category: str | None = None,
    involved: Iterable[str] | None = None,
) -> bool:
    """Passive bot (no reaction AI yet), „Skip all reactions”, pas w kategorii okna albo okno,
    które gracza nie dotyczy przy „only when it concerns me” (RULES.md 54.11-54.12).

    An autonomous bot seat is NOT passed here: it answers its reaction windows itself
    (RULES.md 65.9). A seat with nothing playable is still passed at once by ``auto_passers``.
    """
    player = state.players.get(player_id)
    if player is None:
        return True
    if bot_seat.engine_decides(player) or player.private.auto_pass_reactions:
        return True
    if reaction_prefs.is_afk(state, player_id):
        return True  # AFK: stół nie czeka na nieobecnego (dowolna akcja w UI go przywraca)
    if reaction_prefs.declares_pass(state, player_id, category):
        return True
    return involved is not None and reaction_prefs.skips_uninvolved(state, player_id, involved)


def auto_passers(
    state: GameState,
    registry: StaticDataRegistry,
    eligible: Iterable[str],
    *,
    category: str | None = None,
    involved: Iterable[str] | None = None,
) -> list[str]:
    """Uprawnieni, za których silnik pasuje od razu (stan z JUŻ otwartym oknem).

    Kolejność jak w ``eligible``. Wynik zależy od treści rąk, dlatego trafia wyłącznie do
    prywatnej listy pasów - na zewnątrz okno wygląda identycznie (stała długość).
    """
    concerned = list(involved) if involved is not None else None
    return [
        pid
        for pid in eligible
        if skips_automatically(state, pid, category, concerned)
        or not has_playable_reaction(
            state, registry, pid, reaction_prefs.skipped_moments(state, pid, category)
        )
    ]


def all_passed(window: TimedWindow) -> bool:
    """Czy wszyscy uprawnieni spasowali (ręcznie albo auto-pasem)."""
    return set(window.eligible) <= set(window.passed)


def closes_early(state: GameState, window: TimedWindow) -> bool:
    """„Quick windows” hosta (54.12): okno kończy się, gdy wszyscy uprawnieni spasowali."""
    return state.quick_reaction_windows and all_passed(window)


def bluffing(state: GameState) -> bool:
    """Czy działa bluff auto-pass (54.13): „Quick windows” z zakresem > 0.

    Fewer than two human seats (54.13, user decision 2026-12-12; T-0510): the bluff
    schedule is off — it only protects hands from another person, and bots do not read
    timing. With exactly one human it protected bots' hands from that person (the
    accepted leak is that the human learns no bot reacted); with no human at all
    (a bots-only arena/playtest game) there is nobody to hide anything from. Engine
    auto-passes then land at once; with quick windows OFF the fixed length still applies.
    """
    return (
        state.quick_reaction_windows
        and float(state.reaction_jitter_seconds) > 0.0
        and bot_seat.human_seat_count(state) >= 2
    )


def bluff_offset(state: GameState, key: str, player_id: str) -> float:
    """Kiedy (s od otwarcia) „ląduje” auto-pas silnika za gracza w oknie ``key`` (54.13).

    Losowe z TAJNEGO ziarna silnika (``rng_seed`` jest redagowane w projekcji), więc inni gracze
    nie mogą go przewidzieć; deterministyczne dla (ziarno, okno, gracz) - Undo/powtórka dają ten
    sam wynik i nie zużywa licznika kości. Zakres: ``BLUFF_MIN_FRACTION``..100% zakresu blefu.
    """
    jitter = max(0.0, float(state.reaction_jitter_seconds))
    if jitter == 0.0:
        return 0.0
    digest = hashlib.sha256(f"{state.rng_seed}|{key}|{player_id}".encode()).digest()
    fraction = int.from_bytes(digest[:4], "big") / 0xFFFFFFFF
    return jitter * (BLUFF_MIN_FRACTION + (1.0 - BLUFF_MIN_FRACTION) * fraction)


def schedule_auto_passes(
    state: GameState, window: TimedWindow, passers: Iterable[str], key: str
) -> None:
    """Rozkłada auto-pasy silnika w czasie okna (MUTUJE ``state`` i ``window``; 54.13).

    Bez blefu nic nie robi (auto-pas jest natychmiastowy jak dotąd). Moment nigdy nie przekracza
    długości okna - okno i tak kończy się po ``seconds``.
    """
    if not bluffing(state):
        return
    if state.rng_seed == 0:
        state.rng_seed = secrets.randbelow(2**31 - 1) + 1  # jak ``dice.next_rng``: leniwe ziarno
    cap = float(window.seconds)
    window.auto_pass_at = {
        **window.auto_pass_at,
        **{pid: round(min(cap, bluff_offset(state, key, pid)), 2) for pid in passers},
    }


def quick_settle(state: GameState, window: TimedWindow, key: str) -> bool:
    """„Quick windows”: czy okno ma się zamknąć TERAZ, bo wszyscy spasowali (MUTUJE ``window``).

    Bez blefu zwraca ``True``. Z blefem (54.13) okno NIE znika natychmiast: dostaje prywatny
    moment zamknięcia ``closes_after`` = najpóźniejszy zaplanowany auto-pas (od otwarcia) i
    kończy się po nim zwykłym ``release`` (:func:`expired`). Jawne ``seconds`` się nie zmienia.
    """
    del key  # klucz okna wybiera już momenty w :func:`schedule_auto_passes`
    if not closes_early(state, window):
        return False
    if not bluffing(state):
        return True
    latest = max((float(t) for t in window.auto_pass_at.values()), default=0.0)
    if latest <= 0.0:
        return True  # sami ręcznie spasowali - wybór graczy, nic nie zdradza
    window.closes_after = min(float(window.seconds), latest)
    return False


def note_pause_played(state: GameState, player_id: str) -> None:
    """Marks ``player_id`` as having played a card while the reaction pause is open (T-0333).

    Called by the central card-play entry points (`action_cards.play_action_card`,
    `promissory_play.play`, `faction_components._use_in_window`) on their successful result
    state. The mark lives only on the pause object, so a play in an earlier window never
    affects a later one, and nothing is published while the window is open (the pause
    projection redacts it like ``passed``). At the settled close, ``record_pause_passed``
    excludes marked players whether their pass was recorded before or after the play.
    Queued plays do NOT mark here (T-0353): queueing is indistinguishable from a pass, and
    only the actual resolution names the play.
    """
    pause = state.reaction_pause
    if pause is None or player_id not in pause.eligible:
        return
    if player_id not in pause.played:
        pause.played = [*pause.played, player_id]


def record_pause_passed(
    state: GameState,
    *,
    label: str,
    eligible: Iterable[str],
    played: Iterable[str] = (),
) -> None:
    """Records a settled reaction-pause close for the Activity feed (T-0333; MUTATES ``state``).

    Called exactly once per pause, at the moment its close sites drop the pause (manual pass
    quick-close, expiry/release, quick settle, or the window passing in
    ``reaction_pause.sync``). The entry rides ``ability_notes`` like the T-0268 lapsed notes:
    public from the close on, sequenced so ``core.activity`` reads it once, in the closing
    commit. It names every eligible player who did not play in ``pause.label``'s window -
    ``eligible`` minus ``played`` (marked by :func:`note_pause_played`): their play already
    has its own feed entry.

    Membership never depends on ``passed`` (T-0346): a timeout and a window passing count as
    a pass for every eligible non-player, exactly like a manual pass or an engine auto-pass.
    Reading membership off the private ``passed`` list would omit precisely the players who
    held a playable card and never answered - publishing that would leak hand contents. The
    private ``passed``/AFK bookkeeping is untouched.

    Published order is the pause's ``eligible`` (seating) order, NEVER ``passed`` order:
    ``passed`` lists engine auto-passers first (written at window open) and manual passes
    appended later, so its order encodes how each pass arose — publishing it would let an
    observer infer who held a playable reaction (T-0333 attempt 3).
    """
    played_set = set(played)
    passers = [pid for pid in eligible if pid not in played_set]
    if not passers:
        return
    state.ability_note_seq += 1
    entry: dict[str, Any] = {
        "seq": str(state.ability_note_seq),
        "player": passers[0],
        "component": "reactions:passed",
        "detail": label,
        "reactions_passed": True,
        "label": label,
        "passed": passers,
    }
    # Cap mirrors ``ability_notes._KEEP`` (30): duplicated here rather than importing the
    # private constant — the notes list shape is the shared seq-watermark mechanism anyway.
    state.ability_notes = [*state.ability_notes[-29:], entry]


def record_timeout(state: GameState, window: TimedWindow) -> None:
    """Okno zakończone upływem czasu: cisi uprawnieni dostają strajk AFK (MUTUJE ``state``).

    Cisi = uprawnieni, którzy nie spasowali (także auto-pasem) i nie prosili o czas.
    """
    silent = [
        pid for pid in window.eligible
        if pid not in window.passed and pid not in window.extended_by
    ]
    reaction_prefs.record_timeout(state, silent)


def configure_jitter(state: GameState, seconds: float) -> GameState:
    """Host ustawia „bluff jitter” przy „Quick windows” (nowy stan).

    Raises:
        ValueError: Wartość poza ``0``..``MAX_JITTER_SECONDS``.
    """
    if not 0.0 <= seconds <= MAX_JITTER_SECONDS:
        raise ValueError(f"Jitter must be between 0 and {MAX_JITTER_SECONDS} seconds.")
    new_state = state.clone()
    new_state.reaction_jitter_seconds = float(seconds)
    return new_state


def configure_quick(state: GameState, enabled: bool) -> GameState:
    """Host włącza/wyłącza „Quick windows” (nowy stan; trwające okna zamyka wołający)."""
    new_state = state.clone()
    new_state.quick_reaction_windows = bool(enabled)
    return new_state


def ask_for_time(window: TimedWindow, player_id: str) -> None:
    """„More time”: przedłuża okno o ``WAIT_EXTENSION_SECONDS`` (MUTUJE okno na klonie stanu).

    Raises:
        ValueError: Gracz nie jest uprawniony albo już prosił w tym oknie.
    """
    if player_id not in window.eligible:
        raise ValueError(f"{player_id} is not asked to react in this window.")
    if player_id in window.extended_by:
        raise ValueError("You already asked for more time in this window.")
    window.extended_by = [*window.extended_by, player_id]
    window.seconds = float(window.seconds) + WAIT_EXTENSION_SECONDS
    if window.closes_after is not None:
        window.closes_after = float(window.closes_after) + WAIT_EXTENSION_SECONDS


def set_auto_pass(state: GameState, player_id: str, enabled: bool) -> GameState:
    """Gracz włącza/wyłącza „Skip all reactions” (nowy stan).

    Włączenie w trakcie okna pasuje od razu w trwających oknach; wyłączenie nie cofa pasu.

    Raises:
        ValueError: Nieznany gracz.
    """
    if player_id not in state.players:
        raise ValueError(UNKNOWN_PLAYER_MESSAGE)
    new_state = state.clone()
    new_state.players[player_id].private.auto_pass_reactions = bool(enabled)
    pass_open_windows(new_state, player_id)
    return new_state


def pass_open_windows(
    state: GameState, player_id: str, registry: StaticDataRegistry | None = None
) -> None:
    """Po zmianie preferencji: pasuje za gracza w trwających oknach, które teraz pomija (MUTUJE).

    Odwołanie nie cofa pasu (54.11). Z ``registry`` uwzględnia też deklaracje połowiczne
    („No whens”, gdy gracz ma tylko karty „when” = pas). Zamknięcie okien w trybie
    „Quick windows” robi :func:`settle_quick` (potrzebuje rejestru do rozstrzygnięcia karty).
    """
    pause = state.reaction_pause
    if pause is not None and player_id in pause.eligible and player_id not in pause.passed:
        category = reaction_prefs.category_of_event(pause.event)
        skip = reaction_prefs.skipped_moments(state, player_id, category)
        if skips_automatically(state, player_id, category, pause.involved) or (
            registry is not None
            and bool(skip)
            and not has_playable_reaction(state, registry, player_id, skip)
        ):
            pause.passed = [*pause.passed, player_id]
    held = state.held_play
    if held is not None and player_id in held.eligible and player_id not in held.passed:
        if skips_automatically(state, player_id, reaction_prefs.SABOTAGE, held.involved):
            held.passed = [*held.passed, player_id]


def settle_quick(state: GameState, registry: StaticDataRegistry) -> GameState:
    """„Quick windows”: zamyka trwające okna, w których wszyscy spasowali (nowy stan albo ten sam).

    Pauza po prostu znika; czekająca karta (okno Sabotage) rozstrzyga się od razu.
    """
    from src.core import card_hold  # lokalnie: card_hold importuje ten moduł

    result = state
    if result.reaction_pause is not None and closes_early(result, result.reaction_pause):
        result = result.clone()
        pause = result.reaction_pause
        assert pause is not None
        if quick_settle(result, pause, pause.key):
            record_pause_passed(
                result, label=pause.label,
                eligible=pause.eligible, played=pause.played,
            )
            result.reaction_pause = None
    held = result.held_play
    if held is not None and closes_early(result, held):
        result = result.clone()
        held = result.held_play
        assert held is not None
        if quick_settle(result, held, card_hold.hold_key(held)):
            result = card_hold.resolve(result, registry)
    return result

