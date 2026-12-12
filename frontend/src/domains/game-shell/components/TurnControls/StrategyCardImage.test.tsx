import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { StrategyCardImage } from "./TurnControls";

/*
 * The slot card opens its Primary/Secondary details on hover and the Play
 * overlay is pressed in the same gesture. The details used to mount their
 * popover wrapper on the first open, which remounted the card between the press
 * and the release: the click never fired and Play needed a second press.
 */
const card = {
  initiative: 1,
  id: "",
  name: "Leadership",
  primary_texts: [] as string[],
  secondary_texts: [] as string[],
  colour_hex_code: null,
  trade_goods: 0,
  picked_by: null,
  exhausted: false,
};

function renderCard() {
  const onPlay = vi.fn();
  render(
    <StrategyCardImage
      card={card}
      index={0}
      canPlay
      busy={false}
      onPlay={onPlay}
    />,
  );
  return onPlay;
}

describe("StrategyCardImage — hover details keep the first press", () => {
  it("plays with one press while the hover details open", async () => {
    const user = userEvent.setup();
    const onPlay = renderCard();

    await user.click(screen.getByRole("button", { name: /Play/ }));

    expect(onPlay).toHaveBeenCalledTimes(1);
    // The same press brought the details up.
    expect(screen.getByText("Primary")).toBeInTheDocument();
  });

  it("plays with one press when the details are already open", async () => {
    const user = userEvent.setup();
    const onPlay = renderCard();

    await user.hover(screen.getByTitle("Leadership"));
    expect(await screen.findByText("Primary")).toBeInTheDocument();

    // Re-query: the press goes to the card that is on screen.
    await user.click(screen.getByRole("button", { name: /Play/ }));

    expect(onPlay).toHaveBeenCalledTimes(1);
  });

  it("shows a Played badge instead of Play on an exhausted card", () => {
    const onPlay = vi.fn();
    render(
      <StrategyCardImage
        card={{ ...card, exhausted: true }}
        index={0}
        canPlay={false}
        busy={false}
        onPlay={onPlay}
      />,
    );

    expect(screen.getByText("Played")).toBeInTheDocument();
    expect(screen.getByRole("img", { name: "Already used this round" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /Play/ })).toBeNull();
  });
});
