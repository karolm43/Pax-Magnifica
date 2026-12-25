import { create } from "zustand";
import type { Tile } from "@/entities/game/types";
import { ZOOM_LADDER, nextZoom } from "@/utils/zoom";
import {
  loadStoredChoice,
  mergeStoredSettings,
  readStoredObject,
  saveJsonSettings,
  saveStoredChoice,
} from "@/utils/localStorageSettings";
import type { ControlTokenDisplayMode } from "@/entities/game/controlTokenDisplay";
import {
  otherRoleCount,
  pickKey,
  prunePicks,
  type MoveDraft,
  type MoveRouteData,
  type PickTarget,
} from "@/domains/movement/routeTypes";
import {
  draftAsLeg,
  legBlocker,
  legCargoCount,
  legShipCount,
  mergePicks,
  movesSeparately,
  newLegId,
  type SeparateOrder,
  type StagedLeg,
} from "@/domains/movement/flightPlan";
import type { SeatSide } from "@/domains/map/boardRotation";
import { FACTION_FX_LEVELS, type FactionFxLevel } from "@/shared/motion/factionFx";
import { resolveUiScaleSlider } from "./uiScale";

const STORAGE_KEY = "ti4_settings";
const THEME_STORAGE_KEY = "ti4_theme";

export const THEME_NAMES = [
  "playercolortheme",
  "midnightbluetheme",
  "midnightgraytheme",
  "midnightredtheme",
  "vaporwavetheme",
  "midnightviolettheme",
  "midnightgreentheme",
] as const;

type ThemeName = (typeof THEME_NAMES)[number];

/** Domyślnie akcent w kolorze mojego gracza (decyzja użytkownika 2026-11-23); inne motywy do wyboru. */
const DEFAULT_THEME: ThemeName = "playercolortheme";

/** Removed themes and the theme a stored value migrates to. */
const DEPRECATED_THEMES: Record<string, ThemeName> = {
  bluetheme: "midnightbluetheme",
  slatetheme: "midnightgraytheme",
  midnighttheme: "midnightbluetheme",
  sunsettheme: "midnightgraytheme",
  magmatheme: "midnightgraytheme",
};

const CONTROL_TOKEN_DISPLAY_MODES: ControlTokenDisplayMode[] = [
  "always",
  "ambiguous",
  "empty",
];
const DEFAULT_SETTINGS: Settings = {
  isFirefox: false,
  settingsModalOpened: false,
  keyboardShortcutsModalOpened: false,
  overlaysEnabled: false,
  planetTypesMode: false,
  techSkipsMode: false,
  attachmentsMode: false,
  showPDSLayer: false,
  controlTokenDisplayMode: "ambiguous",
  showExhaustedPlanets: true,
  themeName: DEFAULT_THEME,
  accessibleColors: false,
  showPlayerAreaCommandTokens: true,
  showPlayerAreaArmyStrength: true,
  showPlayerAreaUnitUpgrades: true,
  showPlayerAreaTotalSpend: true,
  showPlayerAreaReinforcements: true,
  showPlayerAreaFactionAbilities: true,
  showPlayerAreaNeighborship: true,
  adminFastMode: false,
  factionFx: "full",
  paxDefault: false,
  paxShardCopies: 3,
  freeUnitDrag: false,
  browseDecks: false,
  skipPhases: false,
  rotateBoardToSeat: false,
  seatRotationSide: "top",
  showPlayerHands: true,
  showMyHand: true,
  // "What just happened" (RecentActivity) starts collapsed in decision windows;
  // opening it once keeps it open in this browser (T-0424).
  showRecentActivity: false,
  chessClockEnabled: false,
  chessClockMinutes: 120,
  chessClockIncrementSeconds: 30,
  // UI scale multiplier over the automatic window scale (T-0703); 1.0 = 100%.
  uiScale: 1.0,
};

/** Legacy settings stored a boolean `showControlTokens` instead of the mode. */
function resolveControlTokenDisplayMode(
  stored: Record<string, unknown> | null,
): ControlTokenDisplayMode {
  const storedMode = CONTROL_TOKEN_DISPLAY_MODES.find(
    (mode) => mode === stored?.controlTokenDisplayMode,
  );
  if (storedMode) return storedMode;
  if (typeof stored?.showControlTokens !== "boolean") return "ambiguous";
  return stored.showControlTokens ? "always" : "empty";
}

/** Shard of the Throne copies in a PAX relic deck (1-3, user decision 2026-12-05). */
export const PAX_SHARD_COPIES_MIN = 1;
export const PAX_SHARD_COPIES_MAX = 3;
export const PAX_SHARD_COPIES_DEFAULT = 3;

/** Saves an in-range integer count of Shard copies; anything else falls back to 3. */
export function resolvePaxShardCopies(value: unknown): number {
  return typeof value === "number" &&
    Number.isInteger(value) &&
    value >= PAX_SHARD_COPIES_MIN &&
    value <= PAX_SHARD_COPIES_MAX
    ? value
    : PAX_SHARD_COPIES_DEFAULT;
}

function loadSettingsFromStorage(): Settings {
  const stored = readStoredObject(STORAGE_KEY);
  return {
    ...mergeStoredSettings(stored, DEFAULT_SETTINGS),
    controlTokenDisplayMode: resolveControlTokenDisplayMode(stored),
    // PAX default for new games (this computer). The removed `gameVariants` list is
    // ignored on purpose: one content set replaced the eight variant modules.
    paxDefault: stored?.paxDefault === true,
    paxShardCopies: resolvePaxShardCopies(stored?.paxShardCopies),
    // UI scale slider (this computer, T-0703): old saved settings have no key -> 1.0.
    uiScale: resolveUiScaleSlider(stored?.uiScale),
    seatRotationSide: stored?.seatRotationSide === "bottom" ? "bottom" : "top",
    factionFx: FACTION_FX_LEVELS.includes(stored?.factionFx as FactionFxLevel)
      ? (stored?.factionFx as FactionFxLevel)
      : "full",
  };
}

function saveSettingsToStorage(settings: Settings) {
  saveJsonSettings<Settings>(STORAGE_KEY, settings);
}

function loadThemeFromStorage(): ThemeName {
  const deprecated = loadStoredChoice(
    THEME_STORAGE_KEY,
    Object.keys(DEPRECATED_THEMES),
  );
  if (deprecated) {
    const migrated = DEPRECATED_THEMES[deprecated];
    saveThemeToStorage(migrated);
    return migrated;
  }
  return loadStoredChoice(THEME_STORAGE_KEY, THEME_NAMES) ?? DEFAULT_THEME;
}

