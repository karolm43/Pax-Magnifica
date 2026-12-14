// Store konfiguracji kreatora setupu (Setup_Wizard) — Zustand.
//
// Trzyma PEŁNY, autorytatywny model slotu gracza (per gracz) oraz ustawienia lobby.
// To ten store jest „jednym źródłem prawdy" konfiguracji nowej gry na froncie:
// ekran pokoju lobby (`room/LobbyRoom.tsx`, przez `useLobbyRoom`) czyta i zapisuje
// te same pola, a kontener (`SetupWizard.tsx`) mapuje stan na `NewGameRequest`
// i wysyła do `/game/new`.
//
// The one-screen lobby room (T-0474) replaced the step scenes; `currentStepIndex`
// and the step actions remain only because the network draft still syncs its
// `step` field (`setupSync.ts`). The full slot model lives HERE (`SetupSlot`).

import { create } from "zustand";
import { SETUP_STEPS } from "./setupSteps";
import { hasDeferredStartingTech } from "./deferredTech";
import { familyOfVariant, variantMentor, VARIANT_FAMILIES } from "./factionVariants";
import type { FactionInfo, NewGamePlayer } from "@/api/useNewGame";
import {
  PAX_SHARD_COPIES_MAX,
  PAX_SHARD_COPIES_MIN,
  resolvePaxShardCopies,
  useSettingsStore,
} from "@/state/appStore";
import {
  DEFAULT_PLAYER_COLORS,
  PLAYER_COLOR_OPTIONS,
  preferredColorsOf,
} from "./playerColors";
import {
  DEFAULT_LOBBY_SETTINGS,
  isUndoPolicy,
  isVpOption,
  normalizeClock,
  normalizeFactionPool,
  resolveClock,
  type ClockSettings,
  type FactionPool,
  type SpeakerIndex,
  type UndoPolicy,
  type VpOption,
} from "./room/lobbySettings";
import {
  MILTY_DEFAULTS,
  normalizeMiltySettings,
  type MiltySettings,
} from "./creator/miltySettings";

export type { ClockSettings, FactionPool, SpeakerIndex, UndoPolicy, VpOption } from "./room/lobbySettings";

/** Typ sterowania graczem — odwzorowuje `ControlType` z backendu (R10.1). */
export type ControlType = "HUMAN" | "BOT";

/** Specjalna wartość oznaczająca „losowa frakcja" (gdy gracz nie wybrał jawnie). */
export const RANDOM_FACTION = "__random__";

/** Lobby type chosen in the creator (R44.5c, T-0533); Milty options arrive in T-0535. */
export type LobbyType = "random" | "milty";
export const DEFAULT_LOBBY_TYPE: LobbyType = "random";
export const isLobbyType = (value: unknown): value is LobbyType =>
  value === "random" || value === "milty";

/** Random-lobby faction mode (R44.5c): players pick, or every seat is random. */
export type FactionMode = "choose" | "random";
export const DEFAULT_FACTION_MODE: FactionMode = "choose";
export const isFactionMode = (value: unknown): value is FactionMode =>
  value === "choose" || value === "random";

/**
 * Zbiór dostępnych kolorów graczy — WSZYSTKIE kolory AsyncTI4 (zwykłe, split,
 * specjalne; patrz `playerColors.ts`), jako aliasy kanoniczne. Backend akceptuje ten
 * sam zbiór (`src/core/player_colors.py`); liczność >> maksymalnej liczby graczy (R7.7).
 */
export const AVAILABLE_COLORS: readonly string[] = PLAYER_COLOR_OPTIONS.map((o) => o.alias);

/** Kolor gracza = alias z `AVAILABLE_COLORS`. */
export type PlayerColor = string;

/** Zakres liczby graczy wspierany przez układ 6-osobowy (R11.3). */
export const MIN_PLAYERS = 2;
export const MAX_PLAYERS = 6;
export const DEFAULT_PLAYERS = 6;

/** Liczba miejsc przy stole (sloty domowe układu 6-osobowego). */
export const SEAT_COUNT = 6;

/** Maksymalna długość nazwy wyświetlanej po strip (R7.2/R1.4). */
export const MAX_NAME_LENGTH = 50;

/**
 * Pełna konfiguracja jednego slotu gracza w setupie.
 *
 * - `name` — nazwa wyświetlana (pusta → backend nada automatyczną, R7.3).
 * - `color` — kolor ze zbioru `AVAILABLE_COLORS`.
 * - `seat` — miejsce przy stole (0..SEAT_COUNT-1); backend dostaje je jako
 *   `home_position` (pozycje miejsc pochodzą z `/engine/config`).
 * - `factionId` — `RANDOM_FACTION` oznacza „losowa"; inaczej id grywalnej frakcji.
 * - `startingTech` — wybrane technologie startowe (tylko dla frakcji z wyborem).
 * - `controlType` — HUMAN/BOT (R10.1).
 * - `difficulty` — poziom trudności bota; `null` = losowa (BOT) lub brak (HUMAN, R10.4).
 * - `personality` — osobowość bota; `null` = losowa (BOT) lub brak (HUMAN).
 */
