/*
 * Faction board model (T-0527): the pure data behind the lobby draft
 * table's Factions board. Given the playable factions, the seats and the
 * active seat, it builds the grouped portrait tiles, the preview
 * navigation order (collapsed variant families, representative slot —
 * the `FactionPreviewModal` contract) and who took what.
 *
 * Draw two (T-0511): offers reach this client projected per caller — a
 * seat only ever carries its own dealt offers (`LobbySeat.offer` / the
 * `offers` map). When a deal is live for the active seat the board is
 * exactly those offers. With a live deal but no projected offers for the
 * active seat (another seat's secret offers) the board shows the full
 * catalogue `previewOnly` — browsable, nothing pickable; before any deal
 * the full catalogue stays pickable, as before.
 */
import type { FactionInfo } from "@/api/useNewGame";
import { getAbility } from "@/entities/lookup/abilities";
import { getTechData } from "@/entities/lookup/tech";
import { getPromissoryNoteData } from "@/entities/lookup/promissoryNotes";
import {
  EXPANSION_LABEL,
  EXPANSION_ORDER,
  FAMILY_LABEL,
  familyOfVariant,
  firstVariant,
  groupByExpansion,
  type ExpansionGroup,
} from "../factionVariants";
import { RANDOM_FACTION } from "../useSetupStore";

/** Complexity pips out of 3, from the faction's complexity word (old picker). */
export function complexityPips(faction: FactionInfo): number {
  const word = (faction.complexity ?? "").toLowerCase();
  if (word.includes("high") || word.includes("hard") || word.includes("expert")) return 3;
  if (word.includes("med") || word.includes("moderate") || word.includes("normal")) return 2;
  if (word.includes("low") || word.includes("easy") || word.includes("simple")) return 1;
  return 0;
}

/** One-line muted summary under a faction name: abilities · commodities · tech · note. */
export function factionCardSummary(faction: FactionInfo): string {
  const parts: string[] = [];
  const abilities = faction.abilities
    .map((id) => getAbility(id)?.name)
    .filter((n): n is string => Boolean(n));
  if (abilities.length > 0) parts.push(abilities.join(" · "));
  parts.push(`${faction.commodities} commodities`);
  const techs = faction.faction_tech
    .map((id) => getTechData(id)?.name)
    .filter((n): n is string => Boolean(n));
  if (techs.length > 0) parts.push(techs.join(" · "));
  const notes = faction.promissory_notes
    .map((id) => getPromissoryNoteData(id, {})?.displayName)
    .filter((n): n is string => Boolean(n));
  if (notes.length > 0) parts.push(notes.join(" · "));
  return parts.join(" · ");
}

/** The seat facts the board needs (a `LobbySeat` satisfies this). */
export interface FactionBoardSeat {
  index: number;
  factionId: string;
  color: string;
  /** This seat's own draw-two offers as projected to the viewer, if any. */
  offer?: readonly string[] | null;
}

export interface FactionBoardFilter {
  /** Free text matched against the faction name and id. */
  text?: string;
  /** Expansion group key (`base`/`pok`/`thunders_edge`), or all when omitted. */
  expansion?: string | null;
}

export interface FactionBoardTile {
  /** Faction id; for a variant family, its representative variant id. */
  id: string;
  name: string;
  taken: { seatIndex: number; label: string; colour: string } | null;
  /**
   * Milty ban round (T-0536): the label of the seat that banned this faction,
   * or null. Banned factions are out of the pool and cannot be picked.
   */
  bannedByLabel: string | null;
  /** Complexity pips out of 3. */
  complexity: number;
  summary: string;
}

export interface FactionBoardGroup {
  expansion: ExpansionGroup;
  label: string;
  tiles: FactionBoardTile[];
}

export interface FactionBoard {
  groups: FactionBoardGroup[];
  /** Tile ids in board order — the preview modal's navigation order. */
  order: string[];
  /**
   * True when a draw-two deal is live but the active seat's offers are not
   * projected to this caller (another seat's secret offers, T-0511): the
   * catalogue stays browsable, but nothing may be picked from it. False
   * before any deal (pre-deal picking is unchanged) and for the dealt seat.
   */
  previewOnly: boolean;
}

export interface BuildFactionBoardArgs {
  factions: readonly FactionInfo[];
  seats: readonly FactionBoardSeat[];
  activeSeat: number;
  drawTwo: boolean;
  /** Dealt offers by seat index (string keys), as projected to this caller. */
  offers?: Record<string, readonly string[]> | null;
  filter?: FactionBoardFilter;
  /** Milty bans (T-0536): faction id -> banning seat's label. */
  bannedFactions?: ReadonlyMap<string, string>;
}

/** Offers known for one seat: the explicit map wins, then the seat's own projection. */
export function seatOffers(
  seats: readonly FactionBoardSeat[],
  offers: Record<string, readonly string[]> | null | undefined,
  seatIndex: number,
): string[] {
  const fromMap = offers?.[String(seatIndex)];
  if (fromMap && fromMap.length > 0) return [...fromMap];
  const fromSeat = seats.find((s) => s.index === seatIndex)?.offer;
  return fromSeat && fromSeat.length > 0 ? [...fromSeat] : [];
}

