import { act, fireEvent, render, renderHook, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { FactionInfo } from "@/api/useNewGame";
import { FactionLore, loadFactionAccent, useFactionAccent } from "./FactionBackdrop";

vi.mock("@/shared/motion/motionPolicy", () => ({
  prefersReducedMotion: () => false,
}));

const BENTOR_FACTION: FactionInfo = {
  id: "bentor",
  name: "Bentor Conglomerate",
  source: "ds",
  home_system: "d07",
  home_planets: ["benc", "hau"],
  starting_fleet: null,
  preferred_colours: [],
  starting_tech_options: [],
  starting_tech_amount: 0,
  starting_tech: [],
  abilities: [],
  faction_tech: [],
  leaders: ["bentoragent", "bentorcommander", "bentorhero"],
  units: [],
  promissory_notes: [],
  commodities: 2,
  complexity: "Low",
  breakthrough: null,
  starting_units: [],
};

describe("FactionLore — Bentor paywall blur & unlock", () => {
  beforeEach(() => {
    vi.useFakeTimers();
    if (typeof ResizeObserver === "undefined") {
      vi.stubGlobal(
        "ResizeObserver",
        class {
          observe() {}
          disconnect() {}
        },
      );
    }
  });

  afterEach(() => {
    vi.useRealTimers();
    vi.unstubAllGlobals();
  });

  it("blurs redacted Bentor paragraphs initially and reveals them when Unlock is clicked", () => {
    const { container } = render(<FactionLore faction={BENTOR_FACTION} />);

    expect(
      screen.getByText(/last free intelligence report-preview this galactic cycle/i),
    ).toBeInTheDocument();

    const lockedSpans = container.querySelectorAll('[data-redacted="true"]');
    expect(lockedSpans.length).toBeGreaterThanOrEqual(4);

    const unlockBtn = screen.getByRole("button", { name: "Unlock" });
    fireEvent.click(unlockBtn);

    expect(screen.getByRole("button", { name: "Authorizing…" })).toBeDisabled();

    act(() => {
      vi.advanceTimersByTime(800);
    });

    expect(container.querySelectorAll('[data-redacted="true"]').length).toBe(0);
    expect(container.querySelectorAll('[data-redacted="false"]').length).toBe(lockedSpans.length);
    expect(screen.getByText(/Subscriber clearance active/i)).toBeInTheDocument();

    const lockBtn = screen.getByRole("button", { name: "Lock preview" });
    fireEvent.click(lockBtn);
    expect(container.querySelectorAll('[data-redacted="true"]').length).toBe(lockedSpans.length);
  });
});

describe("useFactionAccent", () => {
  const DEFAULT = "hsl(33 96% 58%)";
  let online = true;
  let asked: string[] = [];

  beforeEach(() => {
    online = true;
    asked = [];
    vi.stubGlobal(
      "Image",
      class {
        onload?: () => void;
        onerror?: () => void;
        set src(url: string) {
          asked.push(url);
          queueMicrotask(() => (online ? this.onload?.() : this.onerror?.()));
        }
      },
    );
    // A pure blue icon.
    const context = {
      drawImage: () => {},
      getImageData: (_x: number, _y: number, w: number, h: number) => ({
        data: Uint8ClampedArray.from({ length: w * h * 4 }, (_, i) => (i % 4 >= 2 ? 255 : 0)),
      }),
    };
    vi.spyOn(HTMLCanvasElement.prototype, "getContext").mockReturnValue(context as never);
  });

  afterEach(() => {
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
  });

  it("starts with the default and takes the colour of the icon once it is loaded", async () => {
    const { result } = renderHook(() => useFactionAccent("test_blue"));
    expect(result.current).toBe(DEFAULT);
    await waitFor(() => expect(result.current).toBe("hsl(240 72% 58%)"));
  });

  it("asks once however many scenes want it at the same time", async () => {
    await Promise.all([loadFactionAccent("test_shared"), loadFactionAccent("test_shared")]);
    await loadFactionAccent("test_shared");
    expect(asked).toEqual(["/static/factions/test_shared.png"]);
  });

  it("forgets a failure: the next mount tries again", async () => {
    online = false;
    const first = renderHook(() => useFactionAccent("test_offline"));
    await act(async () => void (await loadFactionAccent("test_offline")));
    expect(first.result.current).toBe(DEFAULT);
    first.unmount();

    online = true;
    const { result } = renderHook(() => useFactionAccent("test_offline"));
    await waitFor(() => expect(result.current).toBe("hsl(240 72% 58%)"));
  });
});
