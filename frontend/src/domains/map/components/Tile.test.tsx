import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { Tile } from "./Tile";

describe("Tile", () => {
  it("draws a hex tile from the HD map file at 345x299", () => {
    render(<Tile systemId="01" alt="Jord" />);
    const img = screen.getByRole("img", { name: "Jord" });
    expect(img).toHaveAttribute("src", "/static/tiles_hd/map/01_Jord.webp");
    expect(img).toHaveAttribute("width", "345");
    expect(img).toHaveAttribute("height", "299");
  });

  it("draws a spiral tile from the HD map file at 416x386", () => {
    render(<Tile systemId="51" alt="Creuss" />);
    const img = screen.getByRole("img", { name: "Creuss" });
    expect(img).toHaveAttribute("src", "/static/tiles_hd/map/51_Creuss.webp");
    expect(img).toHaveAttribute("width", "416");
    expect(img).toHaveAttribute("height", "386");
  });

  it("falls back once to the original map file on error, without looping", () => {
    const onError = vi.fn();
    render(<Tile systemId="01" alt="Jord" onError={onError} />);
    const img = screen.getByRole("img", { name: "Jord" });
    fireEvent.error(img);
    expect(img).toHaveAttribute("src", "/static/tiles/01_Jord.png");
    expect(onError).not.toHaveBeenCalled();
    fireEvent.error(img);
    expect(img).toHaveAttribute("src", "/static/tiles/01_Jord.png");
    expect(onError).toHaveBeenCalledTimes(1);
  });
});