function saveThemeToStorage(themeName: Settings["themeName"]) {
  saveStoredChoice(THEME_STORAGE_KEY, themeName, "theme");
}

/** The player's own step of the zoom ladder; without one the desktop starts at Fit. */
function savedZoom(): number | undefined {
  return ZOOM_LADDER[Number.parseInt(localStorage.getItem("zoomIndex") ?? "", 10)];
}

/** Fit before the map has measured it. */
const DEFAULT_FIT_ZOOM = 0.4;

/** Rodzaj celu na mapie: heks systemu (jego przestrzeń) albo planeta. */
export type MapTargetKind = "system" | "planet";

/** Wybór celu na mapie (patrz ``AppStore.mapPick``). */
export type MapPick = {
  /**
   * Dozwolone cele: pozycje systemów (klik w heks) i id planet (klik w planetę). Jeden wybór
   * może mieć oba rodzaje naraz - „na planecie albo w przestrzeni” (Yin Spinner) to jeden klik.
   */
  systems: string[];
  planets: string[];
  onPick: (target: string, kind: MapTargetKind) => void;
  /** Kolor podświetlenia (np. kolor karty strategii); domyślnie akcent. */
  hue?: string;
  /**
   * Currently selected target - a system position or a planet id (drawn stronger).
   * A list when one window picks several targets at once (e.g. Diplomacy, T-0442).
   */
  selected?: string | string[] | null;
  /**
   * A highlight that only shows systems (the answer is in the window, e.g. the Hyperlane
   * consent, T-0220): a still outline with one slow settle, no pulse, no pointer cursor.
   */
  still?: boolean;
};

/**
 * Whether `target` is selected in the map pick: a single id (existing windows)
 * or a list (multi-select, T-0442).
 */
export function isMapPickSelected(
  selected: MapPick["selected"],
  target: string,
): boolean {
  return Array.isArray(selected) ? selected.includes(target) : selected === target;
}

/** Wpis rejestru wyborów: właściciel (okno) + jego wybór. */
export type MapPickEntry = { owner: string; pick: MapPick };

/** Aktywny wybór = ostatni wpis rejestru (okno użyte najpóźniej). */
function topPick(entries: MapPickEntry[]): MapPick | null {
  return entries.length > 0 ? entries[entries.length - 1].pick : null;
}

/** Najechany system (dymek z opisem po krótkim zawisie kursora); `coords` = punkt na mapie. */
export type HoveredSystem = { tile: Tile; coords: { x: number; y: number } };

/** A system awaiting confirmation to activate; ``x``/``y`` = click point (null = centred). */
export type ActivationAsk = {
  position: string;
  x: number | null;
  y: number | null;
  /** Warfare primary variant (T-0862): no command token is placed, already-tokened systems allowed. */
  warfare?: boolean;
};

