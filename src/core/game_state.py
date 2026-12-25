"""GameState — dynamiczny, walidowany i serializowalny stan gry.

Model opisuje bieżący stan fizycznej planszy odwzorowany cyfrowo: graczy wraz
z zasobami i punktami zwycięstwa, jednostki rozmieszczone w systemach, właścicieli
planet oraz bieżącą turę i fazę. Jest w pełni serializowalny do JSON, co pozwala
zapisywać go jako lekkie migawki (Snapshot Stack) w ``EventStore``.
"""

from __future__ import annotations

import copy
from enum import StrEnum
from typing import Any, Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_serializer,
    field_validator,
    model_validator,
)

from src.core.expedition_state import ExpeditionState, FractureState


class Phase(StrEnum):
    """Fazy rundy Twilight Imperium."""

    STRATEGY = "STRATEGY"
    ACTION = "ACTION"
    STATUS = "STATUS"
    AGENDA = "AGENDA"


class TacticalStep(StrEnum):
    """Kroki akcji taktycznej (okna czasowe fazy akcji — E3).

    Sekwencja wg LRR / AsyncTI4 (``service/tactical/``): aktywacja systemu →
    ruch → space cannon offense → walka kosmiczna → inwazja → produkcja. To
    maszyna stanów PROWADZĄCA gracza przez kroki; aplikacja NIE waliduje reguł
    (gracze grają fizycznie i wprowadzają wynik), więc kroki służą strukturze i
    podpowiedziom, nie egzekwowaniu.
    """

    ACTIVATION = "ACTIVATION"
    MOVEMENT = "MOVEMENT"
    SPACE_CANNON = "SPACE_CANNON"
    SPACE_COMBAT = "SPACE_COMBAT"
    INVASION = "INVASION"
    PRODUCTION = "PRODUCTION"


class ControlType(StrEnum):
    """Typ sterowania graczem (R1.6).

    Dokładnie dwie wartości: gracz-człowiek oraz gracz-bot (docelowo sterowany
    przez warstwę AI). Wartość spoza tego zbioru jest odrzucana przez Pydantic
    jako ``ValidationError`` (R1.7).
    """

    HUMAN = "HUMAN"
    BOT = "BOT"


class WindowType(StrEnum):
    """Typ okna czasowego (timing window) — RULES.md 29.2.

    Jednolite pojęcie dla wszystkich momentów, w których gracze reagują PO KOLEI:
    - ``STRATEGY_SECONDARY`` — secondary karty strategii (po primary aktywnego gracza);
    - ``COMBAT_ASSIGN_HITS`` — przypisanie strat w walce (obrońca wskazuje, co ginie);
    - ``SPACE_CANNON`` — space cannon offense (okno przed walką kosmiczną);
    - ``REACTION`` — uniwersalne okno „when/after" (karty akcji, technologie reagujące);
    - ``COMBAT_RETREAT`` — ogłoszenie odwrotu w walce kosmicznej (obrońca, potem atakujący);
    - ``CAPACITY`` — usunięcie nadwyżki myśliwców/sił naziemnych ponad pojemność (RULES.md 39.6).
    - ``FLEET_POOL`` — usunięcie statków ponad pulę floty w systemie (RULES.md 42).

    Model kolejki jest WSPÓLNY (``TimingWindow``); typ niesie tylko znaczenie okna
    i pozwala warstwom wyżej (``core`` fazy/walki, UI) rozpoznać, co rozstrzygać.
    """

    STRATEGY_SECONDARY = "STRATEGY_SECONDARY"
    COMBAT_ASSIGN_HITS = "COMBAT_ASSIGN_HITS"
    SPACE_CANNON = "SPACE_CANNON"
    REACTION = "REACTION"
    COMBAT_RETREAT = "COMBAT_RETREAT"
    CAPACITY = "CAPACITY"
    FLEET_POOL = "FLEET_POOL"


class StrategyResolution(BaseModel):
    """Trwające, WIELOETAPOWE rozstrzyganie PRIMARY karty strategii (RULES.md 30.5).

    Większość kart wymaga wyborów aktywnego gracza (kogo wskazać, który system, jaką
    technologię...). Zamiast jednego strzału, primary idzie krok po kroku: ``step`` to
    bieżący krok, ``draft`` zbiera dotychczasowe wybory (walidowane, ale jeszcze NIE
    zastosowane). Efekt stosuje się atomowo po ostatnim kroku. Tylko ``owner_id`` może
    odpowiadać (serwer sprawdza tożsamość — pod grę sieciową). Po primary otwiera się
    okno ``STRATEGY_SECONDARY`` (``pending_window``), a ten obiekt znika.
    """

    model_config = ConfigDict(extra="forbid")

    initiative: int
    owner_id: str
    step: str
    draft: dict[str, Any] = Field(default_factory=dict)
    # Primary wykonane z karty akcji Overrule: po nim NIE otwiera się okno secondary
    # (wykonujemy wyłącznie primary; RULES.md 53).
    no_secondary: bool = False
    # Tylko ci gracze mogą rozstrzygnąć secondary (Mathis Mathinus, RULES.md 62.7); None = wszyscy.
    secondary_players: list[str] | None = None


class TimingWindow(BaseModel):
    """Otwarte okno czasowe — kolejka graczy pytanych PO KOLEI (RULES.md 29.2).

    Mechanika kolejki jest NEUTRALNA względem reguł konkretnego okna: trzyma listę
    graczy do zapytania (``queue``), wskaźnik bieżącego respondenta (``cursor``),
    listę tych, którzy już odpowiedzieli (``responded``), oraz dowolne dane
    kontekstowe (``context`` — np. numer karty strategii, pozycja systemu walki).

    Kolejność ustala warstwa otwierająca okno (zwykle speaker order rotowany od
    gracza PO aktywnym, zgodnie z zegarem — ``core.timing.open_window``). Tu trzymamy
    już gotową listę ``queue``, żeby model był niezależny od sposobu jej wyliczenia.

    Bieżący respondent = ``queue[cursor]`` dopóki ``cursor < len(queue)``. Gdy
    ``cursor`` dojdzie do końca kolejki, okno jest ZAKOŃCZONE (``is_complete``) —
    warstwa wyżej je zamyka (``close_window``) i stosuje efekty.
    """

    model_config = ConfigDict(extra="forbid")

    window_type: WindowType
    # Gracze do zapytania, w ustalonej kolejności reagowania.
    queue: list[str] = Field(default_factory=list)
    # Indeks bieżącego respondenta w ``queue`` (0..len). len == koniec okna.
    cursor: int = 0
    # Gracze, którzy już odpowiedzieli (w kolejności odpowiedzi) — audyt/UI.
    responded: list[str] = Field(default_factory=list)
    # Dane kontekstowe okna (np. {"initiative": 1} dla secondary, {"position": "101"}
    # dla walki). Luźny słownik — konkretne klucze definiuje warstwa otwierająca.
    context: dict[str, str | int] = Field(default_factory=dict)
    # REACTION window: the full context of the event it was opened for - a component gained
    # while the window is open is offered in it (``triggers.offer_new_source``; F_nekro
    # technological-singularity 5).
    event_ctx: dict[str, Any] = Field(default_factory=dict)

    @property
    def is_complete(self) -> bool:
        """Czy wszyscy z kolejki już odpowiedzieli (okno gotowe do zamknięcia)."""
        return self.cursor >= len(self.queue)

    @property
    def current_responder(self) -> str | None:
        """Gracz, którego teraz kolej odpowiadać (None, gdy okno zakończone)."""
        if self.is_complete:
            return None
        return self.queue[self.cursor]

class ActiveEffect(BaseModel):
    """Efekt trwały z czasem trwania (RULES.md 54): wygasa na końcu swojego zakresu.

    ``scope`` to wartość ``game_events.Duration`` (turn / tactical_action / combat / combat_round /
    invasion / agenda / phase / round / game). Efekt zostaje, nawet gdy komponent, który go
    wywołał, zniknął z gry (R_abilities). ``key`` wskazuje źródło hooka
    (``HookSource(effect, key)``).
    Zmienia go WYŁĄCZNIE ``core/active_effects.py``.
    """

    model_config = ConfigDict(extra="forbid")

    id: str
    key: str
    scope: str
    owner: str | None = None  # None = dotyczy wszystkich graczy
    created_round: int = 1
    data: dict[str, Any] = Field(default_factory=dict)


class PendingOffer(BaseModel):
    """Opcjonalna reakcja („you may ...”) czekająca na decyzję gracza (RULES.md 54).

    Powstaje z hooka TRIGGER/REPLACE oznaczonego ``optional``, gdy źródło jest PUBLICZNE (frakcja,
    technologia, relikt w grze, lider...). Karty z ręki nie tworzą ofert (nie zdradzamy ręki).
    """

    model_config = ConfigDict(extra="forbid")

    id: str
    player_id: str  # decydent (odpowiada na ofertę)
    event: str
    moment: str
    hook_seq: int
    # Stable hook identity (T-0486); None only in saves from older code (fall back to hook_seq).
    hook_id: str | None = None
    label: str = ""
    ctx: dict[str, Any] = Field(default_factory=dict)
    # Właściciel źródła hooka, gdy to NIE decydent (np. Assault Cannon: ofiara decyduje, kogo
    # statek ginie); None = właściciel == ``player_id``.
    owner_id: str | None = None
    # Decyzja obowiązkowa (bez prawa odmowy), np. wybór celu efektu, który i tak następuje.
    mandatory: bool = False


class PendingDestructionUnit(BaseModel):
    """One type of units a paused destruction would remove (``core/destruction``).

    The four counts are the interchangeable unit groups of ``core/unit_states.States``: a unit
    that is BOTH galvanized and damaged lives in ``both`` alone. Storing them exactly (instead of
    a count plus separate galvanized/damaged totals) keeps the offer's unit options and the
    removal exact - ``galvanized=1, damaged=1`` of 2 units could be two single-state units or one
    plain plus one ``both``, and only the former could be reconstructed from the totals.
    """

    model_config = ConfigDict(extra="forbid")

    base_type: str
    plain: int = 0
    damaged: int = 0  # damaged, not galvanized (SUSTAIN DAMAGE, RULES.md 39)
    galvanized: int = 0  # galvanized, not damaged (RULES.md 62.27)
    both: int = 0  # galvanized and damaged

    @property
    def count(self) -> int:
        """Units of this type the plan removes."""
        return self.plain + self.damaged + self.galvanized + self.both


class PendingDestruction(BaseModel):
    """A planned destruction paused for the owner's answer (X-89 / Metali Void Shielding PAX).

    X-89 ground forces: "When 1 or more of your ground forces on a planet would be destroyed, you
    may exhaust this card; half of those ground forces, rounded up, are not destroyed." Metali
    Void Shielding ships: "When 1 of your non-fighter ships would be destroyed due to any hit or
    effect, you may purge this card to cancel that ship's destruction." The units stay on the
    board while the offer waits - that is what "would be destroyed" means. ``planet`` stores the
    zone (a planet or ``"space"``); ``survivors`` = the owner's picks through the offer's form
    (``"infantry#0"`` / ``"destroyer#0"``); ``resume["tag"]`` names how the operation goes on
    after the removals (``core/destruction.register_continuation``).
    """

    model_config = ConfigDict(extra="forbid")

    player: str
    position: str
    planet: str  # the ground zone the losses stand in
    losses: list[PendingDestructionUnit] = Field(default_factory=list)
    survivors: list[str] = Field(default_factory=list)
    resume: dict[str, Any] = Field(default_factory=dict)
    # The point's own offer: the pause is over once that offer is answered (or gone).
    offer_id: str | None = None


class AskRecord(BaseModel):
    """A request one seat made of another in this round (RULES.md 65.9, ``core.asks``).

    PUBLIC and round-scoped: it exists so the BOT GENERATOR can ask the same thing at most once
    per round (a table with a partner, a boost from an owner, a free window use that asks another
    player to decide). ``kind`` names the request family (``table_open`` / ``boost_request`` /
    ``faction_component_play``), ``target`` is the seat that was asked, and ``subject`` is what
    was asked for (the partner / boost id / component key). People's requests are recorded the
    same way, but no rule ever reads the record: it limits only what the generator offers.
    """

    model_config = ConfigDict(extra="forbid")

    actor: str  # the seat that asked
    kind: str
    round: int
    target: str = ""
    subject: str = ""


class StatusStep(StrEnum):
    """Krok fazy statusu, na którym aktualnie stoi gra (R_status_phase).

    Fazę statusu dzielimy na cztery etapy; reszta kroków LRR jest automatyczna:
    - ``SCORE_OBJECTIVES`` — krok 1: gracze po kolei (initiative order) punktują cele;
    - ``REVEAL_OBJECTIVE`` — step 2: the next public objective lies face down until the speaker
      reveals it (T-0944); also held while a card deals the action cards of step 3;
    - ``REDISTRIBUTE`` — kroki 3–4 wykonane automatycznie, krok 5: gracze rozdzielają
      żetony dowodzenia (równolegle);
    - ``COMPLETE`` — kroki 6–7 wykonane automatycznie; czeka na krok 8 (mówca „Next phase").
    """

    SCORE_OBJECTIVES = "SCORE_OBJECTIVES"
    REVEAL_OBJECTIVE = "REVEAL_OBJECTIVE"
    REDISTRIBUTE = "REDISTRIBUTE"
    COMPLETE = "COMPLETE"


class StatusPhaseState(BaseModel):
    """Stan trwającej fazy statusu (``None`` poza nią) — RULES.md 41.

    ``scored_public`` / ``scored_secret`` = gracze, którzy W TEJ fazie statusu zdobyli już
    publiczny / tajny cel (limit: po jednym na fazę — R_objective_cards). ``done`` = gracze,
    którzy zakończyli swoją część bieżącego kroku (krok 1: „skończyłem punktować", krok 5:
    „zatwierdziłem rozdział żetonów"). ``unassigned_cc`` = żetony zdobyte w kroku 5, a jeszcze
    nieprzydzielone do puli (strategy/tactic/fleet). ``fleet_excess`` = nadwyżka statków ponad
    fleet pool po redystrybucji (pozycja → liczba), do ręcznego usunięcia. ``log`` = dziennik
    automatycznych kroków 2–8 (zasila panel).
    """

    model_config = ConfigDict(extra="forbid")

    step: StatusStep = StatusStep.SCORE_OBJECTIVES
    scored_public: list[str] = Field(default_factory=list)
    scored_secret: list[str] = Field(default_factory=list)
    done: list[str] = Field(default_factory=list)
    unassigned_cc: dict[str, int] = Field(default_factory=dict)
    fleet_excess: dict[str, dict[str, int]] = Field(default_factory=dict)
    log: list[dict[str, Any]] = Field(default_factory=list)
    # Step 3 draws waiting for the reshuffle (R_status_phase notes): the deck ran out, and the
    # players dealt its last cards discard down to the hand limit BEFORE the discard pile is
    # shuffled; these players (in draw order) draw after that (``status_phase.resume_draws``).
    deferred_draws: list[str] = Field(default_factory=list)


class AgendaStep(StrEnum):
    """Krok fazy agendy, na którym stoi gra (R_agenda_phase, RULES.md 51).

    - ``REVEAL`` — mówca ma ujawnić kolejną agendę (krok 1/2: „Reveal Agenda");
    - ``VOTE`` — gracze głosują po kolei od lewej mówcy (mówca ostatni);
    - ``TIEBREAK`` — remis albo brak głosów: mówca (nie głosem) wybiera wynik;
    - ``COUNTED`` — głosy policzone, wynik (``pending_outcome``) jeszcze NIE rozstrzygnięty:
      pauza na reakcje (Bribery, Distinguished Councilor, Confounding/Confusing Legal Text,
      Deadly Plot - RULES.md 53.5.a); mówca potwierdza (``confirm_outcome``). Pauza powstaje
      zawsze, więc nie zdradza zawartości rąk (user decision 2026-11-30);
    - ``RESOLVED`` — wynik ustalony i widoczny, czeka na „dalej" mówcy;
    - ``COMPLETE`` — obie agendy rozstrzygnięte, planety odświeżone (krok 3);
      czeka na „Next phase" mówcy.
    """

    REVEAL = "REVEAL"
    VOTE = "VOTE"
    TIEBREAK = "TIEBREAK"
    COUNTED = "COUNTED"
    RESOLVED = "RESOLVED"
    COMPLETE = "COMPLETE"


class AgendaVote(BaseModel):
    """Oddane głosy jednego gracza: jeden wynik, wyczerpane planety i suma głosów."""

    model_config = ConfigDict(extra="forbid")

    outcome: str
    votes: int
    planets: list[str] = Field(default_factory=list)
    # Technologie użyte do tego głosu (Predictive Intelligence: +3 głosy). Wyczerpanie karty
    # zapada dopiero po rozstrzygnięciu agendy (gdy wynik głosu przegrał).
    techs: list[str] = Field(default_factory=list)


class PendingRider(BaseModel):
    """A rider waiting to resolve after an agenda outcome (R_agenda_phase notes/8-9).

    Riders of the resolved agenda resolve after its effect, in speaker order; when one player
    predicted SEVERAL riders successfully, THAT player picks which one goes first, one at a
    time (notes/9). A missed prediction is queued too: it resolves with no reward and leaves
    its public "missed" note in the history.
    """

    model_config = ConfigDict(extra="forbid")

    effect_id: str  # the prediction's ``ActiveEffect`` (owner + reward data)
    player: str
    card: str
    predicted: str  # the outcome this player predicted


