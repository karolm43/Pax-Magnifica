import { act, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import { PAX_VERSION_LABEL } from "@/entities/data/officialSources";
import { MOTION_QUERY } from "@/shared/motion/motionPolicy";
import { PAX_ACTIVATE_MS, PAX_DEACTIVATE_MS, PaxDlcTile } from "./PaxDlcTile";

const tile = () => screen.getByRole("group", { name: `${PAX_VERSION_LABEL} expansion` });

function stubReducedMotion(reduced: boolean) {
  vi.stubGlobal("matchMedia", (query: string) => ({
    matches: reduced && query === MOTION_QUERY,
    media: query,
    addEventListener: () => {},
    removeEventListener: () => {},
  }));
}

afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

describe("PaxDlcTile", () => {
  it("shows the off state: name, subtitle, unchecked switch, no effect", () => {
    render(<PaxDlcTile enabled={false} />);
    expect(tile()).toHaveAttribute("data-state", "off");
    expect(tile()).not.toHaveAttribute("data-fx");
    expect(screen.getByText(PAX_VERSION_LABEL)).toBeVisible();
    expect(screen.getByText("Pact of Amended eXpansions")).toBeVisible();
    expect(screen.getByText("Off")).toBeVisible();
    expect(screen.getByRole("switch", { name: "PAX" })).not.toBeChecked();
  });

  it("shows the on state without playing the effect on first mount", () => {
    render(<PaxDlcTile enabled />);
    expect(tile()).toHaveAttribute("data-state", "on");
    expect(tile()).not.toHaveAttribute("data-fx");
    expect(screen.getByText("Enabled")).toBeVisible();
    expect(screen.getByRole("switch", { name: "PAX" })).toBeChecked();
  });

  it("plays the activation only on an off→on change and clears it after ~900 ms", () => {
    vi.useFakeTimers();
    const { rerender } = render(<PaxDlcTile enabled={false} />);
    rerender(<PaxDlcTile enabled />);
    expect(tile()).toHaveAttribute("data-fx", "activate");
    act(() => { vi.advanceTimersByTime(PAX_ACTIVATE_MS - 1); });
    expect(tile()).toHaveAttribute("data-fx", "activate");
    act(() => { vi.advanceTimersByTime(1); });
    expect(tile()).not.toHaveAttribute("data-fx");
    expect(tile()).toHaveAttribute("data-state", "on");
  });

  it("fades back quietly on on→off", () => {
    vi.useFakeTimers();
    const { rerender } = render(<PaxDlcTile enabled />);
    rerender(<PaxDlcTile enabled={false} />);
    expect(tile()).toHaveAttribute("data-fx", "deactivate");
    act(() => { vi.advanceTimersByTime(PAX_DEACTIVATE_MS); });
    expect(tile()).not.toHaveAttribute("data-fx");
  });

  it("changes state without any effect under reduced motion", () => {
    stubReducedMotion(true);
    const { rerender } = render(<PaxDlcTile enabled={false} />);
    rerender(<PaxDlcTile enabled />);
    expect(tile()).toHaveAttribute("data-state", "on");
    expect(tile()).not.toHaveAttribute("data-fx");
  });

  it("reports the switch and shows children only while on", async () => {
    vi.stubGlobal("PointerEvent", MouseEvent);
    const onChange = vi.fn();
    const { rerender } = render(
      <PaxDlcTile enabled={false} onChange={onChange}>
        <span>Shard copies</span>
      </PaxDlcTile>,
    );
    expect(screen.queryByText("Shard copies")).toBeNull();
    await userEvent.setup().click(screen.getByRole("switch", { name: "PAX" }));
    expect(onChange).toHaveBeenCalledWith(true);
    rerender(
      <PaxDlcTile enabled onChange={onChange}>
        <span>Shard copies</span>
      </PaxDlcTile>,
    );
    expect(screen.getByText("Shard copies")).toBeVisible();
  });

  it("compact strip keeps name, state and the PAX switch, with a kicker instead of the subtitle", () => {
    render(<PaxDlcTile enabled={false} compact description="Off by default." />);
    expect(tile()).toHaveAttribute("data-size", "compact");
    expect(screen.getByText(PAX_VERSION_LABEL)).toBeVisible();
    expect(screen.getByText("Off")).toBeVisible();
    expect(screen.getByText("Expansion")).toBeVisible();
    expect(screen.getByText("Off by default.")).toBeVisible();
    expect(screen.queryByText("Pact of Amended eXpansions")).toBeNull();
    expect(screen.getByRole("switch", { name: "PAX" })).not.toBeChecked();
  });

  it("is read-only for a guest", () => {
    render(<PaxDlcTile enabled disabled />);
    expect(screen.getByRole("switch", { name: "PAX" })).toHaveAttribute("aria-disabled", "true");
  });
});
