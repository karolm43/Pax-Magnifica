import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";
import { render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { DevIndexPage } from "./DevIndexPage";
import { UNIT_VIEWS, type UnitView } from "./DevUnitHardwarePage";
import { SCENE_VIEWS, type SceneView } from "./DevSceneFxPage";

const read = (name: string) => readFileSync(fileURLToPath(new URL(name, import.meta.url)), "utf8");

/** Every `param === "id"` comparison of one page: the branches a menu entry must exist for. */
function branches(source: string, param: string): string[] {
  const pattern = new RegExp(`\\b${param} === "([^"]+)"`, "g");
  return [...source.matchAll(pattern)].map((match) => match[1]);
}

function renderPage() {
  return render(
    <MemoryRouter initialEntries={["/dev"]}>
      <DevIndexPage />
    </MemoryRouter>,
  );
}

/** The card of one preview, found by the id its page branches on. */
function card(selector: string): HTMLElement {
  const element = document.querySelector(selector);
  if (!(element instanceof HTMLElement)) throw new Error(`no card for ${selector}`);
  return element;
}

/** One chip of a view, addressed by its accessible name: `<label>, <suffix>`. */
const unitChip = (view: UnitView, suffix: string) =>
  within(card(`[data-view="${view.id}"]`)).getByRole("link", { name: `${view.label}, ${suffix}` });

/** One chip of a scene, addressed by its accessible name: `<label>, <suffix>`. */
const sceneChip = (scene: SceneView, suffix: string) =>
  within(card(`[data-show="${scene.id}"]`)).getByRole("link", { name: `${scene.label}, ${suffix}` });

const view = (id: string) => UNIT_VIEWS.find((v) => v.id === id) as UnitView;
const scene = (id: string) => SCENE_VIEWS.find((s) => s.id === id) as SceneView;

describe("/dev index", () => {
  it("links every unit view to its own preview", () => {
    renderPage();
    for (const item of UNIT_VIEWS) {
      const article = card(`[data-view="${item.id}"]`);
      expect(within(article).getAllByRole("link")[0]).toHaveAttribute(
        "href",
        `/dev/units?view=${item.id}`,
      );
    }
  });

  it("offers a version and an entrance chip only where the view reads them", () => {
    renderPage();
    for (const item of UNIT_VIEWS) {
      const article = card(`[data-view="${item.id}"]`);
      expect(within(article).queryAllByRole("link", { name: /, version I$/ })).toHaveLength(
        item.version ? 1 : 0,
      );
      expect(within(article).queryAllByRole("link", { name: /, entrance/ })).toHaveLength(
        item.entry ? (item.version ? 2 : 1) : 0,
      );
    }
    // One card opened by the browser: I / II and the arrival of each.
    const battle = view("battle");
    expect(unitChip(battle, "version I")).toHaveAttribute("href", "/dev/units?view=battle&version=1");
    expect(unitChip(battle, "version II")).toHaveAttribute(
      "href",
      "/dev/units?view=battle&version=2",
    );
    expect(unitChip(battle, "entrance I")).toHaveAttribute(
      "href",
      "/dev/units?view=battle&version=1&entry=1",
    );
    expect(unitChip(battle, "entrance II")).toHaveAttribute(
      "href",
      "/dev/units?view=battle&version=2&entry=1",
    );
    // The dock has versions but no arrival.
    expect(unitChip(view("dock"), "version II")).toBeInTheDocument();
    expect(
      within(card('[data-view="dock"]')).queryAllByRole("link", { name: /entrance/ }),
    ).toEqual([]);
  });

  it("offers every unit look with its own address", () => {
    renderPage();
    for (const item of UNIT_VIEWS.filter((v) => v.units)) {
      for (const unit of item.units ?? []) {
        expect(unitChip(item, unit.label)).toHaveAttribute(
          "href",
          `/dev/units?view=${item.id}&unit=${unit.id}`,
        );
      }
    }
    // The look names come from the tables the views already render, not from a second list.
    expect(unitChip(view("ground"), "Letani Warrior")).toHaveAttribute(
      "href",
      "/dev/units?view=ground&unit=letani",
    );
    expect(unitChip(view("destroyer"), "with Anti-Fighter Barrage")).toHaveAttribute(
      "href",
      "/dev/units?view=destroyer&afb=1",
    );
  });

  it("links every scene, with own and opponent rolls where they apply", () => {
    renderPage();
    for (const item of SCENE_VIEWS) {
      const article = card(`[data-show="${item.id}"]`);
      expect(within(article).getAllByRole("link")[0]).toHaveAttribute(
        "href",
        `/dev/scene-fx?show=${item.id}`,
      );
    }
    const proxima = scene("proxima");
    expect(sceneChip(proxima, "own forces")).toHaveAttribute(
      "href",
      "/dev/scene-fx?show=proxima&roll=own",
    );
    expect(sceneChip(proxima, "opponent roll")).toHaveAttribute(
      "href",
      "/dev/scene-fx?show=proxima",
    );
    // Only Proxima reads `?roll=`.
    for (const item of SCENE_VIEWS.filter((s) => !s.roll)) {
      expect(within(card(`[data-show="${item.id}"]`)).getAllByRole("link")).toHaveLength(1);
    }
  });

  it("links the two catalogues and the UI gallery", () => {
    renderPage();
    expect(screen.getByRole("link", { name: /Every faction animation/ })).toHaveAttribute(
      "href",
      "/dev/fx",
    );
    expect(screen.getByRole("link", { name: /Component gallery/ })).toHaveAttribute(
      "href",
      "/dev/ui",
    );
    expect(screen.getByRole("link", { name: /Window slots board/ })).toHaveAttribute(
      "href",
      "/dev/slots",
    );
    expect(screen.getByRole("link", { name: /^Sounds/ })).toHaveAttribute("href", "/dev/sounds");
  });

  it("links the wall of every unit preview (T-0171)", () => {
    renderPage();
    expect(screen.getByRole("link", { name: /Every unit preview on one page/ })).toHaveAttribute(
      "href",
      "/dev/units/wall",
    );
  });
});

describe("guard: a new preview cannot be forgotten", () => {
  it("has one entry per id", () => {
    expect(new Set(UNIT_VIEWS.map((v) => v.id)).size).toBe(UNIT_VIEWS.length);
    expect(new Set(SCENE_VIEWS.map((s) => s.id)).size).toBe(SCENE_VIEWS.length);
  });

  it("lists every `view ===` branch of /dev/units", () => {
    const found = [...new Set(branches(read("DevUnitHardwarePage.tsx"), "view"))];
    expect(found.length).toBeGreaterThan(10);
    const listed = new Set(UNIT_VIEWS.map((v) => v.id));
    expect(found.filter((id) => !listed.has(id))).toEqual([]);
  });

  it("lists every `show ===` branch of /dev/scene-fx", () => {
    const found = [...new Set(branches(read("DevSceneFxPage.tsx"), "show"))];
    expect(found.length).toBeGreaterThan(1);
    const listed = new Set(SCENE_VIEWS.map((s) => s.id));
    expect(found.filter((id) => !listed.has(id))).toEqual([]);
    // `galvanize` is the page default and has no branch of its own.
    expect(listed.has("galvanize")).toBe(true);
  });
});
