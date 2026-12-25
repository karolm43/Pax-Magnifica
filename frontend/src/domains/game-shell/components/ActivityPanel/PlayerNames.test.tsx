import { render } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import { PlayerNames } from "./PlayerNames";

vi.mock("@/state/useGameContext", () => ({
  useGameData: () => ({
    playerData: [
      { discordId: "p1", faction: "saar", color: "red", displayName: "The Clan of Saar" },
      { discordId: "p2", faction: "sol", color: "blue", displayName: "The Federation of Sol" },
      { discordId: "p3", faction: null, color: null, displayName: "is" },
    ],
  }),
}));

it("every player in a plain sentence is shown as in Activity, and the words stay the same (T-0909)", () => {
  const text = "Combat starts (The Clan of Saar against The Federation of Sol). The Clan of Saar is up.";
  const { container } = render(<PlayerNames text={text} />);
  expect(container).toHaveTextContent(text);
  expect([...container.querySelectorAll("b")].map((name) => name.textContent)).toEqual([
    "The Clan of Saar", "The Federation of Sol", "The Clan of Saar",
  ]);
});