export interface SetupSlot {
  name: string;
  color: PlayerColor;
  seat: number;
  factionId: string;
  startingTech: string[];
  controlType: ControlType;
  difficulty: string | null;
  personality: string | null;
}

/**
 * Domyślny slot dla gracza o indeksie `index`: kolor i miejsce to pierwsze WOLNE
 * (domyślne kolory miejsc, potem reszta palety), więc po zmianie liczby graczy
 * nowy slot nie dubluje kolorów ani miejsc istniejących.
 */
function makeDefaultSlot(index: number, existing: readonly SetupSlot[] = []): SetupSlot {
  const usedColors = new Set(existing.map((s) => s.color));
  const usedSeats = new Set(existing.map((s) => s.seat));
  const color =
    [...DEFAULT_PLAYER_COLORS, ...AVAILABLE_COLORS].find((c) => !usedColors.has(c)) ??
    DEFAULT_PLAYER_COLORS[index % DEFAULT_PLAYER_COLORS.length];
  const seat = Array.from({ length: SEAT_COUNT }, (_, i) => i).find(
    (i) => !usedSeats.has(i),
  );
  return {
    name: "",
    color,
    seat: seat ?? index % SEAT_COUNT,
    factionId: RANDOM_FACTION,
    startingTech: [],
    controlType: "HUMAN",
    difficulty: null,
    personality: null,
  };
}

/** Buduje listę `count` domyślnych slotów, zachowując istniejące wpisy przy zmianie liczby. */
function resizeSlots(prev: SetupSlot[], count: number): SetupSlot[] {
  const next: SetupSlot[] = [];
  for (let i = 0; i < count; i++) {
    next.push(prev[i] ?? makeDefaultSlot(i, next));
  }
  return next;
}

/**
 * Dobiera kolory wg preferencji wybranych frakcji (`preferred_colours`).
 *
 * Gracze po kolei dostają pierwszy WOLNY preferowany kolor swojej frakcji; gracze bez
 * jawnej frakcji (losowa) albo bez wolnego preferowanego koloru zachowują obecny kolor,
 * a jeśli został zajęty — pierwszy wolny z palety. Wynik nigdy nie dubluje kolorów.
 * Czysta funkcja (testowalna bez Reacta).
 */
export function assignPreferredColors(
  slots: readonly SetupSlot[],
  factionById: Map<string, FactionInfo>,
): SetupSlot[] {
  const taken = new Set<string>();
  const chosen: (string | null)[] = slots.map(() => null);

  slots.forEach((slot, i) => {
    const faction =
      slot.factionId !== RANDOM_FACTION ? factionById.get(slot.factionId) : undefined;
    const pick = preferredColorsOf(faction?.preferred_colours).find((c) => !taken.has(c));
    if (pick) {
      chosen[i] = pick;
      taken.add(pick);
    }
  });

  return slots.map((slot, i) => {
    let color = chosen[i];
    if (color === null) {
      color = taken.has(slot.color)
        ? (AVAILABLE_COLORS.find((c) => !taken.has(c)) ?? slot.color)
        : slot.color;
      taken.add(color);
    }
    return { ...slot, color };
  });
}

/**
 * Losuje frakcje graczom, którzy wybrali „Random" — jeszcze w kroku miejsca i koloru,
 * żeby od razu znać ich preferowane kolory.
 *
 * Pula = frakcje nie zajęte jawnie przez innych (rodzina wariantów, np. Keleres, liczy
 * się jako jedna frakcja — losujemy z niej jeden wariant); najpierw frakcje zrobione w
 * silniku (`implemented`), dopiero gdy ich zabraknie — pozostałe. Wylosowanej frakcji z wyborem
 * technologii startowych losujemy też technologie (frakcje z odroczonym wyborem
 * pomijamy), żeby slot był od razu kompletny i przechodził walidację. Gdy pula jest
 * pusta, slot zostaje losowy. Czysta funkcja — `rng` wstrzykiwany dla testów.
 *
 * The Tribunii (RULES.md 62.25): a variant's hero must belong to a faction that is not in
 * the game, so this draw mirrors `_fitting_variant` from `src/core/setup_service.py` — a
 * drawn variant switches to a sibling variant whose mentor is unused, and a faction that
 * is the mentor of a seated variant is never drawn.
 */