class AgendaPhaseState(BaseModel):
    """Stan trwającej fazy agendy (``None`` poza nią) — RULES.md 51.

    ``agenda_number`` = 1 albo 2 (faza rozstrzyga dwie agendy). ``kind`` = rodzaj wyniku
    wyliczony z pola ``target`` karty (``for_against``, ``player``, ``planet``…), a
    ``outcomes`` = dopuszczalne wyniki zamrożone w chwili ujawnienia (głosowanie nie zmienia
    się w trakcie). ``votes`` = oddane głosy (klucz = player_id), ``abstained`` = gracze,
    którzy zrezygnowali, ``blocked`` = gracze, którzy NIE mogą głosować przez efekt gry.
    ``history`` = rozstrzygnięte agendy tej fazy (panel i podsumowanie).
    """

    model_config = ConfigDict(extra="forbid")

    step: AgendaStep = AgendaStep.REVEAL
    agenda_number: int = 1
    agenda_id: str | None = None
    kind: str = ""
    outcomes: list[str] = Field(default_factory=list)
    # Nie da się rozstrzygnąć (brak kandydatów, np. „Elect Law" bez praw w grze) — mówca odrzuca.
    unresolvable: bool = False
    vote_order: list[str] = Field(default_factory=list)
    votes: dict[str, AgendaVote] = Field(default_factory=dict)
    abstained: list[str] = Field(default_factory=list)
    blocked: list[str] = Field(default_factory=list)
    # PAX (Absol 8.14b): players who passed while unable to vote on this agenda. Recorded
    # separately from ``blocked`` (which also holds pre-blocked players who never acted) and
    # from ``PlayerState.passed`` (which under an Executive Order carries the action-phase
    # pass and must not change) so the "after the agenda is revealed" window can tell an
    # unable pass from a block. Defaults empty so old saves still load.
    unable_passed: list[str] = Field(default_factory=list)
    tied: list[str] = Field(default_factory=list)
    resolved_outcome: str | None = None
    decided_by_speaker: bool = False
    # Gracz, który OSTATNI oddał głosy (okno „po tym, jak oddasz głosy"); czyści go następna
    # decyzja (wstrzymanie się innego gracza) albo rozstrzygnięcie. Karty: Distinguished Councilor.
    last_vote_by: str | None = None
    # Wynik czekający na rozstrzygnięcie w kroku ``COUNTED`` (po podmianie wybranego gracza
    # przez Confounding/Confusing Legal Text zawiera już nowego wybranego).
    pending_outcome: str | None = None
    pending_by_speaker: bool = False
    history: list[dict[str, Any]] = Field(default_factory=list)
    # Gracze, którzy NIE mogą głosować do końca TEJ FAZY (Public Execution) - dopisywani do
    # ``blocked`` każdej kolejnej agendy fazy.
    phase_blocked: list[str] = Field(default_factory=list)
    # Covert Legislation: ukryta agenda dobrana przez mówcę; gracze głosują nad jej wynikami,
    # rozstrzyga się JEJ efekt (jawna dopiero przy rozstrzygnięciu; widzi ją tylko mówca).
    covert_card: str | None = None
    # Karta, której efekt właśnie się rozstrzyga (krok RESOLVED) - źródło hooków agendy dla
    # KAŻDEGO gracza, dopóki decyzje graczy z jej efektu nie zostaną podjęte.
    resolving: str | None = None
    # R_agenda_phase notes/8-9: successful riders still to resolve (speaker order). A player with
    # 2+ of them picks the order one at a time (``agenda_riders.options`` / ``choose_rider``).
    pending_riders: list[PendingRider] = Field(default_factory=list)
    # PAX "the player who cast the most votes" (R67 67.7, ``core.agenda_tally``): the speaker's
    # order of tied voters per (outcome, excluded players) question. Only ties are stored; vote
    # counts always decide first, and the voting order breaks ties the speaker has not ordered.
    top_voter_order: dict[str, list[str]] = Field(default_factory=dict)
    # PAX Committee Formation (T-0125): the card owner "is considered to have cast the most
    # votes for the resolved outcome" after choosing without a vote -> ``{outcome: player}``.
    deemed_top_voter: dict[str, str] = Field(default_factory=dict)
    # Miscount Disclosed: prawo, nad którym głosuje się ponownie po „dalej” mówcy.
    revote_law: str | None = None
    # Agenda, przy której ktoś już zagrał kartę w oknie „after an agenda is revealed” (ridery,
    # Sanction...): okno „when revealed” (Veto, Diplomatic Pressure) jest wtedy zamknięte -
    # wszystkie „when” przed „after” (R_abilities, ruling Veto). Veto zmienia agendę = nowe okno.
    after_reveal_played: str | None = None
    # Executive Order (RULES.md 62.25): an agenda voted on OUTSIDE the agenda phase - the player
    # who acts as speaker for it (``agenda_phase.agenda_speaker``); ``None`` = the agenda phase.
    executive: str | None = None
    # The component whose action opened it: its "after a component action" window (Suffi An)
    # opens only when the agenda is fully resolved.
    executive_source: str = ""
    # Tarrock — Council Black Site (R60 60.7, PAX): {player_id: predicted outcome} for the
    # agenda currently being voted on, recorded aloud right after it was revealed. Checked
    # against the resolved outcome in ``agenda_phase._resolve`` (a match draws 1 secret
    # objective) and cleared there, when the agenda is discarded/voided, and when the round
    # of voting is cleared for the next agenda. Default empty so old saves still load.
    tarrock_predictions: dict[str, str] = Field(default_factory=dict)


class ObjectivesState(BaseModel):
    """Cele publiczne gry: talie, odkryte i zdobyte (RULES.md 41.1).

    ``stage1_deck`` / ``stage2_deck`` = ZAKRYTE cele (od góry talii, ``[0]`` = następny do
    odkrycia). Setup losuje po 5 z każdego etapu, a mówca odkrywa dwa cele I etapu
    (R_objective_cards). ``revealed`` = odkryte w kolejności odsłaniania (I i II etap).
    ``scored`` = ``{id_celu: [player_id, ...]}`` — kto zdobył dany cel publiczny (też
    „inne punkty": custodians itd.); powtórzony gracz = punkt zdobyty wielokrotnie.
    ``custom_points`` = ``{klucz: VP}`` dla punktów spoza kart (custodians, imperial...).
    ``point_sources`` = rejestr VP spoza kart celów: ``{źródło: {player_id: VP netto}}``
    (``objectives.award_points(source=...)``; np. ``relics:shard``, ``planets:styx``).
    ``objectives.record_point_source`` pisze sam wiersz (punkt, który zostaje, gdy znika zapis
    karty - Checks and Balances „Against" -> ``agendas:checks`` - bez zmiany VP).
    Klucz źródła zostaje po utracie punktu - panel „Other points" dalej go pokazuje.
    """

    model_config = ConfigDict(extra="forbid")

    stage1_deck: list[str] = Field(default_factory=list)
    stage2_deck: list[str] = Field(default_factory=list)
    revealed: list[str] = Field(default_factory=list)
    scored: dict[str, list[str]] = Field(default_factory=dict)
    custom_points: dict[str, int] = Field(default_factory=dict)
    point_sources: dict[str, dict[str, int]] = Field(default_factory=dict)
    # Plots Within Plots (RULES.md 62.30): ``{secret objective: [players]}`` - the Firmament's
    # control token on another player's scored secret (scored without a victory point; it cannot
    # be scored again - C_agendas classified-document-leaks 8).
    plot_scored: dict[str, list[str]] = Field(default_factory=dict)


class DecksState(BaseModel):
    """Talie wspólne: karty akcji i tajne cele (kolejność = od góry, ``[0]`` dobierana)."""

    model_config = ConfigDict(extra="forbid")

    action_card_deck: list[str] = Field(default_factory=list)
    action_card_discard: list[str] = Field(default_factory=list)
    secret_objective_deck: list[str] = Field(default_factory=list)
    # Talia agend (kolejność = od góry) i stos odrzuconych. Powstaje LENIWIE przy pierwszym
    # użyciu (Politics: podgląd; faza agendy) - ``agenda_deck_seeded`` odróżnia „jeszcze nie
    # zasiana" od „zużyta". Mechanika: ``core/card_draw.py``.
    agenda_deck: list[str] = Field(default_factory=list)
    agenda_discard: list[str] = Field(default_factory=list)
    agenda_deck_seeded: bool = False
    # Zestaw treści gry (``core/variants.py``, ``docs/WARIANTY.md``): oficjalny albo PAX 1.1.
    # Ustawiany raz w ``/game/new``; decyduje o rejestrze danych i składzie talii.
    content_set: Literal["official", "pax-1.1"] = "official"
    # Liczba kopii Shard of the Throne w talii reliktów PAX (zakres z ``pax.json``, wybór w
    # lobby). ``None`` w grze oficjalnej: brak wartości „tylko PAX" w stanie (R67 67.1).
    pax_shard_copies: int | None = None
    # Usunięte moduły wariantów (zapisy przed PAX). Nowe gry zostawiają puste/standard; wczytanie
    # zapisu z niepustą wartością kończy się czytelnym błędem (walidator niżej).
    variants: list[str] = Field(default_factory=list)
    agenda_variant: str = "standard"

    @field_validator("content_set", mode="before")
    @classmethod
    def _reject_pax_1_0(cls, value: object) -> object:
        """Refuse a PAX 1.0 save with a readable message (not a raw literal error)."""
        if value == "pax-1.0":
            raise ValueError(
                "This save uses PAX 1.0, which this build no longer supports (PAX 1.1). "
                "Start a new game."
            )
        return value

    @model_validator(mode="after")
    def _validate_content_set(self) -> DecksState:
        """Refuse removed variant saves and validate the PAX copy count against ``pax.json``."""
        if self.variants or self.agenda_variant != "standard":
            raise ValueError(
                "This save was created with a removed game variant "
                f"(variants={self.variants!r}, agenda_variant={self.agenda_variant!r}). "
                "Only the official game and PAX 1.1 are supported; start a new game."
            )
        # Local import: ``variants`` -> ``components`` -> ``game_state`` would be a cycle.
        from src.core import variants

        if self.content_set == variants.PAX:
            variants.validate_content_set(self.content_set)
            variants.validate_shard_copies(self.pax_shard_copies)
        elif self.pax_shard_copies is not None:
            raise ValueError(
                "An official game must not carry PAX Shard of the Throne copies "
                f"(got {self.pax_shard_copies})."
            )
        return self
    # Prawa (laws) w grze: {id agendy: rozstrzygnięty wynik ("for" / id gracza / id planety…)}.
    # Prawo zostaje w grze po wyniku „For" albo „Elect" (R_agenda_card); dyrektywy i „Against"
    # trafiają na ``agenda_discard``. Efekty praw NIE są kodowane - to tylko ewidencja
    # (RULES.md 51).
    agenda_laws: dict[str, str] = Field(default_factory=dict)
    # PAX Absol law control tokens (T-0125): {law id: {player id: count}}. The physical token
    # supply is not counted anywhere in the engine (the Firmament plot tokens are seats too),
    # so this record is the whole state; ``core.law_tokens`` is the ONE place it changes and
    # ``agenda_phase.remove_law`` returns the tokens when the law leaves play.
    agenda_law_tokens: dict[str, dict[str, int]] = Field(default_factory=dict)
    # Talie eksploracji (RULES.md 46): klucz = "cultural"/"hazardous"/"industrial"/"frontier".
    # Talia powstaje LENIWIE przy pierwszym dobraniu (brak klucza = jeszcze niezasiana);
    # pusta talia tasuje się z własnego stosu odrzuconych. Karty, które się purge'ują
    # (żetony wormhole), nie trafiają na stos odrzuconych.
    exploration_deck: dict[str, list[str]] = Field(default_factory=dict)
    exploration_discard: dict[str, list[str]] = Field(default_factory=dict)
    # Stos kart PURGE'OWANYCH (usuniętych z gry): karty eksploracji i inne — wspólny dla
    # wszystkich talii. Purge to nie odrzucenie: te karty nie wracają przy tasowaniu.
    purged: list[str] = Field(default_factory=list)
    # Karty leżące we WSPÓLNEJ strefie gry (Ion Storm: żeton w systemie, karta obok planszy).
    common_play_area: list[str] = Field(default_factory=list)
    # Talia reliktów (Thunder's Edge: planety The Fracture, RULES.md 50) — od góry; tworzona
    # LENIWIE (``core/relics.py``), ``relic_deck_seeded`` odróżnia „niezasiana" od „zużyta".
    relic_deck: list[str] = Field(default_factory=list)
    relic_discard: list[str] = Field(default_factory=list)
    relic_deck_seeded: bool = False
    # Copy numbers of the repeated relic ids still lying in ``relic_deck``, in DRAW order
    # (PAX Shard of the Throne, T-0245). The deck keeps ONE id repeated (T-0121), so the number
    # is the only thing telling the physical cards apart; the next draw takes the head. A key
    # marks a repeated id (an empty list = every copy already drawn). Maintained only by
    # ``core/relics.py``; hidden by the strict projection with the rest of the deck.
    relic_copy_queue: dict[str, list[int]] = Field(default_factory=dict)


class PassDeclaration(BaseModel):
    """Zadeklarowany z góry pas w kategorii okien reakcji (RULES.md 54.12; ``core/reaction_prefs``).

    ``until`` = jak długo obowiązuje (``turn``/``round``/``agenda``/``always``), ``stamp``
    = znacznik chwili deklaracji dla tego czasu (deklaracja wygasa, gdy znacznik się zmieni).
    """

    model_config = ConfigDict(extra="forbid")

    until: str = "always"
    stamp: str = ""
    # "Unless something changes" pre-pass (RULES.md 54.13): the declaration lapses as soon as
    # ANOTHER player makes a notable move (``GameState.situation_log`` entry newer than ``since``).
    unless_changes: bool = False
    since: int = 0
    # Who declared it (an opponent's change cancels it, the owner's own moves do not).
    owner: str = ""


class PrePassNotice(BaseModel):
    """A pre-pass cancelled because something changed (RULES.md 54.13) - shown once in the UI."""

    model_config = ConfigDict(extra="forbid")

    category: str
    # Who made the move ("" = unknown / older than the log) and what they did ("played an
    # action card"); the UI renders the player with ``PlayerTag``.
    actor: str = ""
    reason: str


class BoostSetting(BaseModel):
    """How the owner of a cooperative effect lets other players use it (RULES.md 54.15).

    ``ask`` - only when a player requests it, the owner decides each time; ``standing`` - a
    request paying at least ``price`` (trade goods + commodities) is accepted automatically, free
    for ``free_for``; ``self`` - never offered to others.
    """

    model_config = ConfigDict(extra="forbid")

    mode: str = "ask"
    price: int = 0
    free_for: list[str] = Field(default_factory=list)


class ReactionPrefs(BaseModel):
    """Prywatne preferencje okien reakcji gracza (RULES.md 54.12) - nic z nich nie jest jawne."""

    model_config = ConfigDict(extra="forbid")

    # Kategoria okna (``all``, ``strategy``, ``agenda``, ``combat``, ``sabotage``) -> deklaracja.
    passes: dict[str, PassDeclaration] = Field(default_factory=dict)
    # „Ask me only when it concerns me”: pas w oknach, które gracza nie dotyczą (z info jawnej).
    only_involved: bool = False
    # Nazwy kart reakcji z ręki (akcji/notek), o które silnik ma nie pytać (wszystkie kopie).
    muted_cards: list[str] = Field(default_factory=list)
    # Klucze ``covers`` komponentów, których oferty „you may” mają nie powstawać (z góry „nie”).
    muted_offers: list[str] = Field(default_factory=list)
    # Wyciszone komponenty frakcji/agenci z oknem użycia: ``effect_key`` -> zasięg (``combat`` /
    # ``turn`` / ``round`` / ``always``). Wyciszony komponent nie liczy się jako „ma reakcję”.
    muted_components: dict[str, PassDeclaration] = Field(default_factory=dict)
    @model_validator(mode="before")
    @classmethod
    def _drop_retired(cls, data: Any) -> Any:
        """Old saves: the AFK bookkeeping (54.12 e removed 2026-12-23) no longer exists."""
        return _without(data, "afk_strikes", "responded")
    # "Unless something changes" pre-passes the engine cancelled (RULES.md 54.13), newest last.
    notices: list[PrePassNotice] = Field(default_factory=list)
    # Auto-assign combat hits (RULES.md 54.14): ``off`` / ``sustain`` / ``cheap``.
    auto_hits: str = "off"
    # Cooperative ("pull") effects the player owns (RULES.md 54.15): effect key
    # (``leaders:saaragent``) -> how other players may get it. Missing = ``ask``.
    boosts: dict[str, BoostSetting] = Field(default_factory=dict)
    # "Watch / Hold" (54.15 d): until this lapses (``combat`` / ``turn``) the player is offered
    # their cooperative effects unprompted on other players' events, as before.
    watch: PassDeclaration | None = None


class PlotCard(BaseModel):
    """A Firmament plot card in the play area (RULES.md 62.30) - public part only.

    ``identifier`` = the number on its back (placement order, 1..5); ``tokens`` = players whose
    control tokens lie on it (the puppeted players of the Obsidian's Marionettes); ``plot`` = the
    card id once it is revealed (The Blade's Orchestra). While it lies facedown its identity is
    only in the owner's ``PlayerPrivateState.plot_identities``.
    """

    model_config = ConfigDict(extra="forbid")

    identifier: int
    tokens: list[str] = Field(default_factory=list)
    plot: str | None = None


