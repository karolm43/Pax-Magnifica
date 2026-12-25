/*
 * Colour picker popover for one seat row (T-0474): the full AsyncTI4 palette
 * grouped by kind, the faction's preferred colours first, and a unit-sprite
 * preview of the seat's current colour (same sprites as in game).
 * Picking a colour held by another seat swaps the two (the store swaps, so a
 * duplicate can never be made).
 */
import { useMemo, type CSSProperties } from "react";
import { SpriteUnitImage } from "@/shared/ui/Unit/components/SpriteUnitImage";
import { getUnitSprite } from "@/shared/ui/Unit/unitSprites";
import {
  COLOR_KINDS,
  COLOR_KIND_LABEL,
  PLAYER_COLOR_OPTIONS,
  colorLabel,
  colorSwatchBackground,
  preferredColorsOf,
} from "../playerColors";
import type { FactionInfo } from "@/api/useNewGame";
import styles from "./ColourPopover.module.css";

/** Units shown in the colour preview (fleet + ground + structures). */
const PREVIEW_UNITS = ["dn", "ca", "dd", "ff", "gf", "sd", "pd"] as const;

/** Height of a preview sprite box: all seven fit one row inside the 340 px popover. */
const PREVIEW_UNIT_FIT = 34;

/** What the seat's fleet looks like in its colours — the previews from Step_SeatColor. */
export function ColourUnitPreview({ alias }: { alias: string }) {
  return (
    <div
      className={styles.unitRow}
      aria-label="Unit preview"
      style={{ "--unit-fit": `${PREVIEW_UNIT_FIT}px` } as CSSProperties}
    >
      {PREVIEW_UNITS.map((unit) => {
        const sprite = getUnitSprite(alias, unit);
        return sprite ? (
          <SpriteUnitImage
            key={unit}
            sprite={sprite}
            alt={`${colorLabel(alias)} ${unit}`}
            scaled
          />
        ) : null;
      })}
    </div>
  );
}

function Swatch({
  alias,
  selected,
  suggestedFor,
  owner,
  onPick,
}: {
  alias: string;
  selected: boolean;
  /** Faction name the colour is suggested for (same wording as the heading), or `null`. */
  suggestedFor: string | null;
  /** 1-based seat number holding this colour (click swaps), or `null`. */
  owner: number | null;
  onPick: () => void;
}) {
  const label = colorLabel(alias);
  const title = [
    label,
    suggestedFor ? `suggested for ${suggestedFor}` : null,
    owner !== null ? `swap with seat ${owner}` : null,
  ]
    .filter(Boolean)
    .join(" · ");
  return (
    <button
      type="button"
      role="radio"
      aria-checked={selected}
      aria-label={title}
      title={title}
      className={`${styles.swatch} ${selected ? styles.swatchOn : ""} ${suggestedFor ? styles.swatchPreferred : ""}`}
      style={{ background: colorSwatchBackground(alias) }}
      onClick={onPick}
    >
      {owner !== null && (
        <span className={styles.swatchOwner} aria-hidden>
          {owner}
        </span>
      )}
    </button>
  );
}

export function ColourPopover({
  alias,
  faction,
  colourOwners,
  onPick,
}: {
  /** The seat's current colour alias. */
  alias: string;
  /** The seat's faction (its preferred colours lead the picker). */
  faction: FactionInfo | undefined;
  /** Colour alias → 1-based seat number holding it (other seats). */
  colourOwners: ReadonlyMap<string, number>;
  onPick: (alias: string) => void;
}) {
  const preferred = useMemo(() => preferredColorsOf(faction?.preferred_colours), [faction]);
  const preferredSet = useMemo(() => new Set(preferred), [preferred]);
  const suggestedFor = faction?.name ?? null;
  const sections = useMemo(
    () =>
      COLOR_KINDS.map((kind) => ({
        kind,
        options: PLAYER_COLOR_OPTIONS.filter((o) => o.kind === kind),
      })).filter((section) => section.options.length > 0),
    [],
  );

  return (
    <div className={styles.popover}>
      <div className={styles.current}>
        <span
          className={styles.currentChip}
          style={{ background: colorSwatchBackground(alias) }}
          aria-hidden
        />
        <span>
          Colour: <strong>{colorLabel(alias)}</strong>
        </span>
      </div>
      <ColourUnitPreview alias={alias} />

      {preferred.length > 0 && suggestedFor !== null ? (
        <div className={styles.block}>
          <h3 className={styles.heading}>Suggested for {suggestedFor}</h3>
          <div className={styles.swatchRow} role="radiogroup" aria-label="Suggested colors">
            {preferred.map((c) => (
              <Swatch
                key={c}
                alias={c}
                selected={alias === c}
                suggestedFor={suggestedFor}
                owner={colourOwners.get(c) ?? null}
                onPick={() => onPick(c)}
              />
            ))}
          </div>
        </div>
      ) : (
        <p className={styles.hint}>
          {suggestedFor === null
            ? "Suggested colours come with a faction — pick one for this seat to see them."
            : `${suggestedFor} has no suggested colours of its own.`}
        </p>
      )}

      {sections.map(({ kind, options }) => (
        <div key={kind} className={styles.block}>
          <h3 className={styles.heading}>{COLOR_KIND_LABEL[kind]}</h3>
          <div className={styles.swatchRow} role="radiogroup" aria-label={`${COLOR_KIND_LABEL[kind]} colors`}>
            {options.map((option) => (
              <Swatch
                key={option.alias}
                alias={option.alias}
                selected={alias === option.alias}
                suggestedFor={
                  preferredSet.has(option.alias) ? suggestedFor : null
                }
                owner={colourOwners.get(option.alias) ?? null}
                onPick={() => onPick(option.alias)}
              />
            ))}
          </div>
        </div>
      ))}
      <p className={styles.hint}>Picking a taken colour swaps the two seats.</p>
    </div>
  );
}