export function resolveRandomFactions(
  slots: readonly SetupSlot[],
  factions: readonly FactionInfo[],
  rng: () => number = Math.random,
  pool: FactionPool = null,
): SetupSlot[] {
  const keyOf = (id: string) => familyOfVariant(id) ?? id;
  const seated = slots
    .filter((s) => s.factionId !== RANDOM_FACTION)
    .map((s) => s.factionId);
  const taken = new Set(seated.map(keyOf));
  // The host's random pool (T-0469) limits the DRAW only: explicit picks outside the
  // pool stay, and mentor lookups below still see the full faction list.
  const drawable =
    pool === null ? factions : factions.filter((f) => pool.includes(f.id));
  const free = drawable.filter((f) => !taken.has(keyOf(f.id)));
  // Najpierw frakcje zrobione w silniku (decyzja użytkownika 2026-11-18); gdy ich zabraknie
  // — pozostałe grywalne.
  const ready = free.filter((f) => f.implemented);
  const rest = free.filter((f) => !f.implemented);
  const pickIndex = (length: number) => Math.min(length - 1, Math.floor(rng() * length));

  // The Tribunii: which factions sit at the table, and which heroes they claim.
  const seatedIds = new Set(seated);
  const mentorOf = (id: string): string | null => {
    const faction = factions.find((f) => f.id === id);
    return faction === undefined ? null : variantMentor(faction, factions);
  };
  const seatedMentors = new Set(
    seated.map(mentorOf).filter((id): id is string => id !== null),
  );

  /** A variant may be seated only while its mentor's faction is not in the game. */
  const fits = (faction: FactionInfo): boolean => {
    const mentor = variantMentor(faction, factions);
    return mentor === null || !seatedIds.has(mentor);
  };

  /** One draw from the pool; `null` when no family has a usable variant left. */
  const draw = (): FactionInfo | null => {
    for (;;) {
      const drawPool = ready.length > 0 ? ready : rest;
      if (drawPool.length === 0) return null;
      const [candidate] = drawPool.splice(pickIndex(drawPool.length), 1);
      // Reszta wariantów tej samej rodziny wypada z puli (jedna frakcja na grę).
      const key = keyOf(candidate.id);
      for (const list of [ready, rest]) {
        for (let i = list.length - 1; i >= 0; i--) {
          if (keyOf(list[i].id) === key) list.splice(i, 1);
        }
      }
      // The hero of a seated variant must stay out of the game.
      if (seatedMentors.has(candidate.id)) continue;
      // A plain faction, or a variant whose hero is unused: exactly what was drawn.
      if (fits(candidate)) return candidate;
      // Its hero plays: switch to a sibling whose hero is unused (family order decides which).
      const family = familyOfVariant(candidate.id);
      const siblings = family === null ? [] : (VARIANT_FAMILIES[family] ?? []);
      const fit = siblings
        .map((id) => drawable.find((f) => f.id === id))
        .find((f): f is FactionInfo => f !== undefined && fits(f));
      if (fit !== undefined) return fit;
      // No sibling fits — the whole family sits this game out.
    }
  };

  return slots.map((slot) => {
    if (slot.factionId !== RANDOM_FACTION) return slot;
    const faction = draw();
    if (faction === null) return slot;
    seatedIds.add(faction.id);
    const mentor = mentorOf(faction.id);
    if (mentor !== null) seatedMentors.add(mentor);
    const startingTech: string[] = [];
    if (!hasDeferredStartingTech(faction.id) && faction.starting_tech_amount > 0) {
      const options = [...faction.starting_tech_options];
      while (startingTech.length < faction.starting_tech_amount && options.length > 0) {
        startingTech.push(...options.splice(pickIndex(options.length), 1));
      }
    }
    return { ...slot, factionId: faction.id, startingTech };
  });
}

/**
 * Frakcje z domów na gotowej mapie: gracz siedzący na miejscu z kafelkiem domowym dostaje
 * tę frakcję (wybór domyślny — „Auto"; w kroku frakcji można go zmienić).
 *
 * `seatFactions[seat]` = frakcja domu na miejscu `seat` albo `null`. Nadpisujemy tylko
 * sloty „Random" albo z frakcją domu INNEGO miejsca (gracz się przesiadł — frakcja jedzie
 * z miejscem, inaczej powstałby duplikat); jawnie wybrana frakcja spoza mapy zostaje.
 * Gracz przesadzony na miejsce bez domu wraca do „Random". Czysta, idempotentna funkcja.
 */
export function applySeatFactions(
  slots: readonly SetupSlot[],
  seatFactions: readonly (string | null)[],
): SetupSlot[] {
  const mapFactions = new Set(seatFactions.filter((f): f is string => f !== null));
  return slots.map((slot) => {
    const target = seatFactions[slot.seat] ?? null;
    const followsSeat = slot.factionId === RANDOM_FACTION || mapFactions.has(slot.factionId);
    if (!followsSeat) return slot;
    const next = target ?? RANDOM_FACTION;
    return next === slot.factionId ? slot : { ...slot, factionId: next, startingTech: [] };
  });
}

/**
 * Wartość `mapString` oznaczająca „losowa mapa" (generuje backend przy starcie gry).
 * Trzymana w `mapString`, bo to pole jest już synchronizowane w lobby sieciowym.
 */
export const RANDOM_MAP = "random";

