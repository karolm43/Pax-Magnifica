import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import type { ActivityEntry, ActivityFact } from "@/api/boardQueries";
import type { ActivityPlayer } from "@/api/useBoardEditor";
import { SignatureGlyph } from "@/shared/ui/SignatureMarks/SignatureMarks";
import { FractureScene } from "./KeyMomentStage";
import { ALRAITH, momentsForEntry, signatureMapUnits, type KeyMoment } from "./keyMoments";
import { SIGNATURE_FX, isBattleRecipe } from "./signatureFx";

/**
 * T-0147, Cabal: Vortex (map signature `technologies:vtx`) and Al'raith Ix Ianovar (its own Fracture
 * scene, no roll).
 */

const stageCss = readFileSync(resolve(__dirname, "KeyMomentStage.module.css"), "utf8");

const fact = (f: Partial<ActivityFact> & { type: string }): ActivityFact => ({
  player_id: null,
  value: null,
  delta: null,
  detail: null,
  position: null,
  planet: null,
  ...f,
});

const entry = (facts: ActivityFact[]): ActivityEntry => ({
  seq: 5,
  is_current: true,
  created_at: null,
  activity: {
    kind: "tactical",
    action: "component.use",
    actor_id: "p1",
    target_id: null,
    subject: null,
    detail: null,
    round: 2,
    phase: "action",
    facts,
  },
});

const isHero = () => false;

describe("Al'raith Ix Ianovar - The Fracture without a roll", () => {
  it("the fracture moment of the entry that unlocks cabalbt carries `via`, after the breakthrough", () => {
    const moments = momentsForEntry(
      entry([
        fact({ type: "breakthrough_unlocked", player_id: "p1", value: ALRAITH }),
        fact({ type: "fracture_entered", player_id: "p1" }),
      ]),
      isHero,
    );
    expect(moments.map((m) => m.kind)).toEqual(["breakthrough", "fracture"]);
    expect(moments[1]).toMatchObject({ kind: "fracture", via: "cabalbt" });
  });

  it("another breakthrough's roll opens the generic scene", () => {
    const moments = momentsForEntry(
      entry([
        fact({ type: "breakthrough_unlocked", player_id: "p1", value: "solbt" }),
        fact({ type: "fracture_entered", player_id: "p1" }),
      ]),
      isHero,
    );
    expect(moments.find((m) => m.kind === "fracture")).not.toHaveProperty("via");
  });

  const player: ActivityPlayer = { faction: "cabal", color: "red", display_name: "Vuil'raith", is_bot: false };

  it("its scene names the card, says there is no roll and opens with the transponder static", () => {
    const { container } = render(
      <FractureScene moment={{ kind: "fracture", seq: 1, player: "p1", via: "cabalbt" }} player={player} />,
    );
    expect(screen.getByRole("heading", { name: "The Fracture" })).toBeInTheDocument();
    expect(screen.getByText("Al'raith Ix Ianovar")).toBeInTheDocument();
    expect(screen.getByText("enters play without a roll")).toBeInTheDocument();
    expect(container.querySelector('[data-part="static"]')?.children).toHaveLength(9);
    expect(container.querySelector('[data-part="eye"]')).not.toBeNull();
  });

  it("the generic scene keeps its own look", () => {
    const { container } = render(<FractureScene moment={{ kind: "fracture", seq: 1, player: "p1" }} player={player} />);
    expect(screen.getByText("has entered play")).toBeInTheDocument();
    expect(container.querySelector('[data-part="static"]')).toBeNull();
  });

  it("the stage starts the tear after the static and the stylesheet handles reduced motion", () => {
    expect(stageCss).toMatch(/\[data-via="cabalbt"\] \.riftGlow,\s*\.stage\[data-via="cabalbt"\] \.riftCore \{\s*animation-delay: 1300ms/);
    expect(stageCss).toContain("prefers-reduced-motion: reduce");
  });
});

describe("Vortex - the captured unit type is reeled into the maw", () => {
  it("is a tier A map signature drawn by the vortex glyph", () => {
    const fx = SIGNATURE_FX["technologies:vtx"];
    expect(fx.tier).toBe("A");
    expect(isBattleRecipe(fx.recipe)).toBe(false);
    expect(fx.recipe.mark).toBe("vortex");
  });

  it("fires on the Vortex note, at the chosen unit's system, with the victim and the captured type", () => {
    const [moment] = momentsForEntry(
      entry([
        fact({ type: "ability_used", value: "technologies:vtx", player_id: "p1", position: "302", victim: "p2", lost: { destroyer: 1 } }),
      ]),
      isHero,
    );
    expect(moment).toMatchObject({ kind: "signature", ability: "technologies:vtx", positions: ["302"], victim: "p2" });
    const signature = moment as Extract<KeyMoment, { kind: "signature" }>;
    expect(signatureMapUnits(signature)).toEqual([{ planet: null, units: { destroyer: 1 } }]);
  });

  it("does not fire without its note; placed units still win over taken ones", () => {
    expect(momentsForEntry(entry([fact({ type: "ability_used", value: "technologies:dt2", player_id: "p1" })]), isHero)).toEqual([]);
    const placed: Extract<KeyMoment, { kind: "signature" }> = {
      kind: "signature",
      seq: 1,
      player: "p1",
      ability: "abilities:star_forge",
      positions: [],
      planets: [],
      units: [{ planet: null, units: { fighter: 2 } }],
      victim: null,
      lost: { destroyer: 1 },
    };
    expect(signatureMapUnits(placed)).toEqual(placed.units);
  });

  it("draws a GHOST of the captured type in the victim's colour - the board piece stays", () => {
    const { container } = render(
      <svg>
        <SignatureGlyph name="vortex" surface="map" owner={{ color: "red", units: ["dd"] }} rival={{ color: "blue", faction: "sol" }} />
      </svg>,
    );
    const ghost = container.querySelector('[data-part="seized"] [data-unit="dd"]');
    expect(ghost?.getAttribute("data-ghost")).toBe("true");
    // An old entry without the type keeps the plain silhouette.
    const old = render(
      <svg>
        <SignatureGlyph name="vortex" surface="map" />
      </svg>,
    ).container;
    expect(old.querySelector('[data-part="seized"] [data-unit]')).toBeNull();
    expect(old.querySelector('[data-part="seized"] path')).not.toBeNull();
  });
});
