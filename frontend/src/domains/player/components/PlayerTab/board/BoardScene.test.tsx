import { render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { loadPortrait } from "@/domains/setup/FactionBackdrop";
import { BoardScene } from "./BoardScene";

/** Pictures that "exist"; everything else answers with an error. */
let files: string[] = [];
let asked: string[] = [];

beforeEach(() => {
  files = [];
  asked = [];
  vi.stubGlobal(
    "Image",
    class {
      naturalWidth = 600;
      naturalHeight = 800;
      onload?: () => void;
      onerror?: () => void;
      set src(url: string) {
        asked.push(url);
        queueMicrotask(() => (files.includes(url) ? this.onload?.() : this.onerror?.()));
      }
    },
  );
  vi.spyOn(HTMLCanvasElement.prototype, "getContext").mockReturnValue(null);
});

afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

/** Every picture is made of these pixels: `opaque(x, y)` in fractions of the picture. */
function pixels(opaque: (x: number, y: number) => boolean) {
  const context = {
    drawImage: () => {},
    getImageData: (_x: number, _y: number, w: number, h: number) => {
      const data = new Uint8ClampedArray(w * h * 4);
      for (let y = 0; y < h; y++)
        for (let x = 0; x < w; x++) if (opaque(x / w, y / h)) data[(y * w + x) * 4 + 3] = 255;
      return { data };
    },
  };
  vi.spyOn(HTMLCanvasElement.prototype, "getContext").mockReturnValue(context as never);
}

const portrait = () =>
  screen.getAllByRole("presentation", { hidden: true }).find((img) => img.hasAttribute("data-kind"));

const pictures = () =>
  screen.queryAllByRole("presentation", { hidden: true }).map((img) => img.getAttribute("src") ?? "");
const tiles = () =>
  pictures().filter((src) => src.includes("/tiles_hd/planet/"));

describe("BoardScene", () => {
  it("shows every home planet of the faction, and none for a faction without a home", () => {
    const { rerender } = render(<BoardScene faction="hacan" />);
    expect(tiles()).toHaveLength(3);
    rerender(<BoardScene faction="nomad" />);
    expect(tiles()).toHaveLength(1);
    rerender(<BoardScene faction="nobody" />);
    expect(tiles()).toHaveLength(0);
  });

  it("cuts rocks and stations along their own outline, round planets as a circle", () => {
    const outlines = () =>
      screen
        .getAllByRole("presentation", { hidden: true })
        .filter((img) => img.getAttribute("src")?.includes("/tiles_hd/planet/"))
        .map((img) => Boolean(img.parentElement?.style.clipPath));
    const { rerender } = render(<BoardScene faction="saar" />);
    expect(outlines()).toEqual([true, true]);
    rerender(<BoardScene faction="hacan" />);
    expect(outlines()).toEqual([false, false, false]);
    // Ordinian is round, Revelation is a station.
    rerender(<BoardScene faction="bastion" />);
    expect(outlines().sort()).toEqual([false, true]);
  });

  it("is decoration: nothing of it reaches the accessibility tree", () => {
    render(<BoardScene faction="hacan" />);
    expect(screen.queryAllByRole("presentation")).toHaveLength(0);
  });

  it("draws only a portrait that exists", async () => {
    files = ["/leaders/letnevhero.webp"];
    render(<BoardScene faction="test_hero_only" leaders={["letnevagent", "letnevhero"]} />);
    await vi.waitFor(() => expect(pictures()).toEqual(["/leaders/letnevhero.webp"]));
  });

  it("tells a cut-out figure from a picture with its own background", async () => {
    files = ["/faction_portraits/test_cutout.png", "/faction_portraits/test_square.png"];
    // A figure in the middle that reaches the lower edge.
    pixels((x, y) => x > 0.3 && x < 0.7 && y > 0.1);
    const figure = await loadPortrait({ id: "test_cutout", leaders: [] });
    expect(figure?.left).toBeCloseTo(0.3, 1);
    expect(figure?.top).toBeCloseTo(0.1, 1);
    pixels(() => true);
    const picture = await loadPortrait({ id: "test_square", leaders: [] });
    expect(picture?.rim).toBe(1);

    const { rerender } = render(<BoardScene faction="test_cutout" />);
    expect(portrait()).toHaveAttribute("data-kind", "figure");
    expect(portrait()).not.toHaveAttribute("data-free");
    rerender(<BoardScene faction="test_square" />);
    expect(portrait()).toHaveAttribute("data-kind", "picture");
  });

  it("places a figure by its width: clear of the unit boxes on its left, and no further right than 79% (T-0925)", async () => {
    files = ["/faction_portraits/test_wide.png"];
    // 600 x 800, opaque over the whole width from a tenth of the height down: 90 / 0.9 * 0.75 / 2 = 37.5.
    pixels((_x, y) => y > 0.1);
    await loadPortrait({ id: "test_wide", leaders: [] });
    render(<BoardScene faction="test_wide" />);
    // jsdom keeps the sizes of `clamp(...)` and loses their order, so only the sizes are compared.
    const { left } = portrait()!.style;
    expect(left.match(/[\d.]+cqw/g)!.sort()).toEqual(["37cqw", "51cqw", "75.5cqw", "79cqw"]);
    expect(parseFloat(/[\d.]+cqh/.exec(left)![0])).toBeCloseTo(37.5, 0);
  });

  it("finds the hero's picture also when the faction was first asked for without leaders", async () => {
    files = ["/leaders/solhero.webp", "/static/factions/test_late.png"];
    await loadPortrait({ id: "test_late", leaders: [] });
    render(<BoardScene faction="test_late" leaders={["solhero"]} />);
    await vi.waitFor(() => expect(pictures()).toEqual(["/leaders/solhero.webp"]));
  });

  it("asks again after a failure on the next mount, and not on fresh game data", async () => {
    const { rerender, unmount } = render(<BoardScene faction="test_retry" leaders={["solagent"]} />);
    await vi.waitFor(() => expect(asked).toContain("/static/factions/test_retry.png"));
    const once = asked.length;
    rerender(<BoardScene faction="test_retry" leaders={["solagent"]} />);
    await Promise.resolve();
    expect(asked).toHaveLength(once);
    unmount();

    files = ["/faction_portraits/test_retry.png"];
    render(<BoardScene faction="test_retry" leaders={["solagent"]} />);
    await vi.waitFor(() => expect(pictures()).toEqual(["/faction_portraits/test_retry.png"]));
  });

  it("stands with the emblem alone when there is no portrait, and empty when there is nothing", async () => {
    files = ["/static/factions/test_emblem.png"];
    const { rerender } = render(<BoardScene faction="test_emblem" />);
    await vi.waitFor(() => expect(pictures()).toEqual(["/static/factions/test_emblem.png"]));
    rerender(<BoardScene faction="test_nothing" />);
    await vi.waitFor(() => expect(asked).toContain("/static/factions/test_nothing.png"));
    expect(pictures()).toEqual([]);
  });

  it("has a portrait loaded ahead on the first frame and never asks for it twice", async () => {
    files = ["/faction_portraits/test_ready.png"];
    await loadPortrait({ id: "test_ready", leaders: [] });
    render(<BoardScene faction="test_ready" />);
    expect(pictures()).toEqual(["/faction_portraits/test_ready.png"]);
    expect(asked).toEqual(["/faction_portraits/test_ready.png"]);
  });
});