class ClaimableObjective(BaseModel):
    """An action/agenda-phase objective whose condition the player has just met (RULES.md 41.5).

    Private to its holder: the engine never scores it and never asks publicly - the owner scores
    it from their own UI (``objective_events.claim``) or lets it lapse. ``combat`` = key of the
    combat it arose in (``objective_events.combat_key``): it can be scored only while that
    combat's window is open. Otherwise it lasts for the rest of ``phase`` in ``round``.
    """

    model_config = ConfigDict(extra="forbid")

    objective: str
    phase: str
    round: int
    combat: str = ""


class PlayerPrivateState(BaseModel):
    """Prywatne (tajne) komponenty gracza — widoczne tylko właścicielowi (R2.3).

    Wydzielone w osobny podmodel, aby klasyfikacja Public/Private pozostała
    jednopoziomowa i oczywista (całe pole ``private`` jest tajne), a redakcja
    w projekcji widoczności sprowadzała się do podmiany jednego pola. Listy
    trzymają identyfikatory kart (Hand_Card) i domyślnie są puste (R1.10).

    Limity rozmiarów rąk (max kart akcji / tajnych obiektywów / promissory notes)
    to ⚠️ ZAŁOŻENIE wg R1 — NIE są tu hardkodowane; górny limit (gdy potwierdzony
    ze źródła) dojdzie jako wartość czytana ze ``StaticDataRegistry`` w warstwie setup.
    """

    model_config = ConfigDict(extra="forbid")

    action_cards: list[str] = Field(default_factory=list)  # R1.1
    secret_objectives: list[str] = Field(default_factory=list)  # R1.2
    promissory_notes: list[str] = Field(default_factory=list)  # R1.3
    # Dwa tajne cele dobrane w setupie, z których gracz zatrzymuje JEDEN (drugi wraca do
    # talii). Pusta lista poza etapem wyboru (RULES.md 45).
    secret_candidates: list[str] = Field(default_factory=list)
    # Tajne cele INNYCH graczy pokazane tej osobie przez efekt karty (Extreme Duress):
    # {właściciel: [cele]}. Migawka z chwili pokazania; pole prywatne, więc projekcja ukrywa je.
    revealed_secrets: dict[str, list[str]] = Field(default_factory=dict)
    # Wiedza o talii agend (Insider Information, Politics; RULES.md 53.5.a1) - TAJNA, tylko dla
    # właściciela: znane karty od góry (kolejność) i od spodu (ostatnia = sam spód). Trwa, aż talia
    # zmieni się tak, że wiedza przestaje być pewna; zmienia ją WYŁĄCZNIE ``core/card_draw``.
    agenda_peek: list[str] = Field(default_factory=list)
    agenda_peek_bottom: list[str] = Field(default_factory=list)
    # „Skip all reactions” (RULES.md 54.11): silnik pasuje za gracza w każdym oknie reakcji, także
    # gdy ma kartę do zagrania. Ustawienie TAJNE (okno trwa tyle samo, z zewnątrz nic nie widać).
    auto_pass_reactions: bool = False
    # Deklaracje pasu, „tylko gdy dotyczy mnie”, wyciszenia (RULES.md 54.12) - TAJNE.
    reaction_prefs: ReactionPrefs = Field(default_factory=ReactionPrefs)
    # Action/agenda-phase objectives the player may score right now (RULES.md 41.5) - SECRET:
    # nobody else learns that the holder met a condition until they score it. Not counted in
    # ``hidden_card_counts`` (``visibility``): even their number would reveal a held secret.
    claimable_objectives: list[ClaimableObjective] = Field(default_factory=list)
    # The Firmament's plot cards (RULES.md 62.30): still in the hand, and the identity of each
    # facedown plot in the play area (``{identifier: plot id}``) - hidden information
    # (F_firmament plots-within-plots/4). Changed only by ``core/plots.py``.
    plot_hand: list[str] = Field(default_factory=list)
    plot_identities: dict[str, str] = Field(default_factory=dict)


class SetupStage(StrEnum):
    """Setup stage (RULES.md 45, §45.4).

    - ``HOME`` - each player places starting ground forces/structures, picks starting tech
      when the faction offers a choice, keeps one secret objective and becomes ready;
    - ``SECRETS`` / ``CUSTODIANS`` / ``OBJECTIVES`` - legacy saves only (kept so a game saved
      before the HOME stage still loads and can finish its old sequence).
    """

    HOME = "HOME"
    SECRETS = "SECRETS"
    CUSTODIANS = "CUSTODIANS"
    OBJECTIVES = "OBJECTIVES"


class SetupState(BaseModel):
    """Ongoing game setup (``None`` in ``GameState.setup`` = setup finished).

    ``secrets_chosen`` = players who kept their secret objective. ``home_placed`` = players
    whose home placement and starting technologies were applied. ``tech_pending`` = player ->
    number of starting technologies still to choose. ``home_ready`` = players marked Ready
    (home set AND secret chosen). ``custodians_placed`` = the Custodians token is on Mecatol
    Rex (visible on the map; legacy saves also set it when the speaker placed it).
    """

    model_config = ConfigDict(extra="forbid")

    stage: SetupStage = SetupStage.HOME
    secrets_chosen: list[str] = Field(default_factory=list)
    home_placed: set[str] = Field(default_factory=set)
    home_ready: set[str] = Field(default_factory=set)
    tech_pending: dict[str, int] = Field(default_factory=dict)
    custodians_placed: bool = False

    @field_serializer("home_placed", "home_ready", when_used="json")
    def _sorted_set_fields(self, value: set[str]) -> list[str]:
        # Sets iterate in hash order, which can differ after a JSON round-trip
        # (rebuilt set); dumping sorted makes the JSON byte-stable. The
        # in-memory type stays ``set`` (python-mode dumps are unaffected).
        return sorted(value)


class PlayerState(BaseModel):
    """Stan pojedynczego gracza."""

    model_config = ConfigDict(extra="forbid")

    player_id: str
    # Nazwa wyświetlana gracza — odrębna od ``player_id`` (R1.4). Docelowy zakres
    # 1..50 znaków wymuszany w warstwie setup; default ``""`` zapewnia wsteczną
    # kompatybilność migawek bez tego pola (R3.3). Pole JAWNE (Public_Info).
    display_name: str = ""
    # Typ sterowania graczem — domyślnie HUMAN (R1.11). Pole JAWNE (Public_Info).
    control_type: ControlType = ControlType.HUMAN
    # Poziom trudności bota — ustawiany wyłącznie dla ``BOT``; dla ``HUMAN`` None
    # (R10.4). Dozwolony zbiór wartości to ⚠️ ZAŁOŻENIE (R1.8) — nie enum, bo zbiór
    # jest danymi konfigurowalnymi, nie strukturą kodu. Pole JAWNE (Public_Info).
    difficulty: str | None = None
    # Osobowość (styl gry) bota — tylko dla ``BOT``, dla ``HUMAN`` None. Pole JAWNE.
    personality: str | None = None
    # Seat autonomy (RULES.md 65.9): the engine asks this BOT seat instead of deciding for it
    # (starting secret objective, reactions, trades, boosts, epilogue vote). ``False`` = today's
    # passive bot. Only ``BOT`` seats may have it; ``HUMAN`` seats never. Pole JAWNE.
    bot_autonomy: bool = False
    # Covered seat (disconnect hand-over, RULES.md 65.10): the SAME seat is a person's, played by
    # an autonomous bot while they are away. ``None`` = not covered (every ordinary seat, bot or
    # human); while covered it holds the control type the seat had before the cover, so the seat
    # knows it is a person's seat again on reconnect — across a backend restart too, because the
    # field is part of the saved state. Default ``None`` keeps old saves loading. Pole JAWNE.
    covered_from: ControlType | None = None
    faction: str | None = None
    color: str | None = None
    # Pozycja ``RPP`` slotu domowego gracza (gdzie stoi jego kafelek domowy).
    # Ustawiana przy setupie frakcji; kotwiczy heks stat-area niezależnie od tego,
    # które planety gracz aktualnie kontroluje (po podbojach — patrz RULES.md 4).
    home_position: str | None = None
    # The seat the player sits at on the board, set only once a system swap has moved the home
    # tile (Creuss hero): the stat area stays there; ``None`` = same as ``home_position``.
    seat_position: str | None = None
    # Jednostki piechoty „leżące na karcie" Infantry II (odrodzone rzutem 6+); na początku
    # następnej tury wracają na planetę w systemie domowym (RULES.md 55.8). ONE pool for the
    # infantry upgrade card in effect (Spec Ops II, Letani Warrior II, Crimson Legionnaire II;
    # a Nekro copy - F_nekro valefar-assimilator 6.2, 11.5; ``technology.settle_card_infantry``).
    infantry_ii_on_card: int = 0
    # Ships on Homesick Phantom's card (RULES.md 62.28): {base_type: count}, public; they are not
    # in the player's reinforcements.
    hero_ships: dict[str, int] = Field(default_factory=dict)
    # Action cards lying on Data Skimmer (RULES.md 62.29): public, NOT in the discard pile
    # (F_ral_nel data-skimmer/3), not in the hand. Only ``card_draw`` puts cards here.
    skimmed_action_cards: list[str] = Field(default_factory=list)
    # Plot cards in the Firmament / Obsidian play area (RULES.md 62.30): public seats and control
    # tokens; the identity of a facedown plot stays private. Changed only by ``core/plots.py``.
    plots: list[PlotCard] = Field(default_factory=list)

    victory_points: int = 0
    trade_goods: int = 0
    # Commodities AKTUALNIE posiadane. Gracz ZACZYNA GRĘ Z ZEREM
    # (tirules R_commodities: „A player starts the game with zero commodities").
    # Uzupełniane dopiero przez efekty (np. Trade) do ``commodity_value``.
    commodities: int = 0
    # Commodity value = MAKSIMUM commodities gracza (z karty frakcji). To NIE jest
    # ilość startowa — to górny limit, do którego gracz „replenishuje" (R_commodities).
    # Ustawiane przy setupie z ``faction.commodities``. Viewer pokazuje
    # ``commodities / commodity_value`` (bieżące / maks).
    commodity_value: int = 0

    # Żetony dowodzenia (command counters). Start TI4: 3 taktyczne, 3 floty,
    # 2 strategiczne (reguła spisana w docs/RULES.md 5). Rezerwa = ccReinf.
    tactical_cc: int = 3
    fleet_cc: int = 3
    strategic_cc: int = 2
    cc_reinf: int = 8
    # Other players' command tokens in this player's fleet pool (owners' ids, at most one each):
    # Mahact Edict (RULES.md 62.23). Counted by ``command_tokens.fleet_pool_count``; never
    # redistributed. Changed only in ``core/command_tokens.py``.
    foreign_fleet_tokens: list[str] = Field(default_factory=list)

    # Czy gracz spasował w fazie akcji.
    passed: bool = False
    # Czy gracz WYKONAŁ już akcję w BIEŻĄCEJ turze fazy akcji (RULES.md 31.7,
    # R_action_phase: „During a player's turn, they perform a single action"). Jedna
    # z: akcja strategiczna, taktyczna (aktywacja systemu) albo komponentu — pas jest
    # osobną ścieżką (``passed``). Flaga jest RESETOWANA przy każdym przekazaniu tury
    # (``end_turn``) i przy wejściu w fazę akcji, bo dotyczy POJEDYNCZEJ tury, nie całej
    # fazy. End turn jest zablokowany, dopóki gracz nie wykona akcji LUB nie spasuje.
    took_action_this_turn: bool = False
    # Ile akcji gracz wykonał w BIEŻĄCEJ turze (limit: ``core/action_budget``; bazowo 1, Fleet
    # Logistics 2). ``took_action_this_turn`` zostaje flagą „co najmniej jedna" (End turn).
    actions_this_turn: int = 0
    # Z kim (``player_id`` partnera) aktywny gracz JUŻ rozstrzygnął transakcję w tej turze
    # (RULES.md 47, R_transactions: „up to one transaction with each of their neighbors").
    # Resetowane razem z ``took_action_this_turn`` (nowa tura). Utrata i ponowne uzyskanie
    # sąsiedztwa w tej samej turze NIE daje drugiej transakcji — stąd lista, nie wyliczenie.
    transacted_with: list[str] = Field(default_factory=list)
    # Karty strategii gracza (numery inicjatywy, np. [3]); puste poza fazą.
    strategy_cards: list[int] = Field(default_factory=list)
    # Zagrane (wyczerpane) karty strategii gracza — po użyciu primary (odwrócone).
    exhausted_strategy_cards: list[int] = Field(default_factory=list)

    # Planety kontrolowane przez gracza (identyfikatory planet).
    controlled_planets: list[str] = Field(default_factory=list)
    # Planety WYCZERPANE (exhausted) — po wydaniu ich zasobów/wpływów. Gotowe
    # (ready) planety to te kontrolowane, których tu NIE ma. Odświeżenie w fazie
    # statusu czyści tę listę (RULES.md — Status Phase „ready cards"). Trzymamy
    # jawnie, bo kontrola (``planet_owners``) nie niesie stanu wyczerpania.
    exhausted_planets: list[str] = Field(default_factory=list)
    # Technologie posiadane przez gracza (identyfikatory technologii).
    technologies: list[str] = Field(default_factory=list)
    # Technologies purged from the game (Vaults of the Heir, RULES.md 62.23): never gained again.
    purged_technologies: list[str] = Field(default_factory=list)
    # Valefar Assimilator X/Y (RULES.md 62.24): {assimilator tech id: copied tech id}. The copied
    # id is ALSO in ``technologies`` (the card "gains that technology's text"); only
    # ``technology.assimilate`` / ``technology.release_assimilated`` change this map.
    assimilated: dict[str, str] = Field(default_factory=dict)
    # Valefar Assimilator Z (RULES.md 62.24): factions whose sheet holds a Z token - the player's
    # flagship gains the text abilities of their flagships.
    assimilated_flagships: list[str] = Field(default_factory=list)
    # Technologie WYCZERPANE (exhausted) — np. część technologii jednostkowych/akcji.
    # Gotowe = posiadane, których tu nie ma. Odświeżane w fazie statusu.
    exhausted_technologies: list[str] = Field(default_factory=list)
    # Ocean cards held (Oceanbound, RULES.md 62.26; exhausted ones in ``exhausted_planets``) and
    # the coexisting planets ("position:planet") of the last step - ``core/oceans.sync``.
    ocean_cards: list[str] = Field(default_factory=list)
    ocean_planets: list[str] = Field(default_factory=list)
    # Stan liderów: {leader_id: "locked"|"unlocked"|"exhausted"}. Brak wpisu =
    # stan domyślny z danych frakcji (agent gotowy, commander/hero zablokowani).
    leader_states: dict[str, str] = Field(default_factory=dict)
    # Trade goods lying on a leader card (Artuno the Betrayer, RULES.md 62.21): {leader_id: TG}.
    # Changed only through ``core/economy.py`` (``stash_on_leader`` / ``release_from_leader``).
    leader_trade_goods: dict[str, int] = Field(default_factory=dict)

    # Stan przełomu frakcji (breakthrough — mechanika Thunder's Edge). Przełom jest
    # jeden per frakcja (dane w BreakthroughDef, mapowane po frakcji), więc trzymamy
    # tu tylko jego stan: odblokowany (po spełnieniu synergii), wyczerpany (po użyciu
    # akcji), oraz liczba odłożonych trade goods. Start: zablokowany.
    breakthrough_unlocked: bool = False
    breakthrough_exhausted: bool = False
    breakthrough_tg: int = 0
    # Karta przełomu odwrócona (Absolute Synergy Naaz-Rokha: Eidolon Maximum na karcie mecha,
    # RULES.md 62.15). Zmiana tylko przez ``core/breakthrough.py`` (flip / flip_back).
    breakthrough_flipped: bool = False
    # Siła naziemna-statek w przestrzeni (Eidolon Maximum, F_naaz_rokha eidolon-maximum 3) liczy się
    # „albo do pojemności, albo do puli floty” - wybór gracza: ``fleet`` (domyślnie, „Auto”) /
    # ``capacity``. Zmiana tylko przez ``floating_structures.choose_ground_ship_pool``.
    ground_ship_pool: str = "fleet"

    # Promissory notes POŁOŻONE w strefie gracza (play area) — identyfikatory kart
    # zagranych i leżących odkryte, np. Support for the Throne, Alliance (RULES.md 2d,
    # R_promissory_notes: „promissory notes in the play area cannot be traded").
    # Pole JAWNE (Public_Info) — ODRĘBNE od prywatnej RĘKI (``private.promissory_notes``,
    # tajnej). Puste do czasu, aż silnik zacznie obsługiwać zagrywanie notek; dziś
    # edytowalne przez God-Mode. NIE mieszać z ręką: ręka jest ukryta, strefa — jawna.
    promissory_notes_in_play: list[str] = Field(default_factory=list)

    # Zdobyte (ujawnione) tajne cele gracza — identyfikatory kart, w kolejności zdobycia.
    # JAWNE: tajny cel po zdobyciu leży odkryty w strefie gracza (R_objective_cards).
    scored_secrets: list[str] = Field(default_factory=list)

    # Fragmenty reliktów (karty eksploracji) leżące odkryte w strefie gracza — identyfikatory
    # kart (RULES.md 46). JAWNE: reguła każe położyć je „faceup in play area".
    relic_fragments: list[str] = Field(default_factory=list)
    # Relikty gracza (karty z talii reliktów) leżące odkryte w jego strefie. JAWNE.
    # Efekty: ``core/relic_cards.py`` + ``core/hooks/relics_*.py`` (RULES.md 59).
    relics: list[str] = Field(default_factory=list)
    # Display-only identity of repeated relic copies (PAX Shard of the Throne, T-0245): the
    # numbers of the physical cards this player holds per relic id, in the order the cards
    # were gained. ``relics`` keeps ONE id (T-0121) so every relic hook works; web-data and
    # the viewer map ``shard`` + number to that copy's own name and lore. Official games and
    # relics without copies stay empty. Maintained only by ``core/relics.py``.
    relic_copies: dict[str, list[int]] = Field(default_factory=dict)
    # Relikty POZA strefą gry: karty położone obok planszy (Luxarch Treatise, C_relics), dopóki
    # nie zostaną purge'owane. Nie są oferowane efektom reliktów ani Neuraloopowi.
    placed_relics: list[str] = Field(default_factory=list)
    # Przechwycone jednostki na arkuszu frakcji (RULES.md 61.5, zmiana tylko ``core/capture.py``).
    # JAWNE. ``captured_units`` = {pierwotny właściciel: {typ bazowy: sztuki}} (statki inne niż
    # myśliwce i mechy, także własne); ``captured_tokens`` = żetony myśliwców/piechoty z puli.
    captured_units: dict[str, dict[str, int]] = Field(default_factory=dict)
    captured_tokens: dict[str, int] = Field(default_factory=dict)
    # Karty frontier leżące odkryte u gracza (Enigmatic Device). JAWNE; w UI w zakładce Action
    # cards, zagrywane jak akcja komponentu (``core/frontier_cards.py``).
    frontier_cards: list[str] = Field(default_factory=list)
    # Relikty WYCZERPANE (exhaust) - gotowy = posiadany, którego tu nie ma. Odświeżane w statusie.
    exhausted_relics: list[str] = Field(default_factory=list)
    # Karty zdolności legendarnych planet WYCZERPANE (id planety). Wyczerpują się i odświeżają
    # NIEZALEŻNIE od karty planety (R_legendary_planets); odświeżane w statusie, krok 6.
    exhausted_legendaries: list[str] = Field(default_factory=list)

    # Prywatne ręce gracza (karty akcji, tajne obiektywy, promissory notes) —
    # TAJNE (Private_Info), widoczne tylko właścicielowi (R1.1–R1.3, R2.3).
    # Domyślnie puste ręce (R1.10).
    private: PlayerPrivateState = Field(default_factory=PlayerPrivateState)
    # Liczniki ukrytych kart — wypełniane WYŁĄCZNIE przez projekcję widoczności dla
    # graczy ≠ viewer (R4.4). W pełnym (niezredagowanym) stanie zawsze pusty słownik.
    # Klucze: "action_cards" / "secret_objectives" / "promissory_notes".
    hidden_card_counts: dict[str, int] = Field(default_factory=dict)


