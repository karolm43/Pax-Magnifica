/*
 * The Milty slice-settings window (R44.5d, T-0535): Milty defaults with tiers
 * on, the tiers switch saved as `useTiers: false`, reset/cancel semantics,
 * save returning the edited values, and an invalid range blocking the save.
 */
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

beforeEach(() => {
  vi.stubGlobal("PointerEvent", MouseEvent);
});

afterEach(() => {
  vi.unstubAllGlobals();
});
import { MILTY_DEFAULTS, SLICE_SETTINGS_DEFAULTS } from "./miltySettings";
import { SliceSettingsModal } from "./SliceSettingsModal";

function renderModal(onSave = vi.fn(), onClose = vi.fn()) {
  const utils = render(
    <SliceSettingsModal
      opened
      value={{ ...SLICE_SETTINGS_DEFAULTS }}
      sliceCount={7}
      maxSliceCount={11}
      onSave={onSave}
      onClose={onClose}
    />,
  );
  return { ...utils, onSave, onClose };
}

describe("SliceSettingsModal", () => {
  it("opens on the Milty defaults with tiers on", () => {
    renderModal();
    expect(screen.getByRole("switch", { name: "Use Milty tiers" })).toBeChecked();
    expect(screen.getByRole("spinbutton", { name: "Slice value minimum" })).toHaveValue(9);
    expect(screen.getByRole("spinbutton", { name: "Slice value maximum" })).toHaveValue(13);
    expect(screen.getByRole("spinbutton", { name: "Minimum optimal resources" })).toHaveValue(3);
    expect(screen.getByRole("spinbutton", { name: "Minimum optimal influence" })).toHaveValue(4);
    expect(screen.getByRole("spinbutton", { name: "Alpha wormholes at least" })).toHaveValue(2);
    expect(screen.getByRole("spinbutton", { name: "Legendary planets at least" })).toHaveValue(1);
    expect(screen.getByRole("spinbutton", { name: "Equidistant multiplier" })).toHaveValue(0.5);
    expect(screen.getByText(/The tile pool allows at most 11 slices/)).toBeTruthy();
  });

  it("saving with tiers off stores useTiers: false and explains the draw", async () => {
    const { onSave } = renderModal();
    const user = userEvent.setup();

    await user.click(screen.getByRole("switch", { name: "Use Milty tiers" }));
    expect(screen.getByText(/any three blue tiles and two red tiles/)).toBeTruthy();
    await user.click(screen.getByRole("button", { name: "Save" }));

    expect(onSave).toHaveBeenCalledTimes(1);
    expect(onSave.mock.calls[0][0]).toMatchObject({ useTiers: false });
  });

  it("save returns the edited values", async () => {
    const { onSave } = renderModal();
    const user = userEvent.setup();

    const min = screen.getByRole("spinbutton", { name: "Slice value minimum" });
    await user.clear(min);
    await user.type(min, "10");
    await user.click(screen.getByRole("button", { name: "Save" }));

    expect(onSave.mock.calls[0][0]).toMatchObject({ valueMin: 10, valueMax: 13 });
  });

  it("reset restores the Milty defaults in the draft; cancel discards them", async () => {
    const { onSave, onClose, rerender } = renderModal();
    const user = userEvent.setup();

    const min = screen.getByRole("spinbutton", { name: "Slice value minimum" });
    await user.clear(min);
    await user.type(min, "5");
    await user.click(screen.getByRole("button", { name: "Reset to Milty defaults" }));
    expect(screen.getByRole("spinbutton", { name: "Slice value minimum" })).toHaveValue(9);

    await user.click(screen.getByRole("button", { name: "Cancel" }));
    expect(onClose).toHaveBeenCalled();
    expect(onSave).not.toHaveBeenCalled();

    // Reopening starts again from the saved settings, not the discarded draft.
    rerender(
      <SliceSettingsModal
        opened={false}
        value={{ ...SLICE_SETTINGS_DEFAULTS }}
        sliceCount={7}
        maxSliceCount={11}
        onSave={onSave}
        onClose={onClose}
      />,
    );
    rerender(
      <SliceSettingsModal
        opened
        value={{ ...SLICE_SETTINGS_DEFAULTS }}
        sliceCount={7}
        maxSliceCount={11}
        onSave={onSave}
        onClose={onClose}
      />,
    );
    expect(screen.getByRole("spinbutton", { name: "Slice value minimum" })).toHaveValue(9);
  });

  it("an invalid value range blocks the save and shows the reason", async () => {
    const { onSave } = renderModal();
    const user = userEvent.setup();

    const min = screen.getByRole("spinbutton", { name: "Slice value minimum" });
    await user.clear(min);
    await user.type(min, "20");
    await user.click(screen.getByRole("button", { name: "Save" }));

    expect(onSave).not.toHaveBeenCalled();
    expect(screen.getByRole("alert")).toHaveTextContent(/must not exceed/);
    expect(screen.getByRole("dialog", { name: "Milty slice settings" })).toBeTruthy();
  });

  it("the worked example follows the current modifier values", async () => {
    renderModal();
    const user = userEvent.setup();

    expect(screen.getByText(/Example slice value:/)).toHaveTextContent(/Hope's End \(\+2\)/);
    expect(screen.getByText(/Example slice value:/)).toHaveTextContent(/Industrex \(\+2\)/);
    expect(screen.getByText(/Example slice value:/)).toHaveTextContent(/other legendary \(\+1\)/);
    const hopesEnd = screen.getByRole("spinbutton", { name: "Hope's End bonus" });
    await user.clear(hopesEnd);
    await user.type(hopesEnd, "4");
    expect(screen.getByText(/Example slice value:/)).toHaveTextContent(/Hope's End \(\+4\)/);
    const industrex = screen.getByRole("spinbutton", { name: "Industrex bonus" });
    await user.clear(industrex);
    await user.type(industrex, "5");
    expect(screen.getByText(/Example slice value:/)).toHaveTextContent(/Industrex \(\+5\)/);
    expect(MILTY_DEFAULTS.sliceSettings.hopesEndBonus).toBe(2);
  });
});
