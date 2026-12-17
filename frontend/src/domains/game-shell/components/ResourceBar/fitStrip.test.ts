import { describe, expect, it } from "vitest";
import { STRIP_DROPS, fitStrip } from "./fitStrip";

/** A strip whose width follows what is hidden: 260 px of tokens and trade goods, 100 per extra. */
function strip() {
  const bar = document.createElement("div");
  Object.defineProperty(bar, "offsetWidth", {
    get: () => {
      const hidden = (bar.dataset.hide ?? "").split(" ").filter(Boolean);
      return 260 + 100 * (STRIP_DROPS.length - hidden.length);
    },
  });
  return bar;
}

describe("fitStrip", () => {
  it("shows everything when there is room", () => {
    const bar = strip();
    fitStrip(bar, 2000);
    expect(bar.dataset.hide).toBe("");
  });

  it("sheds only help and labels, never counters, even at minimum width", () => {
    const bar = strip();
    fitStrip(bar, 360);
    expect(bar.dataset.hide).toBe("help");
    fitStrip(bar, 260);
    expect(bar.dataset.hide).toBe("help labels");
  });

  it("gives everything back when the room returns", () => {
    const bar = strip();
    fitStrip(bar, 100);
    expect(bar.dataset.hide).toBe(STRIP_DROPS.join(" "));
    fitStrip(bar, 2000);
    expect(bar.dataset.hide).toBe("");
  });

  it("never lists the command pools or the trade goods", () => {
    expect(STRIP_DROPS).not.toContain("pools");
    expect(STRIP_DROPS.join()).not.toMatch(/cc|command|trade/);
  });
});
