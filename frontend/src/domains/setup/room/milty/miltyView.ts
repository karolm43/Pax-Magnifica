/*
 * Pure Milty draft model for the lobby room (R44.5d, T-0536): everything the
 * order strip, the Slices/Factions/Positions tabs, the seat rows and the map
 * preview render from. The input is the server's public lobby shape
 * (`LobbyView.milty` / `draft.milty`, projected by T-0534 — slices with
 * values/features, faction pool, bans, picks, order, current turn, phase)
 * plus who I am (`mySeat`, host flag). No fetching, no React, no client-only
 * draft state: a refresh re-derives exactly this from the server view.
 */
import {
  sliceLetter,
  type MiltySliceView,
} from "../../creator/miltySettings";

/** One seat's picks in the public shape (`SeatPicks.to_dict` in core). */
export interface MiltySeatPicks {
  slice: number | null;
  faction: string | null;
  position: number | null;
}

/** The server's public Milty draft (`project_milty_into`, T-0534). */
export interface MiltyPublic {
  version?: number;
  phase: string;
  slices: MiltySliceView[];
  factions: string[];
  bansEnabled: boolean;
  banned: Record<string, string>;
  remainingFactions: string[];
  picks: MiltySeatPicks[];
  order: number[];
  currentTurn: { seat: number; action: string } | null;
  legalActions: {
    ban: string[];
    slice: number[];
    faction: string[];
    position: number[];
  } | null;
  history?: Array<{ action: string; seat: number | null; value: string | number | null }>;
  config?: unknown;
  mapString?: string;
}

/** The parts of a lobby view this module reads (top level or under `draft`). */
export interface MiltyLobbyViewLike {
  milty?: MiltyPublic | null;
  miltyMap?: string | null;
  /** The wire `LobbyView.draft` is `unknown`; only its milty fields are read. */
  draft?: unknown;
}

function draftMiltyFields(view: MiltyLobbyViewLike): {
  milty?: MiltyPublic | null;
  miltyMap?: string | null;
} {
  const draft = view.draft;
  if (typeof draft !== "object" || draft === null) return {};
  return draft as { milty?: MiltyPublic | null; miltyMap?: string | null };
}

/** A slice as the tabs render it: server fields kept, gaps filled with zeros. */
export function normalizeMiltySlice(raw: unknown): MiltySliceView {
  const record = (typeof raw === "object" && raw !== null ? raw : {}) as Record<string, unknown>;
  const tiles = Array.isArray(record.tiles)
    ? record.tiles.filter((t): t is string => typeof t === "string")
    : [];
  const value = typeof record.value === "number" ? record.value : typeof record.total === "number" ? record.total : 0;
  const optimal = (typeof record.optimal === "object" && record.optimal !== null
    ? record.optimal
    : {}) as Record<string, unknown>;
  const num = (v: unknown): number => (typeof v === "number" && Number.isFinite(v) ? v : 0);
  const rawFeatures: Record<string, unknown> =
    typeof record.features === "object" && record.features !== null
      ? (record.features as Record<string, unknown>)
      : {};
  const strList = (v: unknown): string[] =>
    Array.isArray(v) ? v.filter((x): x is string => typeof x === "string") : [];
  const features: MiltySliceView["features"] = {
    alpha: num(rawFeatures.alpha),
    beta: num(rawFeatures.beta),
    otherWormholes: strList(rawFeatures.otherWormholes),
    legendary: strList(rawFeatures.legendary),
    techSpecialties: strList(rawFeatures.techSpecialties),
    anomalies: strList(rawFeatures.anomalies),
  };
  return {
    tiles,
    value,
    total: value,
    breakdown: Array.isArray(record.breakdown)
      ? (record.breakdown as MiltySliceView["breakdown"])
      : [],
    optimal: {
      resources: num(optimal.resources),
      influence: num(optimal.influence),
      flex: num(optimal.flex),
    },
    features: {
      alpha: num(features.alpha),
      beta: num(features.beta),
      otherWormholes: features.otherWormholes ?? [],
      legendary: features.legendary ?? [],
      techSpecialties: features.techSpecialties ?? [],
      anomalies: features.anomalies ?? [],
    },
  };
}

/** The accepted draft from a lobby view, or null before the host accepts one. */
export function miltyPublicFromLobby(view: MiltyLobbyViewLike | null | undefined): MiltyPublic | null {
  if (!view) return null;
  const raw = view.milty ?? draftMiltyFields(view).milty ?? null;
  if (!raw || typeof raw !== "object") return null;
  return {
    ...raw,
    slices: (raw.slices ?? []).map(normalizeMiltySlice),
    factions: raw.factions ?? [],
    banned: raw.banned ?? {},
    remainingFactions: raw.remainingFactions ?? raw.factions ?? [],
    picks: raw.picks ?? [],
    order: raw.order ?? [],
    currentTurn: raw.currentTurn ?? null,
    legalActions: raw.legalActions ?? null,
    bansEnabled: raw.bansEnabled ?? false,
  };
}

