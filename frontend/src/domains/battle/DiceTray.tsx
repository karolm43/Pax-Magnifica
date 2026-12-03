import {
  useEffect,
  useLayoutEffect,
  useRef,
  useState,
  type CSSProperties,
} from "react";
import { playBattleSound } from "./battleSound";
import { prefersReducedMotion } from "@/shared/motion/motionPolicy";
import {
  CONTACTS,
  DIE_MS,
  countDice,
  diceLandMs,
  dieState,
  planDice,
  trayHoldMs,
  type Die,
  type DiceGroup,
} from "./diceRoll";
import { faceOf } from "./dieGeometry";
import { DicePainter, GLOW_PULSE_MS } from "./dicePainter";
import styles from "./BattleOverlay.module.css";

/**
 * Fizyczny rzut kośćmi d10 na stół pola bitwy (czysta prezentacja — wartości z silnika).
 *
 * Każda kostka to prawdziwa bryła 3D (10 ścianek, oświetlenie liczone w każdej klatce), rysowana
 * na jednym wspólnym płótnie (``dicePainter``). Wpada
 * na stół z krawędzi ekranu albo z puli (gdy gracz przytrzymał „Roll"), obraca się, odbija
 * trzy razy od blatu (coraz niżej, z cieniem) i układa ścianką z wynikiem do góry. Salwa
 * rusza dopiero po wylądowaniu ostatniej kostki (``Volley.diceMs``).
 */

/** Rzut do pokazania na stole: kości obu stron i moment, w którym wszystkie już leżą. */
export type DiceRollSpec = {
  id: number;
  rolls: { left: DiceGroup[]; right: DiceGroup[] };
  diceMs: number;
  /** Wall-clock start (``Date.now()``) to anchor the animation to; absent = starts on mount. */
  startedAt?: number;
};

/** Stół z kośćmi dla jednej salwy (znika sam po odczytaniu rzutu). */
export function DiceTray({
  volley,
  fromPool,
  pool,
  solo = false,
  beforeVolley = false,
}: {
  volley: DiceRollSpec;
  /** Ships fire right after this roll: many dice must not hide them (`trayHoldMs`). */
  beforeVolley?: boolean;
  /** Rzuca jedna strona: kostki lądują pośrodku. */
  solo?: boolean;
  /** Rzut po przytrzymaniu „Roll": kostki startują z puli, nie z krawędzi ekranu. */
  fromPool: boolean;
  /** Liczba kostek w puli każdej strony (układ startowy). */
  pool: { left: number; right: number };
}) {
  const trayRef = useRef<HTMLDivElement>(null);
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const [dice, setDice] = useState<Die[]>([]);
  const [gone, setGone] = useState(false);
  const count = countDice(volley.rolls.left) + countDice(volley.rolls.right);
  const holdMs = trayHoldMs(volley.diceMs, count, beforeVolley);

  useLayoutEffect(() => {
    const tray = trayRef.current;
    if (!tray) return;
    setDice(
      planDice({
        left: volley.rolls.left,
        right: volley.rolls.right,
        width: tray.clientWidth,
        height: tray.clientHeight,
        seed: volley.id,
        fromPool,
        pool,
        solo,
      }),
    );
    // Plan liczymy raz na salwę.
  }, [volley.id]);

  // Pętla animacji: pozycja, obrót i oświetlenie każdej kostki w każdej klatce.
  useLayoutEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas || dice.length === 0) return;
    const painter = DicePainter.on(canvas, Math.max(...dice.map((d) => d.size)));
    if (!painter) return;
    const faces = dice.map((d) => faceOf(d.value));
    /** Draws the table `t` ms after the throw; true = something is still moving. */
    const paint = (t: number, still = false): boolean => {
      let alive = false;
      painter.clear();
      dice.forEach((die, i) => {
        const age = t - die.delayMs;
        const pose = dieState(die, age);
        if (pose.settled) {
          painter.resting(die.id, die.side, pose, die.size, faces[i], die.hit, still ? GLOW_PULSE_MS : age - DIE_MS);
        } else {
          alive = true;
          painter.flying(die.side, pose, die.size, faces[i]);
        }
      });
      return alive;
    };
    if (prefersReducedMotion()) {
      // Landed, the glow of the hits at full strength (the start of a breath).
      const still = () => void paint(diceLandMs(dice.length, dice.length), true);
      still();
      return painter.whenFontReady(still);
    }
    // Anchor to the roll's own start: render lag or a throttled background tab makes the dice
    // skip ahead instead of landing after the result (timed from the same start) is revealed.
    const late = volley.startedAt ? Math.max(0, Date.now() - volley.startedAt) : 0;
    const t0 = performance.now() - late;
    let alive = paint(late);
    let painted = performance.now();
    const glows = dice.some((d) => d.hit);
    let raf = 0;
    const frame = (now: number) => {
      // At rest only the glow of the hits breathes - slowly, half the frames are enough.
      if (alive || now - painted > 30) {
        alive = paint(now - t0);
        painted = now;
      }
      if (alive || glows) raf = requestAnimationFrame(frame);
    };
    raf = requestAnimationFrame(frame);
    const forget = painter.whenFontReady(() => void paint(performance.now() - t0));
    return () => {
      forget();
      cancelAnimationFrame(raf);
    };
  }, [dice]);

  // Dźwięk: grzechot przy rzucie każdej strony i stuknięcia przy kolejnych odbiciach.
  useEffect(() => {
    const tray = trayRef.current;
    if (dice.length === 0 || !tray) return;
    const width = tray.clientWidth || 1;
    const timers: number[] = [];
    const later = (ms: number, fn: () => void) =>
      timers.push(window.setTimeout(fn, ms));
    for (const side of ["left", "right"] as const) {
      const first = dice.find((d) => d.side === side);
      if (first) {
        later(first.delayMs, () =>
          playBattleSound("diceThrow", {
            pan: side === "left" ? -0.5 : 0.5,
            gain: 0.7,
          }),
        );
      }
    }
    dice.forEach((die, i) => {
      die.hops.forEach((p, k) => {
        // Stuknięcia: pierwsze odbicie większości kostek, kolejne tylko kilku (nie ściana hałasu).
        if (!((k === 0 && i < 9) || (k > 0 && i < 4))) return;
        later(die.delayMs + CONTACTS[k] * DIE_MS, () =>
          playBattleSound("diceClack", {
            pan: Math.max(-0.8, Math.min(0.8, (p.x / width - 0.5) * 1.4)),
            gain: [0.9, 0.55, 0.32][k],
          }),
        );
      });
    });
    return () => timers.forEach((t) => window.clearTimeout(t));
  }, [dice]);

  useEffect(() => {
    const t = window.setTimeout(() => setGone(true), holdMs + 600);
    return () => window.clearTimeout(t);
  }, [holdMs]);

  if (gone) return null;
  return (
    <div
      ref={trayRef}
      className={styles.diceTray}
      style={{ "--fade": `${holdMs}ms` } as CSSProperties}
      aria-hidden="true"
    >
      <canvas ref={canvasRef} className={styles.diceCanvas} />
    </div>
  );
}
