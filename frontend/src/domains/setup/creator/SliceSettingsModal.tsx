/*
 * The Milty slice-settings window (R44.5d, T-0535): the host tunes slice
 * balance, wormhole/legendary limits, quality counts and value modifiers
 * before generating the draft. Edits a local draft — Save hands the values
 * back, Cancel discards them, "Reset to Milty defaults" restores the R44
 * defaults in the draft (still needs Save). All controls are explicit and
 * labelled for `getByRole`.
 */
import { useEffect, useState } from "react";
import { Modal, MoreBelowAnchor, Switch, buttonClass } from "@/ds";
import {
  SLICE_SETTINGS_DEFAULTS,
  validateSliceSettings,
  type SliceSettings,
} from "./miltySettings";
import styles from "./SliceSettingsModal.module.css";

function NumberField({
  label,
  value,
  step = 1,
  min,
  max,
  hint,
  onChange,
}: {
  label: string;
  value: number;
  step?: number;
  min?: number;
  max?: number;
  hint?: string;
  onChange: (value: number) => void;
}) {
  return (
    <label className={styles.field}>
      <span className={styles.fieldLabel}>{label}</span>
      <input
        className={styles.input}
        type="number"
        aria-label={label}
        value={Number.isFinite(value) ? value : ""}
        step={step}
        min={min}
        max={max}
        onChange={(e) => onChange(e.currentTarget.valueAsNumber)}
      />
      {hint && <span className={styles.hint}>{hint}</span>}
    </label>
  );
}

function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <section className={styles.section} aria-label={title}>
      <h2 className={styles.sectionTitle}>{title}</h2>
      {children}
    </section>
  );
}

/** A worked example computed from the draft's current modifier values. */
function workedExample(s: SliceSettings): string {
  const optimal = 10;
  const techSkips = 2;
  const tradeStations = 1;
  const parts = [
    `${optimal} optimal`,
    `${techSkips} tech skips (${formatAmount(techSkips * s.techSpecialtyValue)})`,
    `${tradeStations} trade station (${formatAmount(tradeStations * s.tradeStationValue)})`,
    `Hope's End (+${formatAmount(s.hopesEndBonus)})`,
    `Emelpar (+${formatAmount(s.emelparBonus)})`,
    `Industrex (+${formatAmount(s.industrexBonus)})`,
    `other legendary (+${formatAmount(s.otherLegendaryBonus)})`,
  ];
  if (s.entropicScarValue !== 0) {
    parts.push(`entropic scar (+${formatAmount(s.entropicScarValue)})`);
  }
  parts.push(`supernova on the path (${formatAmount(s.supernovaOnPath)})`);
  parts.push(`nebula on the path (${formatAmount(s.nebulaOnPath)})`);
  const subtotal =
    optimal +
    techSkips * s.techSpecialtyValue +
    tradeStations * s.tradeStationValue +
    s.hopesEndBonus +
    s.emelparBonus +
    s.industrexBonus +
    s.otherLegendaryBonus +
    (s.entropicScarValue !== 0 ? s.entropicScarValue : 0) +
    s.supernovaOnPath +
    s.nebulaOnPath;
  return `Example slice value: ${parts.join(" + ")} = ${formatAmount(subtotal)} (the equidistant system counts ×${formatAmount(s.equidistantMultiplier)}).`;
}

function formatAmount(value: number): string {
  return Number.isInteger(value) ? String(value) : value.toFixed(1);
}

