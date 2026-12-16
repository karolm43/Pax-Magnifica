/*
 * Lobby chat + settings-change log (T-0470 frontend, T-0473 hook).
 *
 * The lobby poll (`useLobby`) carries `chat_seq`; this hook fetches
 * `GET /bot/lobby/chat?after=<seq>` whenever that seq grows and keeps the entries in
 * order. `chat_seq` can DROP (the server log is reset on a store swap / fresh lobby),
 * so a decrease resets the local list and refetches from 0 (T-0470 follow-up).
 *
 * System entries carry a stable `code` + raw `params` from the server; `formatSystemLine`
 * turns them into English lines here so the room UI only renders strings.
 */
import { useCallback, useEffect, useRef, useState } from "react";
import { PAX_VERSION_LABEL } from "@/entities/data/officialSources";
import { TIME_PRESETS, UNDO_POLICIES } from "./lobbySettings";

export interface LobbyChatMessage {
  seq: number;
  kind: string;
  sender: string | null;
  text: string | null;
  code: string | null;
  params: Record<string, unknown>;
  at: number;
}

export interface LobbyChatLine {
  seq: number;
  kind: string;
  /** Display name for chat lines; `null` for system lines. */
  sender: string | null;
  /** Chat text, or the formatted English system line. */
  display: string;
}

const asString = (value: unknown): string | null =>
  typeof value === "string" && value !== "" ? value : null;

const asNumber = (value: unknown): number | null =>
  typeof value === "number" && Number.isFinite(value) ? value : null;

const undoLabel = (value: unknown): string =>
  UNDO_POLICIES.find((p) => p.value === value)?.label ?? asString(value) ?? "Everyone";

const clockLabel = (value: unknown): string => {
  const id = asString(value)?.toLowerCase();
  return TIME_PRESETS.find((p) => p.id === id)?.label ?? asString(value) ?? "Off";
};

/**
 * Formats one system `code` + `params` into an English line, or `null` for unknown
 * codes (the UI skips those). Param aliases from the server log are accepted
 * (`vpsToWin`/`victoryPoints`/`vps`, `speakerIndex`/`speaker`).
 */
export function formatSystemLine(
  code: string | null,
  params: Record<string, unknown>,
): string | null {
  const name = asString(params.name) ?? "Someone";
  switch (code) {
    case "member_joined":
      return `${name} joined`;
    case "member_left":
      return `${name} left`;
    case "member_kicked":
      return `${name} was kicked`;
    case "map_changed": {
      const map = asString(params.mapString);
      if (map === "random") return "The host set the map to Random map";
      if (map === null || map === "") return "The host set the default map";
      return "The host changed the map";
    }
    case "pax_changed":
      return params.pax === true
        ? `The host turned on ${PAX_VERSION_LABEL}`
        : `The host turned off ${PAX_VERSION_LABEL}`;
    case "pax_shard_copies_changed":
      return `The host set Shard of the Throne copies to ${asNumber(params.paxShardCopies) ?? "?"}`;
    case "player_count_changed":
      return `The host set the game to ${asNumber(params.playerCount) ?? "?"} players`;
    case "faction_pool_changed": {
      const pool = params.factionPool;
      return Array.isArray(pool)
        ? `The host limited the faction pool to ${pool.length} factions`
        : "The host cleared the faction pool (all factions)";
    }
    case "draw_two_changed":
      return params.drawTwo === true
        ? "The host turned on draw two, pick one"
        : "The host turned off draw two, pick one";
    case "vps_changed": {
      const vps = asNumber(params.vpsToWin) ?? asNumber(params.victoryPoints) ?? asNumber(params.vps);
      return vps === null
        ? "The host changed the victory points"
        : `The host set the game to ${vps} victory points`;
    }
    case "speaker_changed": {
      const raw = params.speakerIndex ?? params.speaker;
      if (raw === null || raw === undefined) return "The host left the first speaker random";
      const index = asNumber(raw);
      return index === null
        ? "The host changed the first speaker"
        : `The host set Player ${index + 1} as the first speaker`;
    }
    case "undo_policy_changed":
      return `The host set undo to ${undoLabel(params.undoPolicy)}`;
    case "clock_preset_changed":
      return `The host set the time limit to ${clockLabel(params.clockPreset)}`;
    case "factions_dealt":
      return "Factions were dealt";
    default:
      return null;
  }
}

/** One display line: the chat text, or the formatted system line (`""` = skip). */
export function describeLobbyMessage(message: LobbyChatMessage): LobbyChatLine {
  if (message.kind === "system") {
    return {
      seq: message.seq,
      kind: message.kind,
      sender: null,
      display: formatSystemLine(message.code, message.params) ?? "",
    };
  }
  return {
    seq: message.seq,
    kind: message.kind,
    sender: message.sender,
    display: message.text ?? "",
  };
}

export interface UseLobbyChatResult {
  messages: LobbyChatMessage[];
  lines: LobbyChatLine[];
  /** Trims and posts a line; `false` when the text is empty. */
  send: (text: string) => Promise<boolean>;
  /** Fetches entries after the last seen seq (also after a `chat_seq` reset). */
  refresh: () => Promise<void>;
}

/**
 * Polls the lobby log as `chatSeq` (the `LobbyView.chat_seq` from the lobby poll) grows.
 * Pass the current `chatSeq` from `useLobby`; `enabled=false` keeps the hook idle
 * (e.g. outside a network lobby — local games have no lobby chat).
 */
export function useLobbyChat(opts?: {
  chatSeq?: number;
  enabled?: boolean;
}): UseLobbyChatResult {
  const chatSeq = opts?.chatSeq;
  const enabled = opts?.enabled ?? true;
  const [messages, setMessages] = useState<LobbyChatMessage[]>([]);
  const lastSeq = useRef(0);
  const seenChatSeq = useRef<number | undefined>(undefined);

  const merge = useCallback((incoming: LobbyChatMessage[]) => {
    if (incoming.length === 0) return;
    setMessages((prev) => {
      const bySeq = new Map(prev.map((m) => [m.seq, m]));
      for (const message of incoming) bySeq.set(message.seq, message);
      return [...bySeq.values()].sort((a, b) => a.seq - b.seq);
    });
    lastSeq.current = Math.max(lastSeq.current, ...incoming.map((m) => m.seq));
  }, []);

  const refresh = useCallback(async () => {
    const res = await fetch(`/bot/lobby/chat?after=${lastSeq.current}`);
    if (!res.ok) return;
    const parsed = (await res.json()) as { messages?: LobbyChatMessage[] };
    merge(parsed.messages ?? []);
  }, [merge]);

  useEffect(() => {
    if (!enabled || chatSeq === undefined) return;
    // `chat_seq` dropped (log reset on the server): forget everything and start over.
    if (seenChatSeq.current !== undefined && chatSeq < seenChatSeq.current) {
      lastSeq.current = 0;
      setMessages([]);
    }
    seenChatSeq.current = chatSeq;
    if (chatSeq > lastSeq.current) void refresh();
  }, [enabled, chatSeq, refresh]);

  const send = useCallback(
    async (text: string): Promise<boolean> => {
      const trimmed = text.trim();
      if (trimmed === "") return false;
      const res = await fetch("/bot/lobby/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text: trimmed }),
      });
      if (!res.ok) return false;
      const parsed = (await res.json()) as { messages?: LobbyChatMessage[] };
      merge(parsed.messages ?? []);
      return true;
    },
    [merge],
  );

  return { messages, lines: messages.map(describeLobbyMessage), send, refresh };
}
