import { useEffect, useLayoutEffect, useRef, useState, type CSSProperties, type RefObject } from "react";
import type { AgendaPhaseData } from "@/entities/data/types";
import { playUi } from "@/shared/audio/uiSounds";
import { useMotionPolicy } from "@/shared/motion/motionPolicy";
import { CircularFactionIcon } from "@/shared/ui/CircularFactionIcon";
import { clientRectToLayoutRect } from "@/utils/layoutViewport";
import { outcomeColor } from "./agendaView";
import type { LookOf } from "./usePlayers";
import styles from "./AgendaOverlay.module.css";

/*
 * Motion of the council: a vote travels from its seat to the outcome, a new law from the card to
 * the laws in play. Pure decoration on top of the finished state: nothing waits for it, it takes
 * no pointer, and it only plays for what happens while the window is open.
 */

const FLIGHT_MS = 620;

export type Flight = {
  key: string;
  from: string;
  to: string;
  rgb: string;
  ring: string;
  faction: string | null;
  text: string;
};

type Seen = { ballot: string; votes: Record<string, number>; laws: string[] };

function look(agenda: AgendaPhaseData): Seen {
  return {
    ballot: `${agenda.agendaNumber}:${agenda.card?.id ?? ""}`,
    votes: Object.fromEntries(Object.entries(agenda.votes).map(([id, v]) => [id, v.votes])),
    laws: Object.keys(agenda.lawsInPlay),
  };
}

/** What changed between two looks at the agenda: new votes and new laws. */
export function newFlights(before: Seen, agenda: AgendaPhaseData, lookOf: LookOf): Flight[] {
  const now = look(agenda);
  const votes =
    before.ballot === now.ballot
      ? Object.entries(agenda.votes).filter(([id]) => before.votes[id] === undefined)
      : [];
  const laws = now.laws.filter((id) => !before.laws.includes(id));
  return [
    ...votes.map(([id, vote]) => ({
      key: `${now.ballot}:${id}`,
      from: `[data-seat="${CSS.escape(id)}"]`,
      to: `[data-outcome="${CSS.escape(vote.outcome)}"]`,
      rgb: lookOf(id).rgb,
      ring: outcomeColor(agenda, vote.outcome),
      faction: lookOf(id).faction,
      text: String(vote.votes),
    })),
    ...laws.map((id) => ({
      key: `law:${id}`,
      from: "[data-agenda-card]",
      to: "[data-laws]",
      rgb: "var(--ds-sig-law)",
      ring: "rgb(var(--ds-sig-law))",
      faction: null,
      text: "Law",
    })),
  ];
}

/** Runs the flights and the two sounds of the council (card turned over, result). */
export function useCouncilMotion(agenda: AgendaPhaseData, lookOf: LookOf) {
  const { reduced, fast } = useMotionPolicy();
  const [flights, setFlights] = useState<Flight[]>([]);
  const seen = useRef<{ look: Seen; step: string } | null>(null);
  useEffect(() => {
    const before = seen.current;
    const now = look(agenda);
    seen.current = { look: now, step: agenda.step };
    if (!before || fast) return;
    if (before.look.ballot !== now.ballot && agenda.card) playUi("transition", 0.7);
    else if (before.step !== agenda.step && agenda.step === "RESOLVED") playUi("confirm");
    if (reduced) return;
    const next = newFlights(before.look, agenda, lookOf);
    if (next.length > 0) setFlights((cur) => [...cur, ...next]);
    // `lookOf` is new on every render; only a change of the agenda can start a flight.
  }, [agenda, reduced, fast]);
  const done = (key: string) => setFlights((cur) => cur.filter((f) => f.key !== key));
  return { flights, done };
}

function FlyingToken({
  flight,
  room,
  onDone,
}: {
  flight: Flight;
  room: RefObject<HTMLDivElement | null>;
  onDone: (key: string) => void;
}) {
  const ref = useRef<HTMLSpanElement>(null);
  useLayoutEffect(() => {
    const el = ref.current;
    // Layout px (T-0703): the flight transforms are layout-space px.
    const fromEl = room.current?.querySelector(flight.from);
    const toEl = room.current?.querySelector(flight.to);
    const from = fromEl ? clientRectToLayoutRect(fromEl.getBoundingClientRect()) : undefined;
    const to = toEl ? clientRectToLayoutRect(toEl.getBoundingClientRect()) : undefined;
    if (!el || !from || !to || typeof el.animate !== "function") {
      onDone(flight.key);
      return;
    }
    const at = (r: { left: number; top: number; width: number; height: number }, scale: number) =>
      `translate(${r.left + r.width / 2}px, ${r.top + r.height / 2}px) translate(-50%, -50%) scale(${scale})`;
    const run = el.animate(
      [
        { transform: at(from, 0.7), opacity: 0 },
        { transform: at(from, 1.1), opacity: 1, offset: 0.2 },
        { transform: at(to, 1), opacity: 1, offset: 0.88 },
        { transform: at(to, 0.6), opacity: 0 },
      ],
      { duration: FLIGHT_MS, easing: "cubic-bezier(0.4, 0, 0.2, 1)", fill: "both" },
    );
    run.onfinish = () => onDone(flight.key);
    return () => run.cancel();
    // One flight per token: it is keyed and never changes.
  }, []);
  return (
    <span
      ref={ref}
      className={styles.flying}
      style={{ "--seat-rgb": flight.rgb, "--ring": flight.ring } as CSSProperties}
    >
      {flight.faction ? <CircularFactionIcon faction={flight.faction} size={22} /> : null}
      {flight.text}
    </span>
  );
}

export function FlightLayer({
  flights,
  room,
  onDone,
}: {
  flights: Flight[];
  room: RefObject<HTMLDivElement | null>;
  onDone: (key: string) => void;
}) {
  return (
    <div className={styles.flights} aria-hidden="true">
      {flights.map((f) => (
        <FlyingToken key={f.key} flight={f} room={room} onDone={onDone} />
      ))}
    </div>
  );
}

/** Counts up to the new total when a vote lands; the first value and smaller ones show at once. */
export function CountUp({ value }: { value: number }) {
  const { reduced, fast } = useMotionPolicy();
  const [shown, setShown] = useState(value);
  const from = useRef(value);
  useEffect(() => {
    const start = from.current;
    from.current = value;
    if (reduced || fast || value <= start) {
      setShown(value);
      return;
    }
    const begin = performance.now() + FLIGHT_MS * 0.8;
    let frame = 0;
    const tick = (now: number) => {
      const t = Math.min(1, Math.max(0, (now - begin) / 350));
      setShown(Math.round(start + (value - start) * t));
      if (t < 1) frame = requestAnimationFrame(tick);
    };
    frame = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(frame);
  }, [value, reduced, fast]);
  return <>{shown}</>;
}
