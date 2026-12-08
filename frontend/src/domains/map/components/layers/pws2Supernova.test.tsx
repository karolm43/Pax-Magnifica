import { act, render, renderHook, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { ActivityEntry, ActivityFact, ActivityFeed, ActivityPlayer } from "@/api/boardQueries";
import type { ActiveEffectData, PlayerDataResponse } from "@/entities/data/types";
import type { Tile } from "@/entities/game/types";
import { TILE_HEIGHT, TILE_WIDTH } from "@/entities/geometry/tilePositioning";
import { useDiceGate } from "@/domains/dice/diceGate";
import { KeyMomentStage } from "@/domains/game-shell/components/KeyMoments/KeyMomentStage";
import { momentsForEntry } from "@/domains/game-shell/components/KeyMoments/keyMoments";
import {
  HERO_BOARD_FX,
  fxTargets,
  heldSupernovasFor,
  useHeroFx,
  type HeroFxRecipe,
} from "@/domains/game-shell/components/KeyMoments/heroBoardFx";
import {
  PWS2_SUPERNOVA,
  SIGNATURE_FX,
  signatureRecipe,
} from "@/domains/game-shell/components/KeyMoments/signatureFx";
import {
  temporarySupernovas,
  useSupernovaIgnition,
  useTemporarySupernova,
} from "../../useTemporarySupernovas";
import { TileMarks } from "./HeroFxMarks";
import { CORE_R, PLUME_LENGTH, Pws2SupernovaOverlay, RING_SEGMENTS } from "./Pws2SupernovaMarks";

/**
 * T-0213: the Prototype War Sun II (PAX) supernova - the `supernova` Activity fact starts a map
 * signature on its system, and the system keeps a quiet supernova look while the effect is active.
 */
const feedRef: { current: ActivityFeed | undefined } = { current: undefined };
const gameRef: { current: Record<string, unknown> } = { current: {} };
const docRef: { current: PlayerDataResponse } = { current: { gameState: {} } as PlayerDataResponse };

vi.mock("@/api/useBoardEditor", async () => {
  const actual = await vi.importActual<typeof import("@/api/useBoardEditor")>("@/api/useBoardEditor");
  return { ...actual, useActivityFeed: () => ({ data: feedRef.current }) };
});
vi.mock("@/domains/network/useNetworkMe", async () => {
  const actual = await vi.importActual<typeof import("@/domains/network/useNetworkMe")>(
    "@/domains/network/useNetworkMe",
  );
  return { ...actual, useNetworkMe: () => ({ data: { player_id: "p1" } }) };
});
vi.mock("@/shared/motion/motionPolicy", async () => {
  const actual = await vi.importActual<typeof import("@/shared/motion/motionPolicy")>(
    "@/shared/motion/motionPolicy",
  );
  return { ...actual, useMotionPolicy: () => ({ reduced: false, fast: false, factionFx: "on" }) };
});
vi.mock("@/api/useGameState", async () => {
  const actual = await vi.importActual<typeof import("@/api/useGameState")>("@/api/useGameState");
  return { ...actual, useGameState: () => ({ data: gameRef.current }) };
});
vi.mock("@/api/usePlayerData", async () => {
  const actual = await vi.importActual<typeof import("@/api/usePlayerData")>("@/api/usePlayerData");
  return {
    ...actual,
    usePlayerData: (_id: string, options?: { select?: (d: PlayerDataResponse) => unknown }) => ({
      data: options?.select ? options.select(docRef.current) : docRef.current,
    }),
  };
});
vi.mock("@/api/useNewGame", async () => {
  const actual = await vi.importActual<typeof import("@/api/useNewGame")>("@/api/useNewGame");
  return { ...actual, useFactions: () => ({ data: [] }) };
});
vi.mock("react-router-dom", async () => {
  const actual = await vi.importActual<typeof import("react-router-dom")>("react-router-dom");
  return { ...actual, useParams: () => ({ mapid: "game" }) };
});

const fact = (f: Partial<ActivityFact> & { type: string }): ActivityFact => ({
  player_id: null,
  value: null,
  delta: null,
  detail: null,
  ...f,
});

const entry = (seq: number, facts: ActivityFact[]): ActivityEntry => ({
  seq,
  is_current: true,
  created_at: null,
  activity: {
    kind: "combat",
    action: "combat.assign_hits",
    actor_id: "p1",
    target_id: "p2",
    subject: null,
    detail: null,
    round: 3,
    phase: "action",
    facts,
  },
});

const player = (faction: string, color: string): ActivityPlayer => ({
  faction,
  color,
  display_name: faction,
  is_bot: false,
});

const novaEntry = (seq = 41) =>
  entry(seq, [fact({ type: "supernova", player_id: "p1", position: "105" })]);

const effect = (key: string, detail: string): ActiveEffectData => ({
  id: key,
  key,
  name: "Prototype War Sun II",
  kind: "Unit",
  text: "",
  owner: "muaat",
  scope: "tactical_action",
  until: "this action",
  detail,
  round: 3,
});

const tile = (position: string, systemId = "37"): Tile =>
  ({
    position,
    systemId,
    planets: {},
    unitsByFaction: {},
    properties: { x: 100, y: 200 },
  }) as unknown as Tile;

beforeEach(() => {
  feedRef.current = { entries: [], players: { p1: player("muaat", "orange") }, current_seq: null };
  gameRef.current = {};
  docRef.current = { gameState: {} } as PlayerDataResponse;
  act(() => {
    useHeroFx.getState().stop();
    useHeroFx.getState().setHeldSupernovas({});
  });
  useDiceGate.getState().setScene(false);
});

afterEach(() => {
  act(() => useHeroFx.getState().stop());
  useDiceGate.getState().setScene(false);
});

describe("PWS II supernova: the fact starts the signature (T-0213)", () => {
  it("a `supernova` fact is one signature moment on its system, owned by the fact's player", () => {
    const moments = momentsForEntry(novaEntry(), () => false);
    expect(moments).toEqual([
      expect.objectContaining({ kind: "signature", ability: PWS2_SUPERNOVA, player: "p1", positions: ["105"] }),
    ]);
  });

  it("the recipe lands on that system and is a heavy tier-A board mark, not the hero's nova", () => {
    const fx = signatureRecipe(PWS2_SUPERNOVA);
    expect(fx?.tier).toBe("A");
    expect(fx?.afterBattle).toBe(true);
    const recipe = fx!.recipe as HeroFxRecipe;
    expect(recipe).toMatchObject({ mark: "warsunnova", tone: "255 150 60", ms: 2800 });
    // Restraint: no board flash, no tile swap, a light dim only.
    expect(recipe.flashAt).toBeUndefined();
    expect(recipe.revealAt).toBeUndefined();
    expect(recipe.dim).toBeLessThanOrEqual(0.25);
    const targets = fxTargets(
      recipe,
      [tile("104"), tile("105"), tile("106")],
      { faction: "muaat", color: "orange", areas: [{ position: "105", self: true, kind: "gain" }] },
      "104",
    );
    expect(targets).toEqual(["105"]);
  });

  it("the stage keeps the signature until the battle window closes, then plays it on the system", () => {
    gameRef.current = { activeCombat: { position: "105", step: "assign" } };
    const view = render(<KeyMomentStage />);
    feedRef.current = { ...feedRef.current!, entries: [novaEntry()], current_seq: 41 };
    act(() => view.rerender(<KeyMomentStage />));
    // The battle window covers the map: nothing plays, nothing blocks, the lasting look waits.
    expect(useHeroFx.getState().run).toBeNull();
    expect(useDiceGate.getState().scene).toBe(false);
    expect(useHeroFx.getState().heldSupernovas).toEqual({ "105": true });

    gameRef.current = {};
    act(() => view.rerender(<KeyMomentStage />));
    const run = useHeroFx.getState().run;
    expect(run?.heroId).toBe(PWS2_SUPERNOVA);
    expect(run?.recipe.mark).toBe("warsunnova");
    expect(run?.areas).toEqual([{ position: "105", self: true, kind: "gain" }]);
    // Playing now: the mark settles into the lasting look, which is no longer held back.
    expect(useHeroFx.getState().heldSupernovas).toEqual({});
  });

  it("outside a battle it plays at once", () => {
    const view = render(<KeyMomentStage />);
    feedRef.current = { ...feedRef.current!, entries: [novaEntry()], current_seq: 41 };
    act(() => view.rerender(<KeyMomentStage />));
    expect(useHeroFx.getState().run?.heroId).toBe(PWS2_SUPERNOVA);
  });

  it("the FX layer above the units draws nothing on the system: no outline, no heat", () => {
    const { container } = render(
      <svg>
        <TileMarks mark="warsunnova" tile={tile("105")} index={0} />
      </svg>,
    );
    const mark = container.querySelector('[data-mark="warsunnova"]')!;
    expect(mark.querySelector("[data-spot]")!.getAttribute("transform")).toBe(
      `translate(${100 + TILE_WIDTH / 2} ${200 + TILE_HEIGHT / 2})`,
    );
    expect(mark.querySelector('[class*="hexRim"]')).toBeNull();
    expect(mark.querySelector("[data-glyph]")!.childElementCount).toBe(0);
  });

  it("the tile draws the ignition: a falloff core, a ring broken in arcs, two short plumes", () => {
    const { container } = render(<Pws2SupernovaOverlay show ignition={{ id: 7, ms: 2800 }} />);
    expect(screen.getByRole("img", { name: /supernova/i }).getAttribute("data-state")).toBe("igniting");
    const core = container.querySelector('[data-part="core"]')!;
    expect(Number(core.getAttribute("r"))).toBe(CORE_R);
    // About a tenth of the hex across, with a white -> ember -> dark falloff.
    expect((CORE_R * 2) / TILE_WIDTH).toBeGreaterThan(0.08);
    expect((CORE_R * 2) / TILE_WIDTH).toBeLessThan(0.12);
    const coreStops = container.querySelector(core.getAttribute("fill")!.slice(4, -1))!;
    expect(coreStops.querySelectorAll("stop")).toHaveLength(4);
    // The ring is broken: separate arcs, each drifting its own way.
    expect(container.querySelectorAll('[data-part="ring"]')).toHaveLength(4);
    expect(new Set(RING_SEGMENTS.map((s) => `${s.dx},${s.dy}`)).size).toBe(4);
    // Two opposite plumes, at most ~40 % of the hex radius, softened by a static filter.
    expect(container.querySelectorAll('[data-part="plume"]')).toHaveLength(2);
    expect(PLUME_LENGTH).toBeLessThanOrEqual(0.4 * (TILE_WIDTH / 2));
    expect(container.querySelector("feTurbulence")).not.toBeNull();
    expect(container.querySelector("feTurbulence animate")).toBeNull();
    // Ash banks, not a particle spray; no flash, shell or ejecta.
    expect(container.querySelectorAll('[data-part="ash"]').length).toBeLessThanOrEqual(4);
    expect(container.querySelector('[data-part="flash"], [data-part="ejecta"]')).toBeNull();
  });
});

describe("PWS II supernova: the lasting look (T-0213)", () => {
  it("reads the systems from the active effects, only for this effect key", () => {
    expect(
      temporarySupernovas([
        effect(PWS2_SUPERNOVA, "system 105"),
        effect("leaders:muaathero", "system 106"),
        effect(PWS2_SUPERNOVA, "War Sun, system 201"),
      ]),
    ).toEqual(["105", "201"]);
    expect(temporarySupernovas(undefined)).toEqual([]);
  });

  it("is shown only while the effect is active and its signature is not waiting", () => {
    const { result, rerender } = renderHook(({ at }) => useTemporarySupernova(at), {
      initialProps: { at: "105" },
    });
    expect(result.current).toBe(false);

    docRef.current = { gameState: { activeEffects: [effect(PWS2_SUPERNOVA, "system 105")] } } as PlayerDataResponse;
    rerender({ at: "105" });
    expect(result.current).toBe(true);
    rerender({ at: "106" });
    expect(result.current).toBe(false);

    act(() => useHeroFx.getState().setHeldSupernovas({ "105": true }));
    rerender({ at: "105" });
    expect(result.current).toBe(false);

    act(() => useHeroFx.getState().setHeldSupernovas({}));
    docRef.current = { gameState: { activeEffects: [] } } as unknown as PlayerDataResponse;
    rerender({ at: "105" });
    expect(result.current).toBe(false);
  });

  it("the lasting look is a static star: glow, banked core, inner rim, darkened edges - no frame", () => {
    const { rerender, container } = render(<Pws2SupernovaOverlay show />);
    expect(screen.getByRole("img", { name: /supernova/i }).getAttribute("data-state")).toBe("lasting");
    for (const part of ["glow", "core", "rim", "shade"]) {
      expect(container.querySelector(`[data-part="${part}"]`), part).not.toBeNull();
    }
    // Nothing of the ignition, nothing animated.
    expect(container.querySelector('[data-part="ring"], [data-part="plume"], [data-part="ash"]')).toBeNull();
    expect(container.querySelector('[class*="Ignite"]')).toBeNull();
    // The rim sits INSIDE the hex edge (no frame on the tile border).
    expect(container.querySelector('[data-part="rim"]')!.getAttribute("transform")).toMatch(/scale\(0\.9/);
    rerender(<Pws2SupernovaOverlay show={false} />);
    expect(screen.queryByRole("img", { name: /supernova/i })).toBeNull();
  });

  it("the tile picks up the running signature on its own system only", () => {
    const { result, rerender } = renderHook(({ at }) => useSupernovaIgnition(at), {
      initialProps: { at: "105" },
    });
    expect(result.current).toBeNull();
    act(() =>
      useHeroFx.getState().play({
        heroId: PWS2_SUPERNOVA,
        recipe: signatureRecipe(PWS2_SUPERNOVA)!.recipe as HeroFxRecipe,
        faction: "muaat",
        color: "orange",
        areas: [{ position: "105", self: true, kind: "gain" }],
      }),
    );
    rerender({ at: "105" });
    expect(result.current?.ms).toBe(2800);
    rerender({ at: "106" });
    expect(result.current).toBeNull();
  });

  it("waiting moments hold their systems; the one playing does not", () => {
    const waiting = { kind: "signature", ability: PWS2_SUPERNOVA, positions: ["105"] };
    const other = { kind: "signature", ability: "abilities:star_forge", positions: ["106"] };
    expect(heldSupernovasFor([waiting, other], null)).toEqual({ "105": true });
    expect(heldSupernovasFor([waiting, other], waiting)).toEqual({});
  });
});

describe("official supernova and Nova Seed stay as they were (T-0213)", () => {
  it("Nova Seed keeps its own hero recipe and mark", () => {
    expect(HERO_BOARD_FX.muaathero).toMatchObject({ target: "nova", mark: "nova", ms: 9000, flashAt: 2850 });
  });

  it("the PWS II key is not in the RULES 64.5 table and no note component draws the new mark", () => {
    expect(PWS2_SUPERNOVA in SIGNATURE_FX).toBe(false);
    for (const fx of Object.values(SIGNATURE_FX)) {
      expect((fx.recipe as { mark: string }).mark).not.toBe("warsunnova");
    }
  });

  it("a printed supernova without the effect keeps the generic anomaly look", () => {
    docRef.current = { gameState: { activeEffects: [] } } as unknown as PlayerDataResponse;
    const { result } = renderHook(() => useTemporarySupernova("43"));
    expect(result.current).toBe(false);
  });
});