class SystemState(BaseModel):
    """Dynamiczny stan pojedynczego systemu na mapie."""

    model_config = ConfigDict(extra="forbid")

    position: str
    system_id: str
    # Jednostki w przestrzeni: {player_id: {unit_base_type: liczba}}.
    space_units: dict[str, dict[str, int]] = Field(default_factory=dict)
    # Jednostki na planetach: {planet_id: {player_id: {unit_base_type: liczba}}}.
    planet_units: dict[str, dict[str, dict[str, int]]] = Field(default_factory=dict)
    # Właściciele planet: {planet_id: player_id}.
    planet_owners: dict[str, str] = Field(default_factory=dict)
    # Żetony dowodzenia (command counters) POŁOŻONE w przestrzeni systemu — lista
    # player_id. Aktywacja systemu kładzie tu żeton aktywnego gracza (odpowiednik
    # ``Space.ccList`` w AsyncTI4; patrz RULES.md 19). Kontrola przestrzeni NIE jest
    # tu trzymana — wynika z obecności statków (``space_units``).
    command_tokens: list[str] = Field(default_factory=list)
    # Jednostki USZKODZONE (Sustain Damage, RULES.md 39 W8): {strefa: {player_id:
    # {base_type: liczba}}}, strefa = "space" albo id planety. Liczba ≤ liczba jednostek
    # (odczyt przycinany w ``core/damage.py``). Naprawa w fazie statusu (W10).
    damaged_units: dict[str, dict[str, dict[str, int]]] = Field(default_factory=dict)
    # GALVANIZED units (galvanize tokens beneath them, RULES.md 62.27): same shape as
    # ``damaged_units``; read clipped to the unit count. Mutated only via ``core/galvanize.py``.
    galvanized_units: dict[str, dict[str, dict[str, int]]] = Field(default_factory=dict)
    # How many units of a group are BOTH damaged and galvanized (same shape) - with the two counts
    # above this gives the four states of identical units (``core/unit_states.py``).
    galvanized_damaged: dict[str, dict[str, dict[str, int]]] = Field(default_factory=dict)
    # Breach tokens in the space area, by side (Crimson Rebellion, RULES.md 62.28); a system may
    # hold several. Mutated only via ``core/breaches.py``; active ones link systems on the map.
    breaches_active: int = 0
    breaches_inactive: int = 0
    # Żeton frontier w przestrzeni systemu (R_frontier_tokens): kładziony w setupie na każdym
    # systemie bez planet; max jeden na system. Zdejmowany przez eksplorację (poza zakresem).
    frontier_token: bool = False
    # Żetony wormhole położone w systemie (np. Gamma Wormhole z eksploracji): lista typów
    # ("GAMMA"...). Dodają systemowi sąsiedztwo przez wormhole — mapa (HexGrid) jest z nich
    # synchronizowana przy każdym odczycie stanu (RULES.md 46).
    wormhole_tokens: list[str] = Field(default_factory=list)
    # Żeton Ion Storm (karta frontier): aktywna strona = typ wormhole ("ALPHA"/"BETA"), None =
    # brak żetonu. Obraca go ``core/ion_storm.py`` na końcu kroku ruchu / odwrotu.
    ion_storm: str | None = None
    # Żeton ingress (The Fracture, RULES.md 50): system z ingressem sąsiaduje z każdym systemem
    # z egressem. Max jeden na system. Mapa jest z niego synchronizowana (jak wormhole_tokens).
    ingress_token: bool = False
    # Planety DOŁOŻONE do systemu w trakcie gry (Thunder's Edge kładziony na pusty system).
    # Pełna lista planet systemu = ``SystemDef.planets`` + to pole (``core/system_planets.py``).
    added_planets: list[str] = Field(default_factory=list)
    # Planety ZNISZCZONE w trakcie gry (Stellar Converter): leży na nich „destroyed planet token”,
    # system liczy się tak, jakby ich nie miał (``core/system_planets.py``).
    destroyed_planets: list[str] = Field(default_factory=list)
    # Żetony frakcji w strefach systemu (RULES.md 61.6): {strefa: {rodzaj: właściciel}}, strefa =
    # "space" albo id planety (sleeper Titans of Ul). Zmiana tylko przez ``core/faction_tokens``.
    faction_tokens: dict[str, dict[str, str]] = Field(default_factory=dict)
    # Coexistence chosen by an effect (R_coexistence, RULES.md 40.1 I7b): {planet: [player_id]}.
    # Listed players keep their units on the planet WITHOUT the forced ground combat of I7a.
    # Read and changed only through ``core/coexistence.py`` (stale entries are filtered there).
    coexisting: dict[str, list[str]] = Field(default_factory=dict)

    def token_wormholes(self) -> list[str]:
        """Typy wormhole z żetonów w systemie: Gamma itd. + aktywna strona Ion Storm + żetony
        wormhole frakcji w przestrzeni (Creuss, RULES.md 62.19)."""
        from src.core.faction_tokens import wormhole_types  # lokalnie: faction_tokens -> tu

        found = list(self.wormhole_tokens)
        if self.ion_storm and self.ion_storm not in found:
            found.append(self.ion_storm)
        found += wormhole_types(self.faction_tokens.get("space", {}))
        return found


class CombatStep(StrEnum):
    """Krok trwającej walki (RULES.md 39.2)."""

    AFB = "AFB"  # Anti-Fighter Barrage (tylko 1. runda walki kosmicznej)
    ANNOUNCE = "ANNOUNCE"  # ogłoszenie odwrotów (okno COMBAT_RETREAT) — RULES.md 39.5
    ROLL = "ROLL"  # rzuty combat obu stron
    ASSIGN = "ASSIGN"  # przypisanie strat (okno COMBAT_ASSIGN_HITS)
    RETREAT = "RETREAT"  # wykonanie ogłoszonego odwrotu (wybór systemu) — RULES.md 39.5
    TRIGGERS = "TRIGGERS"  # walka czeka na decyzje graczy w ofertach (zdolności startu/końca rundy)
    DONE = "DONE"  # walka zakończona (zwycięzca/remis), czeka na zamknięcie okna


class ActiveCombat(BaseModel):
    """Trwająca walka w aktywnym systemie (RULES.md 39.3).

    ``kind`` = "space" albo "ground" (wtedy ``planet`` = id planety). ``attacker`` to
    aktywny gracz (W1). ``pending_hits`` = trafienia do pokrycia przez danego gracza
    (wyprodukowane przez przeciwnika). ``rolls`` = rzuty bieżącej rundy per gracz,
    ``afb`` = rzuty AFB, ``log`` = historia rund (zasila okno pola bitwy).
    """

    model_config = ConfigDict(extra="forbid")

    kind: str
    position: str
    planet: str | None = None
    attacker: str
    defender: str
    round: int = 1
    step: CombatStep = CombatStep.ROLL
    pending_hits: dict[str, int] = Field(default_factory=dict)
    rolls: dict[str, list[dict[str, Any]]] = Field(default_factory=dict)
    afb: dict[str, list[dict[str, Any]]] = Field(default_factory=dict)
    # Rzuty combat strony, która rzuciła PIERWSZA w bieżącej rundzie (każda strona rzuca sama,
    # nie muszą jednocześnie); drugi rzut domyka rundę i czyści pole (``battle.roll_round``).
    side_rolls: dict[str, list[dict[str, Any]]] = Field(default_factory=dict)
    log: list[dict[str, Any]] = Field(default_factory=list)
    # Jednorazowe efekty komponentów poza rundami (np. Assault Cannon: kto, czyj statek, jaki typ)
    # — tylko do animacji w oknie bitwy; NIE wpisy ``log`` (pusty ``log`` = start walki).
    effects: list[dict[str, Any]] = Field(default_factory=list)
    winner: str | None = None
    # Wynik zakończonej walki: "winner" / "draw" (None, dopóki trwa).
    outcome: str | None = None
    # Odwroty (RULES.md 39.5): gracze, którzy OGŁOSILI odwrót w bieżącej rundzie (wykonanie w
    # kroku RETREAT) oraz wykonane odwroty {player_id: pozycja systemu docelowego}.
    retreating: list[str] = Field(default_factory=list)
    retreated: dict[str, str] = Field(default_factory=dict)
    # Od czego wznowić walkę po rozstrzygnięciu decyzji graczy w kroku TRIGGERS (RULES.md 56):
    # "start" (po hookach startu walki) albo "round_end:<KROK>" (po hookach końca rundy).
    resume: str = ""
    # Ślady dla kart reakcji w walce (RULES.md 53.5.c): statki zniszczone / użycia Sustain Damage
    # od ostatnich rzutów (czyszczone na początku kolejnej rundy rzutów). Wpis zniszczenia:
    # ``{"player", "base_type", "hits_on"}``; wpis sustain: ``{"player", "base_type", "count"}``.
    destroyed_ships: list[dict[str, Any]] = Field(default_factory=list)
    # Gracze, których okręt flagowy został zniszczony W TEJ walce (przez kogokolwiek, także
    # przez siebie). Cały czas walki - nie czyszczone co rundę. Cel Unveil Flagship (uf).
    flagships_destroyed: list[str] = Field(default_factory=list)
    # Gracze, którzy zdobyli cel W TRAKCIE albo PO tej walce: najwyżej jeden cel dowolnego typu
    # na walkę (R_objective_cards, C_relics Neuraloop). Osobna walka = osobny limit.
    objective_scorers: list[str] = Field(default_factory=list)
    sustained_ships: list[dict[str, Any]] = Field(default_factory=list)
    # Units that used SUSTAIN DAMAGE in this timing window (the hits of the last Roll Dice step)
    # and were repaired since (Dynamo): ``{"<player>|<zone>|<base_type>": count}``. They look
    # undamaged but cannot use SUSTAIN DAMAGE again in the same window (F_empyrean dynamo 1,
    # C_action_cards reflective-shielding 1.1). Cleared with ``sustained_ships`` at each roll.
    sustain_spent: dict[str, int] = Field(default_factory=dict)
    # How many times each player used SUSTAIN DAMAGE in this combat: every use is a new reaction
    # window (part of ``reaction_pause.window_key``, RULES.md 54.10a).
    sustain_seq: dict[str, int] = Field(default_factory=dict)
    # Players assigning this step's hits one Sustain Damage at a time (``battle.sustain_one``):
    # "before you assign hits" already happened for them (C_action_cards/direct-hit/3).
    stepwise_assign: list[str] = Field(default_factory=list)
    # Przypisanie strat po AFB z Waylay: krok ASSIGN traktowany jak koniec kroku AFB.
    afb_assign: bool = False
    # Combat started by a component outside a tactical action (Benediction, RULES.md 62.23):
    # the component key; the active system is cleared when the combat closes.
    source: str = ""
    # Neither side may retreat (Benediction: "neither player can retreat").
    no_retreat: bool = False
    # Gracze, którzy w tej walce użyją nadanego AFB (Metali Void Armaments: „you may resolve AFB
    # 6 (x3)"): zgoda z oferty na starcie walki; rzut dopisuje ``battle.resolve_afb``.
    afb_extra: list[str] = Field(default_factory=list)
    # The Crown of Thalnos (PAX): dice placed on the card at the start of combat,
    # ``{player: dice count}``; rolled in addition to the combat dice each round (battle.roll_round)
    # and removed when the combat closes (the ActiveCombat is dropped).
    thalnos_dice: dict[str, int] = Field(default_factory=dict)
    # Dodatkowe kości AFB (commander Argent, Strike Wing Ambuscade): wybór gracza przed rzutem
    # ``{gracz: {źródło: base_type | "auto" | "none"}}``; brak wpisu = „auto” (RULES.md 62.11).
    afb_picks: dict[str, dict[str, str]] = Field(default_factory=dict)
    # Trafienia z rzutów „na starcie walki” (Ambush, RULES.md 62.8) czekające na przypisanie przez
    # ``{gracz: liczba}`` — przypisuje je zwykły krok ASSIGN przed AFB (``start_assign``).
    start_hits: dict[str, int] = Field(default_factory=dict)
    start_assign: bool = False
    # Hits produced at the START OF A ROUND (Proxima Targeting VI, RULES.md 62.27) are assigned in
    # an ASSIGN step before that round's Roll Dice (``battle.add_round_start_hits``).
    round_start_assign: bool = False
    # Ground forces in the space area that participate in this space combat as if they were ships
    # (The Alastor, RULES.md 62.24): ``{player: {base type: count}}`` - read by ``ship_roles``.
    ground_as_ships: dict[str, dict[str, int]] = Field(default_factory=dict)
    # The same for ground forces ON PLANETS of the system - they stay on their planets while they
    # participate (F_nekro the-alastor 4, 4.1): ``{player: {base type: {planet: count}}}``.
    ground_on_planets_as_ships: dict[str, dict[str, dict[str, int]]] = Field(
        default_factory=dict
    )
    # The player whose losses from an Assign Hits step are being applied right now (losses of
    # one step are simultaneous - F_nekro the-alastor 10, technological-singularity 6): read
    # by ``unit_ops`` (``assigned`` in the UNIT_DESTROYED context) and ``objective_events``.
    assigning_losses: str = ""
    # Objectives of units destroyed by that simultaneous assignment for a player who still has
    # to assign hits in the same step: ``[{"player", "objective"}]`` - scored after their own
    # assignment unless it eliminated them (``battle.assign_hits``).
    deferred_scores: list[dict[str, str]] = Field(default_factory=list)
    # Start-of-combat offers parked until Assault Cannon has resolved: a player facing an
    # opponent's Assault Cannon may use ONE ability before it (C_technology assault-cannon 3.1,
    # ``core/combat_start_offers``).
    after_assault_offers: list[PendingOffer] = Field(default_factory=list)
    # Ostatnia strona przypisania użyła Sustain Damage, a ktoś może odpowiedzieć (Direct Hit,
    # Reflective Shielding): walka stoi w kroku ASSIGN (okno zamknięte) na czas pauzy ochronnej,
    # potem ``battle.release_sustain_hold`` (z ``step_settle``) prowadzi ją dalej (RULES.md 54.10).
    sustain_hold: bool = False
    # Wszystkie statki zniszczone w TEJ walce (nie czyszczone co rundę, w odróżnieniu od
    # ``destroyed_ships``); wpis ``{"player", "base_type"}`` z ``unit_ops._note_combat_loss``.
    # Salvage Operations, Sleeper Cell (RULES.md 62.8).
    destroyed_all: list[dict[str, Any]] = Field(default_factory=list)
    # Wymagany cel trafień czekających na przypisanie (Impulse Core, Devotion - RULES.md 62.10):
    # ``{gracz: {"types": [base_type…], "count": n}}`` - co najmniej ``n`` trafień na te typy.
    hit_targets: dict[str, dict[str, Any]] = Field(default_factory=dict)
    # Pending hits produced by an ACTION CARD (Reflective Shielding, Waylay): while a player has
    # such hits, units immune to action cards cannot be assigned them (PAX Tyrant's Lament,
    # ``core/unit_immunity``). Cleared with the hits (``battle.assign_combat_hits``).
    card_hits: dict[str, int] = Field(default_factory=dict)
    # Trafienia po rundzie (Devotion) czekające na przypisanie / krok ASSIGN dla nich: po nim runda
    # kończy się bez ponownych zdarzeń końca rundy (``battle.add_round_end_hits``).
    round_end_hits: dict[str, int] = Field(default_factory=dict)
    round_end_assign: bool = False
    # Players whose pending round-end hits were produced by BOMBARDMENT (L1Z1X Harrow): losing
    # the last ground forces to them is Make an Example of Their World (C_objectives mew 4).
    round_end_bombardment: list[str] = Field(default_factory=list)


