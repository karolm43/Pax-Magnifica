import {
  getUnitSpriteFrame,
  type SpriteFrame,
} from "@/entities/data/renderedSpriteDimensions";
import { sheetUrl } from "@/shared/assets/resolveAsset";

const COLORED_SPRITE_COLORS = new Set([
  "abr",
  "azr",
  "beg",
  "bld",
  "blk",
  "blt",
  "blu",
  "bwn",
  "cam",
  "chk",
  "cnb",
  "cpr",
  "cqr",
  "crm",
  "dw",
  "eme",
  "ero",
  "eth",
  "frs",
  "gcr",
  "gld",
  "grn",
  "gry",
  "hqn",
  "jad",
  "jpt",
  "lgy",
  "lme",
  "lvn",
  "mgm",
  "nea",
  "nm",
  "nvy",
  "orca",
  "org",
  "pch",
  "pld",
  "plm",
  "pnk",
  "ppl",
  "psn",
  "psy",
  "ptb",
  "ptr",
  "rbw",
  "rby",
  "red",
  "rse",
  "rst",
  "ryl",
  "sbt",
  "sns",
  "splitbld",
  "splitblu",
  "splitchk",
  "spliteme",
  "splitgld",
  "splitgrn",
  "splitlme",
  "splitnvy",
  "splitorg",
  "splitpnk",
  "splitppl",
  "splitptr",
  "splitrbw",
  "splitred",
  "splittan",
  "splittea",
  "splittqs",
  "splitylw",
  "spr",
  "tan",
  "tea",
  "tpl",
  "tqs",
  "vdg",
  "vpw",
  "wsp",
  "wtm",
  "ylw",
]);

const COLORED_SPRITE_UNITS = new Set([
  "fs",
  "dn",
  "cv",
  "ca",
  "ws",
  "monument",
  "dd",
  "dd_eyes",
  "mf",
  "gf",
  "sd",
  "pd",
  "tkn_ff",
  "tkn_gf",
  "tkn_inf",
  "ff",
]);

export const SPECIAL_UNIT_SPRITES = {
  lady: {
    sprite: "fs",
    label: "LADY",
  },
  lord: {
    sprite: "fs",
    label: "LORD",
  },
  celagrom: {
    sprite: "fs",
    label: "CELAGROM",
  },
} as const;

export const SPECIAL_FACTION_SPRITES = {
  ghemina: [
    {
      sprite: "fs",
      label: "LORD",
    },
  ],
} as const;

/**
 * PAX relic units (T-0177): one shared, faction-neutral sprite for every owner (`plenaryorbital`,
 * `tyrantslament` in `entities/data/renderedSpriteDimensions.ts` `shared`). It is the ONE list of
 * them: the battle window, the map look and the dev previews read it instead of repeating ids.
 * The sprite stays neutral, but the unit belongs to a player - its owner's `colorAlias` is kept.
 */
export const RELIC_UNITS: ReadonlySet<string> = new Set(["plenaryorbital", "tyrantslament"]);

export function isRelicUnit(unitType: string): boolean {
  return RELIC_UNITS.has(unitType);
}

export type UnitSprite = SpriteFrame & {
  color: string;
  unit: string;
  /** Sheet image URL; absent when no sheet exists for the colour. */
  image?: string;
};

export function getUnitSprite(
  colorAlias: string,
  unitType: string,
): UnitSprite | undefined {
  if (isRelicUnit(unitType)) {
    const sprite = createUnitSprite("shared", unitType);
    // The hull is shared (no owner in the art), but the alias is the owner's colour: the map and
    // the battle window read it for the owner ring and the side tint (T-0177).
    return sprite && { ...sprite, color: colorAlias };
  }

  const special =
    SPECIAL_UNIT_SPRITES[unitType as keyof typeof SPECIAL_UNIT_SPRITES];

  if (special) {
    return createUnitSprite(colorAlias, special.sprite);
  }

  if (
    COLORED_SPRITE_COLORS.has(colorAlias) &&
    COLORED_SPRITE_UNITS.has(unitType)
  ) {
    return createUnitSprite(colorAlias, unitType);
  }

  return undefined;
}

function createUnitSprite(color: string, unit: string): UnitSprite | undefined {
  const frame = getUnitSpriteFrame(unit);
  if (!frame) return undefined;

  const hasSheet = color === "shared" || COLORED_SPRITE_COLORS.has(color);
  // Sprite sheet jednostek z LOKALNEGO backendu (`/static/units/sheets/...`),
  // bez CDN AsyncTI4 (R2.1). Rozszerzenie `.webp` rozstrzyga `sheetUrl`.
  const image = hasSheet ? sheetUrl("units", color) : undefined;
  return { color, unit, image, ...frame };
}