export interface SetupStore {
  /** Liczba graczy (slotów); zmiana przeskalowuje `slots`, zachowując dane. */
  playerCount: number;
  /** Konfiguracje slotów (indeks = numer gracza, 0-bazowy). */
  slots: SetupSlot[];
  /** Opcjonalny map string (puste → mapa testowa po stronie backendu). */
  mapString: string;
  /** PAX 1.0 content set for the game being created (host's choice). */
  pax: boolean;
  /** Shard of the Throne copies in a PAX relic deck (1-3). */
  paxShardCopies: number;
  /** Lobby house settings (T-0473, `room/lobbySettings.ts`); host-only in a network lobby. */
  vpsToWin: VpOption;
  /** Index into `players` (request order) of the first speaker; `null` = random. */
  speakerIndex: SpeakerIndex;
  undoPolicy: UndoPolicy;
  clock: ClockSettings;
  /** Random faction pool (`null` = all playable); limits the Random draw, T-0469. */
  factionPool: FactionPool;
  /** "Draw two, pick one": the server deals two offers per seat (T-0469). */
  drawTwo: boolean;
  /** Creator's lobby type (R44.5c, T-0533); fixed once the lobby opened. */
  lobbyType: LobbyType;
  /** Random lobby only: who picks factions (R44.5c); fixed once opened. */
  factionMode: FactionMode;
  /** Milty creator settings (R44.5d, T-0535); stored in the draft at open, fixed after. */
  miltySettings: MiltySettings;
  /** Indeks bieżącego kroku w `SETUP_STEPS` (0-bazowy). */
  currentStepIndex: number;

  setPlayerCount: (count: number) => void;
  /** Aktualizuje wybrane pola jednego slotu (reszta bez zmian). */
  updateSlot: (index: number, patch: Partial<SetupSlot>) => void;
  /**
   * Ustawia frakcję slotu i CZYŚCI jego technologie startowe (R9.4 — zmiana frakcji
   * kasuje poprzedni wybór). Wspólna akcja, bo ta inwariantna reguła dotyczy każdego
   * miejsca, w którym zmienia się frakcja.
   */
  setFaction: (index: number, factionId: string) => void;
  /**
   * Ustawia typ sterowania; przełączenie na HUMAN czyści `difficulty` (R10.4), a na BOT
   * zostawia je puste do czasu jawnego wyboru (walidacja kroku wymusi wartość — R10.2).
   */
  setControlType: (index: number, controlType: ControlType) => void;
  /**
   * Przypisuje kolor slotowi. Gdy kolor ma już INNY slot, kolory się ZAMIENIAJĄ
   * (nigdy nie powstaje duplikat), więc wybór koloru zawsze jest legalny.
   */
  swapColor: (index: number, color: PlayerColor) => void;
  /**
   * Przypisuje miejsce przy stole. Gdy zajmuje je inny gracz, miejsca się ZAMIENIAJĄ
   * (jak kolory), więc duplikat nigdy nie powstaje.
   */
  swapSeat: (index: number, seat: number) => void;
  /**
   * Zamienia numery dwóch graczy (cały slot: nazwa, sterowanie, frakcja, miejsce, kolor).
   * Osoba zostaje na swoim miejscu przy stole, zmienia się tylko numer (gracz 1 = mówca).
   */
  swapPlayers: (a: number, b: number) => void;
  /** Frakcje z domów gotowej mapy (patrz `applySeatFactions`). */
  applySeatFactions: (seatFactions: readonly (string | null)[]) => void;
  /** Dobiera kolory wg preferencji frakcji (patrz `assignPreferredColors`). */
  applyPreferredColors: (factionById: Map<string, FactionInfo>) => void;
  /**
   * Losuje frakcje graczom z „Random" (patrz `resolveRandomFactions`), honouring the
   * store's faction pool (`factionPool`) — the lobby room calls this, not a step.
   */
  rollRandomFactions: (factions: readonly FactionInfo[], rng?: () => number) => void;
  /** Losowo tasuje kolory między istniejącymi slotami (zbiór kolorów bez zmian). */
  shuffleColors: () => void;
  /**
   * Hurtowo ustawia sterowanie: `"HUMAN"` = wszyscy ludzie, `"BOT"` = pierwszy slot
   * zostaje człowiekiem, reszta to boty (typowa gra solo z botami).
   */
  applyControlPreset: (preset: "HUMAN" | "BOT") => void;
  setVpsToWin: (value: VpOption) => void;
  /** `null` = random speaker; a number indexes `players` in request order. */
  setSpeakerIndex: (value: SpeakerIndex) => void;
  setUndoPolicy: (value: UndoPolicy) => void;
  /** Merges a clock patch (preset and/or custom minutes/increment, clamped). */
  setClock: (patch: Partial<ClockSettings>) => void;
  /** Host's random faction pool (`null` = all playable). */
  setFactionPool: (pool: FactionPool) => void;
  setDrawTwo: (value: boolean) => void;
  /** Milty seats exactly 6 players (R44.5c); Random keeps the count. */
  setLobbyType: (value: LobbyType) => void;
  /** Random mode forces every slot to ``RANDOM_FACTION`` (the start draws). */
  setFactionMode: (value: FactionMode) => void;
  /** Replaces the Milty creator settings (normalised; counts at least 6). */
  setMiltySettings: (value: MiltySettings) => void;
  setMapString: (value: string) => void;
  /** PAX switch in the game setup (host only; prefilled from the menu default). */
  setPax: (value: boolean) => void;
  /** Shard of the Throne copies (clamped to 1-3). */
  setPaxShardCopies: (value: number) => void;
  goToStep: (index: number) => void;
  nextStep: () => void;
  prevStep: () => void;
  /** Przywraca store do stanu początkowego (np. przy ponownym wejściu w setup). */
  reset: () => void;
}

