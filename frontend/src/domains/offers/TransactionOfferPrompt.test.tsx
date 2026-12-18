import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { GameState } from "@/entities/data/types";
import { TransactionOfferPrompt, tradingTableRows } from "./TransactionOfferPrompt";

/*
 * T-0719 (T-0574 O7): an open trading table is on screen for BOTH parties. The partner sees the
 * invite; the opener sees their own table waiting. The sweep found the table in state and no
 * trading table on screen because the save's seat was the opener and the prompt only admitted the
 * partner (or a prefilled opener); in host test mode (seatless network host, `handOwners` empty)
 * it rendered nothing at all.
 */

type Table = {
  opener: string;
  partner: string;
  ready: string[];
  prefilled: boolean;
  stamp: number;
};

type Me = {
  network: boolean;
  host?: boolean;
  player_id?: string | null;
  authenticated?: boolean;
  spectator?: boolean;
};

const tableRef: { current: Table[] } = { current: [] };
const meRef: { current: Me | undefined } = {
  current: { network: true, host: false, player_id: "p1", authenticated: true, spectator: false },
};

const emptySide = () => ({
  tradeGoods: 0,
  commodities: 0,
  promissoryNote: null,
  relicFragments: [],
  actionCards: [],
  relics: [],
  secretObjectives: [],
  planets: [],
  capturedUnits: [],
  debtTokens: 0,
  tradeSecondary: false,
  wash: null,
  dealTerms: [],
});

const players = [
  { discordId: "p1", faction: "sol", color: "red" },
  { discordId: "p2", faction: "letnev", color: "grn" },
];

function nameOf(id: string): string {
  if (id === "p1") return "The Federation of Sol";
  if (id === "p2") return "The Barony of Letnev";
  return id;
}

vi.mock("@/api/useBoardEditor", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/api/useBoardEditor")>()),
  useBoardEditor: () => ({ closeTable: vi.fn().mockResolvedValue(undefined) }),
  useTransactionState: (_stamp: string, player: string | null) => {
    const table = tableRef.current[0];
    if (!table || !player) return { data: undefined };
    const other = player === table.opener ? table.partner : table.opener;
    return {
      data: {
        tables: [
          {
            partner: other,
            partnerColor: other === "p1" ? "red" : "grn",
            mine: emptySide(),
            theirs: emptySide(),
            myReady: false,
            theirReady: false,
            components: true,
            actionCards: true,
            extras: true,
            tradeHolder: false,
            tradePartner: false,
            dealComponents: true,
            prefilled: table.prefilled,
          },
        ],
        partners: [],
        myPlanets: [],
        dealPlayers: [],
      },
    };
  },
}));
vi.mock("@/api/usePlayerData", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/api/usePlayerData")>()),
  usePlayerData: () => ({ data: { playerData: players } }),
}));
vi.mock("@/domains/network/useNetworkMe", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/domains/network/useNetworkMe")>()),
  useNetworkMe: () => ({ data: meRef.current }),
}));

function setSave({ prefilled = false }: { prefilled?: boolean } = {}) {
  tableRef.current = [{ opener: "p1", partner: "p2", ready: [], prefilled, stamp: 1 }];
}

function renderPrompt(handOwners: string[]) {
  return render(
    <MemoryRouter>
      <TransactionOfferPrompt
        gameState={{ transactionTables: tableRef.current } as unknown as GameState}
        handOwners={handOwners}
        nameOf={nameOf}
      />
    </MemoryRouter>,
  );
}

beforeEach(() => {
  setSave();
  meRef.current = {
    network: true,
    host: false,
    player_id: "p1",
    authenticated: true,
    spectator: false,
  };
});

afterEach(() => {
  tableRef.current = [];
});

