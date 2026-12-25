/*
 * Tiles the room's map preview can draw before the game exists (T-0882): the default layout,
 * a pasted map string and the Milty draft so far; a random map is not known in advance. The
 * default layout and the centre tile come from `/engine/config` (T-0923). Until they are here,
 * or when an older server does not send them, nothing is drawn rather than a wrong map.
 */
import type { EngineConfigInfo } from "@/api/useNewGame";
import { mapModeOf } from "../creator/creatorModel";
import { validateMapString } from "../useSetupStore";
import { miltyMapTiles } from "./milty/miltyView";

export type MapTile = { position: string; tile: string };
type MapConfig = Pick<EngineConfigInfo, "default_map_string" | "center_system_id"> | undefined;

/** The tiles of a map string around the centre tile, which map strings leave out. */
export function tilesWithCentre(mapString: string, config: MapConfig): MapTile[] | null {
  const centre = config?.center_system_id;
  return centre ? [{ position: "000", tile: centre }, ...miltyMapTiles(mapString)] : null;
}

/** The tiles of a Random lobby's map, or `null` while nobody can know them. */
export function knownMapTiles(mapString: string, config: MapConfig): MapTile[] | null {
  const mode = mapModeOf(mapString);
  if (mode === "random" || validateMapString(mapString) !== null) return null;
  const known = mode === "default" ? config?.default_map_string : mapString;
  return known ? tilesWithCentre(known, config) : null;
}