function initialSlots(): SetupSlot[] {
  return resizeSlots([], DEFAULT_PLAYERS);
}

/** Defaults for a fresh wizard: the menu's PAX switch (this computer) applies. */
function initialPax(): { pax: boolean; paxShardCopies: number } {
  const settings = useSettingsStore.getState().settings;
  return {
    pax: settings.paxDefault,
    paxShardCopies: resolvePaxShardCopies(settings.paxShardCopies),
  };
}

export const useSetupStore = create<SetupStore>((set) => ({
  playerCount: DEFAULT_PLAYERS,
  slots: initialSlots(),
  mapString: "",
  ...initialPax(),
  ...DEFAULT_LOBBY_SETTINGS,
  clock: { ...DEFAULT_LOBBY_SETTINGS.clock },
  lobbyType: DEFAULT_LOBBY_TYPE,
  factionMode: DEFAULT_FACTION_MODE,
  miltySettings: { ...MILTY_DEFAULTS, sliceSettings: { ...MILTY_DEFAULTS.sliceSettings } },
  currentStepIndex: 0,

  setPlayerCount: (count) =>
    set((state) => {
      const clamped = Math.min(MAX_PLAYERS, Math.max(MIN_PLAYERS, count));
      return { playerCount: clamped, slots: resizeSlots(state.slots, clamped) };
    }),

  updateSlot: (index, patch) =>
    set((state) => ({
      slots: state.slots.map((slot, i) => (i === index ? { ...slot, ...patch } : slot)),
    })),

  setFaction: (index, factionId) =>
    set((state) => {
      // Random faction mode (R44.5c): no seat picks — the game start draws; the
      // server refuses a concrete pick too, so the store never takes one.
      if (state.factionMode === "random" && factionId !== RANDOM_FACTION) return state;
      return {
        slots: state.slots.map((slot, i) =>
          i === index ? { ...slot, factionId, startingTech: [] } : slot,
        ),
      };
    }),

  setControlType: (index, controlType) =>
    set((state) => ({
      slots: state.slots.map((slot, i) =>
        i === index
          ? {
              ...slot,
              controlType,
              // HUMAN nie ma trudności ani osobowości; BOT zaczyna z pustym
              // wyborem (= losowo).
              difficulty: controlType === "HUMAN" ? null : slot.difficulty,
              personality: controlType === "HUMAN" ? null : slot.personality,
            }
          : slot,
      ),
    })),

  swapColor: (index, color) =>
    set((state) => {
      const previous = state.slots[index]?.color;
      if (previous === undefined || previous === color) return state;
      return {
        slots: state.slots.map((slot, i) => {
          if (i === index) return { ...slot, color };
          // Slot, który miał żądany kolor, dostaje poprzedni kolor wybierającego.
          if (slot.color === color) return { ...slot, color: previous };
          return slot;
        }),
      };
    }),

  swapSeat: (index, seat) =>
    set((state) => {
      const previous = state.slots[index]?.seat;
      if (previous === undefined || previous === seat) return state;
      if (seat < 0 || seat >= SEAT_COUNT) return state;
      return {
        slots: state.slots.map((slot, i) => {
          if (i === index) return { ...slot, seat };
          if (slot.seat === seat) return { ...slot, seat: previous };
          return slot;
        }),
      };
    }),

  swapPlayers: (a, b) =>
    set((state) => {
      if (a === b || !state.slots[a] || !state.slots[b]) return state;
      const slots = [...state.slots];
      [slots[a], slots[b]] = [slots[b], slots[a]];
      return { slots };
    }),

  applySeatFactions: (seatFactions) =>
    set((state) => {
      const next = applySeatFactions(state.slots, seatFactions);
      return next.some((slot, i) => slot !== state.slots[i]) ? { slots: next } : state;
    }),

  applyPreferredColors: (factionById) =>
    set((state) => ({ slots: assignPreferredColors(state.slots, factionById) })),

  rollRandomFactions: (factions, rng) =>
    set((state) => {
      const next = resolveRandomFactions(state.slots, factions, rng, state.factionPool);
      const changed = next.some((slot, i) => slot !== state.slots[i]);
      return changed ? { slots: next } : state;
    }),

  shuffleColors: () =>
    set((state) => {
      const colors = state.slots.map((slot) => slot.color);
      // Fisher–Yates na kopii — wynik to permutacja dotychczasowych kolorów.
      for (let i = colors.length - 1; i > 0; i--) {
        const j = Math.floor(Math.random() * (i + 1));
        [colors[i], colors[j]] = [colors[j], colors[i]];
      }
      return { slots: state.slots.map((slot, i) => ({ ...slot, color: colors[i] })) };
    }),

  applyControlPreset: (preset) =>
    set((state) => ({
      slots: state.slots.map((slot, i) => {
        const bot = preset === "BOT" && i > 0;
        return {
          ...slot,
          controlType: bot ? "BOT" : "HUMAN",
          difficulty: bot ? slot.difficulty : null,
          personality: bot ? slot.personality : null,
        };
      }),
    })),

  setVpsToWin: (value) => {
    if (isVpOption(value)) set({ vpsToWin: value });
  },

  setSpeakerIndex: (value) =>
    set({
      speakerIndex:
        value === null || !Number.isFinite(value) ? null : Math.max(0, Math.trunc(value)),
    }),

  setUndoPolicy: (value) => {
    if (isUndoPolicy(value)) set({ undoPolicy: value });
  },

  setClock: (patch) =>
    set((state) => ({ clock: normalizeClock({ ...state.clock, ...patch }) })),

  setFactionPool: (pool) => set({ factionPool: normalizeFactionPool(pool) }),

  setDrawTwo: (value) =>
    set((state) => ({
      // Random factions + draw-two is not a combinable pair (R44.5c attempt 2):
      // entering random mode cleared it in the creator; the store refuses it too.
      drawTwo:
        value === true && state.lobbyType === "random" && state.factionMode === "random"
          ? false
          : value === true,
    })),

  setLobbyType: (value) =>
    set((state) => {
      if (!isLobbyType(value) || value === state.lobbyType) return state;
      // Milty is a 6-player draft (R44.5c): seats resize to six and there is no
      // faction mode — a Random choice resets to "choose" (T-0533 attempt 2).
      return value === "milty"
        ? {
            lobbyType: value,
            factionMode: DEFAULT_FACTION_MODE,
            playerCount: MAX_PLAYERS,
            slots: resizeSlots(state.slots, MAX_PLAYERS),
          }
        : { lobbyType: value };
    }),

  setFactionMode: (value) =>
    set((state) => {
      if (!isFactionMode(value) || value === state.factionMode) return state;
      // Milty has no faction mode (R44.5c): "random" never applies to it.
      if (state.lobbyType === "milty" && value === "random") return state;
      return value === "random"
        ? {
            factionMode: value,
            drawTwo: false,
            slots: state.slots.map((slot) =>
              slot.factionId === RANDOM_FACTION && slot.startingTech.length === 0
                ? slot
                : { ...slot, factionId: RANDOM_FACTION, startingTech: [] },
            ),
          }
        : { factionMode: value };
    }),

  setMapString: (value) => set({ mapString: value }),

  setMiltySettings: (value) => set({ miltySettings: normalizeMiltySettings(value) }),

  setPax: (value) => set({ pax: value }),

  setPaxShardCopies: (value) =>
    set({
      paxShardCopies: Math.min(
        PAX_SHARD_COPIES_MAX,
        Math.max(PAX_SHARD_COPIES_MIN, Math.trunc(value)),
      ),
    }),

  goToStep: (index) =>
    set(() => ({
      currentStepIndex: Math.max(0, Math.min(index, SETUP_STEPS.length - 1)),
    })),

  nextStep: () =>
    set((state) => ({
      currentStepIndex: Math.min(state.currentStepIndex + 1, SETUP_STEPS.length - 1),
    })),

  prevStep: () =>
    set((state) => ({
      currentStepIndex: Math.max(state.currentStepIndex - 1, 0),
    })),

  reset: () =>
    set({
      playerCount: DEFAULT_PLAYERS,
      slots: initialSlots(),
      mapString: "",
      ...initialPax(),
      ...DEFAULT_LOBBY_SETTINGS,
      clock: { ...DEFAULT_LOBBY_SETTINGS.clock },
      lobbyType: DEFAULT_LOBBY_TYPE,
      factionMode: DEFAULT_FACTION_MODE,
      miltySettings: { ...MILTY_DEFAULTS, sliceSettings: { ...MILTY_DEFAULTS.sliceSettings } },
      currentStepIndex: 0,
    }),
}));

