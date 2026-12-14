/*
 * The Milty prepare sequence (T-0599, `runMiltyPrepare` below) and the
 * Milty accept sequence (T-0535 attempt 2): committing the creator
 * settings to the store, opening the lobby INVITE-ONLY, the first draft PUT
 * (which stores `miltySettings`, fixed from then on), accepting the previewed
 * slices/factions, and only then flipping the lobby to the creator's `listed`
 * choice. If anything fails the lobby is closed again — guests must never be
 * able to join (listed or not) a lobby whose accept did not complete; the
 * error propagates so the host stays in the preview and can retry (a retry
 * reopens a fresh lobby through the same sequence).
 *
 * The steps are injected (`MiltyAcceptDeps` = the lobby actions + the first
 * PUT) so the order is unit-testable with a mocked fetch. A module-level
 * in-flight guard makes concurrent calls (double click, StrictMode double
 * event) a no-op: the sequence runs exactly once at a time.
 */
import { cleanName } from "@/domains/network/playerName";
import { useSetupStore } from "@/domains/setup/useSetupStore";
import type { CreatorValue } from "./creatorModel";
import type { MiltyGenerateRequest, MiltyProposal } from "./miltySettings";

export interface MiltyAcceptDeps {
  open: (options: {
    reset?: boolean;
    name?: string;
    host_name?: string;
    listed?: boolean;
  }) => Promise<unknown>;
  close: () => Promise<unknown>;
  putInitialDraft: () => Promise<void>;
  accept: (request: {
    sliceCount: number;
    factionCount: number;
    bans: boolean;
    sliceSettings: MiltyGenerateRequest["sliceSettings"];
    slices: string[][];
    factions: string[];
    pax: boolean;
    factionPool: readonly string[] | null;
  }) => Promise<unknown>;
}

/** Commits a creator value to the setup store (the Random "Open lobby" path too). */
export function commitCreatorSettings(value: CreatorValue): void {
  const setup = useSetupStore.getState();
  setup.setLobbyType(value.lobbyType);
  setup.setPlayerCount(value.playerCount);
  setup.setFactionMode(value.factionMode);
  setup.setPax(value.pax);
  setup.setPaxShardCopies(value.paxShardCopies);
  setup.setVpsToWin(value.vpsToWin);
  setup.setUndoPolicy(value.undoPolicy);
  setup.setClock(value.clock);
  setup.setFactionPool(value.factionPool);
  setup.setDrawTwo(value.drawTwo);
  setup.setMiltySettings(value.miltySettings);
  // Milty carries no map/speaker choice of its own (R44.5c): send the neutral
  // defaults the backend expects, never the Random block's leftovers.
  setup.setMapString(value.lobbyType === "milty" ? "" : value.mapString);
  setup.setSpeakerIndex(value.lobbyType === "milty" ? null : value.speakerIndex);
}

/** The deps the prepare sequence needs (a subset of the accept sequence's). */
export type MiltyPrepareDeps = Pick<MiltyAcceptDeps, "open" | "close" | "putInitialDraft">;

let prepareInFlight: Promise<void> | null = null;

/**
 * The pre-generate sequence (T-0599): commit the creator settings, open a
 * FRESH lobby with `reset` INVITE-ONLY (wiping any leftover draft from an
 * earlier lobby — Random or an already-accepted Milty — that the server
 * still holds), and PUT the Milty draft so `miltySettings` are stored and
 * authoritative from then on. Only then may the stateless preview generate:
 * against the stored draft it cannot be refused by the leftover. The lobby
 * stays unlisted (and is closed again if the PUT fails) until the accept
 * sequence flips `listed`; the proposal itself is never stored here.
 *
 * Concurrent calls (double click / StrictMode) share the single in-flight
 * sequence instead of opening twice.
 */
export function runMiltyPrepare(
  deps: MiltyPrepareDeps,
  value: CreatorValue,
  hostName: string,
): Promise<void> {
  if (prepareInFlight) return prepareInFlight;
  prepareInFlight = (async () => {
    commitCreatorSettings(value);
    useSetupStore.getState().updateSlot(0, { name: hostName });
    try {
      await deps.open({
        reset: true,
        name: cleanName(value.lobbyName) || `${hostName}'s lobby`,
        host_name: hostName,
        listed: false,
      });
      await deps.putInitialDraft();
    } catch (e) {
      // No half-open lobby: close it so a failed prepare leaves nothing behind.
      await deps.close().catch(() => undefined);
      throw e;
    }
  })().finally(() => {
    prepareInFlight = null;
  });
  return prepareInFlight;
}

/**
 * The prepared lobby's lifecycle state, tracked by the caller (StartScreen)
 * so a discard can await an in-flight prepare instead of racing it
 * (T-0599 attempt 2). `opened` is set by the prepare wrapper once its
 * sequence succeeds and cleared here only after a successful close.
 */
export interface MiltyPrepareState {
  opened: boolean;
  preparing: Promise<void> | null;
  discarding: Promise<void> | null;
}

export function createMiltyPrepareState(): MiltyPrepareState {
  return { opened: false, preparing: null, discarding: null };
}

/**
 * Discards the prepared lobby: awaits an in-flight prepare first (so a
 * Back/cancel clicked mid-prepare cannot orphan the lobby it is about to
 * open), then closes it. A failed prepare already closed its own lobby, so
 * `opened` stays false and no close is needed. Concurrent discards share
 * the single in-flight one; `opened` clears only after the close succeeds,
 * so a failed close keeps it true and a later discard retries.
 */
export function discardPreparedMilty(
  close: () => Promise<unknown>,
  state: MiltyPrepareState,
): Promise<void> {
  if (state.discarding) return state.discarding;
  state.discarding = (async () => {
    if (state.preparing) await state.preparing.catch(() => undefined);
    if (!state.opened) return;
    try {
      await close();
      state.opened = false;
    } catch {
      // Keep `opened` true: the lobby may still be open, retry on next discard.
    }
  })().finally(() => {
    state.discarding = null;
  });
  return state.discarding;
}

let acceptInFlight = false;

/**
 * Runs the accept sequence once. A concurrent second call returns without
 * doing anything (the caller is already accepting).
 */
export async function runMiltyAccept(
  deps: MiltyAcceptDeps,
  value: CreatorValue,
  proposal: MiltyProposal,
  hostName: string,
): Promise<void> {
  if (acceptInFlight) return;
  acceptInFlight = true;
  commitCreatorSettings(value);
  useSetupStore.getState().updateSlot(0, { name: hostName });
  try {
    await deps.open({
      reset: true,
      name: cleanName(value.lobbyName) || `${hostName}'s lobby`,
      host_name: hostName,
      listed: false,
    });
    await deps.putInitialDraft();
    await deps.accept({
      sliceCount: value.miltySettings.sliceCount,
      factionCount: value.miltySettings.factionCount,
      bans: value.miltySettings.bans,
      sliceSettings: value.miltySettings.sliceSettings,
      slices: proposal.slices.map((slice) => slice.tiles),
      factions: proposal.factions,
      pax: value.pax,
      factionPool: value.factionPool,
    });
    if (value.listed) {
      await deps.open({ listed: true });
    }
  } catch (e) {
    // No half-open lobby: close it so nobody can join a draft whose accept
    // never completed, then surface the error in the preview.
    await deps.close().catch(() => undefined);
    throw e;
  } finally {
    acceptInFlight = false;
  }
}
