import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import type { Described } from "./describeActivity";
import { ActivityLine } from "./ActivityLine";

const view: Described = {
  tone: "var(--gd-blue)",
  headline: (
    <>
      <b>Ala</b> moved
    </>
  ),
  facts: [
    { key: "dest", type: "moved", tone: "info", text: "to Quann" },
    { key: "vp", type: "vp", tone: "good", text: "+1 victory point" },
  ],
  named: [],
  short: [],
};

describe("ActivityLine — the shared entry line (T-0517)", () => {
  it("renders the headline and every fact chip with its tone", () => {
    render(<ActivityLine view={view} />);
    expect(screen.getByText(/moved/)).toBeTruthy();
    const dest = screen.getByText("to Quann");
    expect(dest).toHaveAttribute("data-tone", "info");
    const vp = screen.getByText("+1 victory point");
    expect(vp).toHaveAttribute("data-tone", "good");
  });

  it("an entry without facts renders the headline only (no chip row)", () => {
    const bare: Described = { ...view, facts: [] };
    render(<ActivityLine view={bare} />);
    expect(screen.getByText(/moved/)).toBeTruthy();
    expect(screen.queryByText("to Quann")).toBeNull();
  });
});
