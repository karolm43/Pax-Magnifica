/**
 * "Training game": a small guided solo table started with one click from the main menu or the
 * "How to play" guide (T-0047).
 *
 * It is the same new game the wizard creates - three players, the human on a faction with a
 * simple start, bots on the other seats - but with fixed choices, no wizard and no opening
 * intro. The same calls as the solo wizard run in the same order (`/lobby/open` ->
 * `/lobby/draft` -> `/game/new` -> `/lobby/seat`), then `/speaker/set` gives the first pick to
 * the human, so the live guide has something to lead them through at once.
 *
 * A running game is never replaced without a question: `hasRunningGame` reads the current save
 * and the prompt in `TrainingGamePrompt` asks first, also when the running game is solo.
 */
import {
  createNewGame,
  type EngineConfigInfo,
  type NewGameRequest,
} from "@/api/useNewGame";
import { cleanName, usePlayerName } from "@/domains/network/playerName";
import { seatLobbyPlayers } from "@/domains/network/setupSync";
import { useTutorialStore } from "@/domains/tutorial/tutorialStore";
import { toNewGameRequest, useSetupStore } from "./useSetupStore";

/** The training table: the human plus two bots (T-0047). */
export const TRAINING_PLAYERS = 3;
/** Sol starts with a fixed fleet and technology - the simplest first game. */
export const TRAINING_FACTION = "sol";
export const TRAINING_LOBBY_NAME = "Training game";
/** The human owner of the draft sits in slot 0, which the lobby binds as `p1`. */
export const TRAINING_SEAT = "p1";

/** The remembered name, or a neutral one: the menu has no field to ask for it. */
export function trainingName(): string {
  return cleanName(usePlayerName.getState().name) || "Player";
}

/**
 * Fixed choices in the setup store: reset, three seats, the human first, bots elsewhere,
 * Sol on the human's seat. The bots' factions stay random (the backend draws them).
 */
export function fitTrainingSetup(name: string): void {
  const setup = useSetupStore.getState();
  setup.reset();
  setup.setPlayerCount(TRAINING_PLAYERS);
  setup.updateSlot(0, { name });
  setup.applyControlPreset("BOT");
  setup.setFaction(0, TRAINING_FACTION);
}

async function call(path: string, method: string, body?: unknown): Promise<unknown> {
  const res = await fetch(`/bot${path}`, {
    method,
    headers: body === undefined ? undefined : { "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  if (!res.ok) {
    const raw = await res.text().catch(() => "");
    let message = raw || `Error ${res.status}`;
    try {
      const parsed = JSON.parse(raw) as { detail?: unknown };
      if (typeof parsed.detail === "string") message = parsed.detail;
    } catch {
      // not JSON - the raw text is the message
    }
    throw new Error(message);
  }
  return res.json().catch(() => null);
}

/** Home seats from the engine config, so the fixed seats match the wizard's request. */
async function readSeats(): Promise<string[] | undefined> {
  try {
    const res = await fetch("/bot/engine/config");
    if (!res.ok) return undefined;
    const data = (await res.json()) as Pick<EngineConfigInfo, "seats">;
    return data.seats;
  } catch {
    // The backend picks the homes by player order, like a request without positions.
    return undefined;
  }
}

/** Is a game loaded in the backend? The prompt asks before such a game is replaced. */
export async function hasRunningGame(): Promise<boolean> {
  try {
    const res = await fetch("/bot/saves");
    if (!res.ok) return false;
    const data = (await res.json()) as {
      enabled?: boolean;
      saves?: { current?: boolean }[];
    };
    return data.enabled === true && (data.saves ?? []).some((save) => save.current === true);
  } catch {
    // The start itself reports the server error with a readable message.
    return false;
  }
}

export type StartTrainingOptions = {
  /** Where to go once the game exists; tests inject it, the app reloads into `/game`. */
  navigate?: () => void;
};

/**
 * Creates the training game and enters it. Throws with the server's message on failure, after
 * which the setup store and the running game are left as they were (the game is committed by
 * `/game/new` alone).
 */
export async function startTrainingGame(options: StartTrainingOptions = {}): Promise<void> {
  const name = trainingName();
  const seats = await readSeats();
  fitTrainingSetup(name);
  const { slots, mapString } = useSetupStore.getState();

  // The same lobby calls the wizard makes, in the same order: without the draft the host has
  // no seat after `/game/new`.
  await call("/lobby/open", "POST", {
    reset: true,
    name: TRAINING_LOBBY_NAME,
    host_name: name,
    listed: false,
  });
  await call("/lobby/draft", "PUT", {
    draft: { slots, owners: ["host"], mapString, step: 0 },
  });

  // The training game is always the official content set: the guide is written for it.
  const request: NewGameRequest = toNewGameRequest(
    slots,
    mapString,
    new Map(),
    seats,
    false,
  );
  await createNewGame(request);
  await seatLobbyPlayers();
  // The human opens the strategy phase, so the live guide starts with their first pick.
  await call("/speaker/set", "POST", { player_id: TRAINING_SEAT });

  // The live guide starts from the beginning and is on, whatever was seen before in other games.
  useTutorialStore.getState().beginTrainingGame();

  (options.navigate ?? (() => window.location.assign("/game")))();
}
