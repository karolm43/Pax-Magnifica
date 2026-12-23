/*
 * One-screen lobby room state (T-0473): everything the room UI renders from.
 *
 * Seats come from the setup store (same slots the wizard used), settings are the
 * store's lobby slice, ownership + server-dealt offers come from the lobby role
 * (`setupSync.ts`). The host edits everything; a guest edits only their own seat and
 * only its guest fields (name/faction/tech/colour/seat), mirroring the server's
 * `GUEST_FIELDS` — and with draw two live, only one of their dealt offers.
 *
 * Layout is T-0474; this hook is logic only.
 */
import { useEffect, useMemo, useRef, useState } from "react";
import {
  RANDOM_FACTION,
  toNewGameRequest,
  useSetupStore,
  validateSetup,
  type ControlType,
  type SetupSlot,
} from "../useSetupStore";
import { familyOfVariant } from "../factionVariants";
import { canEditSlot, seatLobbyPlayers, useLobbyRole } from "@/domains/network/setupSync";
import { createNewGame, type FactionInfo } from "@/api/useNewGame";
import type {
  ClockSettings,
  LobbySettings,
  SpeakerIndex,
  UndoPolicy,
  VpOption,
} from "./lobbySettings";

export type LobbyNewGameRequest = ReturnType<typeof toNewGameRequest>;

/** One seat of the room: a store slot plus who owns it and what was dealt to it. */
export interface LobbySeat {
  /** Index into `slots`/`players` (request order) — also the speaker-index order. */
  index: number;
  slot: SetupSlot;
  /** Slot name, else the owner's lobby name, else `Player <n>`. */
  displayName: string;
  owner: string | null;
  ownerName: string | null;
  isMine: boolean;
  canEdit: boolean;
  controlType: ControlType;
  isBot: boolean;
  factionId: string;
  color: string;
  /** Table position (`slot.seat`, 0-based). */
  position: number;
  /** Draw-two offers dealt to this seat, or `null` when no deal is live for it. */
  offer: string[] | null;
}

const GUEST_SEAT_FIELDS = new Set<keyof SetupSlot>([
  "factionId",
  "color",
  "seat",
  "name",
]);

function seatDisplayName(
  slot: SetupSlot,
  index: number,
  ownerName: string | null | undefined,
): string {
  return slot.name.trim() || ownerName || `Player ${index + 1}`;
}

const joinNumbers = (numbers: number[]): string =>
  numbers.length <= 1
    ? String(numbers[0] ?? "")
    : `${numbers.slice(0, -1).join(", ")} and ${numbers[numbers.length - 1]}`;

/**
 * Bots take their first draw-two offer (T-0473): a BOT seat whose faction is not one of
 * its offers (unset/random) gets `offer[0]`. Pure; returns the same slots when nothing
 * changes. Human seats are never touched.
 */
export function applyBotOfferPicks(
  slots: readonly SetupSlot[],
  offers: Record<string, string[]> | undefined,
  drawTwo: boolean,
): SetupSlot[] {
  if (!drawTwo || !offers) return slots as SetupSlot[];
  let changed = false;
  const next = slots.map((slot, i) => {
    const offer = offers[String(i)] ?? [];
    if (slot.controlType !== "BOT" || offer.length === 0 || offer.includes(slot.factionId)) {
      return slot;
    }
    changed = true;
    return { ...slot, factionId: offer[0] };
  });
  return changed ? next : (slots as SetupSlot[]);
}

export interface StartBlockerOptions {
  /** A network lobby is open (seats then need an owner or a bot). */
  active: boolean;
  owners: readonly (string | null)[];
  ownerNames?: readonly (string | null)[];
  drawTwo: boolean;
  offers?: Record<string, string[]>;
  /** Per dealt seat: has it picked one of its offers? (T-0511; booleans only). */
  picked?: Record<string, boolean>;
  speakerIndex?: SpeakerIndex;
  factionById?: Map<string, FactionInfo>;
  mapString?: string;
  /**
   * Milty lobby (T-0536): the accepted draft's phase, or null/undefined in a
   * Random lobby. While set, the draft decides factions/map/speaker: the
   * game cannot start until it is `done`, and the slot-based faction/tech/
   * speaker validation below does not apply (slots carry no picks).
   */
  miltyPhase?: string | null;
}

