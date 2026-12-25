/**
 * Home placement + starting technologies in the setup window (RULES.md 45.4,
 * user decision 2026-12-14).
 *
 * Left side of the one-screen setup: the faction's starting-technologies picker (when it
 * chooses), then the player's home planets as planet cards with a stepper for each unit
 * type from web-data `setup.home.placementKeys`. Ships never move (they stay in space and
 * are listed). Structure limits come from web-data `setup.home.structureLimits` (backend
 * `STRUCTURE_LIMIT_PER_PLANET`), ground forces are unlimited, and the exact starting totals
 * must be placed before Ready — validation lives here in one exported pure function so the
 * overlay's Ready button reads the same rules.
 */
import { useState, type CSSProperties } from "react";
import { MoreBelowAnchor, buttonClass } from "@/ds";
import { Unit } from "@/shared/ui/Unit";
import { PlanetCard } from "@/domains/player/components/PlanetCard";
import { getColorAlias } from "@/entities/lookup/colors";
import { getUnitData } from "@/entities/lookup/units";
import { units } from "@/entities/data/units";
import type { GameSetupHome } from "@/entities/data/types";
import { fleetUnitName } from "./fleetUnits";
import { StartingTechChoice } from "./StartingTechChoice";
import overlayStyles from "./GameSetupOverlay.module.css";
import styles from "./HomeSetupPanel.module.css";

/** Display labels for the home unit types (presentation only; keys come from web-data). */
export const HOME_UNIT_LABEL: Record<string, string> = {
  infantry: "Infantry",
  mech: "Mech",
  pds: "PDS",
  spacedock: "Space dock",
};

function unitLabel(type: string): string {
  return HOME_UNIT_LABEL[type] ?? type;
}

export type HomePlacement = Record<string, Record<string, number>>;

/** The editable draft: placement per home planet + chosen starting technologies. */
export type HomeDraft = {
  placement: HomePlacement;
  tech: string[];
};

function countOf(
  counts: Record<string, number> | undefined,
  type: string,
): number {
  return counts?.[type] ?? 0;
}

/** Deep copy of every planet's unit counts. */
export function clonePlacement(placement: HomePlacement): HomePlacement {
  const next: HomePlacement = {};
  for (const [planet, counts] of Object.entries(placement)) {
    next[planet] = { ...counts };
  }
  return next;
}

/** Draft initialised from the web-data `setup.home` block (server placement + kept techs). */
export function homeDraftFrom(home: GameSetupHome): HomeDraft {
  return {
    placement: clonePlacement(home.placement),
    tech: [...home.techChosen],
  };
}

/** Total number of each unit type present in a placement. */
export function placementTotals(
  placement: HomePlacement,
  placementKeys: readonly string[],
): Record<string, number> {
  const totals: Record<string, number> = {};
  for (const type of placementKeys) {
    totals[type] = 0;
  }
  for (const counts of Object.values(placement)) {
    for (const type of placementKeys) {
      totals[type] = (totals[type] ?? 0) + countOf(counts, type);
    }
  }
  return totals;
}

/** Number of starting technologies this player must end with. */
export function requiredStartingTech(home: GameSetupHome): number {
  return home.techAmount + home.techChosen.length;
}

function plural(count: number, singular: string, pluralForm: string): string {
  return count === 1 ? singular : pluralForm;
}

const UNIT_PLURAL: Record<string, string> = {
  infantry: "infantry",
  mech: "mechs",
  pds: "PDS",
  spacedock: "space docks",
};

function unitPlural(type: string): string {
  return UNIT_PLURAL[type] ?? `${unitLabel(type).toLowerCase()}s`;
}

/**
 * Client-side mirror of the backend validation (T-0592): returns human-readable problems;
 * an empty list means the draft is valid and Ready may be enabled.
 */
