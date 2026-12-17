import { assetUrl } from "@/shared/assets/resolveAsset";
import type { LeaderData } from "@/entities/data/types";

/**
 * Leader portraits: official sets ship a local image at `/leaders/<id>.webp`;
 * PAX leaders (Absol, Black Spectrum) keep it too. A source without art (or a
 * missing file, expected outside the repo) falls back as before — no portrait.
 */
const PORTRAIT_SOURCES: ReadonlySet<string> = new Set([
  "base",
  "pok",
  "thunders_edge",
  "absol",
  "black_spectrum",
]);

export const showLeader = (source: string) => PORTRAIT_SOURCES.has(source);

/**
 * Portrait URL of a leader record: an explicit record `imagePath` (DS Codex
 * emoji portraits, via `assetUrl`) wins; otherwise the official `/leaders/<id>.webp`.
 */
export function leaderPortraitSrc(
  leader: Pick<LeaderData, "id" | "source" | "imagePath">,
): string | undefined {
  if (leader.imagePath) return assetUrl(leader.imagePath);
  return showLeader(leader.source) ? `/leaders/${leader.id}.webp` : undefined;
}