class InvasionPhase(StrEnum):
    """Podkrok inwazji (RULES.md 40.2): Bombardment → Commit → Space Cannon Defense →
    Ground Combat → Establish Control."""

    BOMBARDMENT = "BOMBARDMENT"
    COMMIT = "COMMIT"
    SPACE_CANNON_DEFENSE = "SPACE_CANNON_DEFENSE"
    GROUND_COMBAT = "GROUND_COMBAT"
    ESTABLISH = "ESTABLISH"


class InvasionState(BaseModel):
    """Trwająca inwazja w aktywnym systemie (RULES.md 40.3).

    ``committed`` = siły naziemne zlądowane w tej inwazji ``{planeta: {base_type: n}}``.
    ``bombard_pending`` / ``defense_pending`` = trafienia czekające na przypisanie strat
    (bombardowanie: obrońca planety; Space Cannon Defense: atakujący). ``log`` = historia
    rozstrzygnięć bombardowania i obrony (zasila okno inwazji), ``combat_results`` = wynik
    zamkniętej walki naziemnej per planeta, ``results`` = wyniki Establish Control.
    """

    model_config = ConfigDict(extra="forbid")

    position: str
    attacker: str
    phase: InvasionPhase = InvasionPhase.BOMBARDMENT
    bombarded: bool = False
    bombard_pending: dict[str, int] = Field(default_factory=dict)
    committed: dict[str, dict[str, int]] = Field(default_factory=dict)
    defense_resolved: list[str] = Field(default_factory=list)
    defense_pending: dict[str, int] = Field(default_factory=dict)
    combat_results: dict[str, dict[str, Any]] = Field(default_factory=dict)
    results: list[dict[str, Any]] = Field(default_factory=list)
    log: list[dict[str, Any]] = Field(default_factory=list)
    # Aktywny gracz zdjął w tej inwazji żeton Custodians => MUSI zlądować na Mecatol Rex
    # (R_custodians_token); bez tego nie przejdzie z kroku Commit Ground Forces.
    custodians_claimed: bool = False
    # What was spent on the token while the landing is still owed ({"planets", "trade_goods",
    # "commodities"}); None once a ground force lands on Mecatol Rex. Abandoning the landing
    # gives it all back (RULES.md 52, ``custodians.return_token``).
    custodians_payment: dict[str, Any] | None = None
    # Ostatnie zaangażowanie sił naziemnych ``{planeta: {base_type: n}}`` w kroku COMMIT - okno
    # kart reakcji „po zaangażowaniu jednostek” (Ghost Squad, Parley). Zerowane przy wejściu w
    # inny podkrok inwazji.
    last_commit: dict[str, dict[str, int]] = Field(default_factory=dict)
    # Siły naziemne zwrócone do przestrzeni przez Parley: w tej akcji nie wolno ich zaangażować
    # na inną planetę (R_parley, Notes) - ``{base_type: n}`` odejmowane od puli do lądowania.
    parley_locked: dict[str, int] = Field(default_factory=dict)
    # Planets where the attacker chose to coexist instead of fighting (Research Team, RULES.md
    # 62.26): no combat, no control gain, the choice survives Establish Control.
    coexist_planets: list[str] = Field(default_factory=list)
    # ``(planet, player)`` pairs whose "choose to coexist" (Viper EX-23, Research Team) was
    # DECLINED in this invasion (user decision 2026-12-16, RULES.md 40.1 I7b): later commits to
    # that planet fight without a new prompt. Default empty so old saves still load.
    coexist_declined: list[tuple[str, str]] = Field(default_factory=list)
    # Coexistence (R_coexistence 12, 13, 15): ground combats the attacker CHOSE to start,
    # ``{planet: [opponents]}``, and planets it already won a combat on before another one.
    declared: dict[str, list[str]] = Field(default_factory=dict)
    conquered: list[str] = Field(default_factory=list)
    # Inwazja komponentu poza akcją taktyczną (Quantum Dissemination, RULES.md 62.10): klucz
    # źródła (``leaders:yinhero``) i kolejne systemy ``[{"position", "committed"}]`` - po
    # zamknięciu tej inwazji otwiera się następna. Pusty ``source`` = zwykła inwazja taktyczna.
    source: str = ""
    queue: list[dict[str, Any]] = Field(default_factory=list)
    # PAX Dannel of the Tenth drops the official "players cannot use SPACE CANNON against these
    # units" clause: a component invasion opened with this flag still resolves the Space Cannon
    # Defense step (RULES.md 62.10, C_leaders).
    space_cannon_defense: bool = False
    # Tura aktywnego gracza zakończona efektem (Nullification Field), a walka naziemna Coalescence
    # i tak się odbywa (F_ul coalescence 4): tylko Ground Combat + Establish Control, po czym
    # akcja i tura kończą się same (``invasion.advance``).
    forced_end: bool = False


class ProductionGrant(BaseModel):
    """Jednorazowe prawo do produkcji z efektu karty (np. Freelancers), poza krokiem PRODUCTION.

    ``units`` = ile jednostek wolno wyprodukować (zamiast limitu z wartości PRODUCTION),
    ``influence_as_resources`` = planeta płaci wpływem tak, jakby był zasobami. Znika po
    produkcji albo rezygnacji (RULES.md 46).
    """

    model_config = ConfigDict(extra="forbid")

    player_id: str
    position: str
    units: int = 1
    influence_as_resources: bool = False
    source: str = ""
    # ``standalone`` = produkcja POZA akcją taktyczną (karty strategii: Construction/Warfare).
    # Obowiązują wtedy ZWYKŁE reguły produkcji (limit z wartości PRODUCTION, typy, blokada)
    # w systemie ``position`` dla ``player_id`` (może to być nie-aktywny gracz), a ``units``
    # jest ignorowane. Granta nie zużywa jedno ``produce`` - trwa do ``skip_grant`` („Finish").
    standalone: bool = False
    # Opcjonalne zawężenie do jednego producenta (Construction: JEDEN dok) - id planety,
    # na której stoi dok. ``None`` = wszyscy producenci w systemie (Warfare, TE).
    zone: str | None = None
    # Typy producentów, których PRODUCTION wolno użyć (karty strategii: „1 of your space docks”
    # - bez Hel-Titanów, F_ul hel-titan 1); pusta lista = każdy producent.
    producer_types: list[str] = Field(default_factory=list)
    # ``free`` = produkcja BEZ użycia PRODUCTION jednostek, poza akcją taktyczną i w dowolnym
    # systemie (Sling Relay, Integrated Economy): limit to ``units``, bez wymogu doków, strefy
    # ograniczone do ``zone`` (planeta) i przestrzeni. ``max_cost`` = górny limit łącznego
    # kosztu (Integrated Economy: zasoby planety), ``ships_only`` = tylko statki (Sling Relay).
    free: bool = False
    max_cost: float | None = None
    # Górny limit kosztu JEDNEJ sztuki (Umbat: „units that each have a cost of 4 or less”).
    max_unit_cost: float | None = None
    # "Produce 1 unit with the reduced cost of 1" (PAX Dirzuga Rophal, T-0117): the order's total
    # cost becomes this value and must still be paid (F_arborec 52, 54).
    cost_override: float | None = None
    # Multiplier on the printed cost of every ordered unit ("the cost of that ship is doubled",
    # PAX Sling Relay, T-0111). 1 = no change; the doubled total is still paid normally.
    cost_multiplier: float = 1.0
    # Flat change of the order's total cost ("with its cost reduced by 1", PAX Freelancers,
    # T-0120). Applied after ``cost_override``/``cost_multiplier`` and never below 0.
    cost_delta: float = 0.0
    ships_only: bool = False
    # ``mandatory`` = karta nie może być użyta bez produkcji (Sling Relay) - ``skip_grant`` odmawia.
    mandatory: bool = False
    # Dozwolone typy jednostek (``base_type``); pusta lista = bez ograniczenia. Salvage Operations:
    # typy statków zniszczonych w walce (RULES.md 62.8).
    allowed_types: list[str] = Field(default_factory=list)
    # Most units of each type (``base_type -> count``); empty = no limit per type. Subatomic
    # Splicer: one ship per destroyed ship of that type (RULES.md 62.28).
    type_limits: dict[str, int] = Field(default_factory=dict)
    # Kolejne systemy tej samej produkcji (bohater Arborec: „in any number of systems") - po
    # produkcji/rezygnacji grant przechodzi do następnej pozycji (``production.next_grant``).
    queue: list[str] = Field(default_factory=list)
    # A standalone grant opened IN THE MIDDLE of another production (Agency Supply Network,
    # RULES.md 62.25): the interrupted production's counter, restored when this grant ends.
    restore_used: int | None = None
    # Only ONE unit of the matching producers ("another of your unit's PRODUCTION abilities").
    single_unit: bool = False


class ExploreCurrent(BaseModel):
    """Odkryta (ujawniona wszystkim) karta eksploracji czekająca na rozstrzygnięcie."""

    model_config = ConfigDict(extra="forbid")

    planet: str
    deck: str  # "cultural" / "hazardous" / "industrial"
    card_id: str
    # Distant Suns (RULES.md 62.15): dobrane karty, z których gracz wybiera JEDNĄ do rozstrzygnięcia
    # (reszta na stos odrzuconych). Niepuste = wybór trwa, ``card_id`` jeszcze nie obowiązuje.
    candidates: list[str] = Field(default_factory=list)


class ExplorationState(BaseModel):
    """Okno eksploracji po Establish Control (RULES.md 46).

    ``queue`` = planety czekające na eksplorację (gracz wybiera kolejność; jedna karta
    rozstrzygana w całości przed następną). ``current`` = ujawniona karta. ``log`` = historia
    rozstrzygnięć tego okna. Okno zamyka ``exploration.finish`` (gdy kolejka pusta).
    """

    model_config = ConfigDict(extra="forbid")

    player_id: str
    position: str
    queue: list[str] = Field(default_factory=list)
    # System of every queued planet. One exploration window may span several systems (Swords to
    # Plowshares, PAX); ``position`` is the system of the card being resolved right now.
    planet_positions: dict[str, str] = Field(default_factory=dict)
    current: ExploreCurrent | None = None
    log: list[dict[str, Any]] = Field(default_factory=list)
    # Zdarzenia „po eksploracji planety” czekające na koniec produkcji z karty (Freelancers):
    # eksploracja kończy się dopiero po tej produkcji (F_naaz_rokha pre-fab-arcologies 1).
    deferred_explored: list[dict[str, str]] = Field(default_factory=list)
    # Systems whose frontier tokens wait to be explored in this window, one after another
    # (Multiverse Shift, RULES.md 62.20): the next one opens when the current card is resolved.
    frontier_queue: list[str] = Field(default_factory=list)
    # Planets the explorer gains ONE AT A TIME, each right before it is explored, in the order
    # the player picks (R_exploration rules-reference: "explore each planet as they gain it
    # before gaining the next"): {planet: exhaust it when gained}.
    pending_gain: dict[str, bool] = Field(default_factory=dict)


class GameChronicle(BaseModel):
    """Dziennik wydarzeń partii do podsumowania końcowego (``core/chronicle.py``).

    Tylko do odczytu dla UI: bitwy, podboje planet i transakcje między graczami. Wpisy to
    proste słowniki (runda, gracze, liczby) — z nich powstają „wnioski" (największa bitwa,
    zdrady itd.).
    """

    model_config = ConfigDict(extra="forbid")

    battles: list[dict[str, Any]] = Field(default_factory=list)
    conquests: list[dict[str, Any]] = Field(default_factory=list)
    deals: list[dict[str, Any]] = Field(default_factory=list)
    # Migawki VP po punktowaniu każdej rundy: ``{"round": n, "vp": {player_id: punkty}}``.
    rounds: list[dict[str, Any]] = Field(default_factory=list)
    # Rozstrzygnięte agendy: ``{"round", "outcome", "votes": {pid: {"outcome", "votes"}}}``.
    agendas: list[dict[str, Any]] = Field(default_factory=list)
    # Straty spoza walki (Space Cannon / bombardowanie): ``{"round", "by", "victim", "kind",
    # "units"}`` (``core/chronicle_log.py``).
    fire: list[dict[str, Any]] = Field(default_factory=list)
    # Pasy w fazie akcji w kolejności: ``{"round", "player"}``.
    passes: list[dict[str, Any]] = Field(default_factory=list)
    # Mówca w fazie strategii każdej rundy: ``{"<runda>": player_id}``.
    speakers: dict[str, str] = Field(default_factory=dict)
    # Zagrane karty akcji (id kart) per gracz.
    cards_played: dict[str, list[str]] = Field(default_factory=dict)
    # Liczba eksploracji (ujawnionych kart eksploracji) per gracz.
    explorations: dict[str, int] = Field(default_factory=dict)
    # Zmiany kontroli Mecatol Rex: ``{"round", "player", "gained": bool}``.
    mecatol: list[dict[str, Any]] = Field(default_factory=list)
    # Najwięcej War Sunów naraz na planszy per gracz (szczyt w trakcie partii).
    peak_warsuns: dict[str, int] = Field(default_factory=dict)


class EpilogueState(BaseModel):
    """Głosowanie nad rodzajem zwycięstwa (honorowe / niehonorowe) po końcu gry.

    Głosują wszyscy gracze OPRÓCZ zwycięzcy (``core/epilogue.py``). ``votes`` =
    ``{player_id: "honorable" | "dishonorable"}``; ``result`` ustawiane, gdy zagłosują
    wszyscy uprawnieni.
    """

    model_config = ConfigDict(extra="forbid")

    votes: dict[str, str] = Field(default_factory=dict)
    result: str | None = None


class GameClock(BaseModel):
    """Zegar szachowy graczy — funkcja PROJEKTOWA, nie reguła TI4 (RULES.md 58).

    Każdy gracz ma pulę czasu (``remaining_ms``); tyka zegar tylko tego gracza, który
    TERAZ podejmuje decyzję (``holder_id`` — patrz ``core.game_clock.clock_holder``).
    Czas jest rozliczany przy każdym commicie stanu (``core.game_clock.settle``), a
    pomiędzy commitami UI dolicza go sam od ``running_since``. Zmienia go WYŁĄCZNIE
    ``core/game_clock.py``.
    """

    model_config = ConfigDict(extra="forbid")

    enabled: bool = False
    # Startowa pula czasu na gracza i dodatek (Fischer) za każdą zakończoną turę.
    initial_ms: int = 0
    increment_ms: int = 0
    # Pozostały czas gracza (rozliczony do ``running_since``). Może zejść poniżej zera —
    # silnik nie karze za przekroczenie, tylko je pokazuje (⚠ ZAŁOŻENIE, RULES.md 58).
    remaining_ms: dict[str, int] = Field(default_factory=dict)
    # Gracz, którego zegar tyka, i rozliczony czas jego bieżącej „tury" (ciągu decyzji).
    holder_id: str | None = None
    holder_turn_ms: int = 0
    # Czas UNIX (s) początku nierozliczonego odcinka; None = zegar stoi (pauza/brak holdera).
    running_since: float | None = None
    paused: bool = False
    # ``active_player_id`` z ostatniego rozliczenia — jego zmiana = koniec tury (dodatek).
    turn_owner_id: str | None = None


class TurnEndWindow(BaseModel):
    """Pauza „tura właśnie się skończyła, następny gracz jeszcze nic nie zrobił” (karty reakcji).

    Ustawiana w ``turn_flow.end_turn``; zerowana przy pierwszej akcji/pasie następnego gracza,
    przy nowej turze i przy zmianie fazy. Na niej opierają się okna „at the end of a player's
    turn” i „at the start of another player's turn” (RULES.md 53.5).

    ``ended_player = None`` = pierwsza tura fazy akcji (``turn_flow.next_phase``): nikt nie
    skończył tury, jest tylko okno „początek tury” pierwszego gracza (RULES.md 54.8).
    """

    model_config = ConfigDict(extra="forbid")

    ended_player: str | None = None
    ended_passed: bool = False
    next_player: str | None = None
    # Held end-of-turn window (T-0863, R31.10): ``TURN/END`` already fired but the turn was NOT
    # handed over yet - ``active_player_id`` is still ``ended_player`` and the hand-over runs
    # when the whole window closes. ``False`` = the classic post-hand-over pause (or the
    # first-turn-of-phase pause with ``ended_player=None``).
    held: bool = False


class ActionDiscardTrace(BaseModel):
    """Ślad ostatnio odrzuconej karty akcji (okno „after a player discards an action card”)."""

    model_config = ConfigDict(extra="forbid")

    player: str
    card: str


class ActionCardReveal(BaseModel):
    """Action cards a player chose to show everyone from their hand (R_action_cards/notes/3).

    Public: everyone sees which cards. ``seq`` grows with every reveal, so two reveals of the
    same cards are two events (Activity feed).
    """

    model_config = ConfigDict(extra="forbid")

    seq: int
    player: str
    cards: list[str]


class RevealedCard(BaseModel):
    """One card of a :class:`CardReveal` and what the engine did with it."""

    model_config = ConfigDict(extra="forbid")

    card: str
    # Exploration deck / card family (``cultural``, ``hazardous``…) - None when not a deck card.
    deck: str | None = None
    # ``relic_fragment`` (gained) | ``discarded`` | ``kept`` | ``returned`` ...
    outcome: str