type AppStore = {
  hoveredSystem: HoveredSystem | null;
  setHoveredSystem: (system: HoveredSystem | null) => void;
  hoveredPlanetId: string | null;
  scrollToPlanetId: string | null;
  zoomLevel: number;
  /** Fit: `zoomLevel` is then `fitZoom`, the whole board between the bar and the hand. */
  zoomFitToScreen: boolean;
  fitZoom: number;
  /** The map measures it (`useFitZoom`) and reports it here. */
  setFitZoom: (zoom: number) => void;
  setHoveredPlanetId: (planetId: string | null) => void;
  setScrollToPlanetId: (planetId: string | null) => void;

  /** The system whose dossier modal is open, or null when closed. */
  systemDossier: { position: string; systemId: string } | null;
  openSystemDossier: (position: string, systemId: string) => void;
  closeSystemDossier: () => void;

  /*
   * Tryb przenoszenia jednostek (God-Mode). Gdy aktywny, klik w kafelek wybiera
   * najpierw ŹRÓDŁO, potem CEL — po czym pojawia się menu „co przenieść".
   */
  moveMode: boolean;
  moveFrom: string | null; // pozycja źródłowa
  movePair: { from: string; to: string } | null; // komplet (otwiera menu)
  toggleMoveMode: () => void;
  pickMoveTile: (position: string) => void;
  clearMove: () => void;

  /*
   * Tryb aktywacji systemu (akcja taktyczna E3). Gdy aktywny, klik w kafelek
   * aktywuje system (kładzie żeton dowodzenia aktywnego gracza) zamiast otwierać
   * dossier. Samo wywołanie API robi panel taktyczny — store trzyma tylko flagę
   * oraz ostatnio klikniętą pozycję do odebrania przez panel.
   */
  activateMode: boolean;
  activateRequest: ActivationAsk | null; // żądanie aktywacji z trybu „wskaż system” (odbierane przez TurnControls)
  toggleActivateMode: () => void;
  pickActivateTile: (position: string, point?: { x: number; y: number }) => void;
  clearActivateRequest: () => void;
  /** The pending activation menu (T-0579, T-0927), or null when none is open. */
  activationAsk: ActivationAsk | null;
  /**
   * Asks the player to confirm activating ``position`` (at ``point`` if given). Resolves `true`
   * on Activate, `false` on Cancel/close; a new ask resolves the previous one `false`.
   */
  askActivation: (
    position: string,
    point?: { x: number; y: number },
    options?: { warfare?: boolean },
  ) => Promise<boolean>;
  /** Answers the open activation ask (Activate = true, Cancel/close = false). */
  answerActivation: (ok: boolean) => void;
  /** Cancels any pending activation ask (resolves it `false`, clears the menu). */
  cancelActivationAsk: () => void;

  /*
   * Wybór CELU NA MAPIE dla okien gry (karty strategii, decyzje, inwazja, transakcje).
   * REJESTR: każde okno ma własny wpis (``owner``), więc dwa otwarte okna nie kasują sobie
   * nawzajem wyboru. Aktywny (``mapPick``) jest wpis ostatnio dodany albo przejęty klikiem w
   * jego okno (``raiseMapPick``); po zamknięciu okna mapa wraca do poprzedniego.
   * ``MapTile`` / ``PlanetCirclesLayer`` podświetlają cele aktywnego wpisu i przekazują klik.
   */
  mapPicks: MapPickEntry[];
  mapPick: MapPick | null;
  /** Dodaje wpis (na wierzch) albo aktualizuje istniejący w miejscu (bez zmiany kolejności). */
  putMapPick: (owner: string, pick: MapPick) => void;
  dropMapPick: (owner: string) => void;
  /** Okno przejmuje mapę: jego wpis idzie na wierzch. */
  raiseMapPick: (owner: string) => void;

  /*
   * Podgląd zasięgu ruchu (krok MOVEMENT akcji taktycznej): zbiór pozycji systemów,
   * z których gracz ma statki mogące legalnie ruszyć do aktywnego systemu. Ustawiany
   * przez panel ruchu (z ``/tactical/move-range``), czytany przez ``MapTile`` do
   * podświetlenia heksów. Pusty zbiór = brak podglądu.
   */
  moveRangeSources: Set<string>;
  setMoveRangeSources: (positions: Set<string>) => void;
  /**
   * Gracz ŚWIADOMIE używa Gravity Drive (+1 do ruchu jednego statku w tej akcji). Dołączane do
   * każdego walidowanego ruchu (`/tactical/move`) i do podglądu zasięgu; silnik nigdy nie włącza
   * tej premii sam (RULES.md 56).
   */
  gravityDrive: boolean;
  setGravityDrive: (on: boolean) => void;
  /** Gracz świadomie używa Ionian Fuel Refinery (+1 do ruchu jednego statku, RULES.md 60). */
  tempesta: boolean;
  setTempesta: (on: boolean) => void;
  /** Gracz świadomie używa premii Imperatora (Winnu: +1 do ruchu jednego statku, RULES.md 62.7). */
  imperator: boolean;
  setImperator: (on: boolean) => void;

  /*
   * Okno ZAŁADUNKU transportu (krok MOVEMENT, RULES.md 32.3). Gdy ustawione, otwarte
   * jest okno „pakowania": wybrany statek-nosiciel w systemie źródłowym + dostępny
   * ładunek (myśliwce/siły naziemne) z tego systemu, do spakowania w ramach capacity
   * i ruszenia razem do aktywnego systemu jednym walidowanym /tactical/move.
   */
  loadTransport: {
    fromPosition: string;
    faction: string;
    shipAsyncId: string; // nosiciel (carrier/dread/warsun/flagship)
    // Wstępnie zaznaczony ładunek (gdy okno otwarto przez upuszczenie jednostki NA
    // statek) — asyncId + strefa źródłowa ("space" albo id planety) + liczba.
    preselect?: { asyncId: string; fromZone: string; count: number };
  } | null;
  openLoadTransport: (
    target: NonNullable<AppStore["loadTransport"]>,
  ) => void;
  closeLoadTransport: () => void;

  /*
   * Podczas przeciągania ŁADUNKU: statek-nosiciel pod kursorem, na który upuszczenie
   * otworzy okno załadunku („włóż do statku"). Ustawiany na żywo w trakcie gestu
   * (useUnitDrag.onMove), czyszczony po zakończeniu. Pozwala UI podświetlić ten statek
   * i pokazać na „duchu" sygnał „załaduj". ``asyncId`` + ``position`` identyfikują stos.
   */
  /*
   * Okno pola bitwy (RULES.md 39) jest pełnoekranowe i pokazuje się samo, gdy trwa walka.
   * ``battleHidden`` pozwala je chwilowo schować (podgląd mapy) — wraca przyciskiem
   * „Return to battle" w doku albo pływającej plakietce.
   */
  battleHidden: boolean;
  setBattleHidden: (hidden: boolean) => void;
  /** Okno produkcji (RULES.md 33.3): domyślnie ZAMKNIĘTE (true); otwiera je przycisk „Open production". */
  productionHidden: boolean;
  setProductionHidden: (hidden: boolean) => void;
  /** Okno Rady Galaktycznej (faza agendy, RULES.md 51): domyślnie OTWARTE; „Show board" je chowa. */
  agendaHidden: boolean;
  setAgendaHidden: (hidden: boolean) => void;

  /*
   * Panels toggled by keyboard shortcuts (T-0425): Activity (L), chat (C) and
   * the transaction window (R). The components read/write these fields instead
   * of local state, so the keys and the buttons always agree.
   */
  activityPanelOpen: boolean;
  toggleActivityPanel: () => void;
  setActivityPanelOpen: (open: boolean) => void;
  chatOpen: boolean;
  toggleChat: () => void;
  setChatOpen: (open: boolean) => void;
  transactionOpen: boolean;
  setTransactionOpen: (open: boolean) => void;
  toggleTransaction: () => void;
  /**
   * What the viewer wants from one other player (T-0889), set by the portrait menu. The window of that
   * topic takes the player over and calls `endTalk`; the promise form stays open until then.
   */
  playerTalk: { partner: string; topic: "message" | "trade" | "promise" | "boost" } | null;
  /** Also opens the chat or the transaction window when the topic lives there. */
  talkTo: (partner: string, topic: "message" | "trade" | "promise" | "boost") => void;
  endTalk: () => void;
  /** Transaction windows on screen, whoever opened them: a talk goes to that one instead of opening another. */
  transactionWindows: number;
  countTransactionWindow: (change: 1 | -1) => void;
  /** TurnControls reports whether its Transaction button is currently enabled. */
  transactionAvailable: boolean;
  setTransactionAvailable: (available: boolean) => void;
  /**
   * Read-only spectator (T-0475): watching a running game without a seat. Synced from
   * `/network/me` (`spectator`) by the game shell; while set, the hand, turn controls and
   * every other action surface stay hidden (the server refuses the actions anyway).
   */
  isSpectator: boolean;
  setSpectator: (spectator: boolean) => void;
  /**
   * Shift+E end turn (T-0425): TurnControls registers a handler that runs the
   * button's own `run(() => endTurn())` path. Registered only while the End
   * turn button is enabled, so the shortcut is a no-op otherwise.
   */
  endTurnHandler: (() => void) | null;
  setEndTurnHandler: (handler: (() => void) | null) => void;
  requestEndTurn: () => void;

  dragLoadTarget: { position: string; asyncId: string } | null;
  setDragLoadTarget: (
    target: { position: string; asyncId: string } | null,
  ) => void;

  /*
   * Okno walki (asystent trafień, E3). Gdy ustawione, otwarty jest modal walki dla
   * danego miejsca: ``planet`` = null → walka kosmiczna, inaczej walka naziemna.
   */
  combatTarget: { position: string; planet: string | null } | null;
  openCombat: (position: string, planet: string | null) => void;
  closeCombat: () => void;

  /*
   * Przeciągnięcie jednostki (drag-and-drop na mapie). Po upuszczeniu sprite'a na
   * inną strefę/kafelek zapisujemy TU zamiar przeniesienia; gdy stos ma >1 sztukę,
   * otwiera się pytanie „ile przenieść", inaczej przenosimy od razu. Zero reguł —
   * to wygodny God-Mode (operator decyduje). Pola camelCase = jak endpoint move.
   */
  unitDrop: {
    fromPosition: string;
    fromZone: string;
    toPosition: string;
    toZone: string;
    toLabel: string; // czytelna etykieta celu (np. „Orbita" / nazwa planety)
    faction: string;
    asyncId: string;
    available: number; // ile sztuk jest w źródle (górny limit)
    // Ruch TAKTYCZNY (walidowany) — gdy true, drop celuje w aktywny system i idzie
    // przez /tactical/move (reguły R1–R6 + capacity), a nie God-Mode /units/move.
    tactical?: boolean;
  } | null;
  beginUnitDrop: (drop: NonNullable<AppStore["unitDrop"]>) => void;
  clearUnitDrop: () => void;

  /*
   * Zaznaczenie wielu jednostek (Ctrl+klik) do wspólnego ruchu taktycznego. Jedno
   * kliknięcie = +1 sztuka danego stosu (po wyczerpaniu stosu kolejny klik zdejmuje
   * zaznaczenie). Zaznaczenie dotyczy jednego systemu źródłowego i jednej frakcji.
   * Klucz pozycji: ``asyncId|strefa``.
   */
  multiSelect: {
    fromPosition: string;
    faction: string;
    items: Record<string, { asyncId: string; fromZone: string; count: number }>;
  } | null;
  /** Dodaje 1 sztukę do zaznaczenia (cyklicznie: po ``max`` zdejmuje wpis). */
  ctrlPickUnit: (pick: {
    fromPosition: string;
    faction: string;
    asyncId: string;
    fromZone: string;
    max: number;
  }) => void;
  clearMultiSelect: () => void;

  /** Ctrl+PPM: zdejmuje 1 sztukę stosu z zaznaczenia (odwrotność ``ctrlPickUnit``). */
  ctrlUnpickUnit: (pick: { fromPosition: string; faction: string; asyncId: string; fromZone: string }) => void;

  /*
   * Ruch z trasą (krok MOVEMENT): klik w system źródłowy otwiera box z jednostkami, a trasa
   * jest rysowana na mapie. ``moveDraft`` to roboczy wybór (źródło, waypointy, zaznaczone
   * statki i ładunek z systemów na trasie); ``routePick`` to klikalne cele na mapie
   * (źródła, potem waypointy) - w odróżnieniu od ``mapPick`` nie blokuje dossier.
   */
  moveDraft: MoveDraft | null;
  /**
   * Picked units that cannot join the flight plan yet while another system is open. Closing or
   * staging the open leg brings the next one back, so opening a leg never loses a pick.
   */
  waitingDrafts: MoveDraft[];
  openMoveDraft: (from: string, faction: string) => void;
  /** Units dropped on the active system: they join the leg of their system and, once its route is
   *  known and legal, the flight plan (T-0879). */
  openMoveDraftWith: (from: string, faction: string, picks: MoveDraft["picks"]) => void;
  closeMoveDraft: () => void;
  setMoveDraftVia: (via: string[]) => void;
  setMoveDraftRoute: (route: MoveRouteData | null) => void;
  /** Ion Storm wormhole choice of the open leg (shared by the map picker and the leg editor). */
  setMoveDraftStorm: (token: boolean) => void;
  bumpDraftPick: (target: PickTarget, delta: number) => void;
  /** How many units of a pick (``pickKey``) are galvanized (RULES.md 62.27). */
  setDraftGalvanized: (key: string, galvanized: number) => void;
  clearDraftPicks: () => void;
  routePick: { targets: string[]; selected: string[]; hue?: string; onPick: (position: string) => void } | null;
  setRoutePick: (pick: AppStore["routePick"]) => void;
  /**
   * Flight plan of the Move Ships step (RULES.md 32.4): staged legs flown together with one
   * ``/tactical/move-batch``. ``stageMoveDraft`` adds the edited leg (or replaces the one it
   * edits) and closes the route box; ``editStagedLeg`` reopens a staged leg in the box.
   */
  movePlan: StagedLeg[];
  stageMoveDraft: (leg: StagedLeg) => void;
  editStagedLeg: (id: string) => void;
  removeStagedLeg: (id: string) => void;
  clearMovePlan: () => void;
  /**
   * Legs of the flight request that is running. They leave the plan when "Fly" is pressed, so a
   * drop made meanwhile starts anew; ``settleFlight`` puts back those that did not fly.
   */
  flyingLegs: StagedLeg[];
  launchLegs: (legs: StagedLeg[], sentDraft: MoveDraft | null) => void;
  landLegs: (legs: StagedLeg[]) => void;
  settleFlight: () => void;
  /** Hil Colish "may move before or after your other ships" - the player's pick for this plan. */
  separateMoveOrder: SeparateOrder | null;
  setSeparateMoveOrder: (order: SeparateOrder) => void;

  /*
   * Ruch z EFEKTU (bohater, przełom, karta - ``UnitMovesField``): okno decyzji wystawia, które
   * stosy (``"<pozycja>|<typ bazowy>"``) wolno przeciągnąć i dokąd; przeciągnięcie na mapie
   * woła ``onDrop`` zamiast God-Mode. ``lines`` = zaplanowane ruchy rysowane na mapie,
   * ``dragKey`` = stos przeciągany właśnie teraz (podświetlenie jego celów).
   */
  effectMove: EffectMove | null;
  setEffectMove: (move: EffectMove | null) => void;
  effectMoveDrag: string | null;
  setEffectMoveDrag: (key: string | null) => void;

  /** Czy trwa przeciąganie jednostki (chowa tooltip na czas gestu). */
  isDraggingUnit: boolean;
  setDraggingUnit: (dragging: boolean) => void;

  /*
   * Przelotny komunikat dla gracza (np. odrzucona akcja: „system już aktywowany",
   * „za mało zasobów"). ``kind`` steruje kolorem. Ustawiany przez akcje (np. gdy
   * endpoint zwróci 422), czyszczony przez UI lub kolejny komunikat.
   */
  notice: {
    text: string;
    kind: "error" | "info";
  } | null;
  setNotice: (text: string, kind?: "error" | "info") => void;
  clearNotice: () => void;

  /*
   * Cel pod kursorem w trakcie przeciągania jednostki — do podświetlenia kafelka
   * (planszówkowy feedback „tu upuścisz"). ``zone`` = strefa docelowa po mapowaniu
   * (statek zawsze trafia w orbitę), ``valid`` = czy upuszczenie jest dozwolone.
   */
  dragOver: { position: string; zone: string; valid: boolean } | null;
  setDragOver: (over: AppStore["dragOver"]) => void;

  handleZoomIn: () => void;
  handleZoomOut: () => void;
  handleZoomFit: () => void;
  handleZoomFull: () => void;
};