// ── Czysta logika walidacji i mapowania (testowalna bez Reacta) ───────────────────

/** Czy nazwa po strip mieści się w 0..MAX (pusta jest OK → backend nada auto). */
function isNameLengthValid(name: string): boolean {
  return name.trim().length <= MAX_NAME_LENGTH;
}

// Walidacje per reguła — każda zwraca komunikat (po polsku, wskazujący slot) albo
// `null`. Rozbite na osobne funkcje, by `validateSetup` mogła składać je w jedną
// regułę naraz.

/** Nazwy: długość + brak duplikatów niepustych (case-insensitive, po strip) — R7.4/R7.5. */
function validateNames(slots: SetupSlot[]): string | null {
  const seenNames = new Set<string>();
  for (let i = 0; i < slots.length; i++) {
    const slot = slots[i];
    if (!isNameLengthValid(slot.name)) {
      return `Player ${i + 1}: the name may have at most ${MAX_NAME_LENGTH} characters.`;
    }
    const normalized = slot.name.trim().toLowerCase();
    if (normalized.length > 0) {
      if (seenNames.has(normalized)) {
        return `Player ${i + 1}: the name "${slot.name.trim()}" is duplicated.`;
      }
      seenNames.add(normalized);
    }
  }
  return null;
}

/** Kolory: ze zbioru i bez duplikatów — R7.6/R7.8. */
function validateColors(slots: SetupSlot[]): string | null {
  const seenColors = new Set<string>();
  for (let i = 0; i < slots.length; i++) {
    const slot = slots[i];
    if (!AVAILABLE_COLORS.includes(slot.color)) {
      return `Player ${i + 1}: the color "${slot.color}" is not in the allowed set.`;
    }
    if (seenColors.has(slot.color)) {
      return `Player ${i + 1}: the color "${slot.color}" is duplicated.`;
    }
    seenColors.add(slot.color);
  }
  return null;
}

