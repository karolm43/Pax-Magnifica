/*
 * Saved games on the start screen (RULES.md 44.4): descriptions, loading and the "Load game"
 * window. The lobby list is `LobbyBrowser`, the lobby room is the wizard's first step.
 */
import { useEffect, useRef, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { useNavigate } from "react-router-dom";
import { Button, MoreBelowAnchor, Text } from "@/ds";
import frame from "@/ds/MenuModal.module.css";
import { saveStoryQuery } from "./LobbyScreens.story";
import { AppModal } from "@/shared/ui/AppModal";
import { CircularFactionIcon } from "@/shared/ui/CircularFactionIcon";
import styles from "./LobbyScreens.module.css";
import { type SaveEntry, useLobbyActions, useSaves } from "./useLobby";
import { getCurrentTableId, tableDestination } from "@/api/actorIdentity";

/** Faza z zapisu (`action`, `strategy`…) → „Action phase". */
export function formatSavePhase(phase: string | null): string {
  if (!phase) return "-";
  const words = phase.replace(/[_-]+/g, " ").toLowerCase();
  return `${words.charAt(0).toUpperCase()}${words.slice(1)} phase`;
}

/** Jednolinijkowy opis zapisu: „Round 3 · Action phase" (albo informacja o uszkodzeniu). */
export function describeSave(s: SaveEntry): string {
  if (s.broken) return "Cannot be read";
  return `Round ${s.round_number ?? "-"} · ${formatSavePhase(s.phase)}`;
}

/**
 * Wczytanie zapisu i przejście do gry — wspólne dla okna „Load game" i panelu
 * „Recent games" w menu głównym (jedno miejsce logiki, ten sam komunikat błędu).
 */
export function useLoadSave(onLoaded?: () => void) {
  const navigate = useNavigate();
  const actions = useLobbyActions();
  const [loading, setLoading] = useState<string | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const load = async (name: string) => {
    setLoading(name);
    setLoadError(null);
    try {
      await actions.loadSave(name);
      onLoaded?.();
      navigate(tableDestination(getCurrentTableId(), true));
    } catch (e) {
      setLoadError(e instanceof Error ? e.message : String(e));
    } finally {
      setLoading(null);
    }
  };
  return { load, loading, loadError };
}

const relative = new Intl.RelativeTimeFormat("en", { numeric: "auto" });

function modifiedLabel(seconds: number) {
  const minutes = Math.floor((Date.now() / 1000 - seconds) / 60);
  if (minutes < 1) return "Just now";
  if (minutes < 60) return relative.format(-minutes, "minute");
  if (minutes < 1440) return relative.format(-Math.floor(minutes / 60), "hour");
  return relative.format(-Math.floor(minutes / 1440), "day");
}

type RowProps = { save: SaveEntry } & Pick<ReturnType<typeof useLoadSave>, "load" | "loading">;

function SaveRow({ save, loading, load }: RowProps) {
  // A story includes the activity log. Don't read the entire archive on open.
  const row = useRef<HTMLElement>(null);
  const [visible, setVisible] = useState(false);
  useEffect(() => {
    if (!row.current || typeof IntersectionObserver === "undefined") return;
    const observer = new IntersectionObserver(([entry]) => setVisible(entry.isIntersecting));
    observer.observe(row.current);
    return () => observer.disconnect();
  }, []);
  const { data: players } = useQuery({
    ...saveStoryQuery(save),
    enabled: visible && !save.broken && save.players.length > 0,
    select: (story) => story.players,
  });
  const date = new Date(save.modified * 1000);
  return (
    <article className={styles.save} ref={row} aria-label={save.name}>
      <div>
        <div className={styles.meta}>
          <strong>{describeSave(save)}</strong>
          <time dateTime={date.toISOString()} title={date.toLocaleString()}>{modifiedLabel(save.modified)}</time>
        </div>
        <div className={styles.filename} title={save.name}>{save.name}</div>
      </div>
      <div className={styles.scores}>
        {players?.length ? players.map((player) => (
          <span key={player.id} title={player.name}>
            {player.faction_id ? <CircularFactionIcon faction={player.faction_id} size={22} /> : player.name}
            {player.victory_points} VP
          </span>
        )) : save.players.join(", ") || (save.broken ? null : "Empty game")}
      </div>
      <Button variant="default" size="md" disabled={save.broken || loading !== null}
        loading={loading === save.name} onClick={() => void load(save.name)}>
        {save.current ? "Continue" : "Load"}
      </Button>
    </article>
  );
}

export function LoadGameModal({ opened, onClose }: { opened: boolean; onClose: () => void }) {
  const { data, isLoading, error } = useSaves(opened);
  const { load, loading, loadError } = useLoadSave(onClose);

  return (
    <AppModal opened={opened} onClose={onClose} title="Load game" size={920} padding={0}
      classNames={{ content: frame.content, header: frame.header, body: frame.body }}>
      <div className={styles.list}>
        {isLoading && <Text size="sm">Loading saves…</Text>}
        {error && <Text size="sm">Could not reach the server.</Text>}
        {data && !data.enabled && <Text size="sm">Saves are disabled on this server.</Text>}
        {data?.enabled && data.saves.length === 0 && <Text size="sm">No saved games yet.</Text>}
        {loadError && <Text size="sm">{loadError}</Text>}
        {data?.saves.map((save) => (
          <SaveRow key={save.name} save={save} loading={loading} load={load} />
        ))}
        <MoreBelowAnchor className={frame.cue} />
      </div>
    </AppModal>
  );
}
