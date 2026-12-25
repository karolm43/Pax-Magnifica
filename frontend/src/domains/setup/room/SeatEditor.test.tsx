/*
 * The seat editor after an awaited seat swap (T-0924): the name kept a moment ago is
 * written to the target seat only while that seat still belongs to the same player,
 * and Escape pressed inside a native select closes the list without leaving the editor.
 */
import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { useLobbyRole } from "@/domains/network/setupSync";
import { RANDOM_FACTION, useSetupStore, type SetupSlot } from "../useSetupStore";
import type { LobbySeat, UseLobbyRoomResult } from "./useLobbyRoom";
import { SeatEditor } from "./SeatEditor";

const swap = vi.hoisted(() => ({
  impl: vi.fn<(a: number, b: number) => Promise<void>>(),
}));

vi.mock("@/domains/network/setupSync", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/domains/network/setupSync")>();
  return {
    ...actual,
    swapPlayers: (a: number, b: number): Promise<void> => swap.impl(a, b),
  };
});
vi.mock("@/domains/network/useLobby", () => ({
  useLobbyActions: () => ({ kick: vi.fn() }),
}));

const COLORS = ["red", "grn", "blu"];

function slot(index: number, patch: Partial<SetupSlot> = {}): SetupSlot {
  return {
    name: "",
    color: COLORS[index],
    seat: index,
    factionId: RANDOM_FACTION,
    controlType: "HUMAN",
    difficulty: null,
    personality: null,
    ...patch,
  };
}

function seatOf(index: number, owner: string, name: string): LobbySeat {
  return {
    index,
    slot: useSetupStore.getState().slots[index],
    displayName: name,
    owner,
    ownerName: "Ania",
    isMine: owner === "m1",
    canEdit: owner === "m1",
    controlType: "HUMAN",
    isBot: false,
    factionId: RANDOM_FACTION,
    color: COLORS[index],
    position: index,
    offer: null,
  };
}

function fakeRoom(): UseLobbyRoomResult {
  return {
    isGuest: false,
    updateSeat: vi.fn(() => true),
    setSeatControl: vi.fn(() => true),
    seats: [],
  } as unknown as UseLobbyRoomResult;
}

beforeEach(() => {
  swap.impl.mockReset();
  useSetupStore.getState().reset();
  useLobbyRole.setState({
    active: true,
    isGuest: false,
    mySlot: 1,
    owners: ["host", "m1", "m2"],
    ownerNames: ["Olek", "Ania", "Cid"],
  });
});

describe("SeatEditor", () => {
  it.each([
    {
      name: "the swap lands on the same player's seat",
      owners: ["m1", "host", "m2"],
      failure: null,
      expectWrite: true,
    },
    {
      name: "the target seat now belongs to someone else",
      owners: ["m2", "host", "m1"],
      failure: null,
      expectWrite: false,
    },
    {
      name: "the swap fails",
      owners: null,
      failure: "Swap refused.",
      expectWrite: false,
    },
  ])(
    "writes the name after a swap only for the same owner ($name)",
    async ({ owners, failure, expectWrite }) => {
      useSetupStore.setState({
        slots: [slot(0, { name: "Olek" }), slot(1, { name: "Ola" }), slot(2, { name: "Cid" })],
        playerCount: 3,
      });
      const room = fakeRoom();
      swap.impl.mockImplementation(() => {
        if (failure !== null) return Promise.reject(new Error(failure));
        // The server's answer lacks the freshly typed name.
        const seats = useSetupStore.getState().slots;
        useSetupStore.setState({ slots: [{ ...seats[1], name: "" }, seats[0], seats[2]] });
        useLobbyRole.setState({ owners: owners ?? [] });
        return Promise.resolve();
      });
      render(
        <SeatEditor
          seat={seatOf(1, "m1", "Ola")}
          room={room}
          bot={{ difficulties: [], personalities: [] }}
          canReorder
          controlsLocked={false}
          canRemove={false}
          onLeave={() => undefined}
        />,
      );

      fireEvent.click(screen.getByRole("button", { name: "Make seat 2 seat 1" }));
      await act(() => Promise.resolve());
      if (expectWrite) {
        await waitFor(() =>
          expect(room.updateSeat).toHaveBeenCalledWith(0, { name: "Ola" }),
        );
        expect(room.updateSeat).toHaveBeenCalledTimes(1);
      } else {
        expect(room.updateSeat).not.toHaveBeenCalled();
      }
    },
  );

  it("Escape inside a bot select stays in the editor; elsewhere it leaves", () => {
    useSetupStore.setState({
      slots: [slot(0), slot(1, { controlType: "BOT" })],
      playerCount: 2,
    });
    useLobbyRole.setState({ owners: ["host", null], ownerNames: ["Olek", null] });
    const onLeave = vi.fn();
    render(
      <SeatEditor
        seat={{
          ...seatOf(1, "host", "Bot"),
          slot: useSetupStore.getState().slots[1],
          isBot: true,
          controlType: "BOT",
          canEdit: true,
        }}
        room={fakeRoom()}
        bot={{ difficulties: ["hard"], personalities: ["warmonger"] }}
        canReorder={false}
        controlsLocked={false}
        canRemove={false}
        onLeave={onLeave}
      />,
    );

    const select = screen.getByRole("combobox", { name: "Seat 2 bot difficulty level" });
    fireEvent.keyDown(select, { key: "Escape" });
    expect(onLeave).not.toHaveBeenCalled();
    fireEvent.keyDown(screen.getByRole("button", { name: "Make seat 2 human" }), {
      key: "Escape",
    });
    expect(onLeave).toHaveBeenCalledTimes(1);
  });
});
