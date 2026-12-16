/*
 * Slices tab of the Milty draft (T-0536): the accepted slice cards from the
 * creator preview (`SliceCard` + `SliceMiniMap`, T-0535) in their draft
 * state — taken slices name their taker and cannot be picked again; the
 * pick button is live only on the acting seat's turn (own seat, or any seat
 * for the host), with the reason shown when it is not.
 */
import { SliceCard, valueRange } from "../../creator/SliceCard";
import { sliceLetter, type MiltySliceView } from "../../creator/miltySettings";
import type { MiltyModel } from "./miltyView";
import styles from "./MiltyDraft.module.css";

export function SlicesTab({
  slices,
  model,
  seatLabels,
  seatColors,
  pending,
  onPick,
}: {
  slices: readonly MiltySliceView[];
  model: MiltyModel;
  seatLabels: readonly string[];
  seatColors: readonly string[];
  pending: boolean;
  onPick: (sliceIndex: number) => void;
}) {
  const range = valueRange(slices);
  const takerLabel = (seat: number): string =>
    `seat ${seat + 1} (${seatLabels[seat] ?? `seat ${seat + 1}`})`;

  const hint = model.canPickSlice
    ? "Pick one slice for this seat."
    : model.phase === "picking" && model.canAct
      ? "This seat already has a slice — pick a faction or a position instead."
      : model.phase === "waiting"
        ? "Slices are shown for everyone now; picks open when the host starts the draft."
        : model.phase === "done"
          ? "The draft is complete."
          : "You can pick a slice only on this seat's turn.";

  return (
    <div className={styles.tabBody}>
      <p className={styles.hint}>{hint}</p>
      <div className={styles.sliceGrid} role="group" aria-label="Slices">
        {slices.map((slice, index) => {
          const taker = model.sliceTaker.get(index);
          const takenBy = taker !== undefined ? takerLabel(taker) : null;
          return (
            <SliceCard
              key={index}
              slice={slice}
              range={range}
              seatColor={taker !== undefined ? seatColors[taker] : undefined}
              index={index}
              disabled={pending}
              onReroll={() => undefined}
              takenBy={takenBy}
              onPick={onPick}
              pickDisabled={!model.canPickSlice || pending}
              pickLabel={takenBy ? undefined : `Take slice ${sliceLetter(index)}`}
            />
          );
        })}
      </div>
    </div>
  );
}