/**
 * Why the host cannot start yet, in plain sentences for the Start button:
 * seats with neither player nor bot, humans who have not picked from their draw-two
 * offers, duplicated colours/factions, a first speaker outside the seats, and any
 * remaining wizard validation (names, seats, colours, map string).
 */
export function computeStartBlockers(
  slots: readonly SetupSlot[],
  opts: StartBlockerOptions,
): string[] {
  const blockers: string[] = [];

  if (opts.active) {
    const emptySeats = slots
      .map((slot, i) =>
        slot.controlType === "HUMAN" && (opts.owners[i] ?? null) === null ? slot.seat + 1 : null,
      )
      .filter((n): n is number => n !== null)
      .sort((a, b) => a - b);
    if (emptySeats.length > 0) {
      blockers.push(`Seats ${joinNumbers(emptySeats)} need a player or a bot`);
    }
  }

  if (opts.drawTwo && (opts.offers || opts.picked)) {
    // Offers are secret per seat (T-0511): this client normally sees only its
    // own seat's offer list. A deal is live when any offer or picked entry is
    // present; other seats are judged by the published picked boolean (and,
    // when it is absent, by whether their slot still holds no concrete pick).
    const dealLive =
      (opts.offers && Object.keys(opts.offers).length > 0) ||
      (opts.picked && Object.keys(opts.picked).length > 0);
    if (dealLive) {
      slots.forEach((slot, i) => {
        // A bot seat takes its first offer (see `applyBotOfferPicks`) — never a blocker.
        if (slot.controlType === "BOT") return;
        const offer = opts.offers?.[String(i)] ?? [];
        const notPicked = () =>
          blockers.push(
            `${seatDisplayName(slot, i, opts.ownerNames?.[i])} has not picked a faction yet`,
          );
        if (offer.length > 0) {
          if (
            slot.factionId === RANDOM_FACTION ||
            slot.factionId === "" ||
            !offer.includes(slot.factionId)
          ) {
            notPicked();
          }
          return;
        }
        const picked = opts.picked?.[String(i)];
        if (picked === false) {
          notPicked();
        } else if (
          picked === undefined &&
          (slot.factionId === RANDOM_FACTION || slot.factionId === "")
        ) {
          notPicked();
        }
      });
    }
  }

  const seenColors = new Set<string>();
  let duplicateColor = false;
  for (const slot of slots) {
    if (seenColors.has(slot.color)) duplicateColor = true;
    seenColors.add(slot.color);
  }
  if (duplicateColor) blockers.push("Two seats use the same colour");

  const seenFactions = new Set<string>();
  let duplicateFaction = false;
  for (const slot of slots) {
    if (slot.factionId === RANDOM_FACTION || slot.factionId === "") continue;
    const key = familyOfVariant(slot.factionId) ?? slot.factionId;
    if (seenFactions.has(key)) duplicateFaction = true;
    seenFactions.add(key);
  }
  if (duplicateFaction && opts.miltyPhase == null) blockers.push("Two seats picked the same faction");

  if (opts.miltyPhase != null && opts.miltyPhase !== "done") {
    blockers.push("The Milty draft is not complete yet");
  }

  if (
    opts.miltyPhase == null &&
    opts.speakerIndex !== null &&
    opts.speakerIndex !== undefined &&
    (!Number.isInteger(opts.speakerIndex) ||
      opts.speakerIndex < 0 ||
      opts.speakerIndex >= slots.length)
  ) {
    blockers.push("The first speaker is not one of the seats");
  }

  if (opts.factionById && opts.miltyPhase == null) {
    const error = validateSetup([...slots], opts.factionById, opts.mapString ?? "");
    if (
      error !== null &&
      !(duplicateColor && /color.*duplicated/i.test(error)) &&
      !(duplicateFaction && /faction.*duplicated/i.test(error))
    ) {
      blockers.push(error);
    }
  }

  return blockers;
}

