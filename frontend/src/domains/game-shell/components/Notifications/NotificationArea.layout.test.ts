import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";

const read = (name: string) => readFileSync(fileURLToPath(new URL(name, import.meta.url)), "utf8");

describe("the notification column clears the reaction banner slot (T-0520)", () => {
  const css = read("./NotificationArea.module.css");

  it("every placement starts below --banner-slot-h, including the Council column", () => {
    // The plain, full-screen and reaction-over-full-screen rules already did; the Council rule
    // was the one fixed `top: 62px` left, so a floating banner covered the messages there.
    const council = /data-council[\s\S]*?\.area\s*\{([^}]*)\}/.exec(css)?.[1] ?? "";
    expect(council).toMatch(/top:\s*max\(62px,\s*calc\(var\(--banner-slot-h, 0px\) \+ 8px\)\)/);
    expect(council).not.toMatch(/top:\s*62px\s*;/);
    expect(css.match(/var\(--banner-slot-h/g)).toHaveLength(6);
  });

  it("limits invasion notices to the reserved centre track", () => {
    const invasion = /data-invasion-scene[\s\S]*?\.area\s*\{([^}]*)\}/.exec(css)?.[1] ?? "";
    expect(invasion).toContain("var(--ds-window-head) / 2");
    expect(invasion).toContain("width: min(calc(32vw / var(--ui-scale)), 460px)");
  });

  it("the Council column keeps its old bottom edge when the banner pushes it down", () => {
    const council = /data-council[\s\S]*?\.area\s*\{([^}]*)\}/.exec(css)?.[1] ?? "";
    // top62 + max-height(100vh-340) put the bottom at 100vh-278; with the banner slot the
    // max-height shrinks by the same amount, so the bottom edge does not creep down the seats.
    // (100vh is divided by --ui-scale since T-0703, so it is the layout viewport height.)
    expect(council).toMatch(
      /max-height:\s*min\(calc\(calc\(100vh \/ var\(--ui-scale\)\) - 340px\),\s*calc\(calc\(100vh \/ var\(--ui-scale\)\) - 286px - var\(--banner-slot-h, 0px\)\)\)/,
    );
  });
});
