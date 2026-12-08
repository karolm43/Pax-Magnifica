import { relics } from "@/entities/data/relics";
import { variantData, withVariant } from "@/entities/lookup/variantData";
import { indexBy } from "@/entities/lookup/indexBy";
import type { Relic } from "@/entities/data/types";

const relicsMap = indexBy(relics, (relic) => relic.alias);

export function getRelicData(relicAlias: string): Relic | undefined {
  return withVariant("relics", relicAlias, relicsMap.get(relicAlias));
}

/**
 * Static data for ONE physical copy of a repeated relic (PAX Shard of the Throne, T-0245).
 *
 * The game keeps one id for every copy (`shard`), so `/variant-data.relic_copies` lists the
 * display-only copy ids in copy-number order (`absol_shardofthethrone<n>`); the number from
 * the game state selects the card, whose entry carries that copy's own name, text and lore.
 * Without a number - an official game, a relic without copies, or a number the payload does
 * not know - the base card is returned unchanged.
 */
export function getRelicCopyData(
  relicAlias: string,
  copyNumber?: number | null,
): Relic | undefined {
  const base = getRelicData(relicAlias);
  if (!base || !copyNumber || copyNumber < 1) return base;
  const copyId = variantData().relic_copies?.[relicAlias]?.[copyNumber - 1];
  if (!copyId) return base;
  return withVariant("relics", copyId, relicsMap.get(copyId)) ?? base;
}
