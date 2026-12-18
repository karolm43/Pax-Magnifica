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
    expect(council).toContain(
      "--council-notice-top: calc(max(var(--map-viewport-top), var(--banner-slot-h, 0px)) + 8px)",
    );
    expect(council).toContain("top: var(--council-notice-top)");
    expect(council).not.toMatch(/top:\s*62px\s*;/);
    expect(css.match(/var\(--banner-slot-h/g)).toHaveLength(5);
  });

  it("limits invasion notices to the reserved centre track", () => {
    const invasion = /data-invasion-scene[\s\S]*?\.area\s*\{([^}]*)\}/.exec(css)?.[1] ?? "";
    expect(invasion).toContain("var(--ds-window-head) / 2");
    expect(invasion).toContain("width: min(calc(32vw / var(--ui-scale)), 460px)");
  });

  it("the Council column keeps its old bottom edge when the banner pushes it down", () => {
    const council = /data-council[\s\S]*?\.area\s*\{([^}]*)\}/.exec(css)?.[1] ?? "";
    expect(council).toContain(
      "max-height: calc(100vh / var(--ui-scale) - var(--council-notice-top) - 278px)",
    );
  });
});
