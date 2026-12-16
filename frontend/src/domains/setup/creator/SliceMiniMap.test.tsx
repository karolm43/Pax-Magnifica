import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, it } from "vitest";
import { SliceMiniMap } from "./SliceMiniMap";

function renderMap() {
  render(
    <QueryClientProvider client={new QueryClient()}>
      <SliceMiniMap tiles={["19", "20", "21", "22", "26"]} />
    </QueryClientProvider>,
  );
}

it("places the R44 slots from home toward Mecatol with the equidistant system on the left", () => {
  renderMap();
  const centre = (element: HTMLElement) => [
    Math.round(parseFloat(element.style.left)),
    Math.round(parseFloat(element.style.top)),
  ];
  expect(centre(screen.getByRole("img", { name: "Home" }))).toEqual([50, 83]);
  expect(screen.getAllByRole("button").map(centre)).toEqual([
    [50, 50], [50, 17], [20, 67], [80, 67], [20, 33],
  ]);
});

it("exposes planet values, traits, tech and wormholes and opens the shared details by keyboard", async () => {
  const user = userEvent.setup();
  renderMap();
  const wellon = screen.getByRole("button", { name: /Wellon/ });
  expect(wellon).toHaveAccessibleDescription(/Wellon 1\/2.*Industrial.*Cybernetic/);
  expect(screen.getByRole("button", { name: /Lodor/ })).toHaveAccessibleDescription(/wormhole/i);
  wellon.focus();
  await user.keyboard("{Enter}");
  const dialog = await screen.findByRole("dialog", { name: /Wellon/ });
  expect(within(dialog).getByText("Planets")).toBeVisible();
  await user.keyboard("{Escape}");
  expect(screen.queryByRole("dialog")).toBeNull();
});