export function validateHomeDraft(
  home: GameSetupHome,
  draft: HomeDraft,
): string[] {
  const errors: string[] = [];
  const placementKeys = home.placementKeys;
  const structureLimits = home.structureLimits;
  const planetNames = new Map(home.planets.map((p) => [p.id, p.name]));
  const expected = placementTotals(home.placement, placementKeys);
  const actual = placementTotals(draft.placement, placementKeys);

  for (const planet of home.planets) {
    const counts = draft.placement[planet.id];
    for (const type of placementKeys) {
      const count = countOf(counts, type);
      const limit = structureLimits[type];
      if (limit !== undefined && count > limit) {
        errors.push(
          `${planet.name} can hold at most ${limit} ${plural(limit, unitLabel(type).toLowerCase(), unitPlural(type))}.`,
        );
      }
    }
  }
  for (const planet of Object.keys(draft.placement)) {
    if (!planetNames.has(planet)) {
      errors.push(`${planet} is not one of your home planets.`);
    }
  }
  for (const type of placementKeys) {
    const diff = (actual[type] ?? 0) - (expected[type] ?? 0);
    if (diff > 0) {
      errors.push(`${diff} extra ${plural(diff, unitLabel(type).toLowerCase(), unitPlural(type))}.`);
    } else if (diff < 0) {
      errors.push(
        `${-diff} ${plural(-diff, unitLabel(type).toLowerCase(), unitPlural(type))} still to place.`,
      );
    }
  }

  const requiredTech = requiredStartingTech(home);
  if (requiredTech > 0) {
    if (draft.tech.length !== requiredTech) {
      errors.push(
        `Choose ${requiredTech} starting ${plural(requiredTech, "technology", "technologies")} — chosen ${draft.tech.length} of ${requiredTech}.`,
      );
    } else if (!draft.tech.every((tech) => home.techOptions.includes(tech))) {
      errors.push("Choose starting technologies from your faction's options.");
    }
  }

  return errors;
}

/** AsyncTI4 sprite id for a base type (translation only, same as the backend catalog). */
function unitSpriteId(baseType: string): string {
  return units.find((unit) => unit.baseType === baseType)?.asyncId ?? baseType;
}

export type HomeSetupPanelProps = {
  home: GameSetupHome;
  draft: HomeDraft;
  onChange: (draft: HomeDraft) => void;
  /** Player's faction id (faction-specific unit sprites). */
  faction?: string | null;
  /** Player's colour (unit sprite colour). */
  color?: string | null;
  /** Counts of the starting fleet by base type (faction `starting_units`), when known. */
  spaceCounts?: Readonly<Record<string, number>>;
  /** The faction's unit ids: a variant (e.g. Nomad's flagship) names its own ship. */
  factionUnits?: readonly string[];
  /** Ready submitted / read-only view. */
  disabled?: boolean;
};

