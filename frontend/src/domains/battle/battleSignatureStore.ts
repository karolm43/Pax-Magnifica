/**
 * Faction signatures played INSIDE the battle window (RULES.md 64.5, block F2).
 *
 * The space/ground battle window covers the whole screen with an opaque background, so a mark
 * drawn in map space (the `HeroBoardFxLayer` way) would be invisible during a combat. A signature
 * that resolves in a battle therefore does not go to the map: `KeyMomentStage` routes it to this
 * store and `BattleSignatureFx` draws it over the battle field.
 *
 * Anchors are about the BATTLE, not the map: `self` = the signature owner's fleet panel, `foe` =
 * the other one, `center` = across the middle between them. Attacker is always the left panel,
 * defender the right one (`BattleOverlay`), so the layer only needs the two factions.
 *
 * Kept free of game-shell imports: the recipe type lives here, `signatureFx.ts` (game-shell) knows
 * both worlds and decides which one a signature belongs to.
 */
import { create } from "zustand";

import type { SoundName, SoundOpts } from "./battleSound";

/** Drawings available to an in-battle signature (`BattleSignatureMarks`). */
export const BATTLE_MARKS = [
  "ambush",
  "munitions",
  "exotrireme",
  "hylarim",
  "singularity",
  "devourmaw",
  "rewind",
  "raid",
  "splicer",
  "eidolon",
  "touchdown",
  "refit",
  "gravleash",
  "devotion",
  "indoctrinate",
  "edict",
  "watcher",
  // Heroes that resolve inside a combat (T-0162): Lyra Keen and Ipswitch, Loose Cannon.
  "seraphs",
  "salvage",
] as const;
export type BattleFxMark = (typeof BATTLE_MARKS)[number];

/**
 * `self` = the owner's fleet, `foe` = the opponent's fleet, `center` = between both fleets.
 * "Fleet" means the side panel of that player, not a map tile.
 */
export type BattleFxAnchor = "self" | "foe" | "center";

/** A board effect played over the battle field instead of the map. */
export type BattleFxRecipe = {
  /** Present on every in-battle recipe: this is what routes the signature here. */
  battle: { anchor: BattleFxAnchor };
  mark: BattleFxMark;
  /** Effect colour (rgb); the owner's player colour is the fallback. */
  tone?: string;
  /** Effect length (ms); tier B is capped by the stage like any signature. */
  ms: number;
  /** Dim over the battle field (tier A only - tier B is stripped by the stage). */
  dim?: number;
  /** Sounds (ms from start, `battleSound` samples, `rate`/`reverse` as there). */
  sounds?: ({ at: number; name: SoundName } & SoundOpts)[];
};

/** One running in-battle signature. */
export type BattleFxRun = {
  id: number;
  /** Devotion hit target; never included among destroyed units. */
  hitShip?: string;
  /** Component id from the `ability_used` note (for tests and reading the run). */
  component: string;
  recipe: BattleFxRecipe;
  faction: string | null;
  color: string | null;
  /** Base types with counts the note says the signature placed (Indoctrination's infantry/mech). */
  units?: Record<string, number> | null;
  /** Base types with counts the note says the signature destroyed or captured (Exotrireme II,
   *  Devour): the glyph draws those real sprites in the victim's colour. */
  lost?: Record<string, number> | null;
  /** The player the effect took a piece from (RULES.md 64.5): the rival's sprite and colour. */
  victim?: { faction: string | null; color: string | null } | null;
};

type BattleFxStore = {
  run: BattleFxRun | null;
  play: (run: Omit<BattleFxRun, "id">) => void;
  stop: () => void;
};

/** The one in-battle signature currently playing; started by `KeyMomentStage`, drawn in the window. */
export const useBattleSignatureFx = create<BattleFxStore>((set) => ({
  run: null,
  play: (run) => set({ run: { ...run, id: Date.now() } }),
  stop: () => set({ run: null }),
}));

/**
 * Which panel a mark belongs on. `faction` is the signature owner; when neither side matches
 * (a cooperative use by a third party, a missing owner) the mark falls back to the middle.
 */
export function battleAnchorSide(
  faction: string | null,
  anchor: BattleFxAnchor,
  attackerFaction: string,
  defenderFaction: string,
): "left" | "right" | "center" {
  const mine =
    faction !== null && faction === attackerFaction
      ? "left"
      : faction !== null && faction === defenderFaction
        ? "right"
        : null;
  if (anchor === "center" || mine === null) return "center";
  if (anchor === "self") return mine;
  return mine === "left" ? "right" : "left";
}
