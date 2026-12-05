import { useQuery } from "@tanstack/react-query";
import { parseErrorDetail } from "@/api/apiError";

/*
 * Formularz zagrania karty akcji (RULES.md 53). Backend opisuje, jakich decyzji wymaga karta
 * i jakie są legalne opcje na bieżącym stanie gry — front nie zna kart, tylko renderuje opis.
 */

/** Korzeń proxy do backendu silnika (jak w ``useBoardEditor``; NIE ``/bot/api``). */
const BOT_ROOT = "/bot";

/** Jedna opcja wyboru: ``id`` jest unikalne w obrębie wejścia, ``value`` trafia do parametrów. */
export type ActionCardOption = {
  id: string;
  value: unknown;
  label: string;
  /** Dane strukturalne dla graficznych formularzy (np. Transit Diodes). */
  meta?: Record<string, unknown>;
};

/**
 * Field applies only when an EARLIER field is answered with one of ``in`` (option values, not
 * ids) / with anything but ``not_in`` (``core/offer_inputs.when_in``). Hidden = not validated
 * and left out of the parameters.
 */
export type InputCondition = {
  key: string;
  in?: unknown[];
  not_in?: unknown[];
  /** At least N picks in the earlier field (``offer_inputs.when_count_gte``). */
  min_count?: number;
};

/** How many picks an answer holds: list length, a number's value, 1 for any other answer. */
function answerCount(value: unknown): number {
  if (Array.isArray(value)) return value.length;
  if (typeof value === "number") return value;
  return value === undefined || value === null ? 0 : 1;
}

type InputBase = {
  key: string;
  label: string;
  hint: string;
  /** Branch of an "A or B" decision: exactly one input of the group is answered. */
  exclusive?: string;
  when?: InputCondition;
};

export type ActionCardInput =
  | (InputBase & {
      kind: "choice";
      /** Gdy true, słownik z wybranej opcji jest wklejany do parametrów (np. cel Lucky Shot). */
      merge: boolean;
      options: ActionCardOption[];
      /** Wartość opcji „Auto” - tylko walka i wydawanie (przycisk „Auto”; pominięte pole = ta opcja). */
      auto?: unknown;
      /** Pole wolno pominąć (np. cel dla 2. jednostki, gdy wybrano jedną) - efekt sprawdza resztę. */
      optional?: boolean;
      /** ``list`` = zwykła lista kafelków (np. technologie do oddania), bez okna drzewa. */
      display?: "list";
    })
  | (InputBase & {
      kind: "multi";
      min: number;
      max: number;
      /** Limit while commodities are not spent as trade goods (`COMMODITIES_KEY`). */
      baseMax?: number;
      options: ActionCardOption[];
      /** Wejście jest płatnością: koszt, czym się płaci i które pole liczbowe to TG. */
      payment?: { cost: number; valueKind: string; tradeGoods: string };
      /** Option values picked by the "Auto" button - combat and spending only. */
      auto?: unknown[];
    })
  /**
   * "Take X, put it in Y", one pair at a time (`offer_inputs.pairs`): the player picks a source,
   * then its target; the answer is a list of `"<source>><target>"` (`PAIR_SEP`). A source without
   * a target is a started pair and keeps the form incomplete.
   */
  | (InputBase & {
      kind: "pairs";
      min: number;
      max: number;
      sources: ActionCardOption[];
      targets: ActionCardOption[];
      sourceLabel: string;
      targetLabel: string;
      distinctSources?: boolean;
      distinctTargets?: boolean;
    })
  | (InputBase & {
      kind: "number";
      min: number;
      max: number;
      /** Limit while commodities are not spent as trade goods (`COMMODITIES_KEY`). */
      baseMax?: number;
      /** Wartość „Auto” - tylko walka i wydawanie (przycisk „Auto” w polu); bez niej start = ``min``. */
      auto?: number;
      /** ``{from, to, unit}`` = ile jednostek przenieść z planety na planetę (``RouteNumbersField``). */
      meta?: Record<string, unknown>;
    })
  /** Tylko informacja (bez wyboru); ``options`` = legalne cele, pusta lista blokuje zagranie. */
  | (InputBase & {
      kind: "info";
      options: ActionCardOption[];
      /** Show `options` as read-only chips: cards the player looks at (So Ata, Kyver). */
      show?: boolean;
    })
  /** „Zbadaj technologię”: pełne okno badania (``TechnologyOverlay``) z opisem ``research``. */
  | (InputBase & { kind: "research"; research: Record<string, unknown> });