/** Miejsca przy stole: w zakresie i bez duplikatów. */
function validateSeats(slots: SetupSlot[]): string | null {
  const seen = new Set<number>();
  for (let i = 0; i < slots.length; i++) {
    const seat = slots[i].seat;
    if (!Number.isInteger(seat) || seat < 0 || seat >= SEAT_COUNT) {
      return `Player ${i + 1}: the seat is not valid.`;
    }
    if (seen.has(seat)) {
      return `Player ${i + 1}: the seat ${seat + 1} is duplicated.`;
    }
    seen.add(seat);
  }
  return null;
}

/**
 * Frakcje: bez duplikatów jawnych wyborów — R8.8 (losowe pomijamy, dobiera backend).
 *
 * Duplikat wykrywamy na dwóch poziomach, dokładnie jak backend
 * (`setup_service._resolve_factions` → `faction_family`):
 * 1. ten sam identyfikator frakcji (np. dwa razy `sol`);
 * 2. dwa RÓŻNE warianty jednej rodziny (np. `keleresm` + `keleresx`) — Council Keleres
 *    to jedna frakcja z trzema wariantami mentora, więc w grze może być tylko jeden
 *    (RULES.md 28.1). Bez tego kroku UI puszczało dwa warianty aż do błędu 422 backendu.
 *
 * Klucz do porównań: `familyOfVariant(id)` dla wariantów, sam `id` dla reszty.
 */
function validateFactions(slots: SetupSlot[]): string | null {
  const seenKeys = new Set<string>();
  for (let i = 0; i < slots.length; i++) {
    const slot = slots[i];
    if (slot.factionId === RANDOM_FACTION) continue;
    const key = familyOfVariant(slot.factionId) ?? slot.factionId;
    if (seenKeys.has(key)) {
      return `Player ${i + 1}: the faction is duplicated.`;
    }
    seenKeys.add(key);
  }
  return null;
}

/** Technologie startowe: liczba zaznaczeń == wymagana przez frakcję — R9.2/R9.5. */
function validateStartingTech(
  slots: SetupSlot[],
  factionById: Map<string, FactionInfo>,
): string | null {
  for (let i = 0; i < slots.length; i++) {
    const slot = slots[i];
    if (slot.factionId === RANDOM_FACTION) continue;
    // Frakcje z ODROCZONYM wyborem (Keleres, Deepwrought) wybierają technologie w grze,
    // nie w setupie — nie wymagamy od nich zaznaczenia (i tak nie mają panelu wyboru).
    if (hasDeferredStartingTech(slot.factionId)) continue;
    const faction = factionById.get(slot.factionId);
    const amount = faction?.starting_tech_amount ?? 0;
    if (amount > 0 && slot.startingTech.length !== amount) {
      return `Player ${i + 1}: choose exactly ${amount} starting technologies.`;
    }
  }
  return null;
}

/** Sterowanie: trudność i osobowość bota są opcjonalne (brak = losowo), więc bez błędów. */
function validateControl(_slots: SetupSlot[]): string | null {
  return null;
}

/**
 * Map string: puste = mapa domyślna (backend); inaczej ciąg nieujemnych liczb całkowitych
 * (ID kafelków, `0` = puste miejsce) rozdzielonych białymi znakami. To tylko szybki
 * test kształtu — czy kafelki istnieją, rozstrzyga backend (`parse_map_string`).
 */
export function validateMapString(mapString: string): string | null {
  const trimmed = mapString.trim();
  if (trimmed.length === 0 || trimmed === RANDOM_MAP) return null;
  const bad = trimmed.split(/\s+/).find((token) => !/^\d+$/.test(token));
  return bad === undefined
    ? null
    : `Map string: "${bad}" is not a tile number (use numbers separated by spaces).`;
}

