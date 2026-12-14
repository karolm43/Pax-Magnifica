/*
 * One proposed slice in the host preview (R44.5d, T-0535): letter, mini map,
 * value with a breakdown, optimal R / I / F, feature chips (wormholes,
 * legendaries, tech specialties, anomalies) and its own Reroll button.
 * Display only — tiles are never picked here.
 */
import { buttonClass } from "@/ds";
import {
  BREAKDOWN_LABELS,
  formatMiltyValue,
  sliceLetter,
  type MiltySliceView,
} from "./miltySettings";
import { SliceMiniMap } from "./SliceMiniMap";
import styles from "./MiltyPreview.module.css";

export function SliceCard({
  slice,
  index,
  disabled,
  onReroll,
  takenBy,
  onPick,
  pickDisabled,
  pickLabel,
}: {
  slice: MiltySliceView;
  index: number;
  disabled: boolean;
  onReroll: (index: number) => void;
  /**
   * Milty draft (T-0536): who took this slice ("seat 3 (Anna)"), shown as a
   * badge; taken slices cannot be picked again. Absent in the host preview.
   */
  takenBy?: string | null;
  /** Draft pick action; when given it replaces the Reroll button. */
  onPick?: (index: number) => void;
  /** Draft pick is not legal right now (not my turn / kind already held). */
  pickDisabled?: boolean;
  /** Pick button wording (defaults to "Take this slice"). */
  pickLabel?: string;
}) {
  const letter = sliceLetter(index);
  const { alpha, beta, otherWormholes, legendary, techSpecialties, anomalies } =
    slice.features;
  const chips: string[] = [];
  if (alpha > 0) chips.push(`α wormhole ×${alpha}`);
  if (beta > 0) chips.push(`β wormhole ×${beta}`);
  for (const wormhole of otherWormholes) chips.push(`${wormhole} wormhole`);
  for (const name of legendary) chips.push(`Legendary: ${name}`);
  if (techSpecialties.length > 0) {
    chips.push(`Tech: ${techSpecialties.join(", ")}`);
  }
  for (const anomaly of anomalies) chips.push(anomaly);

  return (
    <article
      className={styles.sliceCard}
      aria-label={takenBy ? `Slice ${letter}, taken by ${takenBy}` : `Slice ${letter}`}
    >
      <div className={styles.sliceHead}>
        <h3 className={styles.sliceName}>Slice {letter}</h3>
        <span className={styles.sliceValue}>
          Value {formatMiltyValue(slice.value)}
        </span>
      </div>
      {takenBy ? <p className={styles.takenBadge}>Taken by {takenBy}</p> : null}

      <SliceMiniMap tiles={slice.tiles} />

      <p className={styles.optimalLine}>
        Optimal R {slice.optimal.resources} · I {slice.optimal.influence} · F{" "}
        {slice.optimal.flex}
      </p>
      <p className={styles.tileList}>{slice.tiles.join(" ")}</p>

      {chips.length > 0 && (
        <div className={styles.featureRow}>
          {chips.map((chip) => (
            <span key={chip} className={styles.featureChip}>
              {chip}
            </span>
          ))}
        </div>
      )}

      <details className={styles.breakdown}>
        <summary>Value breakdown</summary>
        <table className={styles.breakdownTable}>
          <tbody>
            {slice.breakdown.map((row) => (
              <tr key={row.label}>
                <td>{BREAKDOWN_LABELS[row.label] ?? row.label}</td>
                <td>{formatMiltyValue(row.amount)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </details>

      {onPick ? (
        <button
          type="button"
          className={`${buttonClass("default", "md")} ${styles.rerollButton}`}
          aria-label={pickLabel ?? `Take slice ${letter}`}
          title={takenBy ? `Taken by ${takenBy}` : pickLabel}
          disabled={disabled || pickDisabled === true || takenBy != null}
          onClick={() => onPick(index)}
        >
          {pickLabel ?? "Take this slice"}
        </button>
      ) : (
        <button
          type="button"
          className={`${buttonClass("default", "md")} ${styles.rerollButton}`}
          aria-label={`Reroll slice ${letter}`}
          disabled={disabled}
          onClick={() => onReroll(index)}
        >
          Reroll
        </button>
      )}
    </article>
  );
}
