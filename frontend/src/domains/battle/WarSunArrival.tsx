import { useEffect, useLayoutEffect, useRef, type CSSProperties, type RefObject } from "react";
import { hasWarSunArrival, playBattleSound, playWarSunArrival, stopWarSunArrival } from "./battleSound";
import { flameOf } from "./flightBody";
import type { FlightDirector } from "./flightDirector";
import {
  gateDistance,
  sceneMs,
  SLOPE,
  sunAt,
  sunRestMs,
  sunSeenMs,
  timeOf,
  WAR_SUN,
  type SunClock,
} from "./warSunEntry";
import { FORGE, LENS_REACH, paintLens, paintRim, paintStream, paintWell, SPACE, WELL_REACH } from "./wormholeArt";
import styles from "./WarSunArrival.module.css";

const SAMPLE_MS = 50;
/** The pictures of the wormhole are painted this long before the first of them shows. */
const PAINT_AHEAD_MS = 1_800;
/** Younger than this, an arrival starts anew with its sound. */
const FIRST_WORD_MS = 1_000;
const TILT = Math.atan(SLOPE);
/** This many ships, the nearest ones, catch the light of the wormhole. */
const LIT = 4;
const STREAMS = [0, 1, 2, 3, 4, 5];
/** The viewer has to click a ship: the sun hurries. */
const PICK_RATE = 1.6;

/** One arrival of a side: its clock lives outside React (a double mount goes on with it). */
export type SunArrival = { clock: SunClock; short?: boolean };

/** Offsets up to the field, without transforms. */
function placeIn(root: HTMLElement | null, el: HTMLElement) {
  let [x, y] = [0, 0];
  for (let at: HTMLElement | null = el; at && at !== root; at = at.offsetParent as HTMLElement | null) {
    x += at.offsetLeft;
    y += at.offsetTop;
  }
  return { x, y };
}

/** Paints the wormhole of one sun; each picture in a task of its own, so the flight goes on meanwhile. */
function paintGate(back: HTMLElement, front: HTMLElement, radius: number, dir: number, proto: boolean) {
  const palette = proto ? FORGE : SPACE;
  const sharp = Math.min(2, window.devicePixelRatio || 1);
  const canvas = (root: HTMLElement, name: string) => root.querySelector<HTMLCanvasElement>(`[data-art="${name}"]`);
  const px = 2 * WELL_REACH * radius * sharp;
  const jobs: (() => void)[] = [];
  const add = (el: HTMLCanvasElement | null, job: (el: HTMLCanvasElement) => void) => el && jobs.push(() => job(el));
  add(canvas(back, "well"), (el) => paintWell(el, px, palette));
  add(canvas(back, "rim"), (el) => paintRim(el, px, palette, false));
  add(canvas(front, "rim"), (el) => paintRim(el, px, palette, true));
  back.querySelectorAll<HTMLCanvasElement>('[data-art="stream"]').forEach((el, i) => {
    add(el, () => paintStream(el, 2 * radius * sharp, palette, i));
  });
  const sky = document.querySelector<HTMLElement>("[data-battle-sky]");
  const url = sky && /url\("(.+)"\)/.exec(getComputedStyle(sky).backgroundImage)?.[1];
  let off = false;
  if (sky && url) {
    const image = new Image();
    image.src = url;
    void image.decode().then(
      () => {
        if (off) return;
        const [box, at] = [sky.getBoundingClientRect(), back.getBoundingClientRect()];
        const zoom = box.width / (sky.offsetWidth || 1);
        // `background-size: cover`, centred.
        const cover = Math.max(box.width / image.naturalWidth, box.height / image.naturalHeight);
        const x0 = at.left - box.left - (box.width - image.naturalWidth * cover) / 2;
        const y0 = at.top - box.top - (box.height - image.naturalHeight * cover) / 2;
        const unit = radius * zoom;
        const [cos, sin] = [Math.cos(TILT), Math.sin(TILT)];
        const el = canvas(back, "lens");
        if (el) {
          paintLens(el, 2 * LENS_REACH * radius * sharp, palette, {
            image,
            dim: 0.5,
            toSky: (x, y) => ({
              x: (x0 + dir * (x * cos - y * sin) * unit) / cover,
              y: (y0 + (x * sin + y * cos) * unit) / cover,
            }),
          });
        }
      },
      () => undefined,
    );
  }
  let timer = 0;
  const next = () => {
    jobs.shift()?.();
    if (jobs.length) timer = window.setTimeout(next, 0);
  };
  next();
  return () => {
    off = true;
    window.clearTimeout(timer);
  };
}

