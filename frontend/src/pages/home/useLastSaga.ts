/*
 * "Your saga" data hook (T-0478): the last played save turned into a short chronicle for the
 * home screen card (visuals are T-0479). Everything comes from the server's own story preview
 * (`GET /saves/{name}/story`, T-0477) run through the existing Chronicle builder and the
 * KeyMoments handlers — this file only picks the save, matches "you", and ranks moments.
 *
 * Result shape for T-0479 (attempt 2): `{ status, saga, loading, loadError, load }` where
 * - `status: "loading"` — the saves list or the story is still in flight; render a neutral
 *   placeholder, NOT the empty invitation (there is no flash of "first game" any more);
 * - `status: "empty"` — settled, nothing to show: saves disabled, no playable save, every
 *   candidate broken/unreadable, or a guest. `saga` is `null`; show the invitation;
 * - `status: "ready"` — `saga` holds everything the card renders.
 * `loading`/`loadError` are the existing load path's fields (`useLoadSave`): `loading` is the
 * save name currently being loaded (`null` when idle — disable the Continue button and show
 * progress), `loadError` is its failure message for a failed `POST /saves/load`. `load()` is
 * the guarded trigger for this saga's save (also mirrored as `saga.load`): calls while a load
 * is in flight are ignored, so a double-click cannot double-load.
 *
 * Never throws: a HostOnly 403 (guest), a disabled saves folder, or an unreadable story all
 * settle to `status: "empty"`. The caller passes `enabled: false` for guests so the saves
 * routes are never issued at all.
 */
import { useCallback, useEffect, useMemo, useRef } from "react";
import { useQuery } from "@tanstack/react-query";
import { fetchJson } from "@/api/fetchJson";
import type { ActivityEntry, ActivityFeed } from "@/api/useBoardEditor";
import { buildChronicle, type ChronicleQuote } from "@/domains/chronicle/buildChronicle";
import {
  momentsForEntry,
  type KeyMoment,
} from "@/domains/game-shell/components/KeyMoments/keyMoments";
import { resolveSystemName } from "@/domains/game-shell/components/GameEventPanel/eventFormatting";
import { useLoadSave } from "@/domains/network/LobbyScreens";
import { cleanName, usePlayerName } from "@/domains/network/playerName";
import { useSaves } from "@/domains/network/useLobby";
import { getLeaderById } from "@/entities/lookup/leaders";

/** One player's public line from the save story (`SaveStoryPlayer` on the wire). */
export type SagaPlayer = {
  id: string;
  name: string;
  factionId: string | null;
  color: string | null;
  victoryPoints: number;
  isBot: boolean;
};

/** Everything the "Your saga" card renders. Built fresh when the story or the profile changes. */
export type LastSaga = {
  saveName: string;
  round: number | null;
  phase: string | null;
  vpsToWin: number | null;
  /** The local profile matched by name, else the leader (highest VP); null only if no players. */
  you: SagaPlayer | null;
  /** All players of the save, highest VP first (the save's own standings). */
  standings: SagaPlayer[];
  /** Title of the Chronicle's last chapter ("Round N"), or null when the feed tells no chapter. */
  chapterTitle: string | null;
  /** Opener quote of that last chapter, or null alongside `chapterTitle`. */
  opener: ChronicleQuote | null;
  /** The most dramatic key moments so far (at most 3), most dramatic first. */
  moments: KeyMoment[];
  /** Same guarded trigger as the result's top-level `load`. */
  load: () => void;
};

/** Saga fetch state: `loading` (in flight) vs `empty` (settled, nothing to show) vs `ready`. */
export type LastSagaStatus = "loading" | "empty" | "ready";

/** The hook's return value (see the file header for the T-0479 contract). */
export type UseLastSagaResult = {
  status: LastSagaStatus;
  /** The saga to render; non-null exactly when `status` is `"ready"`. */
  saga: LastSaga | null;
  /** Save name the existing load path is currently loading, else `null` (progress/disable). */
  loading: string | null;
  /** Failure message of the last load attempt (failed `POST /saves/load`), else `null`. */
  loadError: string | null;
  /** Loads this saga's save; ignored while a load is in flight or when there is no saga. */
  load: () => void;
};

