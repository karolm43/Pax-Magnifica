/*
 * The player's name, remembered on this computer (RULES.md 44.5b): shown in the menu, used for
 * hosting and for joining a lobby. Accounts are a later stage - this is only a local label.
 */
import { create } from "zustand";

const STORAGE_KEY = "custodian.playerName";
/** Same limit as `MAX_NAME` in `src/api/seats.py`. */
export const MAX_PLAYER_NAME = 40;

export const cleanName = (raw: string): string =>
  raw.replace(/\s+/g, " ").trim().slice(0, MAX_PLAYER_NAME);

function readStored(): string {
  try {
    return cleanName(localStorage.getItem(STORAGE_KEY) ?? "");
  } catch {
    return "";
  }
}

type PlayerNameStore = { name: string; setName: (name: string) => void };

/** `name` is what the input shows (may have a trailing space); send `cleanName(name)`. */
export const usePlayerName = create<PlayerNameStore>((set) => ({
  name: readStored(),
  setName: (name) => {
    const value = name.slice(0, MAX_PLAYER_NAME);
    try {
      localStorage.setItem(STORAGE_KEY, cleanName(value));
    } catch {
      // no storage (private mode) - the name lives until the tab is closed
    }
    set({ name: value });
  },
}));