/** Ruch z efektu przeciąganiem na mapie (``AppStore.effectMove``). */
export type EffectMove = {
  faction: string;
  /** ``"<pozycja>|<typ bazowy>"`` (or ``"<position>|<zone>|<type>"`` for cargo) -> systems the
   * stack may go to. */
  dests: Record<string, string[]>;
  /** Dropping stacks (``key`` -> ``count`` units; a Ctrl group = several at once) on ``to``. */
  onDrop: (items: { key: string; count: number }[], to: string) => void;
  /** Adding (positive) / removing (negative) units of a stack directly, without a destination
   * pick (Ahk Ravin's transport question; ``Infinity`` = all). */
  onPick?: (key: string, delta: number) => void;
  /** Planned moves (lines on the map). */
  lines: { from: string; to: string; count: number }[];
};

type DraftState = Pick<
  AppStore,
  "moveDraft" | "waitingDrafts" | "movePlan" | "gravityDrive" | "tempesta" | "imperator"
>;

/** After the open leg is staged or closed, the next one that still waits for the player opens. */
const nextDraft = ([next, ...waitingDrafts]: MoveDraft[]) => ({
  moveDraft: next ?? null,
  waitingDrafts,
});

/** The open draft makes room for another: a complete one is staged, one with picks waits. */
function setAside(s: DraftState): Pick<DraftState, "movePlan" | "waitingDrafts"> {
  const { moveDraft: draft, movePlan, waitingDrafts } = s;
  if (!draft || legShipCount(draft.picks) + legCargoCount(draft.picks) === 0) {
    return { movePlan, waitingDrafts };
  }
  const leg =
    legBlocker(draft, s) === null
      ? draftAsLeg(draft, draft.legId ?? newLegId(), draft.ionStormToken)
      : null;
  if (!leg) {
    return { movePlan, waitingDrafts: [...waitingDrafts, { ...draft, route: null }] };
  }
  return {
    movePlan: movePlan.some((l) => l.id === leg.id)
      ? movePlan.map((l) => (l.id === leg.id ? leg : l))
      : [...movePlan, leg],
    waitingDrafts,
  };
}

