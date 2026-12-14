/*
 * Factions board (T-0527): the centre tab of the draft table — a board of
 * portrait tiles for every faction available for this game (with draw two
 * live, only the active seat's two dealt offers). Clicking a tile opens
 * the full-screen preview (`FactionPreviewModal`, T-0525) where the
 * player chooses it for the seat the preview was opened for: the active
 * seat from the board, or the seat whose plate was clicked. When the
 * viewer cannot edit that seat the preview is preview-only — as it also is
 * when a draw-two deal is live but this seat's offers are not projected
 * here (`board.previewOnly`). For the preview seat's own picked faction
 * the preview carries the starting-technology chooser (the old picker's
 * `FactionSummary` chooser, never for deferred factions); picking a
 * tech-choosing faction keeps the preview open so the choice is right
 * there, and reopening the seat's plate shows it again.
 *
 * Tile data comes from the pure `buildFactionBoard`; the preview state is
 * owned by LobbyRoom so a seat plate can open the same preview.
 */
import { Fragment, useRef, useState, type CSSProperties } from "react";
import { TextInput } from "@/ds";
import { IconDice5 } from "@tabler/icons-react";
import type { FactionInfo } from "@/api/useNewGame";
import { hasDeferredStartingTech } from "../deferredTech";
import { colorAccent } from "../playerColors";
import { EXPANSION_LABEL, EXPANSION_ORDER, familyOfVariant } from "../factionVariants";
import { RANDOM_FACTION } from "../useSetupStore";
import { FactionPreviewModal } from "../preview/FactionPreviewModal";
import type { LobbySeat } from "./useLobbyRoom";
import { FactionThumb } from "./FactionThumb";
import { buildFactionBoard, drawTwoLive, type FactionBoardSeat } from "./factionBoard";
import styles from "./FactionBoard.module.css";