/** Form toggle "spend commodities as trade goods" (`spend_scope.FLAG`, RULES.md 62.25). */
export const COMMODITIES_KEY = "commodities_as_trade_goods";

/** Separator inside a `pairs` answer: `"<source>><target>"` (`offer_inputs.MOVE_SEP`). */
export const PAIR_SEP = ">";

/** Option VALUE an answer stands for (choice id -> value; numbers as they are). */
function answerValue(input: ActionCardInput, value: FormValue | undefined): unknown {
  if (value === undefined || value === null) return undefined;
  if (input.kind === "choice") return input.options.find((o) => o.id === value)?.value;
  if (input.kind === "multi") {
    const ids = Array.isArray(value) ? value : [];
    return ids.length ? ids.map((id) => input.options.find((o) => o.id === id)?.value) : undefined;
  }
  return value;
}

/** Option value as it goes to the engine (a non-primitive falls back to the option id). */
function optionValue(option: ActionCardOption): string {
  const value = option.value;
  return typeof value === "string" || typeof value === "number" ? String(value) : option.id;
}

function answered(value: FormValue | undefined): boolean {
  return value !== undefined && value !== null && !(Array.isArray(value) && value.length === 0);
}

/**
 * Inputs that apply to the current answers: ``when`` conditions evaluated against earlier
 * (active) fields - the same rule as ``offer_inputs.condition_met`` in the engine.
 */
export function activeInputs(
  inputs: ActionCardInput[],
  values: Record<string, FormValue>,
): ActionCardInput[] {
  const active: ActionCardInput[] = [];
  const seen = new Map<string, unknown>();
  for (const input of inputs) {
    const cond = input.when;
    if (cond) {
      if (!seen.has(cond.key)) continue;
      const v = seen.get(cond.key);
      if (cond.in && !cond.in.some((x) => x === v)) continue;
      if (cond.not_in && cond.not_in.some((x) => x === v)) continue;
      if (cond.min_count !== undefined && answerCount(v) < cond.min_count) continue;
    }
    const limited =
      (input.kind === "number" || input.kind === "multi") &&
      input.baseMax !== undefined &&
      seen.get(COMMODITIES_KEY) !== "yes";
    active.push(limited ? { ...input, max: input.baseMax as number } : input);
    const v = answerValue(input, values[input.key]);
    if (v !== undefined || (input.kind === "choice" && answered(values[input.key]))) {
      seen.set(input.key, v ?? null);
    }
  }
  return active;
}

/** Keys of the OTHER branches of ``key``'s "A or B" group (cleared when ``key`` is answered). */
export function exclusiveSiblings(inputs: ActionCardInput[], key: string): string[] {
  const group = inputs.find((i) => i.key === key)?.exclusive;
  if (!group) return [];
  return inputs.filter((i) => i.exclusive === group && i.key !== key).map((i) => i.key);
}

/** Wejście z opcjami do wyboru (choice / multi / info). */
function optionCount(input: ActionCardInput): number | null {
  return "options" in input ? input.options.length : null;
}

/**
 * Czy któreś wejście nie ma dość legalnych opcji (formularz nie do rozstrzygnięcia). Ta sama
 * reguła co ``action_cards._has_legal_choices`` w silniku.
 */
export function hasNoLegalOption(inputs: ActionCardInput[]): boolean {
  const enough = (input: ActionCardInput) => {
    const count = optionCount(input);
    return count === null || count >= (input.kind === "multi" ? input.min : 1);
  };
  const groups = new Map<string, boolean>();
  for (const input of inputs) {
    if (input.when) continue; // dependent: applies only after the controlling answer
    if (input.exclusive) groups.set(input.exclusive, (groups.get(input.exclusive) ?? false) || enough(input));
    else if (!enough(input)) return true;
  }
  return [...groups.values()].some((ok) => !ok);
}

