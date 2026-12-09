import type { ActivityEntry, ActivityFact } from "@/api/boardQueries";
import type { Tile } from "@/entities/game/types";
import { getExploration } from "@/entities/lookup/explorations";
import {
  prettifyId,
  resolvePlanetName,
  resolveUnitName,
} from "@/domains/game-shell/components/GameEventPanel/eventFormatting";

/**
 * Quiet on-map labels (T-0275): another player's map action, for a few seconds, next to the
 * system it happened in. Pure logic here; `ActionLabelLayer` draws and times them.
 */

/** How long a label stays on the board (fade-in and fade-out included). */
export const LABEL_MS = 4500;
/** At most this many labels at once; the oldest goes first. */
export const MAX_LABELS = 3;

export type LabelKind = "activate" | "move" | "produce" | "explore" | "land";

export type ActionLabel = {
  /** Unique per label: a replaced label gets a new id, so its fade restarts. */
  id: number;
  /** Board position of the system the label sits next to. */
  position: string;
  actor: string;
  kind: LabelKind;
  /** Ships moved in so far (activation + its moves merge into one label). */
  fleet: Record<string, number>;
  /** The action in a few words, without the player ("explored Lodor: Mirage Hunt"). */
  text: string;
};

/** A label without its id - what one Activity entry says. */
export type LabelDraft = Omit<ActionLabel, "id">;

/** Unit ids that read the same in the plural. */
const SAME_PLURAL = new Set(["infantry"]);

/** "2 cruisers, 1 carrier" from a unit -> count record. */
export function fleetText(fleet: Record<string, number>): string {
  return Object.entries(fleet)
    .filter(([, n]) => n > 0)
    .map(([unit, n]) => {
      const name = resolveUnitName(unit).toLowerCase();
      const plural = n > 1 && !name.endsWith("s") && !SAME_PLURAL.has(name);
      return `${n} ${name}${plural ? "s" : ""}`;
    })
    .join(", ");
}

function countFacts(facts: ActivityFact[], type: string): Record<string, number> {
  const out: Record<string, number> = {};
  for (const f of facts) {
    const n = f.delta ?? 0;
    if (f.type !== type || !f.value || n <= 0) continue;
    out[f.value] = (out[f.value] ?? 0) + n;
  }
  return out;
}

/** Board position of the tile that holds `planet`. */
function systemOfPlanet(tiles: readonly Tile[], planet: string): string | null {
  return tiles.find((t) => planet in (t.planets ?? {}))?.position ?? null;
}

function moveText(kind: "activate" | "move", fleet: Record<string, number>): string {
  const ships = fleetText(fleet);
  if (kind === "activate") return ships ? `activated with ${ships}` : "activated";
  return ships ? `moved in ${ships}` : "moved in";
}

/**
 * The label one Activity entry asks for, or null (not a map action, no system, no actor).
 * `activeSystem` places a frontier exploration, which names no planet.
 */
export function labelFromEntry(
  entry: ActivityEntry,
  tiles: readonly Tile[],
  activeSystem: string | null,
): LabelDraft | null {
  const a = entry.activity;
  const actor = a.actor_id;
  if (!actor) return null;
  switch (a.action) {
    case "tactical.activate": {
      if (!a.subject) return null;
      const fleet = countFacts(a.facts, "moved");
      return { position: a.subject, actor, kind: "activate", fleet, text: moveText("activate", fleet) };
    }
    case "tactical.move": {
      // `subject` is the system the ships LEFT; the label goes where they arrived.
      const to = a.facts.find((f) => f.type === "moved" && f.detail)?.detail ?? activeSystem;
      if (!to) return null;
      const fleet = countFacts(a.facts, "moved");
      return { position: to, actor, kind: "move", fleet, text: moveText("move", fleet) };
    }
    case "tactical.produce": {
      if (!a.subject) return null;
      const units = fleetText(countFacts(a.facts, "units"));
      return {
        position: a.subject,
        actor,
        kind: "produce",
        fleet: {},
        text: units ? `produced ${units}` : "produced units",
      };
    }
    case "explore.draw": {
      // T-0274: subject = the card (null while a Distant Suns pair is pending), detail = the
      // planet or "frontier"; old entries keep the planet in subject.
      const planet = a.detail && a.detail !== "frontier" ? a.detail : a.detail ? null : a.subject;
      const position = planet ? systemOfPlanet(tiles, planet) : activeSystem;
      if (!position) return null;
      const place = planet ? resolvePlanetName(planet) : "a frontier";
      const card = a.detail && a.subject ? getExploration(a.subject)?.name ?? prettifyId(a.subject) : null;
      return {
        position,
        actor,
        kind: "explore",
        fleet: {},
        text: card ? `explored ${place}: ${card}` : `explored ${place}`,
      };
    }
    case "invasion.commit": {
      if (!a.subject) return null;
      const landed = a.facts.filter((f) => f.type === "landed");
      const troops = fleetText(countFacts(landed, "landed"));
      const planets = [...new Set(landed.map((f) => f.detail).filter((p): p is string => !!p))];
      const where = planets.length ? ` on ${planets.map(resolvePlanetName).join(", ")}` : "";
      return {
        position: a.subject,
        actor,
        kind: "land",
        fleet: {},
        text: `landed ${troops || "ground forces"}${where}`,
      };
    }
    default:
      return null;
  }
}

/**
 * Puts `draft` on the board: one label per system (the newer action replaces it), and the
 * same player's activation and the moves into it merge into one line ("activated with 2
 * cruisers"). Keeps at most `MAX_LABELS`, dropping the oldest.
 */
export function placeLabel(labels: readonly ActionLabel[], draft: LabelDraft, id: number): ActionLabel[] {
  const previous = labels.find((l) => l.position === draft.position);
  let next: ActionLabel = { ...draft, id };
  if (
    draft.kind === "move" &&
    previous &&
    previous.actor === draft.actor &&
    (previous.kind === "activate" || previous.kind === "move")
  ) {
    const fleet = { ...previous.fleet };
    for (const [unit, n] of Object.entries(draft.fleet)) fleet[unit] = (fleet[unit] ?? 0) + n;
    next = { ...next, kind: previous.kind, fleet, text: moveText(previous.kind, fleet) };
  }
  const rest = labels.filter((l) => l.position !== draft.position);
  return [...rest, next].slice(-MAX_LABELS);
}