/**
 * Opens the one leg of a source system: the draft that is open or waits, else its staged leg,
 * else an empty one. ``dropped`` units join what is already picked there (T-0879).
 */
function openDraft(
  s: DraftState,
  from: string,
  faction: string,
  dropped?: MoveDraft["picks"],
): Partial<DraftState> {
  const same = s.moveDraft?.from === from;
  if (same && !dropped) return {};
  const { movePlan, waitingDrafts } = same ? s : setAside(s);
  const staged = movePlan.find((l) => l.from === from);
  const base: MoveDraft = (same ? s.moveDraft : null) ??
    waitingDrafts.find((d) => d.from === from) ?? {
      from,
      faction,
      via: staged?.via ?? [],
      picks: staged?.picks ?? {},
      route: null,
      legId: staged?.id,
      ionStormToken: staged?.ionStormToken,
    };
  return {
    movePlan,
    waitingDrafts: waitingDrafts.filter((d) => d.from !== from),
    moveDraft: dropped
      ? { ...base, picks: mergePicks(base.picks, dropped), route: null, auto: true }
      : base,
  };
}

/** The before / after choice lives only as long as the plan holds a separately moving leg. */
const orderFor = (legs: StagedLeg[], order: SeparateOrder | null) =>
  legs.some(movesSeparately) ? order : null;

/**
 * The flight request ended. Every route was previewed on the old board, so each leg asks for it
 * again: legs that did not fly return, together with what was picked meanwhile. One entry per
 * source system: the open draft wins, then a waiting one, then the staged leg.
 */
function settleFlight(
  s: DraftState & Pick<AppStore, "flyingLegs" | "separateMoveOrder">,
): Partial<AppStore> {
  const failed = s.flyingLegs;
  const asDraft = ({ id: _id, ...leg }: StagedLeg): MoveDraft => ({ ...leg, auto: true });
  const seen = new Set<string>();
  const once = (draft: MoveDraft): MoveDraft[] => {
    if (seen.has(draft.from)) return [];
    seen.add(draft.from);
    const back = failed.find((l) => l.from === draft.from);
    const picks = back ? mergePicks(back.picks, draft.picks) : draft.picks;
    return [{ ...draft, picks, route: null, legId: undefined }];
  };
  const [open] = s.moveDraft ? once(s.moveDraft) : [];
  const waiting = [...s.waitingDrafts, ...s.movePlan.map(asDraft)].flatMap(once);
  const returned = failed
    .filter((l) => !seen.has(l.from))
    .map((l) => ({ ...asDraft(l), route: null }));
  const waitingDrafts = [...waiting, ...returned];
  return {
    flyingLegs: [],
    movePlan: [],
    ...(open ? { moveDraft: open, waitingDrafts } : nextDraft(waitingDrafts)),
    separateMoveOrder: orderFor(failed, s.separateMoveOrder),
  };
}

