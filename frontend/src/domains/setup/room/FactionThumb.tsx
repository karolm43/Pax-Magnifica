/*
 * Faction portrait thumbnail (T-0527): shared by the seat-row plate and
 * the faction board tiles. Walks the portrait candidate chain on error
 * (the `portraitCandidates` fallback ladder); the caller owns the wrapper
 * box and its classes. `symbolClassName`/`symbolSize` optionally overlay
 * the faction symbol (board tiles).
 *
 * Smooth scroll (T-0541): the img carries explicit `width`/`height`
 * (600x800, the ~3:4 ratio of the source portraits) and
 * `decoding="async"` so a late-loading portrait never resizes its box
 * or blocks the scroll thread on decode; fallback swaps keep the same
 * caller-owned box. `data-loaded` is set only for the src that actually
 * loaded (resetting on every candidate/faction swap), so the board's
 * `.cardPortrait` rule can fade the image in instead of popping it.
 * Consumers without that rule (the seat plate) simply ignore the flag.
 */
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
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
  const [loadedSrc, setLoadedSrc] = useState<string | undefined>(undefined);
  // Reset only on an actual faction change, not on mount: a mount-time
  // reset batches with (and undoes) the ref guard below advancing past
  // a cached-broken first candidate or marking a cached-good one loaded.
  const prevFactionIdRef = useRef(faction.id);
  useEffect(() => {
    if (prevFactionIdRef.current === faction.id) return;
    prevFactionIdRef.current = faction.id;
    setIndex(0);
    setLoadedSrc(undefined);
  }, [faction.id]);
  const src = candidates[Math.min(index, candidates.length - 1)];
  // Bounded, per-src idempotent ladder advance (T-0541 attempt 3):
  // only steps forward when the current candidate is still the one
  // that failed, so a second call for the same src — StrictMode's
  // simulated ref remount re-fires the ref guard with the same node —
  // is a no-op instead of skipping the next (maybe good) candidate.
  // Never steps past the last candidate.
  const advanceCandidate = useCallback(
    (failedSrc: string | undefined) => {
      if (failedSrc === undefined) return;
      setIndex((i) =>
        Math.min(candidates[i] === failedSrc ? i + 1 : i, Math.max(candidates.length - 1, 0)),
      );
    },
    [candidates],
  );
  // Stable per-src ref (T-0541 attempt 2): a portrait cached by the
  // browser can complete — loaded OR broken — before React wires
  // onLoad/onError. A broken-complete (`complete` with
  // `naturalWidth === 0`) must advance the ladder exactly like
  // onError, or the tile would sit at opacity 0 on a dead candidate
  // forever; a good complete just marks the src loaded.
  const imgRef = useCallback(
    (node: HTMLImageElement | null) => {
      if (!node || !node.complete || src === undefined) return;
      if (node.naturalWidth > 0) setLoadedSrc(src);
      else advanceCandidate(src);
    },
    [src, advanceCandidate],
  );
  return (
    <>
      {src && (
        <img
          src={src}
          alt=""
          className={imgClassName}
          width={600}
          height={800}
          loading="lazy"
          decoding="async"
          data-loaded={src !== undefined && loadedSrc === src ? true : undefined}
          onLoad={(e) => {
            if (e.currentTarget.naturalWidth > 0) setLoadedSrc(src);
          }}
          ref={imgRef}
          onError={() => advanceCandidate(src)}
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