export type ActionCardForm = {
  card_id: string;
  name: string;
  text: string;
  /** Czego dotyczy karta teraz i co da (podgląd z silnika) — null, gdy brak. */
  summary?: string | null;
  /** False = silnik nie automatyzuje karty: zagranie ją odrzuca, skutek rozstrzyga operator. */
  implemented: boolean;
  inputs: ActionCardInput[];
};

/** Pobiera formularz karty dla gracza (karta musi być w jego ręce, inaczej 422). */
export function useActionCardForm(
  cardId: string | null,
  playerId: string | null,
  /** Migawka historii (hold-rewind): formularz liczony na stanie z tamtej chwili. */
  seq?: number,
) {
  return useQuery({
    queryKey: ["actionCardForm", cardId, playerId, seq ?? null],
    enabled: Boolean(cardId && playerId),
    // Opcje zależą od bieżącego stanu gry — nie cache'ujemy między otwarciami.
    staleTime: 0,
    gcTime: 0,
    retry: false,
    queryFn: async () => {
      const id = encodeURIComponent(cardId ?? "");
      const player = encodeURIComponent(playerId ?? "");
      const url =
        seq === undefined
          ? `${BOT_ROOT}/action-card/${id}/inputs?player_id=${player}`
          : `${BOT_ROOT}/hold/${id}/inputs?player_id=${player}&seq=${seq}`;
      const response = await fetch(url);
      if (!response.ok) {
        // 422 niesie powód z silnika (np. karty nie ma w ręce); inne kody = błąd serwera/trasy.
        const raw = await response.text().catch(() => "");
        let detail = `Error ${response.status}`;
        try {
          const parsed = JSON.parse(raw) as { detail?: unknown };
          if (typeof parsed.detail === "string") detail = parsed.detail;
        } catch {
          // nie-JSON - zostaje kod statusu
        }
        throw new Error(detail);
      }
      return (await response.json()) as ActionCardForm;
    },
  });
}

/** Wartość pola formularza: wybrane id opcji / lista id / liczba. */
export type FormValue = string | null | string[] | number;

/**
 * Składa parametry żądania z wartości formularza. ``ready`` = wszystkie wymagane pola
 * wypełnione w dozwolonych zakresach (przycisk „Play” wolno nacisnąć).
 */