/**
 * Pełna walidacja konfiguracji — wszystkie reguły naraz (R7.4–R7.6, R9.2/R9.5, R10.2).
 * Używana przy „Generuj" (ostatni krok): dopiero wtedy wymagamy kompletu. Zwraca
 * komunikat błędu (po polsku, wskazujący slot) albo `null`, gdy konfiguracja jest
 * kompletna i spójna.
 *
 * Uwaga: ostateczną, autorytatywną walidację robi backend (`resolve_players`); tu
 * blokujemy „Generuj", by nie wysyłać ewidentnie błędnej konfiguracji.
 */
export function validateSetup(
  slots: SetupSlot[],
  factionById: Map<string, FactionInfo>,
  mapString = "",
): string | null {
  return (
    validateMapString(mapString) ??
    validateNames(slots) ??
    validateSeats(slots) ??
    validateColors(slots) ??
    validateFactions(slots) ??
    validateStartingTech(slots, factionById) ??
    validateControl(slots)
  );
}

/**
 * Mapuje konfigurację setupu na `NewGameRequest` wysyłany do `/game/new`.
 *
 * - Puste nazwy → `undefined` (backend nada automatyczną, R7.3).
 * - `RANDOM_FACTION` → `faction_id: undefined` (backend losuje bez powtórzeń, R8.5).
 * - Technologie startowe dołączamy tylko gdy frakcja wymaga wyboru i gracz coś zaznaczył.
 * - HUMAN nie wysyła `difficulty` (R10.4).
 */
/** Lobby house settings carried by the new-game request (T-0467/T-0468/T-0473). */
export interface NewGameLobbySettings {
  vpsToWin?: number;
  /** Index into `players` (request order); `null`/omitted = random speaker. */
  speakerIndex?: SpeakerIndex;
  undoPolicy?: UndoPolicy;
  clock?: ClockSettings;
}

export function toNewGameRequest(
  slots: SetupSlot[],
  mapString: string,
  factionById: Map<string, FactionInfo>,
  seatPositions?: readonly string[],
  pax = false,
  paxShardCopies = 3,
  settings?: NewGameLobbySettings,
): {
  players: NewGamePlayer[];
  map_string?: string;
  random_map?: boolean;
  pax: boolean;
  pax_shard_copies?: number;
  vps_to_win: VpOption;
  speaker_index?: number;
  undo_policy: UndoPolicy;
  chess_clock?: { total_minutes: number; increment_seconds: number };
} {
  const house = {
    vps_to_win: isVpOption(settings?.vpsToWin) ? settings.vpsToWin : DEFAULT_LOBBY_SETTINGS.vpsToWin,
    undo_policy: isUndoPolicy(settings?.undoPolicy)
      ? settings.undoPolicy
      : DEFAULT_LOBBY_SETTINGS.undoPolicy,
    // A fixed speaker indexes `players` in request order (T-0467); random = omitted.
    ...(settings?.speakerIndex !== null && settings?.speakerIndex !== undefined
      ? { speaker_index: settings.speakerIndex }
      : {}),
    // Clock Off = omitted on the wire (`undefined` also overrides the settings-store
    // clock in `createNewGame`'s spread); no `settings` argument = legacy path, the
    // settings-store clock applies, so the key stays absent entirely.
    ...(settings?.clock ? { chess_clock: resolveClock(settings.clock) ?? undefined } : {}),
  };
  const players: NewGamePlayer[] = slots.map((slot) => {
    const name = slot.name.trim();
    const isRandom = slot.factionId === RANDOM_FACTION;
    const faction = isRandom ? undefined : factionById.get(slot.factionId);
    // Frakcje z odroczonym wyborem (Keleres, Deepwrought) NIE wysyłają technologii —
    // backend startuje je bez technologii, a wybór następuje w grze.
    const deferred = !isRandom && hasDeferredStartingTech(slot.factionId);
    const needsTechChoice = !deferred && (faction?.starting_tech_amount ?? 0) > 0;

    const player: NewGamePlayer = {
      faction_id: isRandom ? undefined : slot.factionId,
      name: name.length > 0 ? name : undefined,
      color: slot.color,
      // Pozycja miejsca (slot domowy) z konfiguracji silnika; brak → backend dobierze
      // miejsce wg kolejności gracza.
      home_position: seatPositions?.[slot.seat],
      control_type: slot.controlType,
      difficulty: slot.controlType === "BOT" ? slot.difficulty ?? undefined : undefined,
      personality: slot.controlType === "BOT" ? slot.personality ?? undefined : undefined,
    };
    if (needsTechChoice && slot.startingTech.length > 0) {
      player.starting_tech = slot.startingTech;
    }
    return player;
  });

  if (mapString.trim() === RANDOM_MAP) {
    return {
      players,
      random_map: true,
      pax,
      ...(pax ? { pax_shard_copies: resolvePaxShardCopies(paxShardCopies) } : {}),
      ...house,
    };
  }
  return {
    players,
    map_string: mapString.trim() || undefined,
    pax,
    ...(pax ? { pax_shard_copies: resolvePaxShardCopies(paxShardCopies) } : {}),
    ...house,
  };
}