class CardReveal(BaseModel):
    """Cards the engine revealed face up and resolved on its own (``core.card_reveal``).

    Public: everyone sees which cards and what happened to each (Archaeological Expedition: the
    top 3 exploration cards - fragments gained, the rest discarded). ``seq`` grows with every
    reveal so two identical reveals are two events (Activity feed + on-screen reveal banner).
    """

    model_config = ConfigDict(extra="forbid")

    seq: int
    player: str
    # The component that revealed them as ``<kind>:<id>`` (``action_card:arch_expedition``…).
    source: str | None = None
    cards: list[RevealedCard] = Field(default_factory=list)


class AgendaPlacement(BaseModel):
    """Public record of a Politics peek-and-place (R_politics/notes/2.1).

    Everyone sees which pile each viewed agenda card went to, but NOT the cards' identities
    (R_politics/notes/2): ``piles`` holds one ``"top"`` / ``"bottom"`` entry per viewed card,
    in the placement order, never a card id. ``seq`` grows with every placement so two
    placements of the same shape are two events (Activity feed).
    """

    model_config = ConfigDict(extra="forbid")

    seq: int
    owner_id: str
    piles: list[str] = Field(default_factory=list)


class TransactionTable(BaseModel):
    """Stół transakcji pary graczy (RULES.md 47.1c).

    ``sides[gracz]`` = strona tego gracza (pola ``TransactionSide``); obie strony mogą edytować
    obie kolumny. ``ready`` = kto potwierdził obecny stan stołu (każda zmiana zawartości go
    zeruje). Zawartość znają tylko strony; publicznie widać samą parę i ``stamp`` (licznik
    zmieniający się przy każdej edycji, bez żadnej treści - nie hashuje zawartości).
    """

    model_config = ConfigDict(extra="forbid")

    opener: str
    partner: str
    sides: dict[str, dict[str, Any]] = Field(default_factory=dict)
    ready: list[str] = Field(default_factory=list)
    # Stół otwarty sam po uzupełnieniu commodities z umowy Trade (wash, RULES.md 47.4).
    prefilled: bool = False
    # Public revision counter (T-0864): changes on every edit, carries no table content.
    stamp: int = 0


class TradeDeal(BaseModel):
    """Umowa z kroku 3 Trade czekająca na uzupełnienie commodities wskazanego (RULES.md 47.4).

    ``holder_side`` / ``player_side`` = odroczone komponenty stron; ``wash`` = obietnica „wash −N”
    wskazanego (None = bez wash). Po uzupełnieniu silnik otwiera stół wstępnie wypełniony.
    """

    model_config = ConfigDict(extra="forbid")

    holder: str
    holder_side: dict[str, Any] = Field(default_factory=dict)
    player_side: dict[str, Any] = Field(default_factory=dict)
    wash: int | None = None


class PromiseTerms(BaseModel):
    """What one promise says (RULES.md 47.9): own text and / or debt tokens per kind (47.3)."""

    model_config = ConfigDict(extra="forbid")

    text: str = ""
    tg: int = 0
    commodities: int = 0


class Promise(PromiseTerms):
    """A promise card ``giver`` -> ``holder`` (``core/promises.py``); remembered, not enforced."""

    id: int
    giver: str
    holder: str
    private: bool = False
    state: Literal["open", "kept", "broken"] = "open"
    # Debt tokens per kind already returned by hand while it was open (``debt.take_tokens``).
    paid: dict[str, int] = Field(default_factory=dict)
    # Private and broken: the holder showed the text (never the amounts) to the table.
    revealed: bool = False
    # Projections only: this viewer may not see the content.
    hidden: bool = False


class ProposalSide(BaseModel):
    """What one player gives in a proposal: ``TransactionSide`` fields and promises."""

    model_config = ConfigDict(extra="forbid")

    components: dict[str, Any] = Field(default_factory=dict)
    promises: list[PromiseTerms] = Field(default_factory=list)


class Proposal(BaseModel):
    """A chat proposal (RULES.md 47.9, ``core/proposals.py``); ``id`` = ``seq`` of its message."""

    model_config = ConfigDict(extra="forbid")

    id: int
    author: str
    recipient: str
    private: bool = False
    give: ProposalSide = Field(default_factory=ProposalSide)
    get: ProposalSide = Field(default_factory=ProposalSide)
    state: Literal["open", "agreed", "declined", "changed"] = "open"
    # The proposal this one answers (Change); it may be gone from the state already
    # (``proposals.forget_old``).
    replaces: int | None = None


def _without(data: Any, *retired: str) -> Any:
    """Raw model input without fields that no longer exist (saves of older versions)."""
    if isinstance(data, dict) and any(key in data for key in retired):
        return {key: value for key, value in data.items() if key not in retired}
    return data


class AnnouncedChoice(BaseModel):
    """One announced choice of a held card that is not a plain target (T-0901 attempt 2).

    ``kind`` names what the choice means (``outcome``, ``strategy``, ``trait``,
    ``technology``, ``fragment``, ``dice``, ``pool``, ``number``) and ``text`` is
    its readable, backend-resolved meaning (a predicted outcome's name, a strategy
    card's name, a technology's name...) - never a raw id or a bare number.
    """

    model_config = ConfigDict(extra="forbid")

    kind: str
    text: str


class WindowFacts(BaseModel):
    """Public facts of the event behind a reaction window (T-0886, T-0901).

    Data, not a sentence (the frontend builds the sentence): every field is
    visible on the board to every player - a player id of a seated player, a
    system position on the board, a planet name, a unit base type, a card or
    agenda id, hit counts from the public combat state. Two builders fill it:
    ``core/reaction_pause.window_facts`` (the event behind a pause, and the
    window a reaction card was played in) and ``core/card_hold._held_facts``
    (the Sabotage window: the window facts overlaid with every choice the
    player of the held card had to announce). A point without extra facts
    keeps its label. Defaults keep old saves loading (a missing ``facts``
    means "label only").

    The singular fields are the headline of their lists: ``system``,
    ``planet`` and ``target`` are the first entry of ``systems``, ``planets``
    and ``players`` (falling back to the event window's own system/planet -
    never its target); ``card`` is the held card's id in a Sabotage window
    (targeted components live in ``cards``).
    """

    model_config = ConfigDict(extra="forbid")

    actor: str | None = None
    target: str | None = None
    attacker: str | None = None
    defender: str | None = None
    system: str | None = None  # board position key
    planet: str | None = None  # catalogue planet name, resolved from its id
    units: list[str] = Field(default_factory=list)  # unit base types
    hits: int | None = None  # hits of the window's subject (hits-to-assign points)
    hits_by: dict[str, int] = Field(default_factory=dict)  # per side, public combat state
    hits_left: int | None = None  # hits the subject still has to assign (Sustain windows)
    card: str | None = None  # agenda / card / technology id
    kind: str | None = None  # combat kind, ability kind or phase name
    # Announced choices of a held card (T-0901, R53 53.6): every target the
    # player of the card had to announce before Sabotage, as data. Built in
    # ``core/card_hold.py`` from the values the card's own inputs offer; a
    # technology merely to be researched never enters any of these.
    systems: list[str] = Field(default_factory=list)  # board positions announced
    planets: list[str] = Field(default_factory=list)  # catalogue planet names announced
    players: list[str] = Field(default_factory=list)  # other seated players announced
    cards: list[str] = Field(default_factory=list)  # targeted agenda / action card ids
    amount: int | None = None  # value of a variable cost announced on play
    # Other announced choices, each with its meaning (attempt 2).
    announced: list[AnnouncedChoice] = Field(default_factory=list)


class WindowResult(BaseModel):
    """Public outcome of the last closed reaction window (T-0886), for the
    short "how it ended" notice. Written only at the close, from public
    facts: who played in the window (their play is public), or the held
    card and whether it was cancelled or resolved. ``seq`` grows per close
    so a client fires the notice once per window. Default ``None`` on the
    state keeps old saves loading.
    """

    model_config = ConfigDict(extra="forbid")

    seq: int = 0
    kind: str  # "pause" | "sabotage"
    window_key: str | None = None  # pause key (queued-play amendment matches on it)
    label: str | None = None
    card_id: str | None = None
    played_by: list[str] = Field(default_factory=list)
    cancelled: bool | None = None  # sabotage windows: True = cancelled, False = resolved


class HeldCounter(BaseModel):
    """Sabotage zagrane na kartę czekającą w ``HeldPlay``, które samo czeka, bo ktoś może je
    anulować bez karty (Instinct Training - F_xxcha: „may cancel a Sabotage”; RULES.md 62.9).

    ``eligible``/``passed`` okna anulowanej karty zachowane, by po anulowaniu Sabotage wróciło
    zwykłe okno tej karty (kolejna Sabotage wciąż możliwa).
    """

    model_config = ConfigDict(extra="forbid")

    player_id: str
    card_id: str
    params: dict[str, Any] = Field(default_factory=dict)
    window: dict[str, Any] | None = None
    held_eligible: list[str] = Field(default_factory=list)
    held_passed: list[str] = Field(default_factory=list)


class HeldPlay(BaseModel):
    """Zagrana karta akcji CZEKAJĄCA na ewentualną reakcję Sabotage (RULES.md 53.6).

    Karta leży jawnie na stole (wyszła z ręki), a jej efekt jeszcze się NIE wykonał. Okno kończy się
    pasami wszystkich uprawnionych, upływem czasu albo anulowaniem. ``opened_at`` to czas serwera
    (s epoch) podany przez router - silnik sam zegara nie czyta (``core/card_hold.py``).
    """

    model_config = ConfigDict(extra="forbid")

    player_id: str
    card_id: str
    params: dict[str, Any] = Field(default_factory=dict)
    opened_at: float
    # Inni gracze z >=1 kartą akcji w ręce w chwili zagrania (kto może zagrać Sabotage / spasować).
    eligible: list[str] = Field(default_factory=list)
    passed: list[str] = Field(default_factory=list)
    # Czy to karta okna ACTION (akcja komponentu, po efekcie odpala się "po akcji") czy reakcja.
    is_action: bool = True
    # Okno, na które reaguje karta reakcji (``OpenWindow.as_dict()``); None dla kart ACTION.
    window: dict[str, Any] | None = None
    # The longest time the window may last in s (RULES.md 54.11), "More time" included. Public.
    seconds: float = 20.0
    # Kto poprosił o więcej czasu (prywatne - projekcja zostawia tylko patrzącego).
    extended_by: list[str] = Field(default_factory=list)
    # Uprawnieni, których okno DOTYCZY wg informacji jawnej (RULES.md 54.12, „only when involved”).
    involved: list[str] = Field(default_factory=list)
    # Sabotage na tę kartę czekające na ewentualne Instinct Training (``None`` = brak).
    counter: HeldCounter | None = None
    # Who clicked Pass themselves (``passed`` also holds the engine's passes) and the secret close
    # moment in s after opening, None = no time limit (RULES.md 54.11). PRIVATE (redacted).
    answered: list[str] = Field(default_factory=list)
    closes_after: float | None = None
    # How many times a waiting Sabotage was cancelled and this window restored (54.11): the
    # client's window identity includes it, so automatic "More time" asks again for the fresh
    # window. The server release key (``hold_key``) does not use it.
    restores: int = 0
    # T-0353 attempt 2: key of the protective pause this hold was born from (a queued play
    # resolving into the hold). ``card_hold.resolve`` forgets it from ``reaction_pause_seen``
    # once the effect lands, so the post-resolution pause can open. SERVER-ONLY bookkeeping
    # (like the queue's seq/chain): projections clear it. None for ordinary holds / old saves.
    queued_pause_key: str | None = None
    # Public facts of the reaction that opened this hold (T-0886; None = label only).
    facts: WindowFacts | None = None

    @model_validator(mode="before")
    @classmethod
    def _drop_retired(cls, data: Any) -> Any:
        """Old saves: the frozen clock and the per-player auto-pass moments (54.11)."""
        return _without(data, "frozen_at", "frozen_by", "auto_pass_at")


class ReactionPause(BaseModel):
    """Pauza ochronna w kluczowym oknie reakcji (RULES.md 43.4 pkt 4, 54.10; czas: 54.11).

    Otwiera ją ``core/reaction_pause.sync`` po zatwierdzonym kroku, gdy pojawi się kluczowe okno
    (ogłoszona akcja strategiczna, ujawniona agenda, wygrana walka, Sustain Damage), a z informacji
    JAWNEJ wynika, że ktoś może zareagować. Uprawnieni = gracze z >=1 kartą akcji, którzy mogą być
    właściwą stroną okna. Kończy się pasami wszystkich uprawnionych albo upływem czasu.
    """

    model_config = ConfigDict(extra="forbid")

    key: str  # klucz okna (runda + zdarzenie + kontekst) - to samo okno nie pauzuje drugi raz
    event: str
    moment: str
    label: str  # angielska etykieta okna (``timing_view.label``)
    subject: str | None = None
    # Strategic action declaration only: the initiative of the strategy card played and who
    # played it, so the banner can name both and show the card's abilities. ``strategy_ability``
    # is ``"primary"`` or ``"secondary"``; for a secondary, ``played_by`` is the follower and
    # ``card_owner`` the holder of the card (T-0484). Defaults keep old saves loading.
    strategy_card: int | None = None
    played_by: str | None = None
    strategy_ability: str | None = None
    card_owner: str | None = None
    opened_at: float
    eligible: list[str] = Field(default_factory=list)
    # Kto nie reaguje (pas ręczny albo auto-pas silnika, RULES.md 54.11) - PRYWATNE: projekcja
    # zostawia tylko patrzącego, bo lista zdradzałaby, kto ma kartę.
    passed: list[str] = Field(default_factory=list)
    # Eligible players who PLAYED a card while this pause was open (T-0333): the settled-close
    # grouped pass record never lists them (their play has its own feed entry), in either
    # order (pass-then-play or play-then-pass). Window-scoped: lives and dies with the pause.
    # PRIVATE like ``passed`` — the projection redacts it; only the close record reads it.
    played: list[str] = Field(default_factory=list)
    # The longest time the window may last in s (RULES.md 54.11), "More time" included. Public.
    seconds: float = 20.0
    extended_by: list[str] = Field(default_factory=list)
    # Uprawnieni, których okno DOTYCZY wg informacji jawnej (RULES.md 54.12, „only when involved”).
    involved: list[str] = Field(default_factory=list)
    # PRIVATE, see ``HeldPlay.answered``.
    answered: list[str] = Field(default_factory=list)
    closes_after: float | None = None
    # Public facts of the event behind this pause (T-0886; None = label only).
    facts: WindowFacts | None = None
    # T-0906 attempt 2 (54.17): eligible players whose ``answered`` mark came from QUEUEING a
    # play in this pause (``queued_plays.mark_answered``), not from a real Pass. A take back
    # undoes only that mark; a real Pass (or an engine pass) stands as a decline. PRIVATE
    # like ``passed`` - projections keep at most the viewer's own id. Default keeps old saves.
    queued_answered: list[str] = Field(default_factory=list)
    # T-0906 (54.17): this pause reopened the same window after a play resolved in it.
    # ``reopened_after_*`` names that PUBLIC play (player/item/kind as queued); the 6 s
    # close-moment floor keys only on ``reopened``. Defaults keep old saves loading.
    reopened: bool = False
    reopened_after_player_id: str | None = None
    reopened_after_card_id: str | None = None
    reopened_after_kind: str = ""

    @model_validator(mode="before")
    @classmethod
    def _drop_retired(cls, data: Any) -> Any:
        """Old saves: the per-player auto-pass moments (54.11)."""
        return _without(data, "auto_pass_at")


class QueuedPlay(BaseModel):
    """A play submitted during a protective reaction pause, resolved after it ends (RULES.md 54.17).

    Lives on ``GameState`` (NOT inside ``ReactionPause``) so it survives the pause ending: the
    pause releases, ``queued_plays.resolve_next`` resolves one play in rule order, then a fresh
    pause opens for the same window. The card/note stays in its owner's hand meanwhile (reserved:
    excluded from playability, discards, hand-limit choices, transactions and Hold candidates).
    ``item_id`` = action card id / promissory note id / ``"<kind>:<component>"`` for a faction
    component. PRIVATE: projections keep only the owner's own entries.
    """

    model_config = ConfigDict(extra="forbid")

    player_id: str
    kind: str  # "action_card" | "promissory" | "component"
    item_id: str
    params: dict[str, Any] = Field(default_factory=dict)
    # Key of the protective pause whose windows this play targets (``ReactionPause.key``).
    window_key: str
    event: str
    moment: str
    seq: int
    # Per-player resolution ordinal inside the current queue chain (R_abilities interleave,
    # RULES.md 54.17): 0 for a player's first queued play of the chain, 1 for a play queued in a
    # later pause after their first one resolved, and so on (see ``core/queued_plays.py``).
    ordinal: int = 0
    # T-0353 attempt 2: an Action card queued from the Dok 'N Pic Salvage Yard stays on the
    # yard until resolution borrows it (a returned play never leaves the yard). Set server-side
    # at queue time - never from client params. False for hand plays / old saves.
    from_yard: bool = False


class WindowReopen(BaseModel):
    """A resolved play whose window is about to reopen (T-0906, RULES.md 54.17).

    Server-only bookkeeping between the resolution (``queued_plays.resolve_next`` /
    ``card_hold._drop_queued_pause_key``) and the ``reaction_pause.sync`` that opens the
    reopened pause in the same settle: ``sync`` consumes the marker matching its window
    key, stamps the pause's public ``reopened_after_*`` fields and draws the 6 s floor.
    The play named is public (it just resolved), but projections clear the marker itself
    (``visibility._clear_queue_bookkeeping``) so a stale marker never reaches a client.
    """

    model_config = ConfigDict(extra="forbid")

    key: str
    player_id: str | None = None
    card_id: str | None = None
    kind: str = ""