export function HomeSetupPanel({
  home,
  draft,
  onChange,
  faction,
  color,
  spaceCounts,
  factionUnits = [],
  disabled = false,
}: HomeSetupPanelProps) {
  const [message, setMessage] = useState<string | null>(null);
  const errors = validateHomeDraft(home, draft);
  const placementKeys = home.placementKeys;
  const structureLimits = home.structureLimits;
  const expected = placementTotals(home.placement, placementKeys);
  const colorAlias = getColorAlias(color ?? undefined);

  const adjust = (planetId: string, planetName: string, type: string, delta: 1 | -1) => {
    if (disabled) return;
    const current = countOf(draft.placement[planetId], type);
    if (delta > 0) {
      const limit = structureLimits[type];
      if (limit !== undefined && current >= limit) {
        setMessage(
          `${planetName} can hold at most ${limit} ${plural(limit, unitLabel(type).toLowerCase(), unitPlural(type))}.`,
        );
        return;
      }
      const totals = placementTotals(draft.placement, placementKeys);
      if ((totals[type] ?? 0) >= (expected[type] ?? 0)) {
        setMessage(
          `All your ${unitPlural(type)} are already placed — take one from another planet first.`,
        );
        return;
      }
    } else if (current <= 0) {
      return;
    }
    setMessage(null);
    const placement = clonePlacement(draft.placement);
    const planet = placement[planetId] ?? {};
    placement[planetId] = { ...planet, [type]: current + delta };
    onChange({ ...draft, placement });
  };

  const techAmount = requiredStartingTech(home);
  const techLocked = disabled || home.techAmount === 0;

  return (
    <section className={overlayStyles.columnPanel} aria-label="Your home">
      <div className={styles.headingRow}>
        <h2 className={overlayStyles.panelHeading}>Your home</h2>
        <button
          type="button"
          className={buttonClass("default", "sm")}
          disabled={disabled}
          onClick={() => {
            setMessage(null);
            onChange(homeDraftFrom(home));
          }}
        >
          Reset to default
        </button>
      </div>

      {home.techOptions.length > 0 && techAmount > 0 && (
        <div className={`${styles.homeBlock} ${styles.techChooser}`}>
          <h3 className={styles.subHeading}>Starting technologies</h3>
          {/* Bounded scroll box; the ds cue shows while more cards sit below. */}
          <div className={styles.techScroll}>
            <StartingTechChoice
              options={home.techOptions}
              amount={techAmount}
              value={draft.tech}
              onChange={(tech) => {
                setMessage(null);
                onChange({ ...draft, tech });
              }}
              disabled={techLocked}
            />
            <MoreBelowAnchor className={styles.techCue} />
          </div>
        </div>
      )}

      <div
        className={`${styles.homeMain} ${home.planets.length === 1 ? styles.homeMainSingle : ""}`}
      >
        <div className={styles.homePlanets}>
          {home.planets.map((planet) => {
            const counts = draft.placement[planet.id];
            return (
              <div
                key={planet.id}
                className={styles.homePlanet}
                role="group"
                aria-label={`Home planet ${planet.name}`}
              >
                <PlanetCard planetId={planet.id} />
                <ul
                  className={styles.unitRows}
                  aria-label={`Units on ${planet.name}`}
                >
                  {placementKeys.map((type) => {
                    const count = countOf(counts, type);
                    const limit = structureLimits[type];
                    const label = unitLabel(type);
                    return (
                      <li key={type} className={styles.unitRow}>
                        <span
                          className={styles.unitSprite}
                          style={{ "--unit-fit": "24px" } as CSSProperties}
                          aria-hidden
                        >
                          <Unit
                            unitType={unitSpriteId(type)}
                            colorAlias={colorAlias}
                            faction={faction ?? undefined}
                            scaleSprite
                            showFactionTokens={false}
                          />
                        </span>
                        <span className={styles.unitLabel}>
                          {label}
                          {limit !== undefined && (
                            <span className={styles.unitLimit}>
                              {" "}
                              (max {limit})
                            </span>
                          )}
                        </span>
                        <button
                          type="button"
                          className={`${buttonClass("default", "sm")} ${styles.stepButton}`}
                          aria-label={`Remove ${label} from ${planet.name}`}
                          disabled={disabled || count <= 0}
                          onClick={() => adjust(planet.id, planet.name, type, -1)}
                        >
                          −
                        </button>
                        <span
                          className={styles.unitCount}
                          aria-label={`${label} on ${planet.name}`}
                        >
                          {count}
                        </span>
                        <button
                          type="button"
                          className={`${buttonClass("default", "sm")} ${styles.stepButton}`}
                          aria-label={`Add ${label} to ${planet.name}`}
                          disabled={disabled}
                          onClick={() => adjust(planet.id, planet.name, type, 1)}
                        >
                          +
                        </button>
                      </li>
                    );
                  })}
                </ul>
              </div>
            );
          })}
        </div>

        {home.spaceOnly.length > 0 && (
          <div className={styles.spaceOnly}>
            <h3 className={styles.subHeading}>In space</h3>
            <ul className={styles.shipChips} aria-label="Ships in space">
              {home.spaceOnly.map((type) => {
                const count = spaceCounts?.[type];
                const name = fleetUnitName(type, factionUnits, getUnitData);
                return (
                  <li key={type} className={styles.shipChip}>
                    <span className={styles.unitSprite} aria-hidden>
                      <Unit
                        unitType={unitSpriteId(type)}
                        colorAlias={colorAlias}
                        faction={faction ?? undefined}
                        scaleSprite
                        showFactionTokens={false}
                      />
                    </span>
                    <span>{count !== undefined ? `${count} ${name}` : name}</span>
                  </li>
                );
              })}
            </ul>
          </div>
        )}
      </div>

      <div className={styles.homeFoot}>
        <div className={styles.homeStatus}>
          {message && (
            <p className={styles.validation} role="alert">
              {message}
            </p>
          )}
          {errors.length > 0 && (
            <ul className={styles.validationList} aria-label="Setup problems">
              {errors.map((error) => (
                <li key={error}>{error}</li>
              ))}
            </ul>
          )}
        </div>
      </div>
    </section>
  );
}