/** True when the board shows a live draw-two deal for the active seat. */
export function drawTwoLive(args: BuildFactionBoardArgs): boolean {
  return args.drawTwo && seatOffers(args.seats, args.offers, args.activeSeat).length > 0;
}

/** True when any deal is live for this caller (some seat's offers are projected). */
export function dealLive(args: BuildFactionBoardArgs): boolean {
  if (!args.drawTwo) return false;
  if (args.offers && Object.values(args.offers).some((offer) => offer.length > 0)) return true;
  return args.seats.some((seat) => (seat.offer?.length ?? 0) > 0);
}

/** Seat (other than `exceptSeat`) holding this faction or its variant family. */
function takenBySeat(
  seats: readonly FactionBoardSeat[],
  factionId: string,
  exceptSeat: number,
): FactionBoardSeat | null {
  const family = familyOfVariant(factionId);
  for (const seat of seats) {
    if (seat.index === exceptSeat) continue;
    if (seat.factionId === RANDOM_FACTION || seat.factionId === "") continue;
    const same =
      family !== null ? familyOfVariant(seat.factionId) === family : seat.factionId === factionId;
    if (same) return seat;
  }
  return null;
}

function toTile(
  faction: FactionInfo,
  name: string,
  seats: readonly FactionBoardSeat[],
  activeSeat: number,
  bannedFactions?: ReadonlyMap<string, string>,
): FactionBoardTile {
  const holder = takenBySeat(seats, faction.id, activeSeat);
  return {
    id: faction.id,
    name,
    taken: holder
      ? { seatIndex: holder.index, label: `seat ${holder.index + 1}`, colour: holder.color }
      : null,
    bannedByLabel: bannedFactions?.get(faction.id) ?? null,
    complexity: complexityPips(faction),
    summary: factionCardSummary(faction),
  };
}

export function buildFactionBoard(args: BuildFactionBoardArgs): FactionBoard {
  const { factions, seats, activeSeat } = args;
  const byId = new Map(factions.map((f) => [f.id, f]));

  if (drawTwoLive(args)) {
    const offerIds = seatOffers(seats, args.offers, activeSeat);
    const offered = offerIds
      .map((id) => byId.get(id))
      .filter((f): f is FactionInfo => Boolean(f));
    // Group the dealt pair by expansion, keeping the deal's order inside a group.
    const groups: FactionBoardGroup[] = EXPANSION_ORDER.map((group) => ({
      expansion: group,
      label: EXPANSION_LABEL[group],
      tiles: offered
        .filter((f) => groupByExpansion([f])[0]?.group === group)
        .map((f) => toTile(f, f.name, seats, activeSeat, args.bannedFactions)),
    })).filter((g) => g.tiles.length > 0);
    return { groups, order: groups.flatMap((g) => g.tiles.map((t) => t.id)), previewOnly: false };
  }

  const filter = args.filter ?? {};
  const q = (filter.text ?? "").trim().toLowerCase();
  const sorted = [...factions]
    .sort((a, b) => a.name.localeCompare(b.name))
    .filter(
      (f) =>
        q.length === 0 ||
        f.name.toLowerCase().includes(q) ||
        f.id.toLowerCase().includes(q),
    );

  const activeFactionId = seats.find((s) => s.index === activeSeat)?.factionId ?? "";
  const groups: FactionBoardGroup[] = groupByExpansion(sorted)
    .filter((section) => !filter.expansion || section.group === filter.expansion)
    .map((section) => ({
      expansion: section.group,
      label: section.label,
      tiles: section.entries.flatMap((entry) => {
        if (entry.kind === "single") {
          return [toTile(entry.faction, entry.faction.name, seats, activeSeat, args.bannedFactions)];
        }
        // Collapsed family: one tile at the representative variant — the
        // active seat's own variant when it holds one, else the family's
        // first variant present in the game.
        const ownVariant = entry.variants.find(
          (v) =>
            v.id === activeFactionId ||
            (familyOfVariant(activeFactionId) === entry.family && v.id === activeFactionId),
        );
        const representative =
          ownVariant ??
          entry.variants.find((v) => v.id === firstVariant(entry.family)) ??
          entry.variants[0];
        if (!representative) return [];
        return [
          toTile(
            representative,
            // Filter matched a variant name: keep that faction reachable under its own name.
            FAMILY_LABEL[entry.family] ?? representative.name,
            seats,
            activeSeat,
            args.bannedFactions,
          ),
        ];
      }),
    }))
    .filter((g) => g.tiles.length > 0);

  // A live deal whose offers for the active seat are not projected here:
  // browse the catalogue, pick nothing (the caller renders preview-only).
  const previewOnly = dealLive(args) && !drawTwoLive(args);
  return { groups, order: groups.flatMap((g) => g.tiles.map((t) => t.id)), previewOnly };
}
