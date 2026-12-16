import { fireEvent, render } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import {
  PLANET_DRAG_TYPE,
  selectTopPayment,
  usePaymentBridgeStore,
} from "@/state/paymentBridge";
import { PaymentTiles, type PaymentPlanet } from "./PaymentTiles";

const planet = (id: string, label: string, value: number, exhausted = false): PaymentPlanet => ({
  id,
  value: id,
  label: `${label} (${value})`,
  meta: { planet: id, value, valueKind: "resources", ...(exhausted ? { exhausted: true } : {}) },
});

const PLANETS: PaymentPlanet[] = [planet("jord", "Jord", 4), planet("darien", "Darien", 2)];

function renderTiles(over: Partial<Parameters<typeof PaymentTiles>[0]> = {}) {
  const onTogglePlanet = vi.fn();
  const utils = render(
    <PaymentTiles
      unit="resources"
      planets={PLANETS}
      picked={[]}
      onTogglePlanet={onTogglePlanet}
      tradeGoods={0}
      tradeGoodsMax={0}
      onTradeGoods={() => {}}
      {...over}
    />,
  );
  return { ...utils, onTogglePlanet };
}

function dropPlanet(target: Element, transferType: string, id: string) {
  const dataTransfer = {
    getData: (type: string) => (type === transferType ? id : ""),
    dropEffect: "",
    effectAllowed: "",
  };
  fireEvent.dragOver(target, { dataTransfer });
  fireEvent.drop(target, { dataTransfer });
}

beforeEach(() => {
  usePaymentBridgeStore.setState({ stack: [] });
});

describe("PaymentTiles: paying from the hand dock (T-0589)", () => {
  it("registers its ready planets, picks and toggle with the payment bridge", () => {
    const { onTogglePlanet, unmount } = renderTiles({
      planets: [...PLANETS, planet("tnek", "Tnek", 1, true)],
      picked: ["jord"],
    });

    const top = selectTopPayment(usePaymentBridgeStore.getState());
    expect(top?.pickable).toEqual(["jord", "darien"]);
    expect(top?.picked).toEqual(["jord"]);
    top?.toggle("darien");
    expect(onTogglePlanet).toHaveBeenCalledWith("darien");

    unmount();
    expect(selectTopPayment(usePaymentBridgeStore.getState())).toBeNull();
  });

  it("registers nothing while disabled or when there are no ready planets, and keeps an underlying payment on top", () => {
    const disabled = renderTiles({ disabled: true });
    expect(selectTopPayment(usePaymentBridgeStore.getState())).toBeNull();
    disabled.unmount();

    const empty = renderTiles({ planets: [] });
    expect(selectTopPayment(usePaymentBridgeStore.getState())).toBeNull();
    empty.unmount();

    const exhaustedOnly = renderTiles({ planets: [planet("tnek", "Tnek", 1, true)] });
    expect(selectTopPayment(usePaymentBridgeStore.getState())).toBeNull();
    exhaustedOnly.unmount();

    const underlying = renderTiles();
    const busyOverlay = renderTiles({
      disabled: true,
      planets: [planet("darien", "Darien", 2)],
    });
    expect(selectTopPayment(usePaymentBridgeStore.getState())?.pickable).toEqual([
      "jord",
      "darien",
    ]);
    busyOverlay.unmount();
    underlying.unmount();
    expect(selectTopPayment(usePaymentBridgeStore.getState())).toBeNull();
  });

  it("toggles the planet when a text/x-planet card is dropped on the tiles container", () => {
    const { container, onTogglePlanet } = renderTiles();
    const target = container.querySelector("[data-planet-drop]")!;
    expect(target).not.toBeNull();

    dropPlanet(target, PLANET_DRAG_TYPE, "jord");
    expect(onTogglePlanet).toHaveBeenCalledTimes(1);
    expect(onTogglePlanet).toHaveBeenCalledWith("jord");

    // Unknown ids, other drag types and disabled payments are ignored.
    dropPlanet(target, PLANET_DRAG_TYPE, "unknown");
    dropPlanet(target, "text/x-actioncard", "darien");
    expect(onTogglePlanet).toHaveBeenCalledTimes(1);
  });

  it("ignores drops while disabled or of a planet marked exhausted", () => {
    const disabled = renderTiles({ disabled: true });
    const disabledTarget = disabled.container.querySelector("[data-planet-drop]")!;
    dropPlanet(disabledTarget, PLANET_DRAG_TYPE, "jord");
    expect(disabled.onTogglePlanet).not.toHaveBeenCalled();
    disabled.unmount();

    const withExhausted = renderTiles({
      planets: [planet("jord", "Jord", 4), planet("tnek", "Tnek", 1, true)],
    });
    dropPlanet(
      withExhausted.container.querySelector("[data-planet-drop]")!,
      PLANET_DRAG_TYPE,
      "tnek",
    );
    expect(withExhausted.onTogglePlanet).not.toHaveBeenCalled();
  });
});
