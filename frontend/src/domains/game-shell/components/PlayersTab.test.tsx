import { render, screen } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import type { PlayerData } from "@/entities/data/types";
import PlayersTab from "./PlayersTab";

vi.mock("@/domains/player/components/composition/PlayerCard", () => ({
  default: ({ playerData }: { playerData: PlayerData }) => <article>{playerData.faction}</article>,
}));

it("shows the players by initiative, those without a strategy card last (T-0880)", () => {
  const seat = (faction: string, scs: number[]) => ({ faction, color: faction, scs }) as unknown as PlayerData;
  render(<PlayersTab playerData={[seat("sol", []), seat("hacan", [6, 3]), seat("yin", [1]), seat("saar", [4])]} />);
  expect(screen.getAllByRole("article").map((el) => el.textContent)).toEqual(["yin", "hacan", "saar", "sol"]);
});