type SaveStoryPlayerWire = {
  id: string;
  name: string;
  faction_id: string | null;
  color: string | null;
  victory_points: number;
  is_bot: boolean;
};

/** `GET /saves/{name}/story` answer (T-0477); `activity` is the `/history/activity` shape. */
type SaveStoryWire = {
  name: string;
  broken: boolean;
  round_number: number | null;
  phase: string | null;
  vps_to_win: number | null;
  players: SaveStoryPlayerWire[];
  activity: ActivityFeed;
};

/** How long a fetched story stays fresh: a window-focus refetch must not re-run the loop. */
const STORY_STALE_MS = 5 * 60_000;

const isHero = (id: string) => getLeaderById(id)?.type === "hero";

/**
 * Drama ranking of the key-moment kinds (most dramatic first): a hero played and Mecatol
 * taken lead the saga, then the board-shaking arrivals, then the signature board effects.
 * Within one kind the newest moment wins, so a later hero outranks an earlier one.
 */
const MOMENT_RANK: Record<KeyMoment["kind"], number> = {
  hero: 0,
  custodians: 1,
  fracture: 2,
  converter: 3,
  breakthrough: 4,
  obsidian: 5,
  signature: 6,
  crimson: 7,
  ralnel: 8,
  icon: 9,
  tide: 10,
  dive: 11,
  wormhole: 12,
  tether: 13,
};

function rankMoments(entries: ActivityEntry[], currentSeq: number | null): KeyMoment[] {
  const all: KeyMoment[] = [];
  for (const entry of entries) {
    // Entries past the current snapshot are the undone (redo) branch — never saga material,
    // the same cut `buildChronicle` makes internally.
    if (currentSeq !== null && entry.seq > currentSeq) continue;
    try {
      all.push(...momentsForEntry(entry, isHero));
    } catch {
      // One malformed entry must not hide the whole saga.
    }
  }
  return all
    .sort((a, b) => MOMENT_RANK[a.kind] - MOMENT_RANK[b.kind] || b.seq - a.seq)
    .slice(0, 3);
}

/** "You": the profile name matched (case-insensitively, non-bots first), else the leader. */
function pickYou(players: SagaPlayer[], profileName: string): SagaPlayer | null {
  const wanted = cleanName(profileName).toLowerCase();
  if (wanted) {
    const byName = players.filter((p) => p.name.trim().toLowerCase() === wanted);
    const human = byName.find((p) => !p.isBot);
    if (human) return human;
    if (byName.length > 0) return byName[0];
  }
  return players[0] ?? null;
}

/** Story-derived fields (everything except `you` and `load`): memoised on the story alone. */
type StoryFields = Omit<LastSaga, "you" | "load">;

function fieldsFromStory(story: SaveStoryWire): StoryFields {
  const standings: SagaPlayer[] = story.players
    .map((p) => ({
      id: p.id,
      name: p.name,
      factionId: p.faction_id,
      color: p.color,
      victoryPoints: p.victory_points,
      isBot: p.is_bot,
    }))
    .sort((a, b) => b.victoryPoints - a.victoryPoints);

  let chapterTitle: string | null = null;
  let opener: ChronicleQuote | null = null;
  try {
    // No board is loaded for a save preview, so system names resolve from the position alone
    // (the static system lookup) — the same names the Chronicle test pins.
    const chapters = buildChronicle(
      {
        entries: story.activity.entries,
        players: story.activity.players,
        currentSeq: story.activity.current_seq,
      },
      { systemName: (position) => resolveSystemName(position) },
    );
    const last = chapters[chapters.length - 1];
    if (last) {
      chapterTitle = last.title;
      opener = last.opener;
    }
  } catch {
    // A feed the Chronicle cannot read still yields standings and moments.
  }

  return {
    saveName: story.name,
    round: story.round_number,
    phase: story.phase,
    vpsToWin: story.vps_to_win,
    standings,
    chapterTitle,
    opener,
    moments: rankMoments(story.activity.entries, story.activity.current_seq),
  };
}

