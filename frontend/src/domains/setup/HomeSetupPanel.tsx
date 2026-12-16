/**
 * Home placement + starting technologies in the setup window (RULES.md 45.4,
 * user decision 2026-12-14).
 *
 * Left side of the one-screen setup: the faction's starting-technologies picker (when it
 * chooses), then the player's home planets as planet cards with an infantry / mech / PDS /
 * space dock stepper each. Ships never move (they stay in space and are listed). Limits are
 * the backend's (T-0592): 1 space dock and 2 PDS per planet, ground forces unlimited, and
 * the exact starting totals must be placed before Ready — validation lives here in one
 * exported pure function so the overlay's Ready button reads the same rules.
 */
import { useState, type CSSProperties } from "react";
import { buttonClass } from "@/ds";
import { Unit } from "@/shared/ui/Unit";
import { PlanetCard } from "@/domains/player/components/PlanetCard";
import { getColorAlias } from "@/entities/lookup/colors";
import { getUnitData } from "@/entities/lookup/units";
import { units } from "@/entities/data/units";
import type { GameSetupHome, GameSetupPlacement } from "@/entities/data/types";
import { StartingTechChoice } from "./StartingTechChoice";
import styles from "./GameSetupOverlay.module.css";

/**
 * Starting ground forces and structures placed on home planets (backend base types).
 * Mirrors `_HOME_PLACEMENT_KEYS` in `src/api/web_setup.py` (derived from Placement.PLANET
 * in `src/core/unit_catalog.py`); web-data `setup.home` does not carry the key list yet.
 */
export const HOME_UNIT_TYPES = ["infantry", "mech", "pds", "spacedock"] as const;
export type HomeUnitType = (typeof HOME_UNIT_TYPES)[number];

export const HOME_UNIT_LABEL: Record<HomeUnitType, string> = {
  infantry: "Infantry",
  mech: "Mech",
  pds: "PDS",
  spacedock: "Space dock",
};

/**
 * Per-planet structure limits — mirror of `STRUCTURE_LIMIT_PER_PLANET` in
 * `src/core/strategy_cards/common.py` (web-data `setup.home` does not carry them yet).
 */
export const HOME_STRUCTURE_LIMIT: Partial<Record<HomeUnitType, number>> = {
  pds: 2,
  spacedock: 1,
};

export type HomePlacement = Record<string, GameSetupPlacement>;

/** The editable draft: placement per home planet + chosen starting technologies. */
export type HomeDraft = {
  placement: HomePlacement;
  tech: string[];
};

const EMPTY_PLACEMENT: GameSetupPlacement = {
  infantry: 0,
  mech: 0,
  pds: 0,
  spacedock: 0,
};

