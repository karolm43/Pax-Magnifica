/*
 * The Milty order strip (T-0536): phase + whose turn it is, the ban/snake
 * sequence as chips (current / done / next), and the host's "Start draft"
 * button — enabled only when all six seats are filled, disabled with the
 * reason spelled out beside it. Before the draft starts the six seats show
 * as filled/empty chips instead of a drawn order. Every state here comes
 * from the server lobby view (`deriveMiltyModel`); nothing is local.
 */
import { buttonClass } from "@/ds";
import type { MiltyModel } from "./miltyView";
import styles from "./MiltyDraft.module.css";

export function OrderStrip({
  model,
  seatLabels,
  isHost,
  emptySeats,
  onStartDraft,
  startPending,
  startError,
}: {
  model: MiltyModel;
  seatLabels: readonly string[];
  isHost: boolean;
  /** 1-based numbers of seats with neither a player nor a bot. */
  emptySeats: readonly number[];
  onStartDraft: () => void;
  startPending: boolean;
  startError: string | null;
}) {
  const showStart = isHost && model.phase === "waiting";
  const startDisabled = emptySeats.length > 0 || startPending;
  const startReason =
    emptySeats.length > 0
      ? `Seats ${emptySeats.join(", ")} need a player or a bot before the draft can start.`
      : null;

  return (
    <section className={styles.strip} data-phase={model.phase} aria-label="Draft order">
      <div className={styles.stripHead}>
        <span className={styles.phaseLabel}>{model.phaseLabel}</span>
        <span className={styles.turnLine} role="status" aria-live="polite">
          {model.turnLine}
        </span>
      </div>

      {model.phase === "waiting" ? (
        <ol className={styles.chips} aria-label="Seats">
          {seatLabels.map((label, seat) => {
            const empty = emptySeats.includes(seat + 1);
            return (
              <li key={seat} className={`${styles.chip} ${empty ? styles.chipEmpty : ""}`}>
                Seat {seat + 1}: {label}
                <span className={styles.chipState}>{empty ? "empty" : "filled"}</span>
              </li>
            );
          })}
        </ol>
      ) : (
        <ol className={styles.chips} aria-label="Draft order sequence">
          {model.orderItems.map((item) => {
            const label = seatLabels[item.seat] ?? `seat ${item.seat + 1}`;
            const what =
              item.kind === "ban" ? "ban" : `pick${item.round !== null ? `, round ${item.round}` : ""}`;
            return (
              <li
                key={item.index}
                data-kind={item.kind}
                className={`${styles.chip} ${
                  item.state === "current"
                    ? styles.chipCurrent
                    : item.state === "done"
                      ? styles.chipDone
                      : ""
                }`}
                aria-label={`Seat ${item.seat + 1} (${label}), ${what}, ${item.state}`}
                aria-current={item.state === "current" ? "step" : undefined}
              >
                {item.seat + 1}. {label}
                <span className={styles.chipState}>{what}</span>
              </li>
            );
          })}
        </ol>
      )}

      {showStart && (
        <div className={styles.startRow}>
          <button
            type="button"
            className={buttonClass("primary", "md")}
            disabled={startDisabled}
            aria-describedby={startReason ? "milty-start-reason" : undefined}
            onClick={onStartDraft}
          >
            {startPending ? "Starting draft…" : "Start draft"}
          </button>
          {startReason && (
            <span className={styles.hint} id="milty-start-reason">
              {startReason}
            </span>
          )}
        </div>
      )}
      {startError && (
        <p className={styles.error} role="alert">
          {startError}
        </p>
      )}
    </section>
  );
}
