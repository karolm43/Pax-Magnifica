import { renderHook } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, describe, expect, it } from "vitest";
import { setCurrentTableId } from "@/api/actorIdentity";
import { useReturnTarget } from "./useReturnTarget";

const targetAt = (url: string) =>
  renderHook(() => useReturnTarget(), {
    wrapper: ({ children }) => <MemoryRouter initialEntries={[url]}>{children}</MemoryRouter>,
  }).result.current;

describe("useReturnTarget", () => {
  afterEach(() => setCurrentTableId(null));

  it("Back to game keeps the current table in the address", () => {
    setCurrentTableId("t1");
    expect(targetAt("/rules?from=game")).toEqual({ path: "/game?table=t1", label: "Back to game" });
  });

  it("without a table it is the plain game route; without a game, the menu", () => {
    expect(targetAt("/rules?from=game").path).toBe("/game");
    expect(targetAt("/rules")).toEqual({ path: "/", label: "Main menu" });
  });
});
