/*
 * Faction portrait thumbnail (T-0527): shared by the seat-row plate and
 * the faction board tiles. Walks the portrait candidate chain on error
 * (the `portraitCandidates` fallback ladder); the caller owns the wrapper
 * box and its classes. `symbolClassName`/`symbolSize` optionally overlay
 * the faction symbol (board tiles).
 */
import { useEffect, useMemo, useState } from "react";
import { CircularFactionIcon } from "@/shared/ui/CircularFactionIcon/CircularFactionIcon";
import type { FactionInfo } from "@/api/useNewGame";
import { portraitCandidates } from "../FactionBackdrop";
import { RANDOM_FACTION } from "../useSetupStore";

export function FactionThumb({
  faction,
  imgClassName,
  symbolClassName,
  symbolSize,
}: {
  faction: FactionInfo;
  imgClassName?: string;
  symbolClassName?: string;
  symbolSize?: number;
}) {
  // Never request art for an empty or Random-faction id: the candidate
  // ladder ends at `/static/factions/<id>.png`, which 404s (and the e2e
  // console guard rightly fails on it). Callers render their placeholder
  // (random die, seat number) for those seats instead.
  const hasArt = faction.id !== "" && faction.id !== RANDOM_FACTION;
  const candidates = useMemo(
    () => (hasArt ? portraitCandidates(faction) : []),
    [faction, hasArt],
  );
  const [index, setIndex] = useState(0);
  useEffect(() => setIndex(0), [faction.id]);
  const src = candidates[Math.min(index, candidates.length - 1)];
  return (
    <>
      {src && (
        <img
          src={src}
          alt=""
          className={imgClassName}
          loading="lazy"
          onError={() => setIndex((i) => i + 1)}
        />
      )}
      {hasArt && symbolClassName && symbolSize ? (
        <span className={symbolClassName}>
          <CircularFactionIcon faction={faction.id} size={symbolSize} />
        </span>
      ) : null}
    </>
  );
}