export function buildActionCardParams(
  inputs: ActionCardInput[],
  values: Record<string, FormValue>,
): { params: Record<string, unknown>; ready: boolean } {
  const params: Record<string, unknown> = {};
  let ready = true;
  const active = activeInputs(inputs, values);
  // "A or B": exactly one branch answered; the other branches stay out of the parameters.
  const branches = new Map<string, number>();
  for (const input of active) {
    if (!input.exclusive) continue;
    branches.set(input.exclusive, (branches.get(input.exclusive) ?? 0) + (answered(values[input.key]) ? 1 : 0));
  }
  if ([...branches.values()].some((n) => n !== 1)) ready = false;
  for (const input of active) {
    const value = values[input.key];
    if (input.exclusive && !answered(value)) continue;
    if (input.kind === "choice") {
      const option = input.options.find((o) => o.id === value);
      if (!option) {
        if (!input.optional) ready = false;
        continue;
      }
      if (input.merge && typeof option.value === "object" && option.value !== null) {
        Object.assign(params, option.value);
      } else {
        params[input.key] = option.value;
      }
    } else if (input.kind === "multi") {
      const ids = Array.isArray(value) ? value : [];
      if (ids.length < input.min || ids.length > input.max) ready = false;
      params[input.key] = ids
        .map((id) => input.options.find((o) => o.id === id)?.value)
        .filter((v) => v !== undefined);
    } else if (input.kind === "pairs") {
      const entries = Array.isArray(value) ? value : [];
      // Every started pair needs a target: a bare source id (no PAIR_SEP) blocks "Use".
      const complete = entries.filter((entry) => entry.includes(PAIR_SEP));
      if (complete.length !== entries.length) ready = false;
      if (complete.length < input.min || complete.length > input.max) ready = false;
      // Same rule as ``multi``: option IDs are form values, the engine receives option VALUES.
      params[input.key] = complete.map((entry) => {
        const at = entry.lastIndexOf(PAIR_SEP);
        const source = input.sources.find((option) => option.id === entry.slice(0, at));
        const target = input.targets.find((option) => option.id === entry.slice(at + PAIR_SEP.length));
        if (!source || !target) {
          ready = false;
          return entry;
        }
        return `${optionValue(source)}${PAIR_SEP}${optionValue(target)}`;
      });
    } else if (input.kind === "number") {
      const amount = typeof value === "number" ? value : (input.auto ?? input.min);
      if (amount < input.min || amount > input.max) ready = false;
      params[input.key] = amount;
    }
  }
  // Płatność (planety + TG oznaczone przez backend jako ``payment``): gotowe dopiero, gdy
  // wybrane planety i trade goods pokrywają koszt - inaczej silnik i tak odrzuci odpowiedź.
  for (const input of active) {
    if (input.kind !== "multi" || !input.payment) continue;
    const ids = Array.isArray(values[input.key]) ? (values[input.key] as string[]) : [];
    const fromPlanets = input.options
      .filter((o) => ids.includes(o.id))
      .reduce((sum, o) => sum + (typeof o.meta?.value === "number" ? o.meta.value : 0), 0);
    const tg = params[input.payment.tradeGoods];
    if (fromPlanets + (typeof tg === "number" ? tg : 0) < input.payment.cost) ready = false;
  }
  return { params, ready };
}

/** Czy karta z ręki jest zagrywalna TERAZ jako akcja (decyzja silnika, nie UI). */
export type ActionCardPlayability = {
  card_id: string;
  playable: boolean;
  /** Powód, gdy nie - pokazywany w podpowiedzi karty. */
  reason: string | null;
  implemented: boolean;
  /** Karta reakcji (okno inne niż ACTION): dok sygnalizuje ją także zwinięty (RULES.md 54.8). */
  reaction?: boolean;
  /**
   * Okno minęło ostatnim krokiem (np. Public Disgrace po wyborze rywala): zagranie cofa grę do
   * tej migawki (hold-rewind, RULES.md 53.7).
   */
  hold_seq?: number | null;
};

/**
 * Zagrywalność kart akcji z ręki gracza (po ``card_id``). Odświeżana co kilka sekund, bo zależy
 * od tury, fazy, okien i celów na planszy; dok ręki pozwala podnieść tylko karty zagrywalne.
 */
/** Odpowiedź ``/action-card/playable``: karty + limit ręki (R_action_cards, RULES.md 53.8). */
type PlayableResponse = {
  cards: ActionCardPlayability[];
  /** Ile kart gracz musi odrzucić do limitu ręki (0 = w limicie). */
  discard?: number;
  handLimit?: number | null;
};

function playableQuery(playerId: string | null, enabled: boolean) {
  return {
    queryKey: ["actionCardPlayable", playerId],
    enabled: Boolean(playerId) && enabled,
    staleTime: 0,
    refetchInterval: 3000,
    retry: false,
    queryFn: async (): Promise<PlayableResponse> => {
      const url = `${BOT_ROOT}/action-card/playable?player_id=${encodeURIComponent(playerId ?? "")}`;
      const response = await fetch(url);
      if (!response.ok) throw new Error(`Error ${response.status}`);
      return (await response.json()) as PlayableResponse;
    },
  };
}

const byCardId = (data: PlayableResponse): Record<string, ActionCardPlayability> =>
  Object.fromEntries(data.cards.map((card) => [card.card_id, card]));

const handLimitOf = (data: PlayableResponse): { discard: number; handLimit: number | null } => ({
  discard: data.discard ?? 0,
  handLimit: data.handLimit ?? null,
});

export function useActionCardPlayability(playerId: string | null, enabled: boolean) {
  return useQuery({ ...playableQuery(playerId, enabled), select: byCardId });
}

