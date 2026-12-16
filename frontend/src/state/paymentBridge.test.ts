import { renderHook } from "@testing-library/react";
import { StrictMode } from "react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import {
  selectTopPayment,
  selectTopPickable,
  selectTopPicked,
  usePaymentBridge,
  usePaymentBridgeStore,
  type PaymentBridgeInput,
} from "./paymentBridge";

const entry = (over: Partial<PaymentBridgeInput> = {}): PaymentBridgeInput => ({
  pickable: ["jord"],
  picked: [],
  toggle: vi.fn(),
  ...over,
});

beforeEach(() => {
  usePaymentBridgeStore.setState({ stack: [] });
});

describe("paymentBridge (T-0589)", () => {
  it("registers on mount, updates the same entry, calls the latest toggle and unregisters on unmount", () => {
    const firstToggle = vi.fn();
    const { rerender, unmount } = renderHook(
      ({ bridge }: { bridge: PaymentBridgeInput | null }) => usePaymentBridge(bridge),
      { initialProps: { bridge: entry({ toggle: firstToggle }) } },
    );

    expect(usePaymentBridgeStore.getState().stack).toHaveLength(1);
    const id = usePaymentBridgeStore.getState().stack[0].id;
    expect(selectTopPickable(usePaymentBridgeStore.getState())).toEqual(["jord"]);
    expect(selectTopPicked(usePaymentBridgeStore.getState())).toEqual([]);
    selectTopPayment(usePaymentBridgeStore.getState())?.toggle("jord");
    expect(firstToggle).toHaveBeenCalledWith("jord");

    rerender({
      bridge: entry({ pickable: ["jord", "darien"], picked: ["jord"], toggle: firstToggle }),
    });
    expect(usePaymentBridgeStore.getState().stack).toHaveLength(1);
    expect(usePaymentBridgeStore.getState().stack[0].id).toBe(id);
    expect(selectTopPickable(usePaymentBridgeStore.getState())).toEqual(["jord", "darien"]);
    expect(selectTopPicked(usePaymentBridgeStore.getState())).toEqual(["jord"]);

    const secondToggle = vi.fn();
    rerender({
      bridge: entry({ pickable: ["jord", "darien"], picked: ["jord", "darien"], toggle: secondToggle }),
    });
    selectTopPayment(usePaymentBridgeStore.getState())?.toggle("darien");
    expect(firstToggle).not.toHaveBeenCalledWith("darien");
    expect(secondToggle).toHaveBeenCalledWith("darien");

    unmount();
    expect(usePaymentBridgeStore.getState().stack).toHaveLength(0);
    expect(selectTopPayment(usePaymentBridgeStore.getState())).toBeNull();
  });

  it("keeps a stack: the last mounted window owns the hand and the previous one returns on unmount", () => {
    const first = renderHook(() =>
      usePaymentBridge(entry({ pickable: ["jord"], picked: [] })),
    );
    const second = renderHook(() =>
      usePaymentBridge(entry({ pickable: ["darien"], picked: ["darien"] })),
    );

    expect(usePaymentBridgeStore.getState().stack).toHaveLength(2);
    expect(selectTopPickable(usePaymentBridgeStore.getState())).toEqual(["darien"]);
    expect(selectTopPicked(usePaymentBridgeStore.getState())).toEqual(["darien"]);

    // Updating the lower entry keeps it below the most recently mounted window.
    first.rerender();
    expect(selectTopPickable(usePaymentBridgeStore.getState())).toEqual(["darien"]);

    second.unmount();
    expect(selectTopPickable(usePaymentBridgeStore.getState())).toEqual(["jord"]);
    expect(selectTopPicked(usePaymentBridgeStore.getState())).toEqual([]);

    first.unmount();
    expect(usePaymentBridgeStore.getState().stack).toHaveLength(0);
  });

  it("registers when a payment opens after mount and unregisters when it closes", () => {
    const { rerender } = renderHook(
      ({ bridge }: { bridge: PaymentBridgeInput | null }) => usePaymentBridge(bridge),
      { initialProps: { bridge: null as PaymentBridgeInput | null } },
    );
    expect(usePaymentBridgeStore.getState().stack).toHaveLength(0);

    rerender({ bridge: entry() });
    expect(selectTopPickable(usePaymentBridgeStore.getState())).toEqual(["jord"]);

    rerender({ bridge: null });
    expect(usePaymentBridgeStore.getState().stack).toHaveLength(0);
    expect(selectTopPayment(usePaymentBridgeStore.getState())).toBeNull();
  });

  it("leaves one stack entry after a StrictMode double mount and clears it on unmount", () => {
    const toggle = vi.fn();
    const { unmount } = renderHook(() => usePaymentBridge(entry({ toggle })), {
      wrapper: StrictMode,
    });
    expect(usePaymentBridgeStore.getState().stack).toHaveLength(1);
    selectTopPayment(usePaymentBridgeStore.getState())?.toggle("jord");
    expect(toggle).toHaveBeenCalledWith("jord");

    unmount();
    expect(usePaymentBridgeStore.getState().stack).toHaveLength(0);
  });
});