/** Deep copy with every unit type present (defensive against partial payloads). */
export function clonePlacement(placement: HomePlacement): HomePlacement {
  const next: HomePlacement = {};
  for (const [planet, counts] of Object.entries(placement)) {
    next[planet] = {
      infantry: counts?.infantry ?? 0,
      mech: counts?.mech ?? 0,
      pds: counts?.pds ?? 0,
      spacedock: counts?.spacedock ?? 0,
    };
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
): Record<HomeUnitType, number> {
  const totals: Record<HomeUnitType, number> = {
    infantry: 0,
    mech: 0,
    pds: 0,
    spacedock: 0,
  };
  for (const counts of Object.values(placement)) {
    for (const type of HOME_UNIT_TYPES) {
      totals[type] += counts?.[type] ?? 0;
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

const UNIT_PLURAL: Record<HomeUnitType, string> = {
  infantry: "infantry",
  mech: "mechs",
  pds: "PDS",
  spacedock: "space docks",
};

/**
 * Client-side mirror of the backend validation (T-0592): returns human-readable problems;
 * an empty list means the draft is valid and Ready may be enabled.
 */
export function validateHomeDraft(
  home: GameSetupHome,
  draft: HomeDraft,
): string[] {
  const errors: string[] = [];
  const planetNames = new Map(home.planets.map((p) => [p.id, p.name]));
  const expected = placementTotals(home.placement);
  const actual = placementTotals(draft.placement);

  for (const planet of home.planets) {
    const counts = draft.placement[planet.id] ?? EMPTY_PLACEMENT;
    for (const type of HOME_UNIT_TYPES) {
      const count = counts[type] ?? 0;
      const limit = HOME_STRUCTURE_LIMIT[type];
      if (limit !== undefined && count > limit) {
        errors.push(
          `${planet.name} can hold at most ${limit} ${plural(limit, HOME_UNIT_LABEL[type].toLowerCase(), UNIT_PLURAL[type])}.`,
        );
      }
    }
  }
  for (const planet of Object.keys(draft.placement)) {
    if (!planetNames.has(planet)) {
      errors.push(`${planet} is not one of your home planets.`);
    }
  }
  for (const type of HOME_UNIT_TYPES) {
    const diff = actual[type] - expected[type];
    if (diff > 0) {
      errors.push(`${diff} extra ${plural(diff, HOME_UNIT_LABEL[type].toLowerCase(), UNIT_PLURAL[type])}.`);
    } else if (diff < 0) {
      errors.push(
        `${-diff} ${plural(-diff, HOME_UNIT_LABEL[type].toLowerCase(), UNIT_PLURAL[type])} still to place.`,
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

function unitName(baseType: string): string {
  return getUnitData(baseType)?.name ?? baseType;
}

export type HomeSetupPanelProps = {
  home: GameSetupHome;
  draft: HomeDraft;
  onChange: (draft: HomeDraft) => void;
  /** Player's faction id (faction-specific unit sprites). */
  faction?: string | null;
  /** Player's colour (unit sprite colour). */
  color?: string | null;
  /** Ready submitted / read-only view. */
  disabled?: boolean;
};

export function HomeSetupPanel({
  home,
  draft,
  onChange,
  faction,
  color,
  disabled = false,
}: HomeSetupPanelProps) {
  const [message, setMessage] = useState<string | null>(null);
  const errors = validateHomeDraft(home, draft);
  const expected = placementTotals(home.placement);
  const colorAlias = getColorAlias(color ?? undefined);

  const adjust = (planetId: string, planetName: string, type: HomeUnitType, delta: 1 | -1) => {
    if (disabled) return;
    const current = (draft.placement[planetId] ?? EMPTY_PLACEMENT)[type] ?? 0;
    if (delta > 0) {
      const limit = HOME_STRUCTURE_LIMIT[type];
      if (limit !== undefined && current >= limit) {
        setMessage(
          `${planetName} can hold at most ${limit} ${plural(limit, HOME_UNIT_LABEL[type].toLowerCase(), UNIT_PLURAL[type])}.`,
        );
        return;
      }
      if (placementTotals(draft.placement)[type] >= expected[type]) {
        setMessage(
          `All your ${UNIT_PLURAL[type]} are already placed — take one from another planet first.`,
        );
        return;
      }
    } else if (current <= 0) {
      return;
    }
    setMessage(null);
    const placement = clonePlacement(draft.placement);
    const planet = placement[planetId] ?? { ...EMPTY_PLACEMENT };
    placement[planetId] = { ...planet, [type]: current + delta };
    onChange({ ...draft, placement });
  };

  const techAmount = requiredStartingTech(home);
  const techLocked = disabled || home.techAmount === 0;

  return (
    <section className={styles.homePanel} aria-label="Your home">
      <h2 className={styles.panelHeading}>Your home</h2>

      {home.techOptions.length > 0 && techAmount > 0 && (
        <div className={styles.homeBlock}>
          <h3 className={styles.subHeading}>Starting technologies</h3>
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
        </div>
      )}

      <div className={styles.homePlanets}>
        {home.planets.map((planet) => {
          const counts = draft.placement[planet.id] ?? EMPTY_PLACEMENT;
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
                {HOME_UNIT_TYPES.map((type) => {
                  const count = counts[type] ?? 0;
                  const limit = HOME_STRUCTURE_LIMIT[type];
                  const label = HOME_UNIT_LABEL[type];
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
        <p className={styles.spaceOnly}>
          <b>In space:</b> {home.spaceOnly.map(unitName).join(", ")}
        </p>
      )}

      <div className={styles.homeActions}>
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
    </section>
  );
}