/**
 * The saga of the most recent playable save. Pass `enabled: false` for guests (the saves
 * routes are HostOnly). See the file header for the exact result contract.
 */
export function useLastSaga(options: { enabled?: boolean } = {}): UseLastSagaResult {
  const enabled = options.enabled ?? true;
  const {
    data: savesData,
    isPending: savesPending,
    isError: savesError,
  } = useSaves(enabled);
  const profileName = usePlayerName((s) => s.name);
  const { load: loadSave, loading: loadingName, loadError } = useLoadSave();

  // `useLoadSave` recreates its `load` every render; keep the latest in a ref so the guarded
  // `load` below stays referentially stable across renders.
  const loadSaveRef = useRef(loadSave);
  useEffect(() => {
    loadSaveRef.current = loadSave;
  }, [loadSave]);

  // Candidates newest first (the server sorts too, but the hook owns the choice). Saves that
  // cannot be a played game are skipped from the list data alone — broken, no players, or
  // round 0 — so the story loop issues no fetch for them. The `name@modified` key also busts
  // the story cache when a save file changes. Saves disabled means no candidates.
  const candidateKey = useMemo(() => {
    if (!enabled || !savesData?.enabled) return "";
    return [...savesData.saves]
      .filter((s) => !s.broken && s.players.length > 0 && (s.round_number ?? 0) > 0)
      .sort((a, b) => b.modified - a.modified)
      .map((s) => `${s.name}@${s.modified}`)
      .join("\n");
  }, [enabled, savesData]);

  // The story of the first candidate that actually reads as a played game. The fallback loop
  // lives in the query itself (no retries — it already tries every candidate), and it never
  // throws: an unreadable candidate just means trying the next one, then giving up with null.
  // `staleTime` keeps a window-focus refetch from re-running the loop.
  const { data: story, isPending: storyPending } = useQuery<SaveStoryWire | null>({
    queryKey: ["network", "saves", "story", candidateKey],
    enabled: candidateKey.length > 0,
    retry: false,
    staleTime: STORY_STALE_MS,
    queryFn: async () => {
      for (const token of candidateKey.split("\n")) {
        const name = token.slice(0, token.lastIndexOf("@"));
        try {
          const data = await fetchJson<SaveStoryWire>(
            `/bot/saves/${encodeURIComponent(name)}/story`,
            "save story",
          );
          if (data.broken || data.players.length === 0) continue;
          return data;
        } catch {
          // 404 unknown, 403 guest, unreachable server: the next candidate, never a throw.
        }
      }
      return null;
    },
  });

  // Chronicle/moments are a pure function of the story — a profile-name change only re-picks
  // `you`, it must not rebuild the Chronicle (the memo below keys on the story alone).
  const fields = useMemo(() => (story ? fieldsFromStory(story) : null), [story]);
  const you = useMemo(
    () => (fields ? pickYou(fields.standings, profileName) : null),
    [fields, profileName],
  );

  // Double-load guard: the synchronous ref ignores a second call in the same tick (before
  // `loadingName` has even re-rendered); `loadingName` covers later calls while in flight.
  // The ref clears when the load settles (`loadingName` back to null), success or failure.
  const loadInFlight = useRef(false);
  useEffect(() => {
    if (loadingName === null) loadInFlight.current = false;
  }, [loadingName]);
  const saveName = fields?.saveName ?? null;
  const load = useCallback(() => {
    if (!saveName || loadingName !== null || loadInFlight.current) return;
    loadInFlight.current = true;
    void loadSaveRef.current(saveName);
  }, [saveName, loadingName]);

  const saga = useMemo<LastSaga | null>(
    () => (fields ? { ...fields, you, load } : null),
    [fields, you, load],
  );

  const status: LastSagaStatus = saga
    ? "ready"
    : !enabled || savesError || (savesData !== undefined && (!savesData.enabled || !candidateKey))
      ? "empty"
      : savesPending || storyPending
        ? "loading"
        : "empty";

  return useMemo<UseLastSagaResult>(
    () => ({ status, saga, loading: loadingName, loadError, load }),
    [status, saga, loadingName, loadError, load],
  );
}
