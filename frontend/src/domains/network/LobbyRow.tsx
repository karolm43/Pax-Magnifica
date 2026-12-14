/*
 * One row of the Play screen lobby browser (T-0476, presentation only).
 *
 * Everything shown here comes from the wire listing (`LobbyListing`, T-0471):
 * the per-seat kinds drive the overlapping seat dots, and VP / map kind / tags /
 * round / phase / spectators / `last_move_at` render only when the listing
 * carries them. There is no per-seat faction or name on the wire and no
 * creation timestamp, so neither is invented here.
 */
import type { ReactNode } from "react";
import { LOBBY_TAG_LABELS, MAP_KIND_LABELS, freeSeatCount } from "./lobbyFilters";
import { describeSave, formatSavePhase } from "./LobbyScreens";
import type { LobbyListing, SaveEntry } from "./useLobby";
import styles from "./LobbyRow.module.css";

const STATUS_LABEL = { open: "Open", full: "Full", in_game: "In game" } as const;

type SeatKind = "human" | "bot" | "open";

/** Per-seat kinds from the wire; falls back to the counts on older listings. */
function seatKinds(lobby: LobbyListing): SeatKind[] {
  const kinds = (lobby.seats ?? []).filter(
    (seat): seat is { kind: SeatKind } =>
      seat.kind === "human" || seat.kind === "bot" || seat.kind === "open",
  );
  if (kinds.length > 0) return kinds.map((seat) => seat.kind);
  const open = Math.max(0, freeSeatCount(lobby) ?? 0);
  return [
    ...Array<SeatKind>(Math.max(0, lobby.players)).fill("human"),
    ...Array<SeatKind>(Math.max(0, lobby.bots)).fill("bot"),
    ...Array<SeatKind>(open).fill("open"),
  ];
}

/**
 * "4/6 filled · 2 free · 1 bot"; "Setting up" while the capacity is unknown.
 * "Filled" counts every non-open dot — humans AND bots — because bot seats
 * render filled too; counting humans only would disagree with the dots.
 */
function seatSummary(lobby: LobbyListing, kinds: SeatKind[]): string {
  const hasWireSeats = (lobby.seats?.length ?? 0) > 0;
  if (!hasWireSeats && lobby.capacity === null) {
    return lobby.bots > 0
      ? `Setting up · ${lobby.bots} ${lobby.bots === 1 ? "bot" : "bots"}`
      : "Setting up";
  }
  const bots = kinds.filter((kind) => kind === "bot").length;
  const botText = bots > 0 ? ` · ${bots} ${bots === 1 ? "bot" : "bots"}` : "";
  const free = kinds.filter((kind) => kind === "open").length;
  const filled = kinds.filter((kind) => kind !== "open").length;
  const total = kinds.length > 0 ? kinds.length : lobby.players + bots;
  const freeText = free > 0 ? ` · ${free} free` : "";
  return `${filled}/${total} filled${freeText}${botText}`;
}

/** "moved 5 min ago" from the listing's ISO `last_move_at`; `null` when unknown. */
export function movedAgo(iso: string | null | undefined, nowMs: number = Date.now()): string | null {
  if (!iso) return null;
  const moved = Date.parse(iso);
  if (Number.isNaN(moved)) return null;
  const minutes = Math.floor(Math.max(0, nowMs - moved) / 60_000);
  if (minutes < 1) return "moved just now";
  if (minutes < 60) return `moved ${minutes} min ago`;
  const hours = Math.floor(minutes / 60);
  if (hours < 24) return `moved ${hours} h ago`;
  return `moved ${Math.floor(hours / 24)} d ago`;
}

export function LobbyRow({ lobby, children }: { lobby: LobbyListing; children: ReactNode }) {
  const kinds = seatKinds(lobby);
  const moved = movedAgo(lobby.last_move_at);
  const tags = lobby.tags ?? [];
  const mapLabel = lobby.map_kind ? (MAP_KIND_LABELS[lobby.map_kind] ?? lobby.map_kind) : null;
  const roundText =
    lobby.status === "in_game" && lobby.round != null
      ? `Round ${lobby.round}${lobby.phase ? ` · ${formatSavePhase(lobby.phase)}` : ""}`
      : null;

  return (
    <li
      className={`${styles.row} ${lobby.own ? styles.rowOwn : ""} ${
        lobby.status === "open" ? "" : styles.rowClosed
      }`}
      aria-label={lobby.name}
    >
      <div className={styles.identity}>
        <h3 className={styles.rowName}>{lobby.name}</h3>
        {(lobby.host_name || moved || (lobby.spectators ?? 0) > 0) && (
          <p className={styles.hostLine}>
            {lobby.host_name && <>Hosted by {lobby.host_name}</>}
            {(lobby.spectators ?? 0) > 0 && <> · {lobby.spectators} watching</>}
            {moved && <> · {moved}</>}
          </p>
        )}
      </div>

      <div className={styles.seats}>
        <span className={styles.dots} aria-hidden="true">
          {kinds.map((kind, i) => (
            <span
              key={i}
              className={`${styles.dot} ${styles[`dot_${kind}`]}`}
              style={{ zIndex: kinds.length - i }}
            >
              {kind === "bot" && <span className={styles.botChip} />}
            </span>
          ))}
        </span>
        <span className={styles.seatSummary}>{seatSummary(lobby, kinds)}</span>
      </div>

      <div className={styles.details}>
        {roundText && <span className={styles.detailItem}>{roundText}</span>}
        {mapLabel && <span className={styles.detailItem}>{mapLabel}</span>}
        {lobby.vps_to_win != null && <span className={styles.detailItem}>{lobby.vps_to_win} VP</span>}
        {tags.map((tag) => (
          <span key={tag} className={styles.tag}>
            {LOBBY_TAG_LABELS[tag] ?? tag}
          </span>
        ))}
        <span className={`${styles.status} ${styles[`status_${lobby.status}`]}`}>
          {STATUS_LABEL[lobby.status]}
        </span>
      </div>

      <div className={styles.rowActions}>{children}</div>
    </li>
  );
}

/** A "Your games" save row, in the same card language (no seats on a save). */
export function LobbySaveRow({ save, children }: { save: SaveEntry; children: ReactNode }) {
  return (
    <li className={`${styles.row} ${styles.rowSave}`} aria-label={save.name}>
      <div className={styles.identity}>
        <h3 className={styles.rowName}>
          {save.players.length > 0 ? save.players.join(", ") : "Empty game"}
          {save.current ? " (current)" : ""}
        </h3>
        <p className={styles.hostLine}>
          {describeSave(save)} · {new Date(save.modified * 1000).toLocaleString()}
        </p>
      </div>
      <div className={styles.rowActions}>{children}</div>
    </li>
  );
}
