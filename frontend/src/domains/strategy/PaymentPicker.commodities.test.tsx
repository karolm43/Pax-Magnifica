import { useState } from "react";
import { beforeAll, describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen } from "@testing-library/react";
import { activeInputs, buildActionCardParams, type ActionCardInput } from "@/api/useActionCard";
import { PaymentPicker, type Payment } from "./PromptParts";

// jsdom has no PointerEvent; the ds Switch (base-ui) dispatches one on click.
beforeAll(() => {
  window.PointerEvent ??= MouseEvent as unknown as typeof PointerEvent;
});

function Harness({ available, spy }: { available: number; spy: (next: Payment) => void }) {
  const [value, setValue] = useState<Payment>({ planets: [], tradeGoods: 0 });
  return (
      <PaymentPicker
        values={{}}
        tradeGoodsAvailable={1}
        commoditiesAvailable={available}
        value={value}
        unit="influence"
        target={3}
        onChange={(next) => {
          spy(next);
          setValue(next);
        }}
      />
  );
}

describe("PaymentPicker: commodities as trade goods (RULES.md 62.25)", () => {
  it("has no toggle when nothing can be lent", () => {
    render(<Harness available={0} spy={() => {}} />);
    expect(screen.queryByRole("button", { name: /Xander Alexin Victori III/ })).toBeNull();
  });

  it("is off by default; Auto counts commodities only after the opt-in; off clamps again", () => {
    const spy = vi.fn();
    render(<Harness available={2} spy={spy} />);
    const toggle = screen.getByRole("button", { name: /Xander Alexin Victori III/ });
    expect(toggle.getAttribute("aria-pressed")).toBe("false");
    fireEvent.click(screen.getByRole("button", { name: /auto/i }));
    expect(spy).toHaveBeenLastCalledWith({ planets: [], tradeGoods: 1 });
    fireEvent.click(toggle);
    fireEvent.click(screen.getByRole("button", { name: /auto/i }));
    expect(spy).toHaveBeenLastCalledWith({ planets: [], tradeGoods: 3, commodities: true });
    fireEvent.click(toggle);
    expect(spy).toHaveBeenLastCalledWith({ planets: [], tradeGoods: 1, commodities: false });
  });
});

describe("PaymentPicker: relic pseudo-planets (The Triad)", () => {
  it("labels a relic pseudo-planet by its card, never by the raw id", () => {
    function PseudoHarness() {
      const [value, setValue] = useState<Payment>({
        planets: ["relic:thetriad"],
        tradeGoods: 0,
      });
      return (
        <PaymentPicker
          values={{ "relic:thetriad": 5 }}
          tradeGoodsAvailable={0}
          value={value}
          unit="resources"
          onChange={setValue}
        />
      );
    }

    render(<PseudoHarness />);

    expect(screen.getByText(/The Triad/)).toBeTruthy();
    expect(screen.queryByText(/relic:thetriad/)).toBeNull();
  });
});

describe("decision forms: baseMax (the rule of offer_inputs._maximum)", () => {
  const inputs: ActionCardInput[] = [
    {
      key: "commodities_as_trade_goods", kind: "choice", label: "", hint: "", merge: false,
      optional: true,
      options: [
        { id: "a", label: "Do not use", value: "no" },
        { id: "b", label: "Use", value: "yes" },
      ],
    },
    { key: "trade_goods", kind: "number", label: "", hint: "", min: 0, max: 4, baseMax: 1 },
  ];
  const max = (values: Record<string, string>) =>
    (activeInputs(inputs, values)[1] as { max: number }).max;

  it("raises the limit only when the toggle is on", () => {
    expect([max({}), max({ commodities_as_trade_goods: "a" })]).toEqual([1, 1]);
    expect(max({ commodities_as_trade_goods: "b" })).toBe(4);
    expect(buildActionCardParams(inputs, { trade_goods: 3 }).ready).toBe(false);
    expect(
      buildActionCardParams(inputs, { commodities_as_trade_goods: "b", trade_goods: 3 }),
    ).toEqual({ params: { commodities_as_trade_goods: "yes", trade_goods: 3 }, ready: true });
  });
});
