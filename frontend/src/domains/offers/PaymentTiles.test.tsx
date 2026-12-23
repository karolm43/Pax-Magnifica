import { fireEvent, render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import {
  PLANET_DRAG_TYPE,
  selectTopPayment,
  usePaymentBridgeStore,
} from "@/state/paymentBridge";
import { describeOption } from "./DecisionPickers";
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

  it("a planet sharing its id with a note/relic is drawn as the planet; the note itself is still described (T-0873)", () => {
    // Bare labels + ``meta.planet``, as ``PaymentPicker`` builds them: the id ``ragh`` is both
    // the planet and Ragh's Call, ``emelpar`` both the planet and the Scepter of Emelpar relic.
    const raghPlanet: PaymentPlanet = {
      id: "ragh",
      value: "ragh",
      label: "Ragh",
      meta: { planet: "ragh", value: 2, valueKind: "resources" },
    };
    const emelparPlanet: PaymentPlanet = {
      id: "emelpar",
      value: "emelpar",
      label: "Emelpar",
      meta: { planet: "emelpar", value: 2, valueKind: "influence" },
    };
    // The engine marks these options as planets, so no other component is described for them.
    expect(describeOption(raghPlanet)).toBeNull();
    expect(describeOption(emelparPlanet)).toBeNull();
    // An option that really is the note (no planet mark) is still described as that note.
    const described = describeOption({ id: "ragh", value: "ragh", label: "Ragh's Call" });
    expect(described?.ref).toEqual({ kind: "promissory", id: "ragh" });

    renderTiles({ planets: [raghPlanet, emelparPlanet] });
    // Planet tiles: name + value badge + unit, and no note/relic name, text or ⓘ button.
    expect(screen.getByText("Ragh")).toBeTruthy();
    expect(screen.getByText("Emelpar")).toBeTruthy();
    expect(screen.getByText("resources")).toBeTruthy();
    expect(screen.getByText("influence")).toBeTruthy();
    expect(screen.queryByText(/Ragh's Call/)).toBeNull();
    expect(screen.queryByText(/Scepter of Emelpar/)).toBeNull();
    expect(screen.queryByText(/ground forces from that planet/)).toBeNull();
    expect(screen.queryByRole("button", { name: /About/ })).toBeNull();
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
