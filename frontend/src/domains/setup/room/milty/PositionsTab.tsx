/*
 * Positions tab of the Milty draft (T-0536): six large chips, position 1 =
 * Speaker (R44.5d). A taken position names its taker and cannot be picked
 * again; picking is also possible by clicking the home on the map. Live
 * only on the acting seat's turn (own seat, or any seat for the host).
 */
import type { MiltyModel } from "./miltyView";
import styles from "./MiltyDraft.module.css";

export function PositionsTab({
  model,
  seatLabels,
  pending,
  onPick,
}: {
  model: MiltyModel;
  seatLabels: readonly string[];
  pending: boolean;
  onPick: (position: number) => void;
}) {
  const hint = model.canPickPosition
    ? "Pick a position for this seat — position 1 is the Speaker. You can also click a home on the map."
    : model.phase === "picking" && model.canAct
      ? "This seat already has a position — pick a slice or a faction instead."
      : model.phase === "waiting"
        ? "Positions open when the host starts the draft. You can also click a home on the map on your turn."
        : model.phase === "done"
          ? "The draft is complete."
          : "You can pick a position only on this seat's turn.";

  return (
    <div className={styles.tabBody}>
      <p className={styles.hint}>{hint}</p>
      <div className={styles.positionGrid} role="group" aria-label="Positions">
        {[1, 2, 3, 4, 5, 6].map((position) => {
          const taker = model.positionTaker.get(position);
          const takenBy =
            taker !== undefined ? `seat ${taker + 1} (${seatLabels[taker] ?? `seat ${taker + 1}`})` : null;
          const label = `Position ${position}${position === 1 ? " (Speaker)" : ""}`;
          return (
            <button
              key={position}
              type="button"
              className={`${styles.positionChip} ${takenBy ? styles.positionTaken : ""} ${position === 1 ? styles.positionSpeaker : ""}`}
              aria-label={takenBy ? `${label}, taken by ${takenBy}` : `${label}, free`}
              disabled={!model.canPickPosition || pending || takenBy !== null}
              title={takenBy ? `Taken by ${takenBy}` : label}
              onClick={() => onPick(position)}
            >
              <span className={styles.positionName}>
                {position === 1 && (
                  <span className={styles.speakerCrown} aria-hidden>
                    ♛
                  </span>
                )}
                {label}
              </span>
              <span className={styles.positionSub}>
                {takenBy ? `Taken by ${takenBy}` : "Free"}
              </span>
            </button>
          );
        })}
      </div>
    </div>
  );
}