class SituationChange(BaseModel):
    """A notable public move that cancels "unless something changes" pre-passes (RULES.md 54.13)."""

    model_config = ConfigDict(extra="forbid")

    seq: int
    actor: str
    reason: str


class QueuedSecondary(BaseModel):
    """A strategy card secondary decision queued ahead of the player's turn (RULES.md 30.13).

    Applied in the legal (clockwise) order when the secondary window reaches the player; dropped
    (the player is asked normally) when it is no longer legal. The decision is PRIVATE until it
    resolves - the projection keeps only the fact that something is queued (``hidden``).
    """

    model_config = ConfigDict(extra="forbid")

    initiative: int
    execute: bool = False
    payload: dict[str, Any] = Field(default_factory=dict)
    hidden: bool = False


class BoostOffer(BaseModel):
    """A cooperative effect another player could use for a beneficiary RIGHT NOW (RULES.md 54.15).

    Created instead of a blocking offer when a "pull" hook fires on another player's event
    (``cooperative.intercept``). It lives until the game moves on (``cooperative.prune``); a
    beneficiary requests it (``cooperative.request``), which turns it into a normal offer.
    """

    model_config = ConfigDict(extra="forbid")

    id: str
    owner: str
    covers: str
    beneficiaries: list[str] = Field(default_factory=list)
    hook_seq: int
    # Stable hook identity (T-0486); None only in saves from older code (fall back to hook_seq).
    hook_id: str | None = None
    event: str
    moment: str
    ctx: dict[str, Any] = Field(default_factory=dict)
    label: str = ""


class BonusTurn(BaseModel):
    """Dodatkowa akcja gracza, który już spasował (Puppets on a String), poza kolejką tur.

    Po jej zakończeniu ``end_turn`` przywraca spasowanie i oddaje turę ``resume_player``
    (ten, który miał zacząć turę), z oknem pauzy sprzed bonusu (``resume_window``).
    """

    model_config = ConfigDict(extra="forbid")

    player: str
    resume_player: str | None = None
    resume_window: TurnEndWindow | None = None
    # Puppets on a String only: the action "is not considered the turn" of the player
    # (C_action_cards/puppets-on-a-string/2) - no transactions, Minister of Peace cannot end it.
    # Jupiter Brain's extra action is a normal part of the player's turn (user decision
    # 2026-11-26, RULES.md 53.10).
    not_a_turn: bool = False


class EliminatedPlayer(BaseModel):
    """Gracz wyeliminowany (R_elimination): nie jest już częścią gry, zostaje tylko ślad.

    Jego system domowy nadal jest systemem domowym (R_elimination, Notes) - ``home_position``.
    ``unlocked_commanders`` = commanders that were unlocked when the player left: they stay in
    play for a faction that holds the player's command token (Imperia, R_elimination 10.6).
    """

    model_config = ConfigDict(extra="forbid")

    player_id: str
    faction: str | None = None
    color: str | None = None
    display_name: str = ""
    home_position: str | None = None
    round_number: int = 0
    unlocked_commanders: list[str] = Field(default_factory=list)


class MoveCargo(BaseModel):
    """Ground forces / fighters carried by a fleet in one ``MoveRecord``."""

    model_config = ConfigDict(extra="forbid")

    base_type: str
    count: int
    from_zone: str = "space"
    from_position: str


class MoveLoss(BaseModel):
    """Units of one ``MoveRecord`` removed by a gravity rift roll on the way (R_gravity_rift):
    a ship that rolled 1-3, or cargo it was carrying. ``at`` = the rift system they were lost
    in, so the replay can draw them being swallowed there (presentation only)."""

    model_config = ConfigDict(extra="forbid")

    base_type: str
    count: int
    at: str


class MoveRecord(BaseModel):
    """The last confirmed fleet move of the current tactical action (presentation only).

    Rules never read it, with one exception: the PAX Claire Gibson landing offer needs the cargo
    list of the move that just happened (it may land only the infantry those ships carried). It
    otherwise exists so the Activity feed (and, through it, every client) can replay the physical
    flight - ordered route, wormhole jumps, anomalies, carried cargo.
    """

    model_config = ConfigDict(extra="forbid")

    player_id: str
    route: list[str]
    # One entry per route segment: ``lane`` (adjacent) or the link kind that jumped it
    # (``wormhole`` / ``portal`` / ``jump`` for hook-granted adjacency).
    hops: list[str] = Field(default_factory=list)
    # Position -> anomaly names (GRAVITY_RIFT, NEBULA, ...) for systems on the route.
    anomalies: dict[str, list[str]] = Field(default_factory=dict)
    ships: dict[str, int] = Field(default_factory=dict)
    cargo: list[MoveCargo] = Field(default_factory=list)
    # Ships / cargo a gravity rift removed on the way (not part of ``ships`` / ``cargo``).
    lost: list[MoveLoss] = Field(default_factory=list)
    # Base types of ships that used the one-ship Gravity Drive bonus on this move (presentation:
    # the replay shows their gravity field).
    boosted: list[str] = Field(default_factory=list)


