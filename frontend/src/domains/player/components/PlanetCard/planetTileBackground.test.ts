import { describe, expect, it } from "vitest";
import { getPlanetData } from "@/entities/lookup/planets";
import { getPlanetTileBackground } from "./planetTileBackground";

describe("getPlanetTileBackground", () => {
  it("sizes Creuss tile art from its 416x386 spiral image, not the 345x299 hex", () => {
    const planet = getPlanetData("creuss");
    expect(planet).toBeDefined();
    const background = getPlanetTileBackground(planet!);
    expect(background).not.toBeNull();
    expect(background!.imageStyle).toMatchObject({
      width: 416,
      height: 386,
      left: "calc(50% - 206px)",
      top: "calc(26% - 161px)",
    });
  });

  it("keeps the default 345x299 size for a regular hex tile", () => {
    const planet = getPlanetData("arretze");
    expect(planet).toBeDefined();
    const background = getPlanetTileBackground(planet!);
    expect(background).not.toBeNull();
    expect(background!.imageStyle).toMatchObject({
      width: 345,
      height: 299,
      left: "calc(50% - 209px)",
      top: "calc(26% - 80px)",
    });
  });
});
