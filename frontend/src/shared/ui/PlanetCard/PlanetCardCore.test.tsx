import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import {
  PlanetAttachmentStrip,
  PlanetCardCore,
  buildPlanetCardModel,
} from ".";

describe("PlanetAttachmentStrip", () => {
  it("pokazuje żeton attachmentu z nazwą i skipem w opisie", () => {
    render(<PlanetAttachmentStrip attachments={["biotic"]} />);
    const strip = screen.getByRole("img", {
      name: /Attachments: Biotic Research Facility/,
    });
    expect(strip.getAttribute("title")).toContain("biotic skip");
    expect(strip.querySelectorAll("img")).toHaveLength(1);
  });

  it("bez attachmentów nic nie renderuje", () => {
    const { container } = render(<PlanetAttachmentStrip attachments={[]} />);
    expect(container.firstChild).toBeNull();
  });
});

describe("PlanetCardCore", () => {
  it("nagłówek panelu pokazuje nazwę, wartości i stan planety", () => {
    const model = buildPlanetCardModel("faunus", { isExhausted: true });
    if (!model) throw new Error("missing planet fixture");

    render(<PlanetCardCore model={model} aside={<span>Shield</span>} />);

    expect(screen.getByText("Faunus")).toBeTruthy();
    expect(screen.getByText(/1 res · 3 inf/)).toBeTruthy();
    expect(screen.getByText("Uncontrolled")).toBeTruthy();
    expect(screen.getByText("Exhausted")).toBeTruthy();
    expect(screen.getByText("Shield")).toBeTruthy();
  });

  it("planeta z legendarną zdolnością dostaje znacznik Legendary", () => {
    const model = buildPlanetCardModel("ako40m");
    if (!model) throw new Error("missing planet fixture");

    render(<PlanetCardCore model={model} />);

    expect(screen.getByText("Legendary")).toBeTruthy();
  });
});