class GameState(BaseModel):
    """Pełny, serializowalny stan gry."""

    model_config = ConfigDict(extra="forbid")

    @model_validator(mode="before")
    @classmethod
    def _drop_retired(cls, data: Any) -> Any:
        """Old saves: the reaction window settings that no longer exist (RULES.md 54.11)."""
        return _without(
            data, "reaction_window_seconds", "strategy_reaction_seconds",
            "quick_reaction_windows", "reaction_jitter_seconds",
        )

    round_number: int = 1
    phase: Phase = Phase.STRATEGY
    active_player_id: str | None = None
    # Mówca (speaker) — zaczyna wybór kart strategii; None dopóki nieustalony.
    speaker_id: str | None = None
    # Kolejność zasiadania graczy przy stole (player_id), zgodnie z ruchem
    # wskazówek zegara. Ustalana przy nowej grze (kolejność podanych graczy).
    # Z niej wynika SPEAKER ORDER (rotacja zaczynająca się od ``speaker_id``),
    # używany w fazie strategii przy wyborze kart (RULES.md 24). Faza akcji
    # używa INICJATYWY kart (RULES.md 9), nie tej kolejności.
    seating_order: list[str] = Field(default_factory=list)
    # Gracze wyeliminowani (R_elimination, ``core/elimination.py``): usunięci z ``players``
    # i ``seating_order``; liczba graczy na start gry = ``players`` + ta lista (RULES.md 13).
    eliminated_players: list[EliminatedPlayer] = Field(default_factory=list)

    # Akcja taktyczna (E3). ``active_system`` = pozycja aktualnie aktywowanego
    # systemu (odpowiednik ``Game.activeSystem``); ``tactical_step`` = bieżący krok
    # maszyny stanów (None = brak trwającej akcji taktycznej). Oba czyszczone po
    # zakończeniu akcji. Aplikacja prowadzi kroki, ale nie waliduje reguł.
    active_system: str | None = None
    tactical_step: TacticalStep | None = None
    # The system activated during the CURRENT turn (stays after the tactical action ends; cleared
    # when the next turn starts) - "the active system" at the end of a turn (Mercer, RULES 62.21).
    turn_active_system: str | None = None
    # Ile jednostek wyprodukowano już w TEJ akcji taktycznej (limit PRODUCTION jest
    # wspólny dla całego kroku, nie per zamówienie — RULES.md 33.3). Zerowane przy
    # aktywacji i zakończeniu akcji.
    production_used: int = 0
    # Czy w tej akcji taktycznej zużyto już „+1 do ruchu dla jednego statku" (Gravity Drive,
    # RULES.md 55.6). Zerowane przy aktywacji i zakończeniu akcji.
    gravity_drive_used: bool = False
    # Czy w tej akcji taktycznej zużyto już „+1 do ruchu dla jednego statku" z Ionian Fuel
    # Refinery (Tempesta, RULES.md 60). Osobne od Gravity Drive; zerowane jak ono.
    tempesta_used: bool = False
    # Czy zużyto „+1 do ruchu jednego statku” z przełomu Imperator (Winnu, RULES.md 62.7).
    # Osobne od Gravity Drive (decyzja użytkownika: premie mogą trafić na różne statki).
    imperator_used: bool = False
    # Czy w tej akcji taktycznej poruszono już jakiś statek (okno „po aktywacji systemu” kart
    # reakcji zamyka się z pierwszym ruchem). Zerowane przy aktywacji i zakończeniu akcji.
    tactical_moved: bool = False
    # Every ship moved so far in this tactical action was lost before reaching the active system
    # (gravity rift): no ships "moved into" it, so SHIPS_MOVED/AFTER stays closed
    # (C_action_cards/experimental-battlestation/3.3). Reset like ``tactical_moved``.
    tactical_none_arrived: bool = False
    # Last confirmed fleet move of this action (route/cargo, so clients can replay the flight).
    # Presentation only - rules never read it. Cleared on activation and at the end of the action.
    last_move: MoveRecord | None = None
    # Czy krok INVASION tej akcji taktycznej został już rozstrzygnięty i zamknięty (RULES.md
    # 40.1: inwazja to JEDEN krok akcji - po zamknięciu nie otwiera się ponownie).
    # Zerowane przy aktywacji i zakończeniu akcji.
    invasion_resolved: bool = False

    # Systemy z Ion Storm, przez których wormhole przeszły statki w tej akcji (flip na końcu
    # kroku ruchu / odwrotu, R: C_exploration_cards). Zerowane przy aktywacji i końcu akcji.
    ion_storm_used: list[str] = Field(default_factory=list)

    # Przejściowy znacznik „kto niszczy jednostki": ustawiany tylko na czas efektu, który niszczy
    # WŁASNE jednostki (Crown of Thalnos), żeby cele typu Destroy Their Greatest Ship nie
    # przypisały zasługi przeciwnikowi. Poza takim efektem ``None``. Also set by effects that
    # destroy units outside a combat roll (Van Hauge, Direct Hit against Space Cannon hits), so
    # Turn Their Fleets to Dust Ω credits their owner (C_objectives ttfd-omega 2, 2.1, 3).
    destroyed_by: str | None = None

    # Właściciele notek, które aktywny gracz miał w strefie gry na starcie akcji taktycznej
    # (tajny cel Betray a Friend, ``core/objective_events.py``). Zerowane z akcją taktyczną.
    tactical_pn_owners: list[str] = Field(default_factory=list)

    # Trwałe ślady dla okien kart reakcji (RULES.md 53.5.e): pauza po końcu tury, strony ostatniej
    # transakcji, ostatnio odrzucona karta akcji i dodatkowa tura spasowanego gracza. Zerowane
    # przy kolejnej akcji dowolnego gracza (``action_budget.register_action``) i nowej turze.
    turn_end_window: TurnEndWindow | None = None
    last_transaction: list[str] = Field(default_factory=list)
    # Public placement of the two agenda cards viewed by Politics (R_politics/notes/2.1):
    # which pile each went to, with no card identities (``AgendaPlacement``).
    agenda_placement: AgendaPlacement | None = None
    # Stoły transakcji (RULES.md 47.1b) — najwyżej jeden na parę graczy.
    transaction_tables: list[TransactionTable] = Field(default_factory=list)
    # Next public table stamp handed to a newly opened table (T-0864): monotonic across a
    # close/reopen so a delayed Ready from the old table can never match; carries no content.
    table_stamp_seq: int = -1
    # Requests one seat made of another this round (RULES.md 65.9, ``core.asks``): public and
    # read ONLY by the bot generator (a request repeated by a bot seat is asked at most once a
    # round). Written by the central places that make such a request; rules never read it.
    asks: list[AskRecord] = Field(default_factory=list)
    # Umowy Trade czekające na uzupełnienie commodities wskazanego: {gracz: umowa} (RULES.md 47.4).
    trade_deals: dict[str, TradeDeal] = Field(default_factory=dict)
    last_action_discard: ActionDiscardTrace | None = None
    # Last voluntary reveal of action cards from a hand (public; R_action_cards/notes/3).
    action_card_reveal: ActionCardReveal | None = None
    # Last engine-resolved public reveal of cards (``core.card_reveal``; Activity + banner).
    card_reveal: CardReveal | None = None
    # Kto uzupełnił commodities od ostatniej akcji (okno Trade Agreement, RULES.md 61.2).
    last_replenished: list[str] = Field(default_factory=list)
    # Replenish serial per player (``economy.replenish_commodities``): every replenishment is its
    # own "when ... replenishes" window and protective pause (RULES.md 61.2, 54.10).
    replenish_seq: dict[str, int] = Field(default_factory=dict)
    # Badania od ostatniej akcji: ``{player, technology}`` (okno Research Agreement, RULES.md 62.3).
    last_research: list[dict[str, str]] = Field(default_factory=list)
    # Ostatnia zapłata zasobami za badanie (``technology.pay_research``): gracz, koszt, planety, TG,
    # ``reduced`` - okno Doctor Sucaban / commandera Deepwrought po zapłacie (RULES.md 62.3).
    last_research_payment: dict[str, Any] | None = None
    # Notatki o zdolnościach stosowanych automatycznie (feed + powiadomienia, ``ability_notes``).
    # `position` (RULES.md 64.5) = system, w którym efekt dzieje się na planszy; jawne.
    # `units` = base types with counts of the units the effect placed (`{"destroyer": 1}`).
    ability_notes: list[dict[str, Any]] = Field(default_factory=list)
    ability_note_seq: int = 0
    bonus_turn: BonusTurn | None = None
    # An effect ended the active player's turn (Nullification Field, Minister of Peace) while
    # something still had to resolve - e.g. the rest of Warfare (R_warfare/notes/2): no further
    # action is allowed, only End turn. Managed by ``action_budget`` (reset at a new turn).
    turn_ended_early: bool = False
    # Ślad zmian kontroli planet w TEJ akcji taktycznej (karty reakcji Infiltrate / Reparations):
    # wpisy ``{"planet", "position", "player" (nowy kontroler), "previous" (poprzedni | None)}``,
    # przy inwazji także ``"destroyed": {gracz: {typ: n}}`` - cudze struktury zniszczone przy
    # przejęciu (R_invasion), które Infiltrate wymienia „when you gain control”.
    # Dopisuje ``control.set_planet_control``; zerowane przy aktywacji i zakończeniu akcji.
    control_changes: list[dict[str, Any]] = Field(default_factory=list)
    # Co wyprodukowano w tej akcji i gdzie: strefa ("space"/id planety) → typ → sztuki.
    # Potrzebne, bo (1) osobne zdolności PRODUCTION mają ograniczenia typów (Arborec: dok nie
    # produkuje piechoty), (2) świeżo wyprodukowane jednostki NIE dokładają PRODUCTION w tym
    # samym kroku (np. piechota Arborec).
    # Card-grant placements ("produce", not "use PRODUCTION") use a "grant:<zone>" key here:
    # skipped by used_by_type / produced_anywhere, still subtracted as fresh by producers.
    production_placed: dict[str, dict[str, int]] = Field(default_factory=dict)
    # Jednostki wyprodukowane w systemie SĄSIEDNIM przez PAX Integrated Economy: pozycja → strefa
    # ("space"/id planety) → typ → sztuki. Osobno, bo ``production_placed`` jest kluczowane strefą
    # produkcji (``producers`` czyta z niego świeże jednostki). Czytane przez ``used_by_type`` i
    # liczniki darmowych małych jednostek; zerowane razem z ``production_placed``.
    production_adjacent: dict[str, dict[str, dict[str, int]]] = Field(default_factory=dict)
    # Otwarte okno czasowe (timing window) — None, gdy żadne nie trwa. Trzyma kolejkę
    # graczy reagujących po kolei (secondary kart strategii, przypisanie strat w walce,
    # space cannon, reakcje „when/after"). Jedno pojęcie dla całej interakcji między
    # graczami (RULES.md 29.2). Mechanika: ``core/timing.py``.
    pending_window: TimingWindow | None = None
    # Okno przerwane przez okno limitu (FLEET_POOL / CAPACITY): limity sprawdzamy NATYCHMIAST,
    # także w trakcie innego okna (RULES.md 42.1). ``timing.close_window`` przywraca je po
    # usunięciu nadwyżki.
    suspended_window: TimingWindow | None = None
    # Efekty trwałe z czasem trwania i opcjonalne reakcje czekające na decyzję (RULES.md 54).
    active_effects: list[ActiveEffect] = Field(default_factory=list)
    pending_offers: list[PendingOffer] = Field(default_factory=list)
    # Offers DECLINED in the open REACTION window: they come back when another player resolves an
    # ability in that window (R_abilities notes/8.4); dropped when the window closes.
    declined_offers: list[PendingOffer] = Field(default_factory=list)
    effect_seq: int = 0
    # Trwające wieloetapowe PRIMARY karty strategii (wybory aktywnego gracza) — None, gdy
    # brak. Blokuje End turn i inne akcje do czasu rozstrzygnięcia (RULES.md 30.5).
    pending_strategy: StrategyResolution | None = None
    # Active player to restore when a strategy primary resolved OUTSIDE the action phase
    # (PAX Galactic Crisis Pact Warfare, RULES.md 51.9, T-0718) finishes or is cancelled.
    # None = no switch in progress. Default None keeps older saves loading unchanged.
    strategy_restore_active: str | None = None
    # Zagrana karta akcji czekająca na ewentualne Sabotage (``core/card_hold.py``, RULES.md 53.6).
    held_play: HeldPlay | None = None
    # Pauza ochronna w kluczowym oknie reakcji (``core/reaction_pause.py``, RULES.md 54.10) i klucze
    # okien, które już miały pauzę (ostatnie kilkanaście; to samo okno nie pauzuje ponownie).
    reaction_pause: ReactionPause | None = None
    reaction_pause_seen: list[str] = Field(default_factory=list)
    # Plays submitted during a protective pause, resolved after it in rule order (RULES.md 54.17,
    # ``core/queued_plays.py``). At most one pending entry per player (user decision 2026-12-11).
    # PRIVATE like the hands: projections keep only the viewer's own entries.
    queued_plays: list[QueuedPlay] = Field(default_factory=list)
    queued_play_seq: int = 0
    # Interleave bookkeeping for the queue chain (RULES.md 54.17, ``core/queued_plays.py``):
    # the window key of the chain being drained (its oldest pending window) and, per player, how
    # many queued plays have RESOLVED in this chain. Reset when the chain's window drains or the
    # queue empties; a play queued afterwards starts at ordinal 0 of the new chain.
    queued_play_chain: str = ""
    queued_play_passes: dict[str, int] = Field(default_factory=dict)
    # T-0353 attempt 4: window key of the most recently released Sabotage hold that was born
    # from a queued play (dropped from ``reaction_pause_seen`` at release). The drain reads
    # and clears it to open that window's post-effect pause before resolving newer entries.
    # Server-only bookkeeping, like the chain above; "" except between the release commit
    # and its settle. Default for old saves.
    released_hold_window_key: str = ""
    # T-0906: the public play after which a pause window is reopening, set by the resolver
    # and consumed by ``reaction_pause.sync`` in the same settle (see ``WindowReopen``).
    # Server-only; ``None`` except between a resolution and its reopened pause.
    pending_window_reopen: WindowReopen | None = None
    # Notable moves by players (RULES.md 54.13, ``reaction_prefs.note_change``): the last few,
    # with a running sequence number. "Unless something changes" pre-passes compare against it.
    situation_seq: int = 0
    situation_log: list[SituationChange] = Field(default_factory=list)
    # Queued strategy card secondary decisions: player_id -> decision (RULES.md 30.13).
    secondary_queue: dict[str, QueuedSecondary] = Field(default_factory=dict)
    # Cooperative effects available on request right now (RULES.md 54.15, ``core/cooperative``).
    boosts: list[BoostOffer] = Field(default_factory=list)
    # Ślad Sustain Damage poza walką (Space Cannon Offense): ``{player, base_type, count, by,
    # position}`` - okno Direct Hit trwa do następnego kroku Space Cannon (RULES.md 53.5.c).
    sustain_trace: list[dict[str, Any]] = Field(default_factory=list)
    # Outcome of the most recently closed reaction window (T-0886): public
    # facts for the client's "how it ended" notice. ``window_result_seq``
    # counts closes (the result's own ``seq`` mirrors it).
    window_result: WindowResult | None = None
    window_result_seq: int = 0

    @field_validator("sustain_trace", mode="after")
    @classmethod
    def _validate_sustain_trace(
        cls, value: list[dict[str, Any]]
    ) -> list[dict[str, Any]]:
        """Refuse a malformed sustain record at ingestion (save load, ``PUT /state``).

        Readers index the keys directly (``reactions_combat``), so a record without them
        must fail here with a readable error instead of a 500 on every later request.
        """
        for index, record in enumerate(value):
            for key in ("player", "base_type", "by", "position"):
                if key not in record:
                    raise ValueError(
                        f"sustain_trace record {index} is missing required key {key!r}"
                    )
                if not isinstance(record[key], str):
                    raise ValueError(
                        f"sustain_trace record {index} key {key!r} must be a string"
                    )
            if "count" not in record:
                raise ValueError(
                    f"sustain_trace record {index} is missing required key 'count'"
                )
            count = record["count"]
            if isinstance(count, bool) or not isinstance(count, int) or count <= 0:
                raise ValueError(
                    f"sustain_trace record {index} key 'count' must be a positive integer"
                )
        return value
    # Generator losowy silnika (rzuty kośćmi — ``core/dice.py``). ``rng_seed`` = 0 oznacza
    # „jeszcze nie zasiane": pierwszy rzut losuje ziarno i zapisuje je w stanie. Ziarno +
    # licznik są częścią stanu, więc Undo/Redo i powtórka migawki dają TE SAME wyniki.
    rng_seed: int = 0
    rng_counter: int = 0
    # Ostatni rzut „na stół" poza walką (The Fracture, karty akcji…) — dla animacji kości w UI
    # (``dice.record_table_roll``). ``table_roll_seq`` rośnie z każdym rzutem, więc UI odróżnia
    # NOWY rzut od starego; sam wynik jest już rozstrzygnięty przez silnik.
    table_roll_seq: int = 0
    table_roll: dict[str, Any] | None = None
    # Ostatnie rzuty „na stół” (rosnące ``seq``): jeden efekt może rzucać za kilku graczy naraz
    # (Dimensional Anchor) — UI odtwarza po kolei wszystkie nowsze niż widziane, nie tylko ostatni.
    table_rolls: list[dict[str, Any]] = Field(default_factory=list)
    # Ostatnie odsłonięcie reliktu z talii (fragmenty, The Fracture, eksploracja) — widowisko
    # dla WSZYSTKICH graczy (``relics.record_reveal``, RULES.md 59.8). ``relic_reveal_seq``
    # rośnie z każdym dobraniem, więc UI odróżnia nowe odsłonięcie od starego.
    relic_reveal_seq: int = 0
    relic_reveal: dict[str, Any] | None = None
    # Dziennik ostatniego rozstrzygnięcia Space Cannon Offense (JSON listy wpisów). Okno
    # czasowe znika po ostatnim graczu, a panel musi nadal pokazać, co się stało (rzuty,
    # trafienia, straty) — do końca akcji taktycznej (RULES.md 38.3).
    space_cannon_log: str = "[]"
    # Trwająca walka (kosmiczna/naziemna) — None, gdy żadna nie trwa (RULES.md 39).
    active_combat: ActiveCombat | None = None
    # Trwająca inwazja (krok INVASION akcji taktycznej) — None, gdy żadna (RULES.md 40).
    invasion: InvasionState | None = None
    # Trwająca eksploracja planet (po Establish Control) — None, gdy żadna (RULES.md 46).
    exploration: ExplorationState | None = None
    # Exploration cards resolved so far, kept AFTER the window finishes (T-0906 attempt 2):
    # a card that draws and resolves itself in one commit leaves no ``exploration`` behind
    # for ``core/activity`` to read, so each resolution also appends here (capped like
    # ``ability_notes``). Entries are PUBLIC facts only (card id, planet/frontier, summary,
    # fate, player, position) - projections keep them unchanged. ``seq`` (from
    # ``exploration_outcome_seq``) watermarks the Activity derivation per commit.
    exploration_outcomes: list[dict[str, Any]] = Field(default_factory=list)
    exploration_outcome_seq: int = 0
    # The Fracture i ekspedycje Thunder's Edge (RULES.md 50).
    fracture: FractureState = Field(default_factory=FractureState)
    expeditions: ExpeditionState = Field(default_factory=ExpeditionState)
    # Jednorazowa produkcja z efektu karty (Freelancers) — None, gdy brak (RULES.md 46).
    production_grant: ProductionGrant | None = None
    # Karty eksploracji PRZYCZEPIONE do planet (attach): {planet_id: [card_id, ...]}. Zostają
    # przy planecie niezależnie od zmiany kontroli (R_attach).
    planet_attachments: dict[str, list[str]] = Field(default_factory=dict)
    # Planet cards that exist in NO system (Custodia Vigilia, RULES.md 62.25): {planet: owner}.
    # Readers of "planets a player controls" include them (``objectives.planet_owners``,
    # ``payment.ready_planet_values``); units are never placed there and control is never lost.
    offboard_planets: dict[str, str] = Field(default_factory=dict)

    # Kafle systemów WYMIENIONE w trakcie gry: {pozycja: nowy system_id} (Nova Seed Muaat ->
    # supernowa ``81``). Mapa (``HexGrid``) synchronizuje się z tego (``core/tile_swap``), więc
    # Undo/Redo przywraca kafel z układu mapy.
    replaced_tiles: dict[str, str] = Field(default_factory=dict)
    # Positions whose system tile was PURGED - removed from the game (The Silver Flame: "purge your
    # home system", R_purge 1). The position is empty: no ``SystemState``, the map (``HexGrid``)
    # drops the tile (``core/tile_swap.sync_grid``), so Undo/Redo restores it.
    purged_systems: list[str] = Field(default_factory=list)
    # Setup-designated board edge ring (seven-/eight-player alternate setups: "Ring 3"); only that
    # ring, home systems, the Creuss home system and the wormhole nexus are on the edge of the
    # game board. ``None`` = geometric edge (``core/board_edge``, R_hyperlanes notes/1.2).
    board_edge_ring: int | None = None

    # Karty akcji leżące jawnie NA karcie zdolności legendarnej planety: {planet_id: [card_id]}
    # (Dok 'N Pic's Salvage Yard na Garbozii). Zostają przy karcie, gdy zmienia ona kontrolera.
    legendary_cards: dict[str, list[str]] = Field(default_factory=dict)
    # Cards a player is playing FROM the Salvage Yard right now: {player_id: [card_id]}. They sit in
    # the hand only for the duration of the play and are PURGED (not discarded) when they leave it
    # (``card_draw.borrow_salvage_yard_card`` / ``discard_specific_action_cards``).
    salvage_yard_borrowed: dict[str, list[str]] = Field(default_factory=dict)
    # Trade goods leżące na kartach strategii: {numer_inicjatywy: liczba_TG}.
    # Niewybrane karty akumulują +1 TG na koniec fazy strategii; wybór przekazuje
    # TG graczowi i zeruje licznik (RULES.md 13).
    strategy_card_tg: dict[int, int] = Field(default_factory=dict)
    # Strategy cards lying in the common play area (the pool) that are exhausted (PAX Absol
    # 8.23/81.6a/84.1d, T-0189). A PAX agenda may exhaust an unchosen card: the marker follows
    # the card to the holder when it is picked (``core.exhaust.take_pool_strategy_card``),
    # readies in status step 6 and collects no trade good while it is exhausted (84.2b). Only a
    # PAX game fills it (``core.exhaust`` checks the content set), so an official game is
    # unchanged.
    exhausted_pool_strategy_cards: list[int] = Field(default_factory=list)
    # Ile kart strategii WYBRAŁ każdy gracz w tej fazie strategii (Checks and Balances: wybrana
    # karta trafia do innego gracza, więc wybory ≠ posiadane karty - RULES.md 51.6).
    strategy_choices: dict[str, int] = Field(default_factory=dict)
    # The latest regular strategy card pick (``round``, ``picker``, ``holder``, ``initiative``,
    # ``trade_goods`` taken from the card): Public Disgrace's normal window (RULES.md 53.7).
    last_strategy_pick: dict[str, Any] | None = None
    # A player's last ship in the active system was destroyed outside their own combat hit
    # assignment (Space Cannon, a card...): ``player``, ``position``, ``round``, ``step`` and the
    # ``forces`` then in the space area (Crash Landing, RULES.md 53.7).
    crash_site: dict[str, Any] | None = None
    # A planned destruction (ground forces or non-fighter ships) waiting for the owner's answer
    # (``core/destruction``; X-89 Bacterial Weapon PAX / Metali Void Shielding PAX). The units
    # stay on the board, the containing operation has returned, and ``destruction.resume``
    # finishes it.
    pending_destruction: PendingDestruction | None = None
    # Gracze, którzy w tej fazie strategii NIE wybierają, bo zachowali karty przez Political
    # Stability (ustawiane w ``strategy_phase.reset_strategy_cards``; także przy Checks and
    # Balances, gdzie liczą się wybory, a nie posiadane karty - C_action_cards).
    strategy_kept: list[str] = Field(default_factory=list)
    # Żetony długu (debt) (nieformalna zasada stołu, NIE reguła TI4 — RULES.md 47.3): małe żetony
    # kontroli gracza-wystawcy oddane innemu graczowi jako „dług"/obietnica (np. 3 TG do
    # zapłaty = 3 żetony), w dwóch rodzajach: ``tg`` i ``commodities``. Niewiążące dla silnika,
    # tylko pamięć stołu. Format: ``{holder_id: {issuer_id: {kind: liczba}}}`` — kto trzyma
    # czyje żetony jakiego rodzaju. Stare zapisy (liczba zamiast mapy) migracja daje jako ``tg``.
    # Wpisy z zerem znikają.
    debt_tokens: dict[str, dict[str, dict[str, int]]] = Field(default_factory=dict)
    # Promise cards and chat proposals (RULES.md 47.9). The debt of a PRIVATE promise is kept in
    # its own ledger (same shape as ``debt_tokens``). Content of private entries belongs to the
    # two players only: ``visibility.redact_private_deals``.
    promises: list[Promise] = Field(default_factory=list)
    private_debt_tokens: dict[str, dict[str, dict[str, int]]] = Field(default_factory=dict)
    proposals: list[Proposal] = Field(default_factory=list)
    # Control tokens lying ON a promissory note (PAX Support for the Throne, R67.5 D1):
    # ``{note id: [player id, ...]}``, one entry per token in placement order. PUBLIC: the
    # card lies faceup in a play area and every token is visible. Changed only by that note's
    # PAX hooks (``core/hooks/promissory_pax.py``) - the ONE place that owns the tokens.
    promissory_tokens: dict[str, list[str]] = Field(default_factory=dict)

    # Cele publiczne, talie wspólne i stan fazy statusu (RULES.md 41). ``status`` = None
    # poza fazą statusu (i dla stanów wprowadzonych God-Mode bez inicjalizacji kroków).
    objectives: ObjectivesState = Field(default_factory=ObjectivesState)
    decks: DecksState = Field(default_factory=DecksState)
    status: StatusPhaseState | None = None
    # Stan fazy agendy (RULES.md 51) - None poza nią i dla stanów wprowadzonych God-Mode
    # bez inicjalizacji (wtedy faza zachowuje się starą ścieżką ``turn_flow``).
    agenda: AgendaPhaseState | None = None
    # Setup startowy (tajne cele, żeton Custodians, odkrycie celów) — None, gdy zakończony
    # albo gdy stan nie przechodził przez ``/game/new`` (testy, God-Mode). RULES.md 43.
    setup: SetupState | None = None
    # Żeton Custodians zdjęty z Mecatol Rex => faza agendy dodana do KAŻDEJ rundy
    # (R_custodians_token). Do czasu zdjęcia status kończy rundę bez fazy agendy.
    custodians_removed: bool = False
    # Active galactic event (``assets/data/galactic_events``; R_status_phase notes/1.2): alias of
    # the ONE event in play (``None`` = no galactic events in this game). Its rules come from
    # hooks owned through ``rules_hooks.SOURCE_EVENT`` for every player, e.g. "Wild, Wild Galaxy"
    # lifts the home-system requirement for public objectives. Drawing/replacing the event at
    # setup and at the start of the status phase is not automated yet (host/God-Mode).
    galactic_event: str | None = None
    # God-Mode (testy): wyłączony limit ręki kart akcji (RULES.md 53.8) - ``hand_limit``
    # zwraca wtedy „bez limitu”. Domyślnie limit obowiązuje.
    action_card_limit_disabled: bool = False
    # Próg punktów zwycięstwa (R_victory_points: 10, albo 14 na drugiej stronie toru).
    vps_to_win: int = 10
    # Per-game undo policy (R44.7, user decision 2026-12-13): who may take back a move —
    # "everyone" (default, today's behaviour), "host" (only the host's own seat) or "off"
    # (no player undo; the host's full-history /undo stays as a recovery tool). The default
    # keeps saves from before this field loading unchanged.
    undo_policy: Literal["everyone", "host", "off"] = "everyone"
    # Zwycięzca (koniec gry) — None, dopóki gra trwa.
    winner_id: str | None = None
    # Limit rund (projektowy, NIE reguła TI4): po zakończeniu tylu rund gra się kończy,
    # wygrywa lider VP. 0 = bez limitu. Patrz RULES.md (koniec gry).
    max_rounds: int = 10
    # Dlaczego gra się skończyła: "victory_points" | "round_limit" | "no_objectives".
    end_reason: str | None = None
    # Głosowanie nad zwycięstwem honorowym/niehonorowym — None, dopóki nie otwarte.
    epilogue: EpilogueState | None = None
    # Dziennik bitew/podbojów/transakcji dla podsumowania końcowego.
    chronicle: GameChronicle = Field(default_factory=GameChronicle)
    # Zegar szachowy graczy (opcja nowej gry, RULES.md 58) — wyłączony domyślnie.
    clock: GameClock = Field(default_factory=GameClock)

    players: dict[str, PlayerState] = Field(default_factory=dict)
    systems: dict[str, SystemState] = Field(default_factory=dict)

    def clone(self) -> GameState:
        """Zwraca głęboką kopię stanu (przez walidowaną serializację)."""
        return GameState.model_validate(self.model_dump())

    def adopt(self, other: GameState) -> None:
        """Takes over every field of ``other`` IN PLACE - for an effect that works on the caller's
        clone and calls a pure ``state -> state`` function (``vars`` is typed as a mutable dict;
        ``__dict__.update`` is a Pylance error).

        Mutable containers (dicts, lists, sets, nested models) are deep-copied so ``self`` and
        ``other`` never alias each other's state; immutable values are shared as they are."""
        immutable = (str, int, float, bool, bytes, type(None), tuple, frozenset)
        vars(self).update(
            {k: v if isinstance(v, immutable) else copy.deepcopy(v) for k, v in vars(other).items()}
        )
