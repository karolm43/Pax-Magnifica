import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { getPlanetData } from "@/entities/lookup/planets";
import { artStyle, getPlanetTileArt } from "@/entities/lookup/planetTileArt";
import { PlanetGlobe } from "./PlanetGlobe";

const artOf = (id: string) => getPlanetTileArt(getPlanetData(id)!)!;

describe("PlanetGlobe", () => {
  it("draws a round planet as a plain circle", () => {
    const art = artOf("arretze");
    render(<PlanetGlobe art={art} globeR={76} label="Arretze" />);
    const globe = screen.getByRole("img", { name: "Arretze" });
    expect(globe).toHaveStyle({ width: "152px", height: "152px" });
    expect(globe).not.toHaveAttribute("data-shaped");
    expect(globe.innerHTML).not.toContain("polygon");
    expect(globe.querySelector("img")).toHaveStyle(artStyle(art, 76) as Record<string, string>);
  });

  it("cuts the picture and its light of a rock along the same outline", () => {
    render(<PlanetGlobe art={artOf("lisisii")} globeR={76} label="Lisis II" />);
    const globe = screen.getByRole("img", { name: "Lisis II" });
    expect(globe).toHaveAttribute("data-shaped");
    const clips = [...globe.querySelectorAll<HTMLElement>("div")]
      .map((layer) => layer.style.clipPath)
      .filter(Boolean);
    expect(clips).toHaveLength(2);
    expect(clips[0]).toMatch(/^polygon\(/);
    expect(clips[1]).toBe(clips[0]);
    // The first point of the outline, x before y: (101.7, 37.7) on the tile.
    expect(clips[0]).toContain("polygon(33.3px 21.6px,");
  });

  it("falls back once to the original tile, then reports a missing picture to its owner", () => {
    const onError = vi.fn();
    const art = artOf("ragh");
    render(<PlanetGlobe art={art} globeR={76} label="Ragh" onError={onError} />);
    const img = screen.getByRole("img", { name: "Ragh" }).querySelector("img")!;
    fireEvent.error(img);
    expect(img).toHaveAttribute("src", "/static/tiles/11_LisisII.png");
    expect(onError).not.toHaveBeenCalled();
    fireEvent.error(img);
    expect(img).toHaveAttribute("src", "/static/tiles/11_LisisII.png");
    expect(onError).toHaveBeenCalledTimes(1);
  });
});
