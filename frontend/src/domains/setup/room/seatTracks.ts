/*
 * Which seat is which after the seats changed (T-0882). Seats are known by their index, but a
 * swap, a new number of seats or another client's change puts somebody else under the same
 * index. A track is a number that stays with the player: with the owner when there is one,
 * else with the table place and the colour, which a swap moves along with the player.
 */
import { useState } from "react";
import { RANDOM_FACTION } from "../useSetupStore";
import type { LobbySeat } from "./useLobbyRoom";

export type TrackedSeat = Pick<LobbySeat, "slot" | "owner">;

export interface SeatTracks {
  seats: readonly TrackedSeat[];
  /** Track of each seat, by index. */
  tracks: readonly number[];
  next: number;
}

export const NO_TRACKS: SeatTracks = { seats: [], tracks: [], next: 0 };

/** How surely seat `b` at index `j` is the player who was seat `a` at index `i`. */
function likeness(a: TrackedSeat, i: number, b: TrackedSeat, j: number): number {
  const same = (yes: boolean, weight: number) => (yes ? weight : 0);
  return (
    same(a.owner !== null && a.owner === b.owner, 16) +
    same(a.slot.seat === b.slot.seat, 4) +
    same(a.slot.color === b.slot.color, 4) +
    same(i === j, 3) +
    same(a.slot.name !== "" && a.slot.name === b.slot.name, 2) +
    same(a.slot.factionId !== RANDOM_FACTION && a.slot.factionId === b.slot.factionId, 1) +
    same(a.slot.controlType === b.slot.controlType, 1)
  );
}

/** Below this only a shared bot/human kind, faction or name speaks for a match. */
const MIN_LIKENESS = 4;

export function followSeats(before: SeatTracks, seats: readonly TrackedSeat[]): SeatTracks {
  const pairs = before.seats
    .flatMap((a, i) => seats.map((b, j) => ({ i, j, score: likeness(a, i, b, j) })))
    .filter((pair) => pair.score >= MIN_LIKENESS)
    .sort((x, y) => y.score - x.score);
  const tracks: (number | undefined)[] = seats.map(() => undefined);
  const used = new Set<number>();
  for (const { i, j } of pairs) {
    if (used.has(i) || tracks[j] !== undefined) continue;
    used.add(i);
    tracks[j] = before.tracks[i];
  }
  let next = before.next;
  return { seats, tracks: tracks.map((track) => track ?? next++), next };
}

const unchanged = (a: readonly TrackedSeat[], b: readonly TrackedSeat[]) =>
  a.length === b.length && a.every((seat, i) => seat.slot === b[i].slot && seat.owner === b[i].owner);

/** The track of every seat, followed from render to render. */
export function useSeatTracks(seats: readonly LobbySeat[]): readonly number[] {
  const [state, setState] = useState(() => followSeats(NO_TRACKS, seats));
  if (unchanged(state.seats, seats)) return state.tracks;
  const followed = followSeats(state, seats);
  setState(followed);
  return followed.tracks;
}