describe("TransactionOfferPrompt (T-0719)", () => {
  it("the opener sees their own open table waiting for the partner", () => {
    renderPrompt(["p1"]);
    const card = screen.getByRole("group", {
      name: "Trading table with The Barony of Letnev",
    });
    expect(card).toHaveAttribute("data-decision-zone", "");
    expect(card).toHaveTextContent("Waiting for");
    expect(card).toHaveTextContent("to join your trading table");
    expect(screen.getByRole("button", { name: /Leave/ })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Open the table/ })).toBeInTheDocument();
  });

  it("the partner sees the invite from the opener", () => {
    meRef.current = {
      network: true,
      host: false,
      player_id: "p2",
      authenticated: true,
      spectator: false,
    };
    renderPrompt(["p2"]);
    const card = screen.getByRole("group", {
      name: "Trading table with The Federation of Sol",
    });
    expect(card).toHaveTextContent("sat down to trade with you");
    expect(card).not.toHaveTextContent("Waiting for");
    expect(screen.getByRole("button", { name: /Leave/ })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Open the table/ })).toBeInTheDocument();
  });

  it("host test mode (seatless network host, no hand owners) still shows the open table", () => {
    meRef.current = {
      network: true,
      host: true,
      player_id: null,
      authenticated: true,
      spectator: false,
    };
    renderPrompt([]);
    const card = screen.getByRole("group", {
      name: "Trading table with The Barony of Letnev",
    });
    expect(card).toHaveAttribute("data-decision-zone", "");
    expect(card).toHaveTextContent("Waiting for");
  });

  it("a prefilled Trade deal asks the opener to confirm too", () => {
    setSave({ prefilled: true });
    renderPrompt(["p1"]);
    const card = screen.getByRole("group", {
      name: "Trading table with The Barony of Letnev",
    });
    expect(card).toHaveTextContent("Confirm your Trade deal with");
    expect(card).toHaveTextContent("Trade deal · wash");
  });

  it("shows nothing for a table the viewer has no seat at", () => {
    meRef.current = {
      network: true,
      host: false,
      player_id: "p3",
      authenticated: true,
      spectator: false,
    };
    renderPrompt(["p3"]);
    expect(screen.queryByRole("group", { name: /Trading table/ })).toBeNull();
  });

  it("shows no row for a spectator, even if hand owners are reported", () => {
    meRef.current = {
      network: true,
      host: false,
      player_id: null,
      authenticated: true,
      spectator: true,
    };
    renderPrompt(["p1"]);
    expect(screen.queryByRole("group", { name: /Trading table/ })).toBeNull();
  });

  it("shows no row while /network/me is still loading (me undefined)", () => {
    meRef.current = undefined;
    renderPrompt(["p1"]);
    expect(screen.queryByRole("group", { name: /Trading table/ })).toBeNull();
  });
});

describe("tradingTableRows (shared row logic, T-0719 attempt 2)", () => {
  const tables = [{ opener: "p1", partner: "p2" }];

  it("counts the opener's table once for a seated opener and once for a seated partner", () => {
    const openerMe = { network: true, host: false, player_id: "p1" };
    const partnerMe = { network: true, host: false, player_id: "p2" };
    expect(tradingTableRows(tables, ["p1"], openerMe)).toEqual([
      { owner: "p1", partner: "p2", role: "own" },
    ]);
    expect(tradingTableRows(tables, ["p2"], partnerMe)).toEqual([
      { owner: "p2", partner: "p1", role: "invite" },
    ]);
  });

  it("local play with both human seats yields two rows for one table", () => {
    const rows = tradingTableRows(tables, ["p1", "p2"], { network: false });
    expect(rows).toEqual([
      { owner: "p2", partner: "p1", role: "invite" },
      { owner: "p1", partner: "p2", role: "own" },
    ]);
  });

  it("host test mode (everySeat) yields one row per table, from the opener's side", () => {
    const rows = tradingTableRows(
      [...tables, { opener: "p3", partner: "p4" }],
      [],
      { network: true, host: true, player_id: null },
    );
    expect(rows).toEqual([
      { owner: "p1", partner: "p2", role: "own" },
      { owner: "p3", partner: "p4", role: "own" },
    ]);
  });

  it("returns no rows while loading or for a spectator", () => {
    expect(tradingTableRows(tables, ["p1"], undefined)).toEqual([]);
    expect(tradingTableRows(tables, ["p1"], { network: true, spectator: true })).toEqual([]);
  });
});