export const useAppStore = create<AppStore>((set, get) => {
  /** Resolver of the open activation ask; settled once when answered/replaced. */
  let activationResolver: ((ok: boolean) => void) | null = null;
  const settleActivation = (ok: boolean) => {
    const resolve = activationResolver;
    activationResolver = null;
    resolve?.(ok);
  };

  const setZoom = (zoomLevel: number, fit = false) => {
    if (!fit) localStorage.setItem("zoomIndex", String(ZOOM_LADDER.indexOf(zoomLevel)));
    localStorage.setItem("zoomFitToScreen", String(fit));
    set({ zoomLevel, zoomFitToScreen: fit });
  };
  /** One ladder step from the zoom on screen, Fit included; at the end of the ladder nothing changes. */
  const stepZoom = (direction: 1 | -1) => {
    const { zoomLevel } = get();
    const next = nextZoom(zoomLevel, direction);
    if (next !== zoomLevel) setZoom(next);
  };

  return {
    hoveredSystem: null,
    setHoveredSystem: (system) => set({ hoveredSystem: system }),
    hoveredPlanetId: null,
    scrollToPlanetId: null,
    zoomLevel: savedZoom() ?? DEFAULT_FIT_ZOOM,
    zoomFitToScreen: savedZoom() === undefined || localStorage.getItem("zoomFitToScreen") === "true",
    fitZoom: DEFAULT_FIT_ZOOM,
    setFitZoom: (fitZoom) => set((s) => (s.zoomFitToScreen ? { fitZoom, zoomLevel: fitZoom } : { fitZoom })),

    systemDossier: null,
    openSystemDossier: (position: string, systemId: string) =>
      set({ systemDossier: { position, systemId } }),
    closeSystemDossier: () => set({ systemDossier: null }),

    moveMode: false,
    moveFrom: null,
    movePair: null,
    toggleMoveMode: () =>
      set((s) => ({
        moveMode: !s.moveMode,
        moveFrom: null,
        movePair: null,
        activateMode: false,
        activateRequest: null,
      })),
    pickMoveTile: (position: string) =>
      set((s) => {
        if (!s.moveMode) return {};
        // Pierwszy klik = źródło; drugi klik = cel (otwiera menu).
        if (s.moveFrom === null) return { moveFrom: position };
        if (position === s.moveFrom) return { moveFrom: null }; // odkliknięcie
        return { movePair: { from: s.moveFrom, to: position } };
      }),
    clearMove: () => set({ moveFrom: null, movePair: null }),

    activateMode: false,
    activateRequest: null,
    // Włączenie trybu aktywacji wyłącza tryb przenoszenia (i odwrotnie) — jeden
    // tryb klikania naraz, by klik w kafelek miał jednoznaczne znaczenie.
    toggleActivateMode: () =>
      set((s) => ({
        activateMode: !s.activateMode,
        activateRequest: null,
        moveMode: false,
        moveFrom: null,
        movePair: null,
      })),
    pickActivateTile: (position, point) =>
      set((s) =>
        s.activateMode
          ? {
              activateRequest: {
                position,
                x: point?.x ?? null,
                y: point?.y ?? null,
              },
            }
          : {},
      ),
    clearActivateRequest: () => set({ activateRequest: null }),
    activationAsk: null,
    askActivation: (position, point, options) => {
      // A new ask replaces the open activation menu: the previous question is a Cancel.
      settleActivation(false);
      return new Promise<boolean>((resolve) => {
        activationResolver = resolve;
        set({
          activationAsk: {
            position,
            x: point?.x ?? null,
            y: point?.y ?? null,
            ...(options?.warfare ? { warfare: true } : {}),
          },
        });
      });
    },
    answerActivation: (ok) => {
      settleActivation(ok);
      set({ activationAsk: null });
    },
    cancelActivationAsk: () => {
      settleActivation(false);
      set({ activationAsk: null });
    },

    mapPicks: [],
    mapPick: null,
    putMapPick: (owner: string, pick: MapPick) =>
      set((s) => {
        const at = s.mapPicks.findIndex((e) => e.owner === owner);
        const mapPicks =
          at >= 0
            ? s.mapPicks.map((e, i) => (i === at ? { owner, pick } : e))
            : [...s.mapPicks, { owner, pick }];
        return { mapPicks, mapPick: topPick(mapPicks) };
      }),
    dropMapPick: (owner: string) =>
      set((s) => {
        if (!s.mapPicks.some((e) => e.owner === owner)) return {};
        const mapPicks = s.mapPicks.filter((e) => e.owner !== owner);
        return { mapPicks, mapPick: topPick(mapPicks) };
      }),
    raiseMapPick: (owner: string) =>
      set((s) => {
        const entry = s.mapPicks.find((e) => e.owner === owner);
        if (!entry || s.mapPicks[s.mapPicks.length - 1] === entry) return {};
        const mapPicks = [...s.mapPicks.filter((e) => e !== entry), entry];
        return { mapPicks, mapPick: topPick(mapPicks) };
      }),

    moveRangeSources: new Set<string>(),
    setMoveRangeSources: (positions: Set<string>) =>
      set({ moveRangeSources: positions }),
    gravityDrive: false,
    setGravityDrive: (on: boolean) => set({ gravityDrive: on }),
    tempesta: false,
    setTempesta: (on: boolean) => set({ tempesta: on }),
    imperator: false,
    setImperator: (on: boolean) => set({ imperator: on }),

    loadTransport: null,
    openLoadTransport: (target) => set({ loadTransport: target }),
    closeLoadTransport: () => set({ loadTransport: null }),

    battleHidden: false,
    setBattleHidden: (hidden: boolean) => set({ battleHidden: hidden }),
    productionHidden: true,
    setProductionHidden: (hidden: boolean) => set({ productionHidden: hidden }),
    agendaHidden: false,
    setAgendaHidden: (hidden: boolean) => set({ agendaHidden: hidden }),

    activityPanelOpen: false,
    toggleActivityPanel: () => get().setActivityPanelOpen(!get().activityPanelOpen),
    setActivityPanelOpen: (open: boolean) => set({ activityPanelOpen: open }),
    chatOpen: false,
    toggleChat: () => set((s) => ({ chatOpen: !s.chatOpen })),
    setChatOpen: (open: boolean) => set({ chatOpen: open }),
    transactionOpen: false,
    setTransactionOpen: (open: boolean) => set({ transactionOpen: open }),
    toggleTransaction: () =>
      set((s) => (s.transactionAvailable ? { transactionOpen: !s.transactionOpen } : {})),
    playerTalk: null,
    talkTo: (partner, topic) =>
      set((s) => ({
        playerTalk: { partner, topic },
        ...(topic === "message" && { chatOpen: true }),
        ...(topic === "trade" && s.transactionWindows === 0 && { transactionOpen: true }),
      })),
    transactionWindows: 0,
    countTransactionWindow: (change) => set((s) => ({ transactionWindows: s.transactionWindows + change })),
    endTalk: () => set({ playerTalk: null }),
    transactionAvailable: false,
    setTransactionAvailable: (available: boolean) => set({ transactionAvailable: available }),
    isSpectator: false,
    setSpectator: (spectator: boolean) => set({ isSpectator: spectator }),
    endTurnHandler: null,
    setEndTurnHandler: (handler: (() => void) | null) => set({ endTurnHandler: handler }),
    requestEndTurn: () => get().endTurnHandler?.(),

    dragLoadTarget: null,
    setDragLoadTarget: (target) => set({ dragLoadTarget: target }),

    combatTarget: null,
    openCombat: (position: string, planet: string | null) =>
      set({ combatTarget: { position, planet } }),
    closeCombat: () => set({ combatTarget: null }),

    unitDrop: null,
    beginUnitDrop: (drop) => set({ unitDrop: drop }),
    clearUnitDrop: () => set({ unitDrop: null }),

    multiSelect: null,
    ctrlPickUnit: ({ fromPosition, faction, asyncId, fromZone, max }) =>
      set((state) => {
        const cur = state.multiSelect;
        // Inny system/frakcja niż dotychczasowe zaznaczenie → zaczynamy od nowa.
        const base =
          cur && cur.fromPosition === fromPosition && cur.faction === faction
            ? cur.items
            : {};
        const key = `${asyncId}|${fromZone}`;
        const next = { ...base };
        const have = next[key]?.count ?? 0;
        if (have + 1 > max) delete next[key];
        else next[key] = { asyncId, fromZone, count: have + 1 };
        return {
          multiSelect:
            Object.keys(next).length > 0
              ? { fromPosition, faction, items: next }
              : null,
        };
      }),
    clearMultiSelect: () => set({ multiSelect: null }),
    ctrlUnpickUnit: ({ fromPosition, faction, asyncId, fromZone }) =>
      set((state) => {
        const cur = state.multiSelect;
        if (!cur || cur.fromPosition !== fromPosition || cur.faction !== faction) return {};
        const key = `${asyncId}|${fromZone}`;
        const have = cur.items[key]?.count ?? 0;
        if (have === 0) return {};
        const next = { ...cur.items };
        if (have <= 1) delete next[key];
        else next[key] = { asyncId, fromZone, count: have - 1 };
        return {
          multiSelect: Object.keys(next).length > 0 ? { ...cur, items: next } : null,
        };
      }),

    moveDraft: null,
    waitingDrafts: [],
    openMoveDraft: (from, faction) => set((s) => openDraft(s, from, faction)),
    openMoveDraftWith: (from, faction, picks) => set((s) => openDraft(s, from, faction, picks)),
    closeMoveDraft: () =>
      set((s) => ({
        ...nextDraft(s.waitingDrafts),
        separateMoveOrder: orderFor(s.movePlan, s.separateMoveOrder),
      })),
    setMoveDraftVia: (via) =>
      set((s) => (s.moveDraft ? { moveDraft: { ...s.moveDraft, via } } : {})),
    setMoveDraftRoute: (route) =>
      set((s) =>
        s.moveDraft
          ? {
              moveDraft: {
                ...s.moveDraft,
                route,
                picks: prunePicks(s.moveDraft.picks, route),
              },
            }
          : {},
      ),
    setMoveDraftStorm: (token) =>
      set((s) => (s.moveDraft ? { moveDraft: { ...s.moveDraft, ionStormToken: token } } : {})),
    bumpDraftPick: (target, delta) =>
      set((s) => {
        const draft = s.moveDraft;
        if (!draft) return {};
        const key = pickKey(target);
        const have = draft.picks[key]?.count ?? 0;
        // Fighter II ze startu: sztuki lecące same i jadące jako ładunek mają wspólny limit.
        const room = target.max - otherRoleCount(draft.picks, draft.from, target);
        const count = Math.min(Math.max(have + delta, 0), Math.max(room, have));
        if (count === have) return {};
        const picks = { ...draft.picks };
        if (count > 0) {
          picks[key] = { ...target, count, galvanized: draft.picks[key]?.galvanized };
        }
        else delete picks[key];
        // Picked by hand from now on: the player says when it is ready.
        return { moveDraft: { ...draft, picks, auto: false } };
      }),
    setDraftGalvanized: (key, galvanized) =>
      set((s) => {
        const pick = s.moveDraft?.picks[key];
        if (!s.moveDraft || !pick) return {};
        const picks = { ...s.moveDraft.picks, [key]: { ...pick, galvanized } };
        return { moveDraft: { ...s.moveDraft, picks } };
      }),
    clearDraftPicks: () =>
      set((s) => (s.moveDraft ? { moveDraft: { ...s.moveDraft, picks: {}, auto: false } } : {})),
    routePick: null,
    setRoutePick: (pick) => set({ routePick: pick }),
    movePlan: [],
    stageMoveDraft: (leg) =>
      set((s) => {
        const index = s.movePlan.findIndex((l) => l.id === leg.id);
        const movePlan =
          index >= 0
            ? s.movePlan.map((l) => (l.id === leg.id ? leg : l))
            : [...s.movePlan, leg];
        return { movePlan, ...nextDraft(s.waitingDrafts) };
      }),
    editStagedLeg: (id) =>
      set((s) => {
        const leg = s.movePlan.find((l) => l.id === id);
        return leg ? openDraft(s, leg.from, leg.faction) : {};
      }),
    removeStagedLeg: (id) =>
      set((s) => {
        const waitingDrafts = s.waitingDrafts.filter((d) => d.legId !== id);
        const movePlan = s.movePlan.filter((l) => l.id !== id);
        return {
          movePlan,
          waitingDrafts,
          separateMoveOrder: orderFor(movePlan, s.separateMoveOrder),
          ...(s.moveDraft?.legId === id ? nextDraft(waitingDrafts) : {}),
        };
      }),
    clearMovePlan: () =>
      set({
        movePlan: [],
        moveDraft: null,
        waitingDrafts: [],
        flyingLegs: [],
        separateMoveOrder: null,
      }),
    flyingLegs: [],
    launchLegs: (legs, sentDraft) =>
      set((s) => ({
        flyingLegs: legs,
        movePlan: s.movePlan.filter((l) => !legs.some((sent) => sent.id === l.id)),
        ...(sentDraft !== null && s.moveDraft === sentDraft ? nextDraft(s.waitingDrafts) : {}),
      })),
    landLegs: (legs) =>
      set((s) => ({
        flyingLegs: s.flyingLegs.filter((l) => !legs.some((landed) => landed.id === l.id)),
      })),
    settleFlight: () => set(settleFlight),
    separateMoveOrder: null,
    setSeparateMoveOrder: (order) => set({ separateMoveOrder: order }),
    effectMove: null,
    setEffectMove: (move) => set({ effectMove: move }),
    effectMoveDrag: null,
    setEffectMoveDrag: (key) => set({ effectMoveDrag: key }),

    notice: null,
    setNotice: (text, kind = "error") => set({ notice: { text, kind } }),
    clearNotice: () => set({ notice: null }),

    isDraggingUnit: false,
    setDraggingUnit: (dragging: boolean) => set({ isDraggingUnit: dragging }),

    dragOver: null,
    setDragOver: (over) => set({ dragOver: over }),

    setHoveredPlanetId: (planetId: string | null) =>
      set({ hoveredPlanetId: planetId }),
    setScrollToPlanetId: (planetId: string | null) =>
      set({ scrollToPlanetId: planetId }),

    handleZoomIn: () => stepZoom(1),
    handleZoomOut: () => stepZoom(-1),
    handleZoomFit: () => setZoom(get().fitZoom, true),
    handleZoomFull: () => setZoom(1),
  };
});