export function SliceSettingsModal({
  opened,
  value,
  sliceCount,
  maxSliceCount,
  onClose,
  onSave,
}: {
  opened: boolean;
  value: SliceSettings;
  sliceCount: number;
  /** Slice-count maximum the tile pool allows; `null` until a generate reports it. */
  maxSliceCount: number | null;
  onClose: () => void;
  onSave: (value: SliceSettings) => void;
}) {
  const [draft, setDraft] = useState<SliceSettings>(value);
  const [error, setError] = useState<string | null>(null);

  // Every opening starts from the saved settings (Cancel really discards).
  useEffect(() => {
    if (opened) {
      setDraft({ ...value });
      setError(null);
    }
  }, [opened, value]);

  const patch = (next: Partial<SliceSettings>) => setDraft((d) => ({ ...d, ...next }));

  const save = () => {
    const problem = validateSliceSettings(draft, sliceCount);
    if (problem) {
      setError(problem);
      return;
    }
    onSave({ ...draft });
    onClose();
  };

  return (
    <Modal
      opened={opened}
      onClose={onClose}
      title="Milty slice settings"
      ariaLabel="Milty slice settings"
      size={760}
      centered
      classNames={{ content: styles.window, header: styles.header }}
      footer={
        <div className={styles.actions}>
          {error && <p className={styles.error} role="alert">{error}</p>}
          <button type="button" className={buttonClass("default", "md", styles.resetAction)}
            onClick={() => {
              setDraft({ ...SLICE_SETTINGS_DEFAULTS });
              setError(null);
            }}>
            Reset to Milty defaults
          </button>
          <button type="button" className={buttonClass("default", "md")} onClick={onClose}>
            Cancel
          </button>
          <button type="button" className={buttonClass("primary", "lg")} onClick={save}>
            Save
          </button>
        </div>
      }
    >
      <div className={styles.body}>
        <Section title="Tiers">
          <Switch
            aria-label="Use Milty tiers"
            label="Use Milty tiers"
            checked={draft.useTiers}
            onChange={(e) => patch({ useTiers: e.currentTarget.checked })}
          />
          <p className={styles.hint}>
            {draft.useTiers
              ? "Each slice holds one high, one medium and one low blue tile plus two red tiles."
              : "Tiers off: each slice gets any three blue tiles and two red tiles."}{" "}
            {maxSliceCount !== null
              ? `The tile pool allows at most ${maxSliceCount} slices.`
              : "The slice-count maximum follows the tiles the pool allows."}
          </p>
        </Section>

        <Section title="Balance">
          <div className={styles.grid}>
            <NumberField
              label="Slice value minimum"
              value={draft.valueMin}
              step={0.5}
              onChange={(v) => patch({ valueMin: v })}
            />
            <NumberField
              label="Slice value maximum"
              value={draft.valueMax}
              step={0.5}
              onChange={(v) => patch({ valueMax: v })}
            />
            <NumberField
              label="Minimum optimal resources"
              value={draft.minOptimalResources}
              min={0}
              hint="Counted as R + F; below 1 = off."
              onChange={(v) => patch({ minOptimalResources: v })}
            />
            <NumberField
              label="Minimum optimal influence"
              value={draft.minOptimalInfluence}
              min={0}
              hint="Counted as I + F; below 1 = off."
              onChange={(v) => patch({ minOptimalInfluence: v })}
            />
          </div>
        </Section>

        <Section title="On the map">
          <div className={styles.grid}>
            <NumberField
              label="Alpha wormholes at least"
              value={draft.minAlphaWormholes}
              min={0}
              onChange={(v) => patch({ minAlphaWormholes: v })}
            />
            <NumberField
              label="Beta wormholes at least"
              value={draft.minBetaWormholes}
              min={0}
              onChange={(v) => patch({ minBetaWormholes: v })}
            />
            <NumberField
              label="Legendary planets at least"
              value={draft.minLegendaryPlanets}
              min={0}
              onChange={(v) => patch({ minLegendaryPlanets: v })}
            />
            <NumberField
              label="Legendary planets at most"
              value={draft.maxLegendaryPlanets}
              min={0}
              onChange={(v) => patch({ maxLegendaryPlanets: v })}
            />
          </div>
        </Section>

        <Section title="Slice quality">
          <div className={styles.grid}>
            <NumberField
              label="Safe path to Mecatol"
              value={draft.safePathToMecatol}
              min={0}
              max={sliceCount}
              hint={`Slices with no anomaly on the path (0..${sliceCount}).`}
              onChange={(v) => patch({ safePathToMecatol: v })}
            />
            <NumberField
              label="High-quality adjacent"
              value={draft.highQualityAdjacent}
              min={0}
              max={sliceCount}
              hint={`Slices with a high-tier tile next to home (0..${sliceCount}).`}
              onChange={(v) => patch({ highQualityAdjacent: v })}
            />
            <NumberField
              label="Safe centre tile"
              value={draft.safeCentreTile}
              min={0}
              max={sliceCount}
              hint={`Slices whose centre tile has a planet and no anomaly (0..${sliceCount}).`}
              onChange={(v) => patch({ safeCentreTile: v })}
            />
          </div>
        </Section>

        <Section title="What a slice is worth">
          <div className={styles.grid}>
            <NumberField
              label="Tech specialty value"
              value={draft.techSpecialtyValue}
              step={0.5}
              onChange={(v) => patch({ techSpecialtyValue: v })}
            />
            <NumberField
              label="Trade station value"
              value={draft.tradeStationValue}
              step={0.5}
              onChange={(v) => patch({ tradeStationValue: v })}
            />
            <NumberField
              label="Entropic scar value"
              value={draft.entropicScarValue}
              step={0.5}
              onChange={(v) => patch({ entropicScarValue: v })}
            />
            <NumberField
              label="Equidistant multiplier"
              value={draft.equidistantMultiplier}
              step={0.1}
              min={0}
              max={1}
              hint="The equidistant system counts this fraction (0-1)."
              onChange={(v) => patch({ equidistantMultiplier: v })}
            />
            <NumberField
              label="Hope's End bonus"
              value={draft.hopesEndBonus}
              step={0.5}
              onChange={(v) => patch({ hopesEndBonus: v })}
            />
            <NumberField
              label="Emelpar bonus"
              value={draft.emelparBonus}
              step={0.5}
              onChange={(v) => patch({ emelparBonus: v })}
            />
            <NumberField
              label="Industrex bonus"
              value={draft.industrexBonus}
              step={0.5}
              onChange={(v) => patch({ industrexBonus: v })}
            />
            <NumberField
              label="Other legendary bonus"
              value={draft.otherLegendaryBonus}
              step={0.5}
              onChange={(v) => patch({ otherLegendaryBonus: v })}
            />
            <NumberField
              label="Supernova on path"
              value={draft.supernovaOnPath}
              step={0.5}
              hint="Added when a supernova sits on the path to Mecatol."
              onChange={(v) => patch({ supernovaOnPath: v })}
            />
            <NumberField
              label="Nebula on path"
              value={draft.nebulaOnPath}
              step={0.5}
              hint="Added when a nebula sits on the path to Mecatol."
              onChange={(v) => patch({ nebulaOnPath: v })}
            />
          </div>
          <p className={styles.example}>{workedExample(draft)}</p>
        </Section>

      </div>
      <MoreBelowAnchor className={styles.cue} />
    </Modal>
  );
}
