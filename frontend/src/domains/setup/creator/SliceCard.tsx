/*
 * One proposed slice in the host preview (R44.5d, T-0535): letter, mini map,
 * value with a breakdown, optimal R / I / F, feature chips (wormholes,
 * legendaries, tech specialties, anomalies) and its own Reroll button.
 * The interactive system details are shared with the draft.
 */
import { buttonClass, Tooltip } from "@/ds";
import type { CSSProperties } from "react";
import InfluenceIcon from "@/shared/ui/InfluenceIcon";
import { IconRefresh, IconAlertTriangle, IconStarFilled } from "@tabler/icons-react";
import {
  BREAKDOWN_LABELS,
  formatMiltyValue,
  sliceLetter,
  type MiltySliceView,
} from "./miltySettings";
import { prettifyId } from "@/domains/game-shell/components/GameEventPanel/eventFormatting";
import { SliceMiniMap } from "./SliceMiniMap";
import styles from "./MiltyPreview.module.css";

/**
 * Anomaly display names for the Milty wire ids (`ASTEROID_FIELD`, …). There is
 * no exported anomaly-label helper keyed by these wire ids: the dossier's
 * `ANOMALY_RULES` (`domains/map/components/SystemDossier/featureRules.ts`) is
 * unexported and keyed by camelCase ids, and `ANOMALY_LABELS` in
 * `domains/search/searchCategories.ts` is unexported and keyed by search
 * types. The small map below is kept for sentence case on chips (the shared
 * `prettifyId` fallback would title-case every word, "Asteroid Field");
 * unknown ids fall back to `prettifyId`, which also labels tech specialties
 * (same reuse as `agenda/Outcomes`).
 */
const ANOMALY_LABELS: Record<string, string> = {
  ASTEROID_FIELD: "Asteroid field",
  GRAVITY_RIFT: "Gravity rift",
  ENTROPIC_SCAR: "Entropic scar",
  SUPERNOVA: "Supernova",
  NEBULA: "Nebula",
};

function anomalyLabel(id: string): string {
  return ANOMALY_LABELS[id] ?? prettifyId(id.toLowerCase());
}

function specialtyLabel(id: string): string {
  return prettifyId(id.toLowerCase());
}

export function valueRange(slices: readonly MiltySliceView[]) {
  const values = slices.map((slice) => slice.value);
  return { min: Math.min(...values), max: Math.max(...values) };
}

export function SliceCard({
  range,
  seatColor,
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
  range: ReturnType<typeof valueRange>;
  seatColor?: string;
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
  const relative = range.max === range.min ? 0.5 : (slice.value - range.min) / (range.max - range.min);
  const chips: { kind: string; text: string }[] = [];
  if (alpha > 0) chips.push({ kind: "wormhole", text: `α wormhole ×${alpha}` });
  if (beta > 0) chips.push({ kind: "wormhole", text: `β wormhole ×${beta}` });
  for (const wormhole of otherWormholes) {
    chips.push({ kind: "wormhole", text: `${wormhole} wormhole` });
  }
  for (const name of legendary) chips.push({ kind: "legendary", text: `Legendary: ${name}` });
  // One chip per specialty kind, with a count when a slice holds several
  // planets of the same specialty ("Cybernetic ×2", never "CYBERNETIC, CYBERNETIC").
  const specialtyCounts = new Map<string, number>();
  for (const specialty of techSpecialties) {
    specialtyCounts.set(specialty, (specialtyCounts.get(specialty) ?? 0) + 1);
  }
  for (const [specialty, count] of specialtyCounts) {
    const label = specialtyLabel(specialty);
    chips.push({ kind: "tech", text: count > 1 ? `${label} ×${count}` : label });
  }
  for (const anomaly of anomalies) {
    chips.push({ kind: "anomaly", text: anomalyLabel(anomaly) });
  }

  return (
    <article
      className={`${styles.sliceCard} ${takenBy ? styles.sliceCardTaken : ""}`}
      style={{ "--seat-color": seatColor, borderLeftColor: seatColor } as CSSProperties}
      aria-label={takenBy ? `Slice ${letter}, taken by ${takenBy}` : `Slice ${letter}`}
    >
      <div className={styles.sliceHead}>
        <h3 className={styles.sliceName}>Slice {letter}</h3>
        <Tooltip events={{ touch: true }} label={
        <table className={styles.breakdownTable}>
          <caption>Value breakdown · draft {range.min.toFixed(1)}–{range.max.toFixed(1)}</caption>
          <tbody>
            {slice.breakdown.map((row) => (
              <tr key={row.label}>
                <td>{BREAKDOWN_LABELS[row.label] ?? row.label}</td>
                <td>{formatMiltyValue(row.amount)}</td>
              </tr>
            ))}
          </tbody>
        </table>
        }>
          <button type="button" className={styles.sliceValue}>
            Value {slice.value.toFixed(1)}
            <span className={styles.bar}><span style={{ width: `${relative * 100}%` }} /></span>
          </button>
        </Tooltip>
        {!onPick && (
        <button
          type="button"
          className={buttonClass("default", "sm", styles.rerollButton)}
          aria-label={`Reroll slice ${letter}`}
          title={`Reroll slice ${letter}`}
          disabled={disabled}
          onClick={() => onReroll(index)}
        >
          <IconRefresh size={16} aria-hidden />
        </button>
        )}
      </div>
      <SliceMiniMap tiles={slice.tiles} />
      <p className={styles.optimalLine} title="Optimal value: resources, influence and flexible points">
        <img src="/pa_resources.png" alt="Resources" width={18} height={18} />{slice.optimal.resources}
        <span role="img" aria-label="Influence"><InfluenceIcon size={18} /></span>{slice.optimal.influence}
        <span className={styles.flexValue}>Flex {slice.optimal.flex}</span>
      </p>
      <div className={styles.featureRow}>
        {chips.map(({ kind, text }, i) => (
          <span key={`${text}-${i}`} className={styles.featureChip} title={text} role="img"
            aria-label={text} data-tech={kind === "tech" ? text.split(" ")[0] : undefined}>
            {kind === "tech" ? "●" : kind === "wormhole" ? text[0]
              : kind === "legendary" ? <IconStarFilled size={13} /> : <IconAlertTriangle size={14} />}
          </span>
        ))}
      </div>
      {onPick && (takenBy ? <p className={styles.takenBadge} title={takenBy}>Taken by {takenBy}</p> :
        <button type="button" className={buttonClass(pickDisabled ? "default" : "primary", "sm", styles.take)}
          aria-label={pickLabel ?? `Take slice ${letter}`} disabled={disabled || pickDisabled}
          onClick={() => onPick(index)}>Take</button>
      )}
    </article>
  );
}
