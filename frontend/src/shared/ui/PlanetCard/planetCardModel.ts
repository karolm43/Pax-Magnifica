import { type CSSProperties, useMemo } from "react";
import type { Planet } from "@/entities/data/types";
import type { TilePlanet } from "@/entities/game/types";
import {
  getAttachmentModifiers,
  type AttachmentModifiers,
} from "@/entities/game/planets";
import {
  getPlanetTraitIconSrc,
  mergePlanetTraits,
  type PlanetTrait,
} from "@/entities/game/planetTraits";
import { getFactionImage } from "@/entities/lookup/factions";
import { getPlanetData } from "@/entities/lookup/planets";
import { getRelicData } from "@/entities/lookup/relics";
import { usePlanet } from "@/hooks/usePlanet";
import { tokenArtFallbackUrl } from "@/shared/assets/tokenArt";
import type { DetailsCardColor } from "@/shared/ui/DetailsCard";
import { TECH_SKIP_IMAGES, type TechType } from "@/shared/ui/TechSkipIcon";

/**
 * One planet, one shape of data — whatever screen shows it (the player's planet
 * rack, the details popover, the invasion window). Everything that is read from
 * the printed card plus the live tile state is resolved here once, so the three
 * views cannot drift apart again (e.g. attachment bonuses or the tile's
 * server-computed resources).
 *
 * The model is pure data + style tokens: no DOM, no layout. `PlanetCardCore`
 * renders it; `PlanetCard`, `PlanetDetailsCard` and `InvasionPlanetCard` lay it
 * out for their own screen.
 */
export type PlanetCardModel = {
  planetId: string;
  data: Planet;
  /** Live tile of this planet in the current game, when there is one. */
  tile?: TilePlanet;
  /** Full printed name ("Mecatol Rex"). */
  name: string;
  /** Rack-friendly name ("Mecatol"). */
  shortName: string;
  /** Faction key of the planet's controller, when the tile says so. */
  controlledBy: string | null;
  isExhausted: boolean;
  /** Effective type, uppercase: CULTURAL / HAZARDOUS / INDUSTRIAL / FACTION / MR / "". */
  planetType: string;
  /** Human label for the type line: "Cultural", "Faction homeworld", … */
  typeLabel: string;
  /** Palettes: the rack's colour variables and the details card's signal colour. */
  colorKey: string;
  detailsColor: DetailsCardColor;
  cssVariables: CSSProperties;
  /** Trait icons, printed traits merged with traits granted by attachments. */
  traits: PlanetTrait[];
  /** Printed tech skips plus skips granted by attachments. */
  techSpecialties: string[];
  /** Same skips as image sources, stacked by the compact rack card. */
  skipIconSources: string[];
  /** Values with attachment bonuses — and the tile's own numbers — applied. */
  resources: number;
  influence: number;
  /** Printed values and the attachment delta, for sheets that show "+1". */
  baseResources: number;
  baseInfluence: number;
  resourcesBonus: number;
  influenceBonus: number;
  attachments: string[];
  modifiers: AttachmentModifiers;
  isLegendary: boolean;
  /** Both name and text are required for the rack's joined ability strip. */
  hasLegendaryAbility: boolean;
  legendaryAbilityName?: string;
  legendaryAbilityText?: string;
  /** Faction flag, single trait icon or trait combo — the planet's own mark. */
  planetIconSrc: string | null;
  /** Alt text matching the mark (empty for a decorative faction flag). */
  planetIconAlt: string;
  planetIconStyle: CSSProperties | undefined;
  /**
   * True for a relic pseudo-planet (`relic:<id>`, The Triad): rendered like a planet card,
   * but not a planet for any other effect.
   */
  isPseudoPlanet: boolean;
  /** Vote-only pseudo-planet (the Syncretone): it has influence, no resource figure. */
  influenceOnly: boolean;
};

/** Prefix of a relic pseudo-planet in every planet-keyed payload (`core/relic_planets`). */
export const RELIC_PLANET_PREFIX = "relic:";

/** Relic id inside a pseudo-planet id; null for a real planet. */
export function relicPlanetId(planetId: string): string | null {
  return planetId.startsWith(RELIC_PLANET_PREFIX)
    ? planetId.slice(RELIC_PLANET_PREFIX.length)
    : null;
}

export function isRelicPlanetId(planetId: string): boolean {
  return relicPlanetId(planetId) !== null;
}