export type Settings = {
  isFirefox: boolean;
  settingsModalOpened: boolean;
  keyboardShortcutsModalOpened: boolean;
  overlaysEnabled: boolean;
  planetTypesMode: boolean;
  techSkipsMode: boolean;
  attachmentsMode: boolean;
  showPDSLayer: boolean;
  controlTokenDisplayMode: ControlTokenDisplayMode;
  showExhaustedPlanets: boolean;
  themeName: ThemeName;
  accessibleColors: boolean;
  showPlayerAreaCommandTokens: boolean;
  showPlayerAreaArmyStrength: boolean;
  showPlayerAreaUnitUpgrades: boolean;
  showPlayerAreaTotalSpend: boolean;
  showPlayerAreaReinforcements: boolean;
  showPlayerAreaFactionAbilities: boolean;
  showPlayerAreaNeighborship: boolean;
  /*
   * Tryb administratora / szybkie testowanie. Gdy włączony, silnik POMIJA oprawę
   * wizualną spowalniającą testy: planszę otwierającą (`GameIntro`), paski przejścia faz
   * (`PhaseSweep`) i sceny kluczowych momentów (`KeyMomentStage`, RULES.md 64). Reguły gry pozostają bez zmian —
   * to wyłącznie przyspieszenie przejść dla dewelopera.
   */
  adminFastMode: boolean;
  /*
   * Faction signature animations (RULES.md 64.5, this browser only): `full` plays every
   * signature as designed, `short` plays the bigger ones as quick marks without dimming
   * the board, `off` skips them. Hero scenes are not affected.
   */
  factionFx: FactionFxLevel;
  /*
   * PAX 1.0 default for NEW games (this computer only): the start screen's "Expansions
   * (DLC)" switch. `createNewGame` sends it when the setup wizard has no explicit choice;
   * a game in progress keeps its content set.
   */
  paxDefault: boolean;
  /** Shard of the Throne copies in a new PAX game (1-3, default 3). */
  paxShardCopies: number;
  /*
   * Swobodne przeciąganie jednostek (God-Mode). Wyłączone (domyślnie): drag na mapie
   * przenosi jednostki WYŁĄCZNIE do aktywnego systemu (walidowany ruch taktyczny).
   * Włączone: jednostkę można upuścić w dowolnym miejscu (omija reguły, /units/move).
   */
  freeUnitDrag: boolean;
  /*
   * Podgląd ZAWARTOŚCI zakrytych talii (God-Mode, testy). Wyłączone (domyślnie): klik w rewers
   * talii nic nie pokazuje - w grze nikt nie przegląda talii; jawne są tylko stosy odrzuconych
   * i purge. Włączone: klik w talię pokazuje jej zawartość (jak dotąd).
   */
  browseDecks: boolean;
  /*
   * Przeskok faz (God-Mode, testy). Włączone: w panelu tury pojawia się przycisk
   * „Skip phase" (/phase/skip) omijający bramy, okna i wybór kart strategii.
   * Wyłączone (domyślnie): zwykły, walidowany przepływ.
   */
  skipPhases: boolean;
  /*
   * Board perspective (this computer only). On: tile POSITIONS turn in 60° steps
   * about the home system so MY seat lands on the chosen screen edge
   * (`seatRotationSide`); the painted tiles stay upright, so planet art, printed
   * values and units stay readable. Game state and position keys are untouched
   * (the lattice maps onto itself at 60°). Off (default): the map as the game
   * data lays it out.
   */
  rotateBoardToSeat: boolean;
  /** Screen edge my seat lands on while `rotateBoardToSeat` is on. */
  seatRotationSide: SeatSide;
  /** Network game (RULES.md 44.8): draw the other players' hands over my map. */
  showPlayerHands: boolean;
  /** Network game (RULES.md 44.8): send my pointer and the pieces I hold to the others. */
  showMyHand: boolean;
  /** "What just happened" starts open in decision windows (T-0424). */
  showRecentActivity: boolean;
  /*
   * Zegar szachowy (RULES.md 58): pula minut na gracza + dodatek (s) za zakończoną turę.
   * Czytany przy tworzeniu NOWEJ gry (`createNewGame` wysyła `chess_clock`); gra w toku
   * zachowuje swój zegar.
   */
  chessClockEnabled: boolean;
  chessClockMinutes: number;
  chessClockIncrementSeconds: number;
  /*
   * "UI scale" slider (Settings -> Display, this browser only, T-0703): multiplies the
   * automatic window scale. 0.75-1.50 in 0.05 steps, default 1.0; see `state/uiScale.ts`.
   */
  uiScale: number;
};