export interface UseLobbyRoomOptions {
  /** Playable factions (the wizard's `/factions` list); validation uses it when given. */
  factions?: readonly FactionInfo[];
  /** Engine seat positions by table seat (`EngineConfigInfo.seats`). */
  seatPositions?: readonly string[];
  /** Network lobby open: the default submit path seats the lobby players. */
  networkLobby?: boolean;
  /**
   * With `networkLobby`: a fresh lobby answer says the game has not started. Together
   * with the active lobby role it is the only thing that opens Start (`networkStartBlocked`);
   * local play never sets `networkLobby` and needs neither.
   */
  lobbyWaiting?: boolean;
  /** Replaces the default submit path (`createNewGame` + seating); tests inject this. */
  onStart?: (request: LobbyNewGameRequest) => Promise<void>;
  /** Milty lobby: accepted draft phase from the lobby view (T-0536); null = Random. */
  miltyPhase?: string | null;
}

export interface UseLobbyRoomResult {
  seats: LobbySeat[];
  settings: LobbySettings;
  isGuest: boolean;
  mySlot: number | null;
  canEditSettings: boolean;
  setVpsToWin: (value: VpOption) => void;
  setSpeakerIndex: (value: SpeakerIndex) => void;
  setUndoPolicy: (value: UndoPolicy) => void;
  setClock: (patch: Partial<ClockSettings>) => void;
  // Player count, faction pool and draw-two have no room setters any more: they
  // are fixed when the lobby opened (T-0533) and live in the creator/store only.
  /** Edits a seat when allowed (guest: own seat + guest fields + dealt offers only). */
  updateSeat: (index: number, patch: Partial<SetupSlot>) => boolean;
  pickFaction: (index: number, factionId: string) => boolean;
  pickColor: (index: number, color: string) => boolean;
  pickSeatPosition: (index: number, seat: number) => boolean;
  setSeatControl: (index: number, controlType: ControlType) => boolean;
  /** Resolves Random slots now (honours the faction pool); host/local only. */
  rollRandomFactions: () => void;
  /** Host: asks the server to deal draw-two offers (`POST /lobby/deal-factions`). */
  deal: () => Promise<boolean>;
  dealing: boolean;
  dealError: string | null;
  startBlockers: string[];
  /** A network lobby that is not (known to be) waiting for its start. */
  networkStartBlocked: boolean;
  canStart: boolean;
  start: () => Promise<boolean>;
  submitting: boolean;
  startError: string | null;
}

