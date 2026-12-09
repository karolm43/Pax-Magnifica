/**
 * Hero shots 21-24 of the trailer (`docs/trailer/SCENARIUSZ.md` v2), each on the full presentation
 * table (`table.ts`) and played through `/faction-component/play` - the same route the hero's
 * flow test uses (`tests/factions/test_flows_<faction>.py`):
 *
 * - 21 Mahact, Airo Shir Aur - Benediction: `{source, destination}` (test_flows_mahact.py);
 * - 22 Creuss, Riftwalker Meian - Singularity Reactor: `{first, second}` (test_flows_ghost.py);
 * - 23 Letnev, Darktalon Treilla - no parameters (test_flows_letnev.py);
 * - 24 L1Z1X, The Helmsman - Dark Space Navigation: `{moves}` (test_flows_l1z1x.py).
 *
 * `boardMs` is the hero's board effect length (`HERO_BOARD_FX[hero].ms`).
 */
import type { Api } from "../live/api";
import { MECATOL, prepareTable, type Board, type Table, type TrailerFaction } from "./table";

export type HeroShot = {
  number: number;
  slug: string;
  faction: TrailerFaction;
  hero: string;
  boardMs: number;
  /** Builds the table; returns the seat, the use parameters and the system the camera pushes to. */
  prepare(api: Api): Promise<PreparedHero>;
};

export type PreparedHero = {
  table: Table;
  seat: string;
  params: Record<string, unknown>;
  /** System to push in on during the board effect; `null` keeps the whole galaxy in frame. */
  focus: string | null;
};

/** Non-home systems next to Mecatol Rex with planets, most planets first (stable on a seeded map). */
function ringNextToMecatol(board: Board): string[] {
  return board
    .neighbours(MECATOL)
    .filter((position) => !board.homes.has(position) && !board.taken.has(position))
    .sort((a, b) => board.planets(b).length - board.planets(a).length || a.localeCompare(b));
}

function freeNeighbour(board: Board, of: string): string {
  const found = board
    .neighbours(of)
    .filter((position) => position !== MECATOL && !board.homes.has(position) && !board.taken.has(position))[0];
  if (!found) throw new Error(`no free system next to ${of}`);
  return found;
}

async function prepare(
  api: Api,
  faction: TrailerFaction,
  hero: string,
  place: (board: Board, seat: string) => { params: Record<string, unknown>; focus: string | null },
): Promise<PreparedHero> {
  let params: Record<string, unknown> = {};
  let focus: string | null = null;
  let seat = "";
  const table = await prepareTable(api, faction, (board) => {
    seat = board.table.seat[faction];
    board.unlockHero(seat, hero);
    board.extras.delete(seat);
    ({ params, focus } = place(board, seat));
  });
  return { table, seat, params, focus };
}

export const HERO_SHOTS: HeroShot[] = [
  {
    number: 21,
    slug: "benediction",
    faction: "The Mahact Gene-Sorcerers",
    hero: "mahacthero",
    boardMs: 7200,
    prepare: (api) =>
      prepare(api, "The Mahact Gene-Sorcerers", "mahacthero", (board, seat) => {
        const enemy = board.table.seat["The Barony of Letnev"];
        const destination = ringNextToMecatol(board)[0];
        board.fleet(destination, enemy, { dreadnought: 1, carrier: 1, cruiser: 2, destroyer: 1, fighter: 3 });
        board.ground(destination, enemy);
        const source = freeNeighbour(board, destination);
        board.fleet(source, seat, { dreadnought: 2, carrier: 1, cruiser: 2, destroyer: 2, fighter: 4 });
        board.ground(source, seat);
        board.fleet(board.home(seat), seat, { carrier: 1, cruiser: 1, fighter: 2 });
        return { params: { source, destination }, focus: destination };
      }),
  },
  {
    number: 22,
    slug: "singularity",
    faction: "The Ghosts of Creuss",
    hero: "ghosthero",
    boardMs: 7600,
    prepare: (api) =>
      prepare(api, "The Ghosts of Creuss", "ghosthero", (board, seat) => {
        const gate = Object.entries(board.state.systems).find(
          ([, system]) => system.system_id === "17",
        )?.[0];
        if (!gate) throw new Error("no Creuss Gate (17) on the map");
        const second = ringNextToMecatol(board)[0];
        board.fleet(second, seat, { dreadnought: 1, carrier: 1, cruiser: 2, destroyer: 1, fighter: 2 });
        board.fleet(gate, seat, { cruiser: 1, destroyer: 1 });
        board.taken.add(gate);
        return { params: { first: gate, second }, focus: second };
      }),
  },
  {
    number: 23,
    slug: "void-transference",
    faction: "The Barony of Letnev",
    hero: "letnevhero",
    boardMs: 5200,
    prepare: (api) =>
      prepare(api, "The Barony of Letnev", "letnevhero", (board, seat) => {
        const home = board.home(seat);
        board.fleet(home, seat, { dreadnought: 2, carrier: 1, cruiser: 1, fighter: 3 });
        const near = board
          .neighbours(home)
          .filter((position) => !board.homes.has(position) && !board.taken.has(position))
          .slice(0, 2);
        for (const position of near) {
          board.fleet(position, seat, { dreadnought: 1, cruiser: 2, destroyer: 1, fighter: 2 });
          board.ground(position, seat);
        }
        const front = ringNextToMecatol(board)[0];
        board.fleet(front, seat, { dreadnought: 2, carrier: 1, cruiser: 1, destroyer: 2, fighter: 3 });
        return { params: {}, focus: front };
      }),
  },
  {
    number: 24,
    slug: "dark-space",
    faction: "The L1Z1X Mindnet",
    hero: "l1z1xhero",
    boardMs: 4600,
    async prepare(api) {
      let home = "";
      let wanted = "";
      const prepared = await prepare(api, "The L1Z1X Mindnet", "l1z1xhero", (board, seat) => {
        home = board.home(seat);
        board.fleet(home, seat, { dreadnought: 3, carrier: 1, infantry: 2, fighter: 2 });
        wanted = ringNextToMecatol(board)[0];
        board.taken.add(wanted);
        return { params: {}, focus: wanted };
      });
      // The move is picked from the engine's own offer (`l1z1xhero` inputs), never guessed: the
      // dreadnoughts at home into the wanted system, or the first system the hero may reach.
      const moves = await heroMoveOptions(api, prepared.seat, "l1z1xhero");
      const fromHome = moves.filter((value) => value.startsWith(`${home}|dreadnought|`));
      const targets = [...new Set(fromHome.map((value) => value.split(">")[1]))];
      const destination = targets.includes(wanted) ? wanted : targets[0];
      if (!destination) {
        throw new Error(
          `Dark Space Navigation offers no move from ${home}; offered: ${moves.slice(0, 12).join(", ") || "none"}`,
        );
      }
      return {
        ...prepared,
        params: { moves: fromHome.filter((value) => value.endsWith(`>${destination}`)) },
        focus: destination,
      };
    },
  },
];

type HeroForm = { inputs: { key?: string; name?: string; options?: { value: string }[] }[] };

/** The `moves` option values of the hero's own form (`/faction-component/leader/<id>/form`). */
async function heroMoveOptions(api: Api, seat: string, hero: string): Promise<string[]> {
  const form = await api.get<HeroForm>(
    `/faction-component/leader/${hero}/form?player_id=${encodeURIComponent(seat)}`,
  );
  const input = form.inputs.find((item) => (item.key ?? item.name) === "moves") ?? form.inputs[0];
  return input?.options?.map((option) => option.value) ?? [];
}