/**
 * Limit ręki kart akcji: ile kart gracz musi odrzucić (to samo zapytanie co zagrywalność — jeden
 * fetch). Nadwyżkę odrzuca się przeciągnięciem karty na stos odrzuconych.
 */
export function useHandLimit(playerId: string | null, enabled: boolean) {
  return useQuery({ ...playableQuery(playerId, enabled), select: handLimitOf });
}

/** Odrzuca wybraną kartę akcji ponad limit ręki; zwraca komunikat błędu albo null. */
export async function postDiscardExcess(actorId: string, cardId: string): Promise<string | null> {
  const response = await fetch(`${BOT_ROOT}/action-card/discard-excess`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ actor_id: actorId, card_id: cardId }),
  });
  if (response.ok) return null;
  const raw = await response.text().catch(() => "");
  try {
    const parsed = JSON.parse(raw) as { detail?: unknown };
    if (typeof parsed.detail === "string") return parsed.detail;
  } catch {
    // nie-JSON — zostaje kod statusu
  }
  return `Error ${response.status}`;
}

/** Shows the chosen action cards from the hand to everyone (R_action_cards); error text or null. */
export async function postRevealActionCards(
  actorId: string,
  cards: string[],
): Promise<string | null> {
  const response = await fetch(`${BOT_ROOT}/action-card/reveal`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ actor_id: actorId, cards }),
  });
  if (response.ok) return null;
  const raw = await response.text().catch(() => "");
  try {
    const parsed = JSON.parse(raw) as { detail?: unknown };
    if (typeof parsed.detail === "string") return parsed.detail;
  } catch {
    // nie-JSON — zostaje kod statusu
  }
  return `Error ${response.status}`;
}

/** Krok historii, do którego można się cofnąć kartą (HOLD, RULES.md 53.7). */
export type HoldStep = {
  seq: number;
  label: string;
  nextLabel?: string | null;
  /** Numer cofanego kroku (wpis feedu Activity o tym `seq` opisuje go po ludzku). */
  nextSeq?: number | null;
  round: number;
  phase: string;
  stepsBack: number;
  cards: { card_id: string; name: string; window: string }[];
};

export type HoldCandidates = { steps: HoldStep[]; limitReason: string | null };

/** Kroki, do których gracz może się cofnąć z kartą (od najnowszego); odświeżane przy otwartym panelu. */
export function useHoldCandidates(playerId: string | null, enabled: boolean) {
  return useQuery({
    queryKey: ["holdCandidates", playerId],
    enabled: Boolean(playerId) && enabled,
    staleTime: 0,
    refetchInterval: 3000,
    retry: false,
    queryFn: async (): Promise<HoldCandidates> => {
      const response = await fetch(
        `${BOT_ROOT}/hold/candidates?player_id=${encodeURIComponent(playerId ?? "")}`,
      );
      if (!response.ok) throw new Error(`Error ${response.status}`);
      const data = (await response.json()) as Partial<HoldCandidates>;
      return { steps: data.steps ?? [], limitReason: data.limitReason ?? null };
    },
  });
}

