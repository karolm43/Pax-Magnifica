/*
 * One proposed slice in the host preview (R44.5d, T-0535): letter, mini map,
 * value with a breakdown, optimal R / I / F, feature chips (wormholes,
 * legendaries, tech specialties, anomalies) and its own Reroll button.
 * The interactive system details are shared with the draft.
 */
import { buttonClass, Tooltip } from "@/ds";
import type { CSSProperties, ReactNode } from "react";
import { IconRefresh, IconInfoCircle } from "@tabler/icons-react";
import { AnomalyIcon, anomalyLabel } from "@/shared/ui/AnomalyIcon";
import { TECH_SKIP_IMAGES, TechSkipIcon, type TechType } from "@/shared/ui/TechSkipIcon";
import { assetUrl } from "@/shared/assets/resolveAsset";
import { CREUSS_WORMHOLE_TOKENS, wormholeTokenImage, wormholeTokenType } from "@/entities/lookup/wormholeTokens";
import {
  BREAKDOWN_LABELS,
  formatMiltyValue,
  sliceLetter,
  type MiltySliceView,
} from "./miltySettings";
import { prettifyId } from "@/domains/game-shell/components/GameEventPanel/eventFormatting";
import { SliceMiniMap } from "./SliceMiniMap";
import styles from "./MiltyPreview.module.css";

function counts(ids: string[]) {
  const result = new Map<string, number>();
  for (const id of ids) {
    const key = id.toLowerCase();
    result.set(key, (result.get(key) ?? 0) + 1);
  }
  return [...result];
}

function Feature({ name, count, children }: { name: string; count: number; children: ReactNode }) {
  const label = count > 1 ? `${name} ×${count}` : name;
  return (
    <Tooltip label={label} events={{ touch: true }}>
      <span className={styles.featureChip} role="img" aria-label={label} tabIndex={0}>
        {children}
        {count > 1 && <b>{count}</b>}
      </span>
    </Tooltip>
  );
}

function SliceFeatures({ features }: { features: MiltySliceView["features"] }) {
  const { alpha, beta, otherWormholes, legendary, techSpecialties, anomalies } = features;
  const holes: [string, number][] = [["alpha", alpha], ["beta", beta], ...counts(otherWormholes)];
  return (
    <div className={styles.featureRow}>
      {counts(techSpecialties).map(([id, count]) => (
        <Feature key={`tech-${id}`} name={prettifyId(id)} count={count}>
          {Object.hasOwn(TECH_SKIP_IMAGES, id)
            ? <TechSkipIcon techType={id as TechType} size={24} />
            : id.slice(0, 2)}
        </Feature>
      ))}
      {holes.map(([id, count]) => {
        if (!count) return null;
        const token = CREUSS_WORMHOLE_TOKENS.find(key => wormholeTokenType(key)?.toLowerCase() === id);
        const path = token && wormholeTokenImage(token);
        return (
          <Feature key={`hole-${id}`} name={`${prettifyId(id)} wormhole`} count={count}>
            {path ? <img src={assetUrl(path)} alt="" /> : id.slice(0, 2).toUpperCase()}
          </Feature>
        );
      })}
      {legendary.length > 0 && (
        <Feature name={`Legendary: ${legendary.join(", ")}`} count={legendary.length}>
          <img src={assetUrl("/planet_cards/pc_legendary_rdy.png")} alt="" />
        </Feature>
      )}
      {counts(anomalies).map(([id, count]) => (
        <Feature key={id} name={anomalyLabel(id) ?? prettifyId(id)} count={count}>
          <AnomalyIcon id={id} />
        </Feature>
      ))}
    </div>
  );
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
  const { resources, influence, flex } = slice.optimal;
  const relative = range.max === range.min ? 0.5 : (slice.value - range.min) / (range.max - range.min);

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
            Value <strong>{slice.value.toFixed(1)}</strong> <IconInfoCircle size={16} aria-hidden />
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
      <div className={styles.optimalLine} role="group" aria-label="Optimal">
        Optimal
        {Object.entries({ Resources: resources, Influence: influence, Flex: flex }).map(([name, value]) => (
          <Tooltip key={name} label={name === "Flex" ? "Flex: resources or influence" : name} events={{ touch: true }}>
            <span role="img" aria-label={`${name} ${value}`} data-stat={name} tabIndex={0}>{value}</span>
          </Tooltip>
        ))}
        <strong>({resources + influence + flex})</strong>
      </div>
      <SliceMiniMap tiles={slice.tiles} />
      <SliceFeatures features={slice.features} />
      {onPick && (takenBy ? <p className={styles.takenBadge} title={takenBy}>Taken by {takenBy}</p> :
        <button type="button" className={buttonClass(pickDisabled ? "default" : "primary", "sm", styles.take)}
          aria-label={pickLabel ?? `Take slice ${letter}`} disabled={disabled || pickDisabled}
          onClick={() => onPick(index)}>Take</button>
      )}
    </article>
  );
}