/**
 * The war suns of one side come through their wormholes. The sun has no engines to speak of: it brings
 * its speed with it, passes the opening steadily and brakes for a long time into its place. Every
 * animation - of the hull, the wormhole and the CSS entrance of a Prototype War Sun - is
 * seeked to the ONE clock of the arrival, so an early roll (`rush`) moves all of it on together with
 * the sound.
 */
export function WarSunArrival({
  arrival,
  ids,
  align,
  proto,
  formationRef,
  layout,
  flight,
  rush,
  onDone,
}: {
  /** Null = no arrival (reload, a battle joined late, reduced motion): the sun is simply there. */
  arrival: SunArrival | null;
  ids: string[];
  align: "left" | "right";
  proto: 1 | 2 | null;
  formationRef: RefObject<HTMLDivElement | null>;
  /** Changes when the formation has other places or sizes. */
  layout: unknown;
  flight: FlightDirector | null;
  /** The dice that count are thrown (`sunsHurry`), or the viewer has to click a ship. */
  rush: "roll" | "pick" | null;
  onDone: () => void;
}) {
  const gates = useRef(new Map<string, HTMLSpanElement>());
  const fronts = useRef(new Map<string, HTMLSpanElement>());
  const restage = useRef<() => void>(() => undefined);
  const done = useRef(onDone);
  done.current = onDone;
  const key = ids.join(",");
  const pan = align === "left" ? -0.6 : 0.6;

  // The sound, and the clock without a warning when the user's file is not there.
  const live = arrival !== null;
  useEffect(() => {
    if (!arrival) return;
    let on = true;
    void hasWarSunArrival().then((has) => {
      if (!on) return;
      const now = performance.now();
      if (has) {
        // The first word is not cut when the list of sounds comes late: nothing of the sun is seen yet.
        if (sceneMs(arrival.clock, now) < FIRST_WORD_MS) {
          arrival.clock = { t: now, s: 0, rate: 1 };
          restage.current();
        }
        playWarSunArrival(timeOf(arrival.clock, 0));
      } else if (!arrival.short) {
        arrival.short = true;
        if (sceneMs(arrival.clock, now) < WAR_SUN.shortMs) arrival.clock = { t: now, s: WAR_SUN.shortMs, rate: 1 };
        restage.current();
      }
    });
    return () => {
      on = false;
      stopWarSunArrival();
    };
  }, [arrival]);

  useLayoutEffect(() => {
    const formation = formationRef.current;
    if (!arrival || !formation) return;
    const now = performance.now();
    const before = sceneMs(arrival.clock, now);
    if (rush && before < WAR_SUN.rushMs) {
      arrival.clock = { t: now, s: WAR_SUN.rushMs, rate: rush === "pick" ? PICK_RATE : 1 };
      if (!arrival.short) playWarSunArrival(now - WAR_SUN.rushMs);
    } else if (rush === "pick" && arrival.clock.rate === 1) {
      arrival.clock = { t: now, s: before, rate: PICK_RATE };
    }

    let undo: (() => void)[] = [];
    const stage = () => {
      undo.forEach((f) => f());
      undo = [];
      const { clock } = arrival;
      const t = performance.now();
      const s = sceneMs(clock, t);
      const field = formation.parentElement?.parentElement ?? null;
      let end = 0;
      const seek = (a: Animation, ms: number) => {
        // A start time, not a current time: a slow frame right after a roll must not hold the sun back.
        a.playbackRate = clock.rate;
        a.startTime = t - ms / clock.rate;
      };
      for (const id of ids) {
        const ship = formation.querySelector<HTMLElement>(`[data-ship-id="${CSS.escape(id)}"]`);
        const hull = ship?.querySelector<HTMLElement>("[data-hull]");
        const gate = gates.current.get(id);
        const front = fronts.current.get(id);
        if (!ship || !hull || !gate || !front) continue;
        const slot = hull.offsetWidth;
        const [at, here, home] = [placeIn(field, hull), placeIn(field, formation), hull.offsetHeight / 2];
        const center = { x: at.x + slot / 2, y: at.y + home };
        const room = align === "left" ? center.x : (field?.clientWidth ?? 0) - center.x;
        const distance = gateDistance(slot, room);
        const dir = align === "left" ? 1 : -1;
        const mouth = { x: center.x - dir * distance, y: center.y - SLOPE * distance };
        for (const part of [gate, front]) {
          part.style.left = `${mouth.x - here.x - formation.clientLeft}px`;
          part.style.top = `${mouth.y - here.y - formation.clientTop}px`;
          part.style.setProperty("--slot", `${slot}px`);
        }
        const radius = 0.85 * slot;
        const ahead = timeOf(clock, WAR_SUN.swellMs - PAINT_AHEAD_MS) - t;
        let unpaint: (() => void) | null = null;
        const brush = window.setTimeout(() => {
          unpaint = paintGate(gate, front, radius, dir, proto !== null);
        }, Math.max(0, ahead));
        undo.push(() => {
          window.clearTimeout(brush);
          unpaint?.();
        });

        const from = sunSeenMs;
        const rest = sunRestMs(slot, distance);
        flight?.expect(align, timeOf(clock, WAR_SUN.gunsMs));
        undo.push(() => flight?.expect(align, 0));
        end = Math.max(end, rest, WAR_SUN.shutMs + WAR_SUN.shutForMs);
        const n = Math.ceil((rest - from) / SAMPLE_MS);
        const move: Keyframe[] = [];
        const light: Keyframe[] = [];
        const brake: Keyframe[] = [];
        for (let i = 0; i <= n; i += 1) {
          const sun = sunAt(from + ((rest - from) * i) / n, slot, distance);
          move.push({
            translate: `${(dir * sun.x).toFixed(2)}px ${sun.y.toFixed(2)}px`,
            scale: sun.scale.toFixed(4),
          });
          light.push({ filter: `brightness(${sun.light.toFixed(3)})` });
          const flame = flameOf(sun.brake * 0.9);
          brake.push({ opacity: flame.opacity.toFixed(2), scale: `${flame.length.toFixed(2)} 1` });
        }
        const play = (el: Element | null | undefined, frames: Keyframe[], start: number, duration: number, fill: FillMode = "both") => {
          if (!el || typeof el.animate !== "function") return;
          const a = el.animate(frames, { duration, fill });
          seek(a, s - start);
          undo.push(() => a.cancel());
        };
        play(hull, move, from, rest - from);
        const sprite = ship.querySelector("[data-emerge]");
        play(sprite, light, from, rest - from);
        play(sprite, [{ opacity: 0 }, { opacity: 1 }], from, 220);
        play(ship.querySelector('[data-jet="bow"]'), brake, from, rest - from);
        // Hit points and name plate show once there is a ship above them.
        for (const label of ship.children) {
          if (label === hull || label.getAttribute("aria-hidden") === "true") continue;
          play(label, [{ opacity: 0 }, { opacity: 1 }], WAR_SUN.exitMs + 700, 900);
          play(label, move, from, rest - from);
        }
        // Its light falls on the nearest ships, from its side.
        const glow = proto ? "255 130 50" : "120 160 255";
        [...formation.querySelectorAll<HTMLElement>("[data-ship-id]")]
          .filter((el) => el !== ship && !ids.includes(el.dataset.shipId ?? ""))
          .map((el) => {
            const p = placeIn(field, el);
            const way = { x: mouth.x - p.x - el.offsetWidth / 2, y: mouth.y - p.y - el.offsetHeight / 2 };
            return { el, way, far: Math.hypot(way.x, way.y) };
          })
          .filter(({ far }) => far < slot * 5)
          .sort((a, b) => a.far - b.far)
          .slice(0, LIT)
          .forEach(({ el, way, far }) => {
            const k = 1 - far / (slot * 6);
            const lit = (share: number) => ({
              filter: `brightness(${(1 + 0.4 * k * share).toFixed(2)}) drop-shadow(${((5 * way.x) / far).toFixed(1)}px ${((5 * way.y) / far).toFixed(1)}px 5px rgb(${glow} / ${(k * share).toFixed(2)}))`,
            });
            const [on, off] = [WAR_SUN.openMs, WAR_SUN.shutMs + WAR_SUN.shutForMs];
            const at = (ms: number, share: number) => ({ ...lit(share), offset: (ms - on) / (off - on) });
            play(
              el.querySelector("[data-emerge]"),
              [at(on, 0), at(on + 1000, 0.6), at(WAR_SUN.exitMs, 1), at(WAR_SUN.shutMs, 0.7), at(off, 0)],
              on,
              off - on,
              "none",
            );
          });
        // The CSS entrances of the wormhole and of a Prototype War Sun run on the same clock.
        for (const root of [gate, front, ship]) {
          for (const a of root.getAnimations?.({ subtree: true }) ?? []) {
            if ("animationName" in a && a.effect?.getTiming().iterations !== Infinity) seek(a, s);
          }
        }
        flight?.setRide(ship, (time) => {
          const sun = sunAt(sceneMs(clock, time), slot, distance);
          return { f: sun.x, l: sun.y };
        });
        undo.push(() => flight?.setRide(ship, null));
        flight?.gate(align, mouth, timeOf(clock, WAR_SUN.swellMs), timeOf(clock, WAR_SUN.exitMs - 500), slot * 3);
      }
      const later = (ms: number, act: () => void) => {
        const wait = timeOf(clock, ms) - t;
        if (wait < 0) return;
        const timer = window.setTimeout(act, wait);
        undo.push(() => window.clearTimeout(timer));
      };
      if (arrival.short) later(WAR_SUN.openMs, () => playBattleSound("warSunEnter", { pan, gain: 0.5 }));
      if (proto) {
        // Prototype War Sun: the star forge ignites as it opens.
        later(WAR_SUN.openMs + 300, () => playBattleSound("explosionHeavy", { pan, heavy: true, gain: 0.45 }));
        later(WAR_SUN.exitMs, () => playBattleSound("sunfire", { pan, heavy: true, gain: 0.35 }));
      }
      const out = window.setTimeout(() => done.current(), Math.max(0, timeOf(clock, end + 200) - t));
      undo.push(() => window.clearTimeout(out));
    };
    restage.current = stage;
    stage();
    return () => undo.forEach((f) => f());
    // `ids` by value (`key`): the list is new with every render.
  }, [arrival, key, layout, flight, rush, align, proto, pan, formationRef]);

  if (!live) return null;
  const parts = [
    { list: gates, className: styles.gate, front: false },
    { list: fronts, className: styles.gateFront, front: true },
  ];
  return ids.flatMap((id) =>
    parts.map(({ list, className, front }) => (
      <span
        key={`${id}|${className}`}
        ref={(el) => {
          if (el) list.current.set(id, el);
          else list.current.delete(id);
        }}
        className={className}
        data-gate=""
        data-proto={proto ?? undefined}
        aria-hidden="true"
        style={
          {
            "--dir": align === "left" ? 1 : -1,
            "--tilt": `${TILT}rad`,
            "--swell": `${WAR_SUN.swellMs}ms`,
            "--bend-for": `${WAR_SUN.openMs + 1300 - WAR_SUN.swellMs}ms`,
            "--open": `${WAR_SUN.openMs}ms`,
            "--exit": `${WAR_SUN.exitMs}ms`,
            "--shut": `${WAR_SUN.shutMs}ms`,
            "--shut-for": `${WAR_SUN.shutForMs}ms`,
          } as CSSProperties
        }
      >
        <span className={styles.frame}>
          {!front && <canvas className={styles.lens} data-art="lens" />}
          <span className={styles.mouth}>
            <span className={styles.strain}>
              {!front && <canvas className={styles.art} data-art="well" />}
              {!front &&
                STREAMS.map((i) => (
                  <canvas key={i} className={styles.stream} data-art="stream" style={{ "--i": i } as CSSProperties} />
                ))}
              <canvas className={styles.art} data-art="rim" />
            </span>
          </span>
          {!front && <span className={styles.tear} />}
        </span>
      </span>
    )),
  );
}