/** Display name of a pseudo-planet from its relic card; null for a real planet. */
export function relicPlanetName(planetId: string): string | null {
  const relicId = relicPlanetId(planetId);
  if (!relicId) return null;
  return getRelicData(relicId)?.name ?? null;
}

/**
 * A pseudo-planet as `PlanetData` so every planet view renders it with one code path:
 * the relic's name, the server's live values (`values`), no traits, skips or attachments.
 */
function buildPseudoPlanetData(
  planetId: string,
  values?: PseudoPlanetValues,
): Planet | null {
  const relicId = relicPlanetId(planetId);
  if (!relicId) return null;
  const relic = getRelicData(relicId);
  if (!relic) return null;
  return {
    id: planetId,
    name: relic.name,
    shortName: relic.shortName ?? relic.name,
    aliases: [relic.alias],
    resources: values?.resources ?? 0,
    influence: values?.influence ?? 0,
    planetType: "FAKE",
    source: relic.source,
  };
}

/** Live values of a relic pseudo-planet, straight from the backend payload.
 *
 * A vote-only pseudo-planet (the Syncretone) omits `resources` - the card then shows its
 * influence figure only.
 */
export type PseudoPlanetValues = { resources?: number; influence: number };

const VALID_CSS_TYPES = new Set([
  "cultural",
  "hazardous",
  "industrial",
  "faction",
  "mr",
  "ocean",
]);

export const PLANET_TYPE_LABEL: Record<string, string> = {
  CULTURAL: "Cultural",
  HAZARDOUS: "Hazardous",
  INDUSTRIAL: "Industrial",
  FACTION: "Faction homeworld",
  MR: "Mecatol Rex",
  // A relic spent as a planet card (The Triad); its own values, no planet traits.
  FAKE: "Relic planet",
};

const PLANET_TYPE_COLOR: Record<string, DetailsCardColor> = {
  CULTURAL: "blue",
  HAZARDOUS: "red",
  INDUSTRIAL: "green",
  MR: "gold",
};

/**
 * Część źródeł (np. thunders_edge) ma TYLKO ``planetTypes`` (lista), bez
 * pojedynczego ``planetType`` — bez tego fallbacku karta nie pokazywała typu.
 */
export function effectivePlanetType(planet: Planet): string {
  return planet.planetType ?? planet.planetTypes?.[0] ?? "";
}

/** A space station (`R_space_stations`): a planet card that ships control, not ground forces. */
export function isSpaceStation(planet: Planet): boolean {
  return planet.planetType === "SPACESTATION" || planet.planetTypes?.includes("SPACESTATION") === true;
}

export function isOceanicPlanet(planetId: string, planet: Planet): boolean {
  return (
    planetId.startsWith("ocean") ||
    (planet.shortName ?? planet.name) === "Deep Abyss"
  );
}

export function planetCssType(
  isOceanic: boolean,
  traits: PlanetTrait[],
): string {
  if (isOceanic) return "ocean";
  return traits.length === 1 ? traits[0] : "default";
}

export function getPlanetCssVariables(colorKey: string): CSSProperties {
  const typeKey = colorKey.toLowerCase() || "default";
  const finalType = VALID_CSS_TYPES.has(typeKey) ? typeKey : "default";

  return {
    "--planet-background": `var(--${finalType}-background)`,
    "--planet-border": `var(--${finalType}-border)`,
  } as CSSProperties;
}

/** Server-computed values (e.g. Triad) win over the client-side sum. */
export function calculateFinalValues(
  planet: Planet,
  modifiers: AttachmentModifiers,
  tile?: TilePlanet,
) {
  if (tile?.resources != null && tile?.influence != null) {
    return { finalResources: tile.resources, finalInfluence: tile.influence };
  }

  return {
    finalResources: planet.resources + modifiers.resources,
    finalInfluence: planet.influence + modifiers.influence,
  };
}

export function skipIconSourcesOf(techSpecialties: readonly string[]): string[] {
  return techSpecialties.flatMap((specialty) => {
    const src = TECH_SKIP_IMAGES[specialty.toLowerCase() as TechType];
    return src ? [src] : [];
  });
}

export function getPlanetIconSrc(
  planet: Planet,
  traits: PlanetTrait[],
): string | null {
  const isFaction =
    planet.planetType === "FACTION" || planet.planetTypes?.includes("FACTION");
  if (isFaction && planet.factionHomeworld) {
    return getFactionImage(planet.factionHomeworld) ?? null;
  }
  if (traits.length === 0) return null;
  return getPlanetTraitIconSrc(traits);
}

