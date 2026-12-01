import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";
import { OFFICIAL_SOURCES } from "./officialSources";

/**
 * The frontend keeps its own copy of the official source list (it filters generated card data
 * before any backend call). The backend's `assets/enabled_sources.json` is the source of truth,
 * so a change there must fail here instead of silently duplicating or hiding cards.
 */
describe("officialSources contract", () => {
  it("matches assets/enabled_sources.json exactly", () => {
    const path = resolve(__dirname, "../../../../assets/enabled_sources.json");
    const backend = JSON.parse(readFileSync(path, "utf-8")) as string[];
    expect([...OFFICIAL_SOURCES].sort()).toEqual([...backend].sort());
  });
});
