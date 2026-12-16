import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { PAX_VERSION_LABEL } from "@/entities/data/officialSources";
import { PaxIcon } from "./PaxIcon";

describe("PaxIcon", () => {
  it("is decorative without a title and drawn in currentColor", () => {
    const { container } = render(<PaxIcon />);
    const svg = container.querySelector("svg")!;
    expect(svg).toHaveAttribute("aria-hidden", "true");
    expect(svg).toHaveAttribute("width", "16");
    expect(svg.querySelector("[data-part='hex']")).toHaveAttribute("fill", "currentColor");
    expect(svg.querySelectorAll("[data-part='stem']")).toHaveLength(2);
    for (const stem of svg.querySelectorAll("[data-part='stem']")) {
      expect(stem).toHaveAttribute("stroke", "currentColor");
      expect(stem).toHaveAttribute("pathLength", "1");
    }
  });

  it("ships the star-crowned take by default (user pick)", () => {
    const { container } = render(<PaxIcon />);
    const svg = container.querySelector("svg")!;
    expect(svg).toHaveAttribute("data-variant", "star");
    expect(svg.querySelector("[data-part='star']")).toHaveAttribute("fill", "currentColor");
  });

  it("is an image with a name when titled", () => {
    render(<PaxIcon title={PAX_VERSION_LABEL} size={24} />);
    expect(screen.getByRole("img", { name: PAX_VERSION_LABEL })).toHaveAttribute("width", "24");
  });

  it.each(["wreath", "open", "star"] as const)("draws the %s take", (variant) => {
    const { container } = render(<PaxIcon variant={variant} />);
    const svg = container.querySelector("svg")!;
    expect(svg).toHaveAttribute("data-variant", variant);
    expect(svg.querySelectorAll("[data-part='leaf']").length).toBeGreaterThan(4);
    expect(svg.querySelector("[data-part='star']") !== null).toBe(variant === "star");
  });
});
