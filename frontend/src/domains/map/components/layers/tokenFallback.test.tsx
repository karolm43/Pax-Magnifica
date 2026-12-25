import { fireEvent, render } from "@testing-library/react";
import type { ReactElement } from "react";
import { describe, expect, it } from "vitest";
import type { Tile } from "@/entities/game/types";
import { PlanetGlyph, buildPlanetCardModel } from "@/shared/ui/PlanetCard";
import { PlanetTraitIcon } from "@/shared/ui/PlanetTraitIcon";
import { SignatureGlyph } from "@/shared/ui/SignatureMarks/SignatureMarks";
import { WormholePortalMark } from "./CreussFxMarks";
import { BreachMark, SeverMark } from "./CrimsonFxMarks";
import { VoidWingMark } from "./EmpyreanFxMarks";
import { PlanetTraitIconsLayer } from "./PlanetTraitIconsLayer";

const planet = { attachments: ["titanspn"], unitsByFaction: {}, tokens: [], techSpecialties: [] };
const tile = {
  position: "104",
  systemId: "66",
  unitsByFaction: {},
  planets: { hopesend: planet },
  properties: { x: 0, y: 0 },
} as unknown as Tile;
const blue = { faction: "sol", color: "blue" };
const model = buildPlanetCardModel("hopesend", { tile: tile.planets.hopesend })!;
const COMBO = "/static/planet_cards/pc_attribute_combo_CHI.png";
const COMMAND = "/static/command_token/command_blu.png";

/** Every place that draws a sharper copy without `TokenSprite`, with the original it falls back to. */
const PLACES: [string, ReactElement, string][] = [
  ["Edict", <svg><SignatureGlyph name="edict" rival={blue} /></svg>, COMMAND],
  ["Starlancer", <svg><SignatureGlyph name="starlancer" rival={blue} /></svg>, COMMAND],
  ["Recall", <svg><SignatureGlyph name="recall" owner={blue} /></svg>, COMMAND],
  ["Creuss wormhole", <svg><WormholePortalMark tile={tile} token="creussalpha" /></svg>, "/static/tokens/token_creussalpha.png"],
  ["breach", <svg><BreachMark tile={tile} stage="breachopen" active /></svg>, "/static/tokens/token_breachActive.png"],
  ["sever", <svg><SeverMark tile={tile} /></svg>, "/static/tokens/token_severed.png"],
  ["frontier under the wing", <svg><VoidWingMark tile={tile} index={0} explore={false} /></svg>, "/static/tokens/token_frontier.png"],
  ["traits lens", <PlanetTraitIconsLayer systemId="66" mapTile={tile} />, COMBO],
  ["trait icon", <PlanetTraitIcon traits={["cultural", "hazardous", "industrial"]} />, COMBO],
  ["planet glyph", <PlanetGlyph model={model} />, COMBO],
];

describe("a sharper copy that is missing on disk", () => {
  it.each(PLACES)("%s goes back to the original", (_, element, original) => {
    const { container } = render(element);
    const image = [...container.querySelectorAll("image, img")].find((node) => addressOf(node).includes("/tokens_hd/"))!;
    fireEvent.error(image);
    expect(addressOf(image)).toBe(original);
  });

  it("a planet card's CSS picture, which has no error event, always takes the original", () => {
    expect(model.planetIconSrc).toContain("/tokens_hd/");
    expect(model.planetIconStyle).toEqual({ "--planet-icon-image": `url("${COMBO}")` });
  });
});

function addressOf(node: Element): string {
  return node.getAttribute("href") ?? node.getAttribute("src") ?? "";
}
