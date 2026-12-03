import { describe, expect, it } from "vitest";
import { getPersonName, getTableName } from "./playerUtils";

const seat = { faction: "sol", displayName: "The Federation of Sol", userName: "p1" };

describe("player names", () => {
  it("uses the name typed in the lobby", () => {
    expect(getTableName({ ...seat, playerName: "Tester" })).toBe("Tester");
    expect(getPersonName({ ...seat, playerName: " Ann " })).toBe("Ann");
  });

  it.each(["p1", "Player p1", "player p12", "Player 3", "", "null", undefined])(
    "calls a seat named %j by its faction",
    (playerName) => {
      expect(getTableName({ ...seat, playerName })).toBe("The Federation of Sol");
      expect(getPersonName({ ...seat, playerName })).toBeNull();
    },
  );

  it("keeps names that only look like an id, and old saves without playerName", () => {
    expect(getTableName({ ...seat, playerName: "Player One" })).toBe("Player One");
    expect(getTableName({ ...seat, userName: "Bob" })).toBe("Bob");
    expect(getTableName({ faction: "sol", userName: "p1" })).toBe("sol");
  });
});