/** The assembled live map preview string (top level wins, then the draft's). */
export function miltyMapStringFromLobby(
  view: MiltyLobbyViewLike | null | undefined,
  milty: MiltyPublic | null,
): string {
  if (!view) return milty?.mapString ?? "";
  return view.miltyMap ?? draftMiltyFields(view).miltyMap ?? milty?.mapString ?? "";
}

/** Board positions of a 36-token map string, in map-string order (R44.5d). */
export const BOARD_POSITIONS: readonly string[] = [
  "101", "102", "103", "104", "105", "106",
  "201", "202", "203", "204", "205", "206", "207", "208", "209", "210", "211", "212",
  "301", "302", "303", "304", "305", "306", "307", "308", "309", "310",
  "311", "312", "313", "314", "315", "316", "317", "318",
];

/** Non-empty tiles of an assembled map string, by board position. */
export function miltyMapTiles(mapString: string | null | undefined): Array<{ position: string; tile: string }> {
  if (!mapString) return [];
  const tokens = mapString.trim().split(/\s+/).filter(Boolean);
  const tiles: Array<{ position: string; tile: string }> = [];
  tokens.forEach((token, i) => {
    const position = BOARD_POSITIONS[i];
    if (position && token !== "0") tiles.push({ position, tile: token });
  });
  return tiles;
}

/** The snake: the drawn order, reversed, then the order again (18 picks). */
export function snakeOrder(order: readonly number[]): number[] {
  return [...order, ...[...order].reverse(), ...order];
}

export type MiltyPickKind = "slice" | "faction" | "position";

export interface MiltyOrderItem {
  /** Index into the flat ban/snake sequence. */
  index: number;
  seat: number;
  kind: "ban" | "pick";
  round: number | null;
  state: "done" | "current" | "next";
}

export interface MiltySeatSummary {
  seat: number;
  label: string;
  sliceIndex: number | null;
  sliceLabel: string | null;
  factionId: string | null;
  position: number | null;
  isSpeaker: boolean;
  isCurrent: boolean;
}

export interface MiltyModel {
  phase: string;
  phaseLabel: string;
  /** Seat whose turn it is (0-based), or null when nobody acts. */
  currentSeat: number | null;
  currentAction: "ban" | "pick" | null;
  /** I may act now: my seat's turn, or I am the host (any seat). */
  canAct: boolean;
  /** The acting seat is mine (the host's own seat included). */
  isMySeatTurn: boolean;
  /** Who to ban/pick for when I act (the current seat), or null. */
  actingSeat: number | null;
  /** Kinds the acting seat still needs, in pick order. */
  kindsLeft: MiltyPickKind[];
  sliceTaker: Map<number, number>;
  factionTaker: Map<string, number>;
  positionTaker: Map<number, number>;
  /** Faction id -> banning seat. */
  bannedBy: Map<string, number>;
  seatSummaries: MiltySeatSummary[];
  orderItems: MiltyOrderItem[];
  /** One-line status for the order strip ("Your turn: …" / "Waiting for …"). */
  turnLine: string;
  canBan: boolean;
  canPickSlice: boolean;
  canPickFaction: boolean;
  canPickPosition: boolean;
  isDone: boolean;
}

const KIND_LABEL: Record<MiltyPickKind, string> = {
  slice: "a slice",
  faction: "a faction",
  position: "a position",
};

function joinKinds(kinds: readonly MiltyPickKind[]): string {
  const labels = kinds.map((k) => KIND_LABEL[k]);
  if (labels.length <= 1) return labels[0] ?? "";
  return `${labels.slice(0, -1).join(", ")} or ${labels[labels.length - 1]}`;
}

export interface MiltyModelOptions {
  /** My lobby seat (0-based), or null when I hold none (host-operator). */
  mySeat: number | null;
  /** The host may ban/pick for any seat (R44.5d). */
  isHost: boolean;
  /** Display name per seat index (players, bots, open seats). */
  seatLabels: readonly string[];
}

