/*
 * Saved games on the start screen (RULES.md 44.4): descriptions, loading and the "Load game"
 * window. The lobby list is `LobbyBrowser`, the lobby room is the wizard's first step.
 */
import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { Button, Group, Modal, Paper, Stack, Text } from "@/ds";
import { type SaveEntry, useLobbyActions, useSaves } from "./useLobby";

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
      navigate("/game");
    } catch (e) {
      setLoadError(e instanceof Error ? e.message : String(e));
    } finally {
      setLoading(null);
    }
  };
  return { load, loading, loadError };
}

/** Lista zapisów + wczytanie. */
export function LoadGameModal({ opened, onClose }: { opened: boolean; onClose: () => void }) {
  const { data, isLoading, error } = useSaves(opened);
  const { load, loading, loadError } = useLoadSave(onClose);

  return (
    <Modal opened={opened} onClose={onClose} title="Load game" size="lg">
      <Stack gap="sm">
        {isLoading && <Text size="sm">Loading saves…</Text>}
        {error && <Text size="sm">Could not list saves: {String(error)}</Text>}
        {data && !data.enabled && <Text size="sm">Saves are disabled on this server.</Text>}
        {data?.enabled && data.saves.length === 0 && <Text size="sm">No saved games yet.</Text>}
        {loadError && <Text size="sm">{loadError}</Text>}
        {data?.saves.map((s) => (
          <Paper key={s.name} p="sm" withBorder>
            <Group justify="space-between" wrap="nowrap">
              <Stack gap={2}>
                <Text fw={600}>
                  {s.players.length > 0 ? s.players.join(", ") : "Empty game"}
                  {s.current ? " (current)" : ""}
                </Text>
                <Text size="xs" c="dimmed">
                  {describeSave(s)} · {new Date(s.modified * 1000).toLocaleString()}
                </Text>
              </Stack>
              <Button
                variant="default"
                size="compact-sm"
                disabled={s.broken}
                loading={loading === s.name}
                onClick={() => void load(s.name)}
              >
                {s.current ? "Continue" : "Load"}
              </Button>
            </Group>
          </Paper>
        ))}
      </Stack>
    </Modal>
  );
}