/** Pas / zwolnienie okna Sabotage (``held_play``). Błędy (np. za wcześnie) są ignorowane. */
/** Pas / zwolnienie pauzy ochronnej w kluczowym oknie reakcji (RULES.md 54.10). */
export async function postReactionPause(action: "pass" | "release" | "wait", actorId: string): Promise<void> {
  await fetch(`${BOT_ROOT}/reaction-pause/${action}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ actor_id: actorId }),
  }).catch(() => undefined);
}

/** „Skip all reactions” gracza (RULES.md 54.11): silnik pasuje za niego w każdym oknie reakcji. */
export async function postAutoPass(actorId: string, enabled: boolean): Promise<void> {
  const response = await fetch(`${BOT_ROOT}/reaction-settings/auto-pass`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ actor_id: actorId, enabled }),
  });
  if (!response.ok) throw new Error(`Failed to change auto-pass (${response.status}).`);
}

/** Zmiana prywatnych preferencji reakcji (RULES.md 54.12); pominięte pola bez zmian. */
export type ReactionPrefsChange = {
  declare?: Record<string, string | null>;
  only_involved?: boolean;
  mute_cards?: Record<string, boolean>;
  mute_offers?: Record<string, boolean>;
  /** Klucz komponentu -> zasięg (combat/turn/round/always); null = odwołanie. */
  mute_components?: Record<string, string | null>;
  /** New declarations lapse when another player makes a move (RULES.md 54.13). */
  unless_changes?: boolean;
  /** Combat hit auto-assignment: off / sustain / cheap (RULES.md 54.14). */
  auto_hits?: string;
  /** The player read the "pre-pass cancelled" notices. */
  clear_notices?: boolean;
};

export async function postReactionPrefs(actorId: string, change: ReactionPrefsChange): Promise<void> {
  const response = await fetch(`${BOT_ROOT}/reaction-settings/prefs`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ actor_id: actorId, ...change }),
  });
  if (!response.ok) throw new Error(`Failed to change reaction settings (${response.status}).`);
}

/** Host włącza „Quick windows” w trwającej grze (RULES.md 54.12). */
export async function postQuickReactionWindows(enabled: boolean): Promise<void> {
  const response = await fetch(`${BOT_ROOT}/reaction-settings/quick`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ enabled }),
  });
  if (!response.ok) throw new Error(`Failed to change quick windows (${response.status}).`);
}

/** Host ustawia stałą długość okien reakcji w trwającej grze (RULES.md 54.11). */
export async function postReactionWindowSeconds(seconds: number): Promise<void> {
  const response = await fetch(`${BOT_ROOT}/reaction-settings/window`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ seconds }),
  });
  if (!response.ok) throw new Error(`Failed to set reaction windows (${response.status}).`);
}

/** Host sets the shorter pause after a strategy card is played (2026-12-05). */
export async function postStrategyReactionWindowSeconds(seconds: number): Promise<void> {
  const response = await fetch(`${BOT_ROOT}/reaction-settings/strategy-window`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ seconds }),
  });
  if (!response.ok) throw new Error(`Failed to set the strategy-card pause (${response.status}).`);
}

/** Host sets the bluff auto-pass range (0-60 s) used with Quick windows (RULES.md 54.13). */
export async function postReactionJitter(seconds: number): Promise<void> {
  const response = await fetch(`${BOT_ROOT}/reaction-settings/jitter`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ seconds }),
  });
  if (!response.ok) throw new Error(`Failed to set quick-window jitter (${response.status}).`);
}

export async function postHeld(
  action: "pass" | "release" | "wait" | "freeze" | "unfreeze",
  actorId: string,
): Promise<void> {
  await fetch(`${BOT_ROOT}/action-card/held/${action}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ actor_id: actorId }),
  }).catch(() => undefined);
}

/** Undo gracza (RULES.md 44.7): czy mogę teraz cofnąć swój ostatni krok, a jeśli nie — dlaczego. */
export type PlayerUndoStatus = {
  available: boolean;
  reason: string | null;
  label: string | null;
  undone_seq: number | null;
};

export function usePlayerUndo(playerId: string | null) {
  return useQuery({
    queryKey: ["playerUndo", playerId],
    enabled: Boolean(playerId),
    staleTime: 0,
    refetchInterval: 2500,
    retry: false,
    queryFn: async (): Promise<PlayerUndoStatus> => {
      const response = await fetch(
        `${BOT_ROOT}/undo/mine?player_id=${encodeURIComponent(playerId ?? "")}`,
      );
      if (!response.ok) throw new Error(`Error ${response.status}`);
      return (await response.json()) as PlayerUndoStatus;
    },
  });
}

/** Cofa ostatni krok gracza; zwraca komunikat błędu (422) albo ``null``. */
export async function postPlayerUndo(playerId: string): Promise<string | null> {
  const response = await fetch(`${BOT_ROOT}/undo/mine`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ player_id: playerId }),
  }).catch(() => null);
  if (response === null) return "The server is not responding.";
  if (response.ok) return null;
  const raw = await response.text().catch(() => "");
  return parseErrorDetail(raw, response.status);
}