type BooleanSettingKey = {
  [K in keyof Settings]: Settings[K] extends boolean ? K : never;
}[keyof Settings];

type SettingsHandlers = {
  updateSettings: (updates: Partial<Settings>) => void;
  setSettingsModalOpened: (opened: boolean) => void;
  setKeyboardShortcutsModalOpened: (opened: boolean) => void;
  toggleOverlays: () => void;
  togglePlanetTypesMode: () => void;
  toggleTechSkipsMode: () => void;
  toggleAttachmentsMode: () => void;
  togglePdsMode: () => void;
  toggleShowExhaustedPlanets: () => void;
  setThemeName: (name: Settings["themeName"]) => void;
  toggleAccessibleColors: () => void;
};

export type SettingsStore = {
  settings: Settings;
  handlers: SettingsHandlers;
  updateSettings: (updates: Partial<Settings>) => void;
};

export const useSettingsStore = create<SettingsStore>((set) => {
  const persist = (getUpdates: (current: Settings) => Partial<Settings>) =>
    set((state) => {
      const settings = { ...state.settings, ...getUpdates(state.settings) };
      saveSettingsToStorage(settings);
      return { settings };
    });

  const updateSettings = (updates: Partial<Settings>) => persist(() => updates);

  const toggle = (key: BooleanSettingKey) => () =>
    persist((current) => ({ [key]: !current[key] }));

  return {
    settings: {
      ...loadSettingsFromStorage(),
      isFirefox:
        typeof navigator !== "undefined" &&
        navigator.userAgent.toLowerCase().indexOf("firefox") > -1,
      themeName: loadThemeFromStorage(),
    },

    handlers: {
      updateSettings,
      setSettingsModalOpened: (opened) =>
        updateSettings({ settingsModalOpened: opened }),
      setKeyboardShortcutsModalOpened: (opened) =>
        updateSettings({ keyboardShortcutsModalOpened: opened }),
      toggleOverlays: toggle("overlaysEnabled"),
      togglePlanetTypesMode: toggle("planetTypesMode"),
      toggleTechSkipsMode: toggle("techSkipsMode"),
      toggleAttachmentsMode: toggle("attachmentsMode"),
      togglePdsMode: toggle("showPDSLayer"),
      toggleShowExhaustedPlanets: toggle("showExhaustedPlanets"),
      setThemeName: (name) => {
        saveThemeToStorage(name);
        set((state) => ({ settings: { ...state.settings, themeName: name } }));
      },
      toggleAccessibleColors: toggle("accessibleColors"),
    },

    updateSettings,
  };
});
