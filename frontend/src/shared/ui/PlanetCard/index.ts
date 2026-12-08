import {
  PlanetAttachmentCorner,
  PlanetAttachmentList,
  PlanetAttachmentStrip,
  PlanetAttachments,
  PlanetCardCore as PlanetCardCoreComponent,
  PlanetGlyph,
  PlanetLegendary,
  PlanetSkips,
  PlanetStatus,
  PlanetValues,
} from "./PlanetCardCore";

export {
  PlanetAttachmentCorner,
  PlanetAttachmentList,
  PlanetAttachmentStrip,
  PlanetAttachments,
  PlanetGlyph,
  PlanetLegendary,
  PlanetSkips,
  PlanetStatus,
  PlanetValues,
  type PlanetValuesLayout,
} from "./PlanetCardCore";

export {
  buildPlanetCardModel,
  getPlanetCssVariables,
  isRelicPlanetId,
  isSpaceStation,
  relicPlanetId,
  relicPlanetName,
  usePlanetCardModel,
  type PlanetCardModel,
  type PseudoPlanetValues,
} from "./planetCardModel";

/**
 * One planet card core, shared by every screen that shows a planet.
 *
 * `PlanetCardCore` is the panel header (mark, name, values, owner/exhausted
 * state); its members are the pieces the rack card and the details sheet
 * compose in their own layouts.
 */
export const PlanetCardCore = Object.assign(PlanetCardCoreComponent, {
  Glyph: PlanetGlyph,
  Values: PlanetValues,
  Skips: PlanetSkips,
  Attachments: PlanetAttachments,
  AttachmentList: PlanetAttachmentList,
  AttachmentStrip: PlanetAttachmentStrip,
  AttachmentCorner: PlanetAttachmentCorner,
  Legendary: PlanetLegendary,
  Status: PlanetStatus,
});