export function FactionBoard({
  factions,
  factionById,
  seats,
  activeSeat,
  drawTwo,
  pax,
  onPick,
  onStartingTech,
  previewFactionId,
  previewSeatIndex,
  onTileOpen,
  onPreviewNavigate,
  onPreviewClose,
  bannedFactions,
  pickLabel,
  hideRandom = false,
  stayOpenForStartingTech = true,
}: {
  factions: readonly FactionInfo[];
  factionById: ReadonlyMap<string, FactionInfo>;
  seats: readonly LobbySeat[];
  activeSeat: number;
  drawTwo: boolean;
  pax: boolean;
  onPick: (seatIndex: number, factionId: string) => boolean;
  /** Writes the seat's starting-technology choice (the old picker's path). */
  onStartingTech: (seatIndex: number, techs: string[]) => void;
  /** Faction shown in the preview modal, or null when it is closed. */
  previewFactionId: string | null;
  /** Seat the preview was opened for (its pick target), or null. */
  previewSeatIndex: number | null;
  /** A tile was clicked: open the preview for the active seat. */
  onTileOpen: (factionId: string) => void;
  onPreviewNavigate: (factionId: string) => void;
  onPreviewClose: () => void;
  /**
   * Milty draft (T-0536): factions banned in the ban round, id -> banning
   * seat label; banned tiles are marked and unpickable in the preview.
   */
  bannedFactions?: ReadonlyMap<string, string>;
  /** Preview pick-button wording ("Ban faction" in the ban round). */
  pickLabel?: string;
  /** Milty: there is no Random sentinel in the draft pool. */
  hideRandom?: boolean;
  /**
   * Keep the preview open after picking a tech-choosing faction so its
   * starting-tech chooser is right there (Random parity, the default).
   * Milty passes false: starting technology is chosen in-game, not in the
   * lobby draft (user decision 2026-12-14), so a Milty faction pick closes
   * the preview like any other pick and no chooser ever shows.
   */
  stayOpenForStartingTech?: boolean;
}) {
  const [query, setQuery] = useState("");
  const [expansion, setExpansion] = useState<string>("all");

  const boardSeats: readonly FactionBoardSeat[] = seats;
  const dealLive = drawTwoLive({ factions, seats: boardSeats, activeSeat, drawTwo });
  const board = buildFactionBoard({
    factions,
    seats: boardSeats,
    activeSeat,
    drawTwo,
    filter: { text: query, expansion: expansion === "all" ? null : expansion },
    bannedFactions,
  });

  const activeSeatData = seats.find((s) => s.index === activeSeat) ?? null;
  const canEditActive = activeSeatData?.canEdit === true;

  const previewSeat = previewSeatIndex ?? activeSeat;
  const previewSeatData = seats.find((s) => s.index === previewSeat) ?? null;
  const canPickPreview =
    previewFactionId !== null && previewSeatData?.canEdit === true && !board.previewOnly;

  // Starting-tech chooser (old picker parity): only for the preview seat's
  // own picked faction, only when the viewer may edit that seat, and never
  // for factions whose choice is deferred into the game.
  const showStartingTech =
    canPickPreview &&
    previewFactionId !== null &&
    previewSeatData !== null &&
    previewSeatData.factionId === previewFactionId &&
    !hasDeferredStartingTech(previewFactionId);
  const modalStartingTech =
    showStartingTech && previewSeatData
      ? {
          value: previewSeatData.slot.startingTech,
          onChange: (techs: string[]) => onStartingTech(previewSeat, techs),
        }
      : undefined;

  // After a successful pick of a tech-choosing faction, absorb the modal's
  // auto-close once so the chooser is right there in the still-open preview.
  const keepOpenAfterPickRef = useRef(false);
  const handlePreviewPick = (id: string): boolean => {
    const ok = onPick(previewSeat, id);
    const picked = factionById.get(id);
    keepOpenAfterPickRef.current =
      stayOpenForStartingTech &&
      ok &&
      picked !== undefined &&
      picked.starting_tech_amount > 0 &&
      !hasDeferredStartingTech(id);
    return ok;
  };
  const handlePreviewClose = () => {
    if (keepOpenAfterPickRef.current) {
      keepOpenAfterPickRef.current = false;
      return;
    }
    onPreviewClose();
  };

  // Same-family holder other than the preview seat (the modal's taken wording).
  // A banned faction (Milty) reads as taken by its banner, with the ban said.
  const takenBy = (factionId: string): string | null => {
    const banner = bannedFactions?.get(factionId);
    if (banner) return `${banner} (banned)`;
    const family = familyOfVariant(factionId);
    for (const seat of seats) {
      if (seat.index === previewSeat) continue;
      if (seat.factionId === RANDOM_FACTION || seat.factionId === "") continue;
      const same =
        family !== null
          ? familyOfVariant(seat.factionId) === family
          : seat.factionId === factionId;
      if (same) return `seat ${seat.index + 1}`;
    }
    return null;
  };

  const isChosenByActive = (factionId: string): boolean => {
    const held = activeSeatData?.factionId ?? "";
    if (!held || held === RANDOM_FACTION) return false;
    const family = familyOfVariant(factionId);
    return family !== null ? familyOfVariant(held) === family : held === factionId;
  };

  return (
    <div className={styles.board}>
      <div className={styles.header}>
        <h2 className={styles.title}>Choosing for: seat {activeSeat + 1}</h2>
        {!dealLive && !board.previewOnly && canEditActive && !hideRandom && (
          <button
            type="button"
            className={styles.randomButton}
            onClick={() => onPick(activeSeat, RANDOM_FACTION)}
          >
            <IconDice5 size={18} aria-hidden /> Random faction
          </button>
        )}
      </div>

      {board.previewOnly && (
        <p className={styles.previewOnlyNote}>
          Draw-two offers for this seat are hidden — preview only.
        </p>
      )}

      {!dealLive && (
        <div className={styles.controls}>
          <TextInput
            placeholder="Search factions…"
            value={query}
            onChange={(e) => setQuery(e.currentTarget.value)}
            aria-label="Search factions"
          />
          <div className={styles.chips} role="radiogroup" aria-label="Expansion filter">
            <button
              type="button"
              role="radio"
              aria-checked={expansion === "all"}
              aria-label="All expansions"
              className={`${styles.chip} ${expansion === "all" ? styles.chipOn : ""}`}
              onClick={() => setExpansion("all")}
            >
              All
            </button>
            {EXPANSION_ORDER.map((group) => (
              <button
                key={group}
                type="button"
                role="radio"
                aria-checked={expansion === group}
                aria-label={EXPANSION_LABEL[group]}
                className={`${styles.chip} ${expansion === group ? styles.chipOn : ""}`}
                onClick={() => setExpansion(group)}
              >
                {EXPANSION_LABEL[group]}
              </button>
            ))}
          </div>
        </div>
      )}

      <div
        className={styles.tiles}
        role="group"
        aria-label="Factions"
        data-draw-two={dealLive || undefined}
      >
        {board.groups.length === 0 && (
          <p className={styles.empty}>No factions match.</p>
        )}
        {board.groups.map((group) => (
          <Fragment key={group.expansion}>
            <h3 className={styles.sectionHeader}>{group.label}</h3>
            <div className={styles.groupTiles}>
              {group.tiles.map((tile) => {
                const faction = factionById.get(tile.id);
                const label = tile.bannedByLabel
                  ? `${tile.name}, banned by ${tile.bannedByLabel}`
                  : tile.taken
                    ? `${tile.name}, taken by ${tile.taken.label}`
                    : tile.name;
                return (
                  <button
                    key={tile.id}
                    type="button"
                    style={
                      tile.taken
                        ? ({ "--taken-colour": colorAccent(tile.taken.colour) } as CSSProperties)
                        : undefined
                    }
                    className={`${styles.tile} ${tile.taken || tile.bannedByLabel ? styles.tileTaken : ""} ${
                      isChosenByActive(tile.id) ? styles.tileChosen : ""
                    }`}
                    aria-label={label}
                    onClick={() => onTileOpen(tile.id)}
                  >
                    {faction ? (
                      <span className={styles.cardArt} aria-hidden>
                        <FactionThumb
                          faction={faction}
                          imgClassName={styles.cardPortrait}
                          symbolClassName={styles.cardSymbol}
                          symbolSize={26}
                        />
                      </span>
                    ) : null}
                    <span className={styles.tileBody}>
                      <span className={styles.tileName}>{tile.name}</span>
                      <span className={styles.tileSummary}>{tile.summary}</span>
                      <span className={styles.tileMeta}>
                        <span className={styles.complexity} aria-hidden>
                          {[0, 1, 2].map((i) => (
                            <span
                              key={i}
                              className={`${styles.pip} ${i < tile.complexity ? styles.pipOn : ""}`}
                            />
                          ))}
                        </span>
                        {faction?.complexity ? (
                          <span className={styles.complexityLabel}>
                            Complexity: {faction.complexity}
                          </span>
                        ) : null}
                        {isChosenByActive(tile.id) && (
                          <span className={styles.badge}>Chosen</span>
                        )}
                        {tile.bannedByLabel ? (
                          <span className={styles.badgeTaken}>
                            Banned by {tile.bannedByLabel}
                          </span>
                        ) : tile.taken ? (
                          <span className={styles.badgeTaken}>
                            Taken by {tile.taken.label}
                          </span>
                        ) : null}
                      </span>
                    </span>
                  </button>
                );
              })}
            </div>
          </Fragment>
        ))}
      </div>

      {/* Mounted only while open: a closed mount still renders the preview
          once with factionId "" — its accent probe then requests
          `/static/factions/.png` (404, caught by the e2e console guard). */}
      {previewFactionId !== null && (
      <FactionPreviewModal
        opened
        factionId={previewFactionId ?? ""}
        order={board.order}
        factions={factions}
        pax={pax}
        seatLabel={canPickPreview ? `seat ${previewSeat + 1}` : undefined}
        takenBy={canPickPreview ? takenBy : undefined}
        pickLabel={pickLabel}
        onPick={canPickPreview ? handlePreviewPick : undefined}
        onNavigate={onPreviewNavigate}
        startingTech={modalStartingTech}
        onClose={handlePreviewClose}
      />
      )}
    </div>
  );
}