export function deriveMiltyModel(milty: MiltyPublic, opts: MiltyModelOptions): MiltyModel {
  const { mySeat, isHost, seatLabels } = opts;
  const phase = milty.phase;
  const labelOf = (seat: number): string => seatLabels[seat] ?? `seat ${seat + 1}`;

  const sliceTaker = new Map<number, number>();
  const factionTaker = new Map<string, number>();
  const positionTaker = new Map<number, number>();
  milty.picks.forEach((picks, seat) => {
    if (picks.slice !== null && picks.slice !== undefined) sliceTaker.set(picks.slice, seat);
    if (picks.faction) factionTaker.set(picks.faction, seat);
    if (picks.position !== null && picks.position !== undefined) positionTaker.set(picks.position, seat);
  });
  const bannedBy = new Map<string, number>();
  for (const [seatKey, factionId] of Object.entries(milty.banned ?? {})) {
    const seat = Number(seatKey);
    if (Number.isInteger(seat)) bannedBy.set(factionId, seat);
  }

  const currentSeat = milty.currentTurn?.seat ?? null;
  const rawAction = milty.currentTurn?.action ?? null;
  const currentAction: "ban" | "pick" | null =
    rawAction === "ban" ? "ban" : rawAction === "pick" ? "pick" : null;
  const isMySeatTurn = currentSeat !== null && mySeat !== null && currentSeat === mySeat;
  const canAct = currentSeat !== null && currentAction !== null && (isHost || isMySeatTurn);

  const actingPicks = currentSeat !== null ? milty.picks[currentSeat] : undefined;
  const kindsLeft: MiltyPickKind[] = [];
  if (currentAction === "pick" && actingPicks) {
    if (actingPicks.slice === null || actingPicks.slice === undefined) kindsLeft.push("slice");
    if (!actingPicks.faction) kindsLeft.push("faction");
    if (actingPicks.position === null || actingPicks.position === undefined) kindsLeft.push("position");
  }

  // Flat order for the strip: bans first (one per seat in the drawn order,
  // only when bans are on — with bans off there are no ban items at all),
  // then the 18-pick snake. Done = how much of the sequence already happened.
  const bansOn = milty.bansEnabled === true || phase === "banning" || bannedBy.size > 0;
  const orderItems: MiltyOrderItem[] = [];
  if (phase === "banning" || phase === "picking" || phase === "done") {
    const bannedCount = bannedBy.size;
    if (bansOn) {
      milty.order.forEach((seat, index) => {
        orderItems.push({
          index,
          seat,
          kind: "ban",
          round: null,
          state: phase === "done" || index < bannedCount ? "done" : index === bannedCount && phase === "banning" ? "current" : "next",
        });
      });
    }
    const pickCount = milty.picks.reduce(
      (n, p) =>
        n + (p.slice !== null && p.slice !== undefined ? 1 : 0) + (p.faction ? 1 : 0) +
        (p.position !== null && p.position !== undefined ? 1 : 0),
      0,
    );
    snakeOrder(milty.order).forEach((seat, i) => {
      orderItems.push({
        index: (bansOn ? milty.order.length : 0) + i,
        seat,
        kind: "pick",
        round: Math.floor(i / Math.max(1, milty.order.length)) + 1,
        state: phase === "done" || i < pickCount ? "done" : i === pickCount && phase === "picking" ? "current" : "next",
      });
    });
  }

  const seatSummaries: MiltySeatSummary[] = milty.picks.map((picks, seat) => ({
    seat,
    label: labelOf(seat),
    sliceIndex: picks.slice ?? null,
    sliceLabel: picks.slice === null || picks.slice === undefined ? null : sliceLetter(picks.slice),
    factionId: picks.faction ?? null,
    position: picks.position ?? null,
    isSpeaker: picks.position === 1,
    isCurrent: seat === currentSeat,
  }));

  let turnLine: string;
  let phaseLabel: string;
  if (phase === "waiting") {
    phaseLabel = "Milty draft — waiting to start";
    turnLine = "Waiting for the host to start the draft.";
  } else if (phase === "done") {
    phaseLabel = "Draft complete";
    turnLine = "Draft complete — the host can start the game.";
  } else if (currentSeat === null) {
    phaseLabel = phase === "banning" ? "Ban round" : "Snake draft";
    turnLine = "Draft in progress…";
  } else if (currentAction === "ban") {
    phaseLabel = "Ban round";
    turnLine = canAct
      ? isMySeatTurn || !isHost
        ? "Your turn: ban a faction."
        : `Your turn: ban a faction for seat ${currentSeat + 1} (${labelOf(currentSeat)}).`
      : `Waiting for seat ${currentSeat + 1} (${labelOf(currentSeat)}) to ban a faction.`;
  } else {
    phaseLabel = "Snake draft";
    const missing = joinKinds(kindsLeft);
    turnLine = canAct
      ? isMySeatTurn || !isHost
        ? `Your turn: pick ${missing}.`
        : `Your turn: pick ${missing} for seat ${currentSeat + 1} (${labelOf(currentSeat)}).`
      : `Waiting for seat ${currentSeat + 1} (${labelOf(currentSeat)}) to pick.`;
  }

  return {
    phase,
    phaseLabel,
    currentSeat,
    currentAction,
    canAct,
    isMySeatTurn,
    actingSeat: canAct ? currentSeat : null,
    kindsLeft: canAct ? kindsLeft : [],
    sliceTaker,
    factionTaker,
    positionTaker,
    bannedBy,
    seatSummaries,
    orderItems,
    turnLine,
    canBan: canAct && currentAction === "ban",
    canPickSlice: canAct && currentAction === "pick" && kindsLeft.includes("slice"),
    canPickFaction: canAct && currentAction === "pick" && kindsLeft.includes("faction"),
    canPickPosition: canAct && currentAction === "pick" && kindsLeft.includes("position"),
    isDone: phase === "done",
  };
}