export function useLobbyRoom(opts?: UseLobbyRoomOptions): UseLobbyRoomResult {
  const factions = opts?.factions ?? [];
  const slots = useSetupStore((s) => s.slots);
  const mapString = useSetupStore((s) => s.mapString);
  const pax = useSetupStore((s) => s.pax);
  const paxShardCopies = useSetupStore((s) => s.paxShardCopies);
  const vpsToWin = useSetupStore((s) => s.vpsToWin);
  const speakerIndex = useSetupStore((s) => s.speakerIndex);
  const undoPolicy = useSetupStore((s) => s.undoPolicy);
  const clock = useSetupStore((s) => s.clock);
  const factionPool = useSetupStore((s) => s.factionPool);
  const drawTwo = useSetupStore((s) => s.drawTwo);
  const role = useLobbyRole();

  const [dealing, setDealing] = useState(false);
  const [dealError, setDealError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [startError, setStartError] = useState<string | null>(null);
  // Synchronous start lock: state alone cannot stop a second click landing
  // before the re-render, and on success the lock stays until the intro/game
  // takes over (the wizard awaits the intro after `start()` resolves).
  const startingRef = useRef(false);

  const isGuest = role.active && role.isGuest;
  const offers = role.factionOffers ?? {};
  const settings: LobbySettings = useMemo(
    () => ({ vpsToWin, speakerIndex, undoPolicy, clock, factionPool, drawTwo }),
    [vpsToWin, speakerIndex, undoPolicy, clock, factionPool, drawTwo],
  );

  const factionById = useMemo(() => {
    if (factions.length === 0) return undefined;
    return new Map(factions.map((f) => [f.id, f]));
  }, [factions]);

  // Bots take their first offer as soon as a deal is live (host/local client writes it;
  // a guest client never writes another seat, the host's room does it for everyone).
  useEffect(() => {
    if (isGuest) return;
    const next = applyBotOfferPicks(slots, offers, drawTwo);
    if (next !== slots) useSetupStore.setState({ slots: next });
  }, [slots, offers, drawTwo, isGuest]);

  // The speaker clamp, in this one place: a fixed first speaker indexes
  // `players` in request order, so shrinking the seat count below them would
  // make the draft PUT invalid — reset to Random (the debounce in the sync
  // layer sends after this effect has run). Guests never write it; the host's
  // correction arrives through the draft.
  useEffect(() => {
    if (isGuest) return;
    if (speakerIndex !== null && speakerIndex >= slots.length) {
      useSetupStore.getState().setSpeakerIndex(null);
    }
  }, [isGuest, speakerIndex, slots.length]);

  const seats: LobbySeat[] = slots.map((slot, index) => {
    const owner = role.owners[index] ?? null;
    const ownerName = role.ownerNames[index] ?? null;
    const offer = offers[String(index)] ?? null;
    return {
      index,
      slot,
      displayName: seatDisplayName(slot, index, ownerName),
      owner,
      ownerName,
      isMine: role.mySlot === index && role.active,
      canEdit: canEditSlot(role, index),
      controlType: slot.controlType,
      isBot: slot.controlType === "BOT",
      factionId: slot.factionId,
      color: slot.color,
      position: slot.seat,
      offer: offer !== null && offer.length > 0 ? offer : null,
    };
  });

  const startBlockers = useMemo(
    () =>
      computeStartBlockers(slots, {
        active: role.active,
        owners: role.owners,
        ownerNames: role.ownerNames,
        drawTwo,
        offers,
        picked: role.factionPicked ?? {},
        speakerIndex,
        factionById,
        mapString,
        miltyPhase: opts?.miltyPhase ?? null,
      }),
    [slots, role.active, role.owners, role.ownerNames, drawTwo, offers, role.factionPicked, speakerIndex, factionById, mapString, opts?.miltyPhase],
  );

  const updateSeat = (index: number, patch: Partial<SetupSlot>): boolean => {
    if (!canEditSlot(role, index)) return false;
    const slot = slots[index];
    if (!slot) return false;

    let effective: Partial<SetupSlot> = patch;
    if (isGuest) {
      effective = Object.fromEntries(
        Object.entries(patch).filter(([key]) => GUEST_SEAT_FIELDS.has(key as keyof SetupSlot)),
      ) as Partial<SetupSlot>;
      if (Object.keys(effective).length === 0) return false;
    }

    if (effective.factionId !== undefined) {
      const offer = offers[String(index)] ?? [];
      const picked = effective.factionId;
      if (
        offer.length > 0 &&
        picked !== "" &&
        picked !== RANDOM_FACTION &&
        !offer.includes(picked)
      ) {
        return false;
      }
    }

    const store = useSetupStore.getState();
    const { factionId, color, seat, ...rest } = effective;
    if (Object.keys(rest).length > 0) store.updateSlot(index, rest);
    if (seat !== undefined && seat !== slot.seat) store.swapSeat(index, seat);
    if (color !== undefined && color !== slot.color) store.swapColor(index, color);
    if (factionId !== undefined) store.setFaction(index, factionId);
    return true;
  };

  const setSeatControl = (index: number, controlType: ControlType): boolean => {
    // Control type is not a guest field (the server decides ownership on join/leave).
    if (isGuest || !canEditSlot(role, index)) return false;
    useSetupStore.getState().setControlType(index, controlType);
    return true;
  };

  const hostOnly = <A,>(apply: (value: A) => void) => (value: A) => {
    if (isGuest) return;
    apply(value);
  };

  const deal = async (): Promise<boolean> => {
    if (isGuest) return false;
    setDealing(true);
    setDealError(null);
    try {
      const res = await fetch("/bot/lobby/deal-factions", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({}),
      });
      if (!res.ok) {
        let message = `Dealing the factions failed (${res.status}).`;
        try {
          const parsed = (await res.json()) as { detail?: unknown };
          if (typeof parsed.detail === "string") message = parsed.detail;
        } catch {
          // keep the generic message
        }
        setDealError(message);
        return false;
      }
      const view = (await res.json()) as {
        draft?: {
          factionOffers?: Record<string, string[]>;
          factionPicked?: Record<string, boolean>;
        };
      };
      const dealt = view.draft?.factionOffers;
      if (dealt) useLobbyRole.setState({ factionOffers: dealt });
      if (view.draft?.factionPicked) {
        useLobbyRole.setState({ factionPicked: view.draft.factionPicked });
      }
      return true;
    } catch (e) {
      setDealError(e instanceof Error ? e.message : "Dealing the factions failed.");
      return false;
    } finally {
      setDealing(false);
    }
  };

  const networkStartBlocked =
    opts?.networkLobby === true && !(role.active && opts.lobbyWaiting === true);

  const start = async (): Promise<boolean> => {
    // Only the host starts the game; a guest waits for the host (and the draft sync).
    if (
      isGuest ||
      networkStartBlocked ||
      startingRef.current ||
      submitting ||
      startBlockers.length > 0
    )
      return false;
    startingRef.current = true;
    setSubmitting(true);
    setStartError(null);
    try {
      // Built inside the try: a synchronous throw must unlock like any failure.
      const request = toNewGameRequest(
        slots,
        mapString,
        factionById ?? new Map<string, FactionInfo>(),
        opts?.seatPositions,
        pax,
        paxShardCopies,
        settings,
      );
      if (opts?.onStart) {
        await opts.onStart(request);
      } else {
        await createNewGame(request);
        if (opts?.networkLobby || role.active) await seatLobbyPlayers();
      }
      return true;
    } catch (e) {
      // Failure unlocks the button for a retry; success stays locked until the
      // intro/game replaces this screen, so Start can never fire twice.
      startingRef.current = false;
      setSubmitting(false);
      setStartError(e instanceof Error ? e.message : "Starting the game failed.");
      return false;
    }
  };

  return {
    seats,
    settings,
    isGuest,
    mySlot: role.mySlot,
    canEditSettings: !isGuest,
    setVpsToWin: hostOnly((value: VpOption) =>
      useSetupStore.getState().setVpsToWin(value),
    ),
    setSpeakerIndex: hostOnly((value: SpeakerIndex) =>
      useSetupStore.getState().setSpeakerIndex(value),
    ),
    setUndoPolicy: hostOnly((value: UndoPolicy) =>
      useSetupStore.getState().setUndoPolicy(value),
    ),
    setClock: hostOnly((patch: Partial<ClockSettings>) =>
      useSetupStore.getState().setClock(patch),
    ),
    updateSeat,
    pickFaction: (index, factionId) => updateSeat(index, { factionId }),
    pickColor: (index, color) => updateSeat(index, { color }),
    pickSeatPosition: (index, seat) => updateSeat(index, { seat }),
    setSeatControl,
    rollRandomFactions: () => {
      if (!isGuest && factions.length > 0) useSetupStore.getState().rollRandomFactions(factions);
    },
    deal,
    dealing,
    dealError,
    startBlockers,
    networkStartBlocked,
    canStart: startBlockers.length === 0 && !networkStartBlocked,
    start,
    submitting,
    startError,
  };
}
