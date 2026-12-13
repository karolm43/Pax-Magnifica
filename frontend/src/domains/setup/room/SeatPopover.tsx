/*
 * Table-position popover for one seat row (T-0474): the mini galaxy board
 * (`SeatBoard`, moved here from the old steps). Clicking a seat swaps this
 * seat with whoever sits there — a free seat simply moves.
 */
import type { SetupSlot } from "../useSetupStore";
import { SeatBoard } from "./SeatBoard";
import styles from "./SeatPopover.module.css";

export function SeatPopover({
  slots,
  activeIndex,
  seatFactions,
  factionName,
  onPickSeat,
}: {
  slots: readonly SetupSlot[];
  activeIndex: number;
  seatFactions?: readonly (string | null)[] | null;
  factionName?: (factionId: string) => string;
  onPickSeat: (seat: number) => void;
}) {
  return (
    <div className={styles.popover}>
      <SeatBoard
        slots={slots}
        activeIndex={activeIndex}
        onPickSeat={onPickSeat}
        seatFactions={seatFactions}
        factionName={factionName}
      />
      <p className={styles.hint}>Click a seat to move there (an occupied seat swaps).</p>
    </div>
  );
}