export function getPlanetIconAlt(traits: PlanetTrait[]): string {
  if (traits.length === 0) return "";
  return traits.length === 1 ? traits[0] : `traits:${traits.join("").toUpperCase()}`;
}

export function getPlanetIconStyle(
  src: string | null,
): CSSProperties | undefined {
  if (!src) return undefined;
  // A CSS image has no error event to fall back on, so it always takes the original file.
  return { "--planet-icon-image": `url("${tokenArtFallbackUrl(src) ?? src}")` } as CSSProperties;
}

/**
 * Resolves everything the planet views share. `tile` overrides the tile read
 * from the game context (map tooltips and setup screens render without one).
 */
export function buildPlanetCardModel(
  planetId: string,
  options: {
    tile?: TilePlanet;
    isExhausted?: boolean;
    /** Live values of a relic pseudo-planet (a real planet ignores them). */
    values?: PseudoPlanetValues;
    /** Record override (Codex DS catalog; omitted = official lookup). */
    planet?: Planet;
  } = {},
): PlanetCardModel | null {
  const pseudoData = buildPseudoPlanetData(planetId, options.values);
  const data = pseudoData ?? options.planet ?? getPlanetData(planetId);
  if (!data) return null;

  const isPseudoPlanet = pseudoData !== null;
  const influenceOnly =
    isPseudoPlanet && options.values !== undefined && options.values.resources === undefined;
  const tile = isPseudoPlanet ? undefined : options.tile;
  const attachments = tile?.attachments ?? [];
  const modifiers = getAttachmentModifiers(
    attachments,
    data.techSpecialties ?? [],
  );
  const traits = mergePlanetTraits(
    data.planetTypes || (data.planetType ? [data.planetType] : []),
    modifiers.planetTypes,
  );
  const { finalResources, finalInfluence } = calculateFinalValues(
    data,
    modifiers,
    tile,
  );
  const planetType = effectivePlanetType(data);
  const colorKey = planetCssType(isOceanicPlanet(planetId, data), traits);
  const techSpecialties = [
    ...(data.techSpecialties ?? []),
    ...modifiers.techSpecialties,
  ];
  const planetIconSrc = getPlanetIconSrc(data, traits);
  const legendaryAbilityName = data.legendaryAbilityName ?? undefined;
  const legendaryAbilityText = data.legendaryAbilityText ?? undefined;

  return {
    planetId,
    data,
    tile,
    name: data.name,
    shortName: data.shortName ?? data.name,
    controlledBy: tile?.controlledBy ?? null,
    isExhausted: options.isExhausted ?? tile?.exhausted ?? false,
    planetType,
    typeLabel: PLANET_TYPE_LABEL[planetType] ?? (planetType || "Planet"),
    colorKey,
    detailsColor: PLANET_TYPE_COLOR[planetType] ?? "none",
    cssVariables: getPlanetCssVariables(colorKey),
    traits,
    techSpecialties,
    skipIconSources: skipIconSourcesOf(techSpecialties),
    resources: finalResources,
    influence: finalInfluence,
    baseResources: data.resources,
    baseInfluence: data.influence,
    resourcesBonus: modifiers.resources,
    influenceBonus: modifiers.influence,
    attachments,
    modifiers,
    isLegendary: !!legendaryAbilityText || attachments.includes("nanoforge"),
    hasLegendaryAbility: !!(legendaryAbilityName && legendaryAbilityText),
    legendaryAbilityName,
    legendaryAbilityText,
    planetIconSrc,
    planetIconAlt: getPlanetIconAlt(traits),
    planetIconStyle: getPlanetIconStyle(planetIconSrc),
    isPseudoPlanet,
    influenceOnly,
  };
}

/** Same model, read through the live tile of the current game. */
export function usePlanetCardModel(
  planetId: string,
  options: {
    tile?: TilePlanet;
    isExhausted?: boolean;
    values?: PseudoPlanetValues;
    /** Record override (Codex DS catalog; omitted = official lookup). */
    planet?: Planet;
  } = {},
): PlanetCardModel | null {
  const tileFromGame = usePlanet(planetId);
  const tile = options.tile ?? tileFromGame;
  const { isExhausted, values, planet } = options;

  return useMemo(
    () => buildPlanetCardModel(planetId, { tile, isExhausted, values, planet }),
    [planetId, tile, isExhausted, values, planet],
  );
}
