import {
  useEffect,
  useRef,
  useState,
  type CSSProperties,
  type ReactNode,
} from "react";
import type { Point } from "@/entities/data/types";
import {
  globeOutline,
  globeRadiusOf,
  type PlanetArt,
} from "@/entities/lookup/planetTileArt";
import { PlanetCutout, shapeClip } from "@/shared/ui/PlanetGlobe";
import { playBattleSound, type SoundName } from "@/domains/battle/battleSound";
import type { InvasionLogEntry } from "./useInvasion";
import styles from "./InvasionOverlay.module.css";

export { globeRadiusOf, type PlanetArt };

/**
 * Efekty okna inwazji (czysto wizualne, bez wpływu na stan):
 * - ``PlanetStage``: okrągła planeta (grafika wycięta z kafelka; bez niej gradienty wg typu), nad
 *   nią orbita ze statkami; kopuła Planetary Shield otacza glob (stoi / zapada się pod war sunem);
 * - ``StrikeLayer``: bombardowanie = ładowanie działa na okręcie → plazmowy pocisk z warkoczem →
 *   trafienie NA powierzchni (kula ognia przycięta do globu, rozświetlenie planety, fala, żar)
 *   oraz iskry i dym nad nią; pudło spala się w atmosferze. War sun: jedna gruba lanca.
 *   Space Cannon Defense to szybkie wyładowania jonowe z ziemi w górę.
 * Każda salwa sprząta po sobie: po zakończeniu warstwa znika z DOM (żadnych pozostałości).
 */

/** Rodzaj powierzchni globu z typu planety (dane: CULTURAL/HAZARDOUS/INDUSTRIAL/FACTION…). */
export function surfaceOf(type: string | undefined): string {
  const t = (type ?? "").toLowerCase();
  if (t.includes("cultur")) return "cultural";
  if (t.includes("hazard")) return "hazardous";
  if (t.includes("industr")) return "industrial";
  if (t.includes("frontier")) return "frontier";
  if (t.includes("faction")) return "faction";
  return "neutral";
}

/** Maksymalny odstęp elementów na orbicie (px). */
export const SHIP_GAP = 74;

/** Przesunięcie (px) n-tego z `count` elementów względem środka globu (zagęszcza tłum). */
export function shipDx(n: number, count: number): number {
  const gap = count > 1 ? Math.min(SHIP_GAP, 250 / (count - 1)) : 0;
  return (n - (count - 1) / 2) * gap;
}

/** Element orbity: statek bombardujący albo mała jednostka desantu (kapsuła). */
export type OrbitItem = {
  node: ReactNode;
  /** Stan kapsuły: drop (zrzut), hold (zawieszona w locie), dead (zestrzelona), land (ląduje). */
  state?: "drop" | "hold" | "dead" | "land";
};

/** Dolna krawędź globu (px od góry sceny): glob stoi na dole sceny, rośnie w górę. */
const GLOBE_FLOOR = 332;

/** How far below the edge of the surface a hit lies (px). */
const HIT_DEPTH = 6;
/** Room a hit needs on both sides (px): the tip of a mast is no target. */
const HIT_SIDE = 4;

/** Parts of the outline on the vertical line at `x`, from the top: [top, bottom]. */
function solidParts(outline: Point[], x: number): [number, number][] {
  const edges = outline
    .flatMap((p, n) => {
      const q = outline[(n + 1) % outline.length];
      if (p.x > x === q.x > x) return [];
      return [p.y + ((x - p.x) / (q.x - p.x)) * (q.y - p.y)];
    })
    .sort((a, b) => a - b);
  return edges.flatMap((top, n): [number, number][] =>
    n % 2 === 0 ? [[top, edges[n + 1]]] : [],
  );
}

/**
 * Surface of a planet that is not a sphere at `x` (px from the middle of the stage): the
 * highest part thick enough to be hit, or the nearest such place when there is none at `x`.
 * `side` is the room it needs on both sides (px). `y` is its height (px from the top of the
 * stage).
 */
function shapeSurface(
  x: number,
  globeR: number,
  outline: Point[],
  side: number,
): { ax: number; y: number } {
  const covers = (px: number, py: number) =>
    solidParts(outline, px).some(([top, bottom]) => top <= py && py <= bottom);
  const surfaceAt = (at: number) =>
    solidParts(outline, at).find(
      ([top, bottom]) =>
        bottom - top >= 2 * HIT_DEPTH &&
        covers(at - side, top + HIT_DEPTH) &&
        covers(at + side, top + HIT_DEPTH),
    )?.[0];
  for (let step = 0; step <= Math.abs(x) + globeR; step++) {
    for (const ax of [x - step, x + step]) {
      const top = surfaceAt(globeR + ax);
      if (top !== undefined) return { ax, y: GLOBE_FLOOR - 2 * globeR + top };
    }
  }
  return { ax: 0, y: GLOBE_FLOOR - globeR };
}

/** `shapeSurface` for a shot: kept off the outermost edge, as on a round globe. */
function shapeTarget(
  x: number,
  globeR: number,
  outline: Point[],
): { ax: number; y: number } {
  const xs = outline.map((p) => p.x - globeR);
  const left = Math.min(...xs);
  const right = Math.max(...xs);
  const inset = Math.min(18, (right - left) / 4);
  const inside = Math.max(left + inset, Math.min(right - inset, x));
  return shapeSurface(inside, globeR, outline, HIT_SIDE);
}

/** Height at which a pod vanishes on a surface `y` px from the top of the stage. */
const landY = (y: number) => `${y + 11}px`;

/** Zmienne CSS geometrii globu (rozmiar, góra, wysokość lądowania kapsuł). */
function globeVars(globeR: number): CSSProperties {
  return {
    "--globe-r": `${globeR}px`,
    "--globe-top": `${GLOBE_FLOOR - 2 * globeR}px`,
    "--land-y": landY(GLOBE_FLOOR - 2 * globeR),
  } as CSSProperties;
}

/**
 * Dźwięki kapsuł desantu: świst spadania i uderzenie o powierzchnię, gdy kapsuły zaczynają
 * opadać (`drop`, 2,6 s w CSS) albo lądują po obronie (`land`, 1,8 s); zestrzelone (`dead`)
 * wybuchają w `StrikeLayer`.
 */
function usePodSounds(ships: OrbitItem[]): void {
  const drop = ships.filter((s) => s.state === "drop").length;
  const land = ships.filter((s) => s.state === "land").length;
  useEffect(() => {
    if (drop + land === 0) return;
    const fall = drop > 0 ? 2350 : 1600;
    const timers = [
      window.setTimeout(() => playBattleSound("dropPod", { gain: 0.6 }), 0),
      window.setTimeout(() => playBattleSound("podLand", { gain: 0.8 }), fall),
    ];
    return () => timers.forEach((t) => window.clearTimeout(t));
  }, [drop, land]);
}

/**
 * Scena planety: orbita ze statkami (``children``), okrągły glob z kopułą tarczy i warstwa
 * salwy. Powierzchnia to grafika planety wycięta z jej kafelka; bez niej - gradienty CSS
 * dobierane po typie planety.
 */
export function PlanetStage({
  surface,
  art,
  globeR,
  shielded,
  collapsed,
  ships,
  children,
  strike,
}: {
  surface: string;
  art?: PlanetArt | null;
  /** Promień globu (``globeRadiusOf``) - ten sam musi dostać ``StrikeLayer``. */
  globeR: number;
  shielded: boolean;
  collapsed: boolean;
  ships: OrbitItem[];
  children?: ReactNode;
  strike: ReactNode;
}) {
  usePodSounds(ships);
  const outline = globeOutline(art, globeR);
  return (
    <div className={styles.orbitFrame}>
    <div className={styles.stage} style={globeVars(globeR)}>
      <div className={styles.orbitRow} aria-label="Ships in orbit">
        {ships.map((ship, n) => {
          const dx = shipDx(n, ships.length);
          return (
            <span
              key={n}
              className={styles.orbitShip}
              data-state={ship.state}
              style={
                {
                  "--dx": `${dx}px`,
                  "--k": n,
                  // A shape has no common top: every pod lands on the surface below it.
                  ...(outline && {
                    "--land-y": landY(shapeSurface(dx, globeR, outline, 0).y),
                  }),
                } as CSSProperties
              }
            >
              {ship.node}
            </span>
          );
        })}
      </div>
      <div
        className={styles.globe}
        data-surface={surface}
        // The round halo belongs to a globe; a shape carries its own glow.
        style={art?.outline && { boxShadow: "none" }}
      >
        {art ? (
          <PlanetCutout
            art={art}
            globeR={globeR}
            surfaceClassName={styles.globeSurface}
            shadeClassName={styles.globeShade}
          />
        ) : (
          <>
            <div className={styles.globeSurface} />
            <div className={styles.globeShade} />
          </>
        )}
        {(shielded || collapsed) && (
          <div
            className={styles.dome}
            data-state={shielded ? "up" : "down"}
            aria-hidden="true"
          />
        )}
        {children}
      </div>
      {strike}
    </div>
    </div>
  );
}

/** Jedno zaplanowane odtworzenie dźwięku salwy (ms od startu warstwy). */
export type StrikeSound = {
  ms: number;
  name: SoundName;
  gain: number;
  heavy?: boolean;
};

/** Najwięcej dźwięków jednej salwy — duże bombardowanie nie zamienia się w ścianę hałasu. */
const MAX_STRIKE_SOUNDS = 14;

/**
 * Dźwięki salwy zsynchronizowane z animacją: bombardowanie = wystrzał z okrętu i wybuch na
 * powierzchni (pudło gaśnie cicho w atmosferze), war sun = lanca; Space Cannon Defense =
 * wyładowanie z ziemi i wybuch zestrzelonej kapsuły. Czasy jak w CSS / ``StrikeLayer``.
 */
export function strikeSounds(
  entry: InvasionLogEntry,
  from: "orbit" | "ground",
  lead: number,
): StrikeSound[] {
  const bolts = entry.rolls.flatMap((r) =>
    r.dice.map((d) => ({ hit: d >= r.hitsOn, sun: r.baseType === "warsun" })),
  );
  const out = bolts.flatMap((b, n): StrikeSound[] => {
    if (from === "ground") {
      const t = lead + n * STAGGER_GROUND;
      const fire: StrikeSound = { ms: t, name: "plasma", gain: 0.45 };
      return b.hit
        ? [fire, { ms: t + FLAK_BURST_MS, name: "explosion", gain: 0.7 }]
        : [fire];
    }
    const t = lead + n * STAGGER_ORBIT;
    if (b.sun) {
      const fire: StrikeSound = { ms: t, name: "sunfire", gain: 0.9 };
      return b.hit
        ? [fire, { ms: t + LANCE_MS, name: "groundBlast", gain: 1, heavy: true }]
        : [fire];
    }
    return [
      { ms: t, name: "plasma", gain: 0.5 },
      b.hit
        ? { ms: t + FLIGHT_MS, name: "groundBlast", gain: 0.85 }
        : { ms: t + FIZZLE_MS, name: "flak", gain: 0.25 },
    ];
  });
  return out.sort((a, b) => a.ms - b.ms).slice(0, MAX_STRIKE_SOUNDS);
}

/** Wybuch flaku na kapsule: tyle ms po strzale (`flakBurst` w CSS). */
const FLAK_BURST_MS = 780;

/** Pseudolosowa, ale stała wartość (0..1) z numeru pocisku. */
function spread(n: number, salt: number): number {
  const h = Math.sin(n * 12.9898 + salt * 78.233) * 43758.5453;
  return h - Math.floor(h);
}

/**
 * Strzał Space Cannon Defense: smuga leci z powierzchni PROSTO W SPADAJĄCĄ KAPSUŁĘ (kąt i długość
 * liczone od działa do kapsuły); trafienie kończy się błyskiem flaku na kapsule, pudło mija ją.
 */
function FlakShot({
  n,
  targetDx,
  shooterDx,
  groundY,
}: {
  n: number;
  targetDx: number;
  shooterDx: number;
  /** Wysokość (px od góry sceny), z której strzela działo na powierzchni. */
  groundY: number;
}) {
  const vx = targetDx - shooterDx;
  const vy = groundY - POD_Y;
  const len = Math.hypot(vx, vy);
  const angle = (Math.atan2(vx, vy) * 180) / Math.PI;
  return (
    <>
      <i
        className={styles.flak}
        style={
          {
            "--sx": `${shooterDx - targetDx}px`,
            "--sy": `${groundY}px`,
            "--ang": `${angle}deg`,
            "--len": `${len}px`,
          } as CSSProperties
        }
      >
        <i />
      </i>
      <i
        className={styles.flakBurst}
        style={
          {
            "--by": `${POD_Y}px`,
            "--bx": `${(spread(n, 11) - 0.5) * 8}px`,
          } as CSSProperties
        }
      />
    </>
  );
}

/** Wylot działa: dolny koniec pocisku w chwili wystrzału (tuż pod okrętem). */
const SHELL_TIP_Y = 74;
/** Wysokość atmosfery nad powierzchnią (px) - tu spala się pocisk, który spudłował. */
const ATMOSPHERE = 14;

/**
 * Tor pocisku bombardowania: z okrętu (przesunięcie `x` od środka sceny) PROSTO w punkt na
 * górnej połowie globu. Okręty poza obrysem globu celują w jego skraj, więc pocisk nigdy nie
 * przelatuje obok planety. `lift` > 0 kończy tor nad powierzchnią (pudło w atmosferze).
 * Planeta o własnym kształcie (`outline`): cel leży na jej obrysie, nie na okręgu.
 * Zwraca przesunięcie (`tx`,`ty`), obrót (`ang`), punkt końca (`ax`,`iy`) i długość toru.
 */
export function shellPath(
  x: number,
  globeR: number,
  lift = 0,
  outline?: Point[],
): {
  tx: number;
  ty: number;
  ang: number;
  ax: number;
  iy: number;
  len: number;
} {
  const cy = GLOBE_FLOOR - globeR;
  const shape = outline && shapeTarget(x, globeR, outline);
  const ax = shape?.ax ?? Math.max(-globeR + 18, Math.min(globeR - 18, x));
  const r = globeR + lift;
  const surface = shape ? shape.y - lift : cy - Math.sqrt(r ** 2 - ax ** 2);
  const iy = surface + (lift > 0 ? 0 : HIT_DEPTH);
  const tx = ax - x;
  const ty = iy - SHELL_TIP_Y;
  return {
    tx,
    ty,
    ax,
    iy,
    ang: -(Math.atan2(tx, ty) * 180) / Math.PI,
    len: Math.hypot(tx, ty),
  };
}

/** Odłamki nad trafieniem: kąty (stopnie, 0 = w górę) - rozprysk tylko od powierzchni. */
const DEBRIS_ANGLES = [-62, -34, -12, 14, 38, 66];

/** Lot pocisku: ładowanie działa + przelot do powierzchni (ms) - musi zgadzać się z CSS. */
const FLIGHT_MS = 760;
/** Pudło: pocisk gaśnie w atmosferze wcześniej, niż doleciałby do powierzchni. */
const FIZZLE_MS = 680;
/** War sun: wiązka sięga planety po tylu ms od startu (ładowanie kuli). */
const LANCE_MS = 420;

/** Najdłuższa animacja salwy (ms) - po tym czasie warstwa jest zdejmowana z DOM. */
const BOMBARD_MS = 3200;
const DEFENSE_MS = 2800;
/** Odstęp między kolejnymi strzałami salwy (ms): bombardowanie to seria, SCD rzadsze strzały. */
const STAGGER_ORBIT = 220;
const STAGGER_GROUND = 380;
/** Wysokość (px od góry sceny), na której stoją kapsuły w locie (Space Cannon Defense). */
const POD_Y = 105;
/** Pociski w jednej serii ze statku: pierwszy pełny, drugi mniejszy (dobicie). */
const ROUNDS = 2;

/** Pojedynczy pocisk salwy z policzonym torem i chwilą wystrzału. */
type Round = {
  key: string;
  hit: boolean;
  sun: boolean;
  /** Promień globu, w który leci pocisk (px). */
  globeR: number;
  /** Okręt-źródło (px od środka sceny). */
  dx: number;
  /** Rozrzut wylotu względem okrętu (px). */
  rx: number;
  /** Chwila wystrzału (ms od startu warstwy). */
  t: number;
  /** Skala efektów trafienia (pierwszy pocisk serii 1, dobicie mniej). */
  size: number;
  path: ReturnType<typeof shellPath>;
};

function vars(v: Record<string, string | number>): CSSProperties {
  return v as CSSProperties;
}

/** Chwila, w której pocisk/wiązka dociera do celu (ms od startu warstwy). */
function arrival(r: Round): number {
  if (r.sun) return r.t + LANCE_MS;
  return r.t + (r.hit ? FLIGHT_MS : FIZZLE_MS);
}

/** Pocisk z okrętu: ładowanie i błysk wylotu na okręcie + plazmowy ładunek lecący po torze. */
function Shell({ r }: { r: Round }) {
  const p = r.path;
  return (
    <span
      className={styles.round}
      data-hit={r.hit || undefined}
      style={vars({
        "--dx": `${r.dx + r.rx}px`,
        "--t": `${r.t}ms`,
        "--tx": `${p.tx}px`,
        "--ty": `${p.ty}px`,
        "--ang": `${p.ang}deg`,
        "--k": r.size,
      })}
    >
      <i className={styles.charge} />
      <i className={styles.shell} />
    </span>
  );
}

/** Lanca war suna: kula ładowania na okręcie i gruba wiązka do punktu na planecie. */
function SunLance({ r }: { r: Round }) {
  const p = r.path;
  return (
    <span
      className={styles.round}
      data-hit={r.hit || undefined}
      data-sun
      style={vars({
        "--dx": `${r.dx}px`,
        "--t": `${r.t}ms`,
        "--ang": `${p.ang}deg`,
        "--len": `${p.len + (r.hit ? 4 : 0)}px`,
      })}
    >
      <i className={styles.sunCharge} />
      <i className={styles.sunBeam} />
    </span>
  );
}

/**
 * Skutek trafienia NA planecie (warstwa przycięta do globu): rozświetlenie półkuli,
 * kula ognia, płaska fala uderzeniowa i stygnący żar. Wszystko wygasa do zera.
 */
function SurfaceHit({ r }: { r: Round }) {
  return (
    <i
      className={styles.surfaceHit}
      data-sun={r.sun || undefined}
      style={vars({
        "--x": `${r.globeR + r.path.ax}px`,
        "--y": `${r.path.iy - (GLOBE_FLOOR - 2 * r.globeR)}px`,
        "--hit": `${arrival(r)}ms`,
        "--k": r.size,
      })}
    >
      <i className={styles.lightUp} />
      <i className={styles.scorch} />
      <i className={styles.shock} />
      <i className={styles.fireball} />
    </i>
  );
}

/** Skutek nad planetą: błysk, odłamki i dym (trafienie) albo rozbłysk w atmosferze (pudło). */
function AirFx({ r, n }: { r: Round; n: number }) {
  return (
    <i
      className={styles.airFx}
      data-hit={r.hit || undefined}
      data-sun={r.sun || undefined}
      style={vars({
        "--x": `${r.path.ax}px`,
        "--y": `${r.path.iy}px`,
        "--hit": `${arrival(r)}ms`,
        "--k": r.size,
        // Odłamki i dym odchylają się od pionu tak jak normalna powierzchni w punkcie trafienia.
        "--tilt": `${(Math.asin(r.path.ax / r.globeR) * 180) / Math.PI}deg`,
      })}
    >
      <i className={styles.flash} />
      {r.hit && (
        <>
          {DEBRIS_ANGLES.map((a, k) => (
            <i
              key={a}
              className={styles.debris}
              style={vars({
                "--a": `${a + (spread(n, 20 + k) - 0.5) * 16}deg`,
                "--d": `${(20 + spread(n, 30 + k) * 22) * (r.sun ? 1.6 : 1)}px`,
              })}
            />
          ))}
          <i className={styles.smoke} />
        </>
      )}
    </i>
  );
}

/**
 * Pokazuje salwę tylko dla wpisu dziennika, który POJAWIŁ SIĘ po zamontowaniu karty
 * (otwarcie okna nie odtwarza starych strzałów), a po jej końcu zdejmuje się sama.
 */
export function StrikeLayer({
  entry,
  entryId,
  from,
  shipCount,
  startMs,
  globeR,
  art,
}: {
  entry: InvasionLogEntry | undefined;
  /** Numer wpisu w dzienniku (rośnie z każdym rozstrzygnięciem). */
  entryId: number;
  /** Salwa rusza dopiero po tylu ms (czas na wylądowanie rzuconych kości). */
  startMs: number;
  from: "orbit" | "ground";
  /** Ile statków stoi na orbicie (źródła ostrzału); 0 = pociski z losowych punktów. */
  shipCount: number;
  /** Promień globu na scenie (``globeRadiusOf``), ten sam co w ``PlanetStage``. */
  globeR: number;
  /** Grafika planety, ta sama co w ``PlanetStage``: strzały trafiają w jej kształt. */
  art?: PlanetArt | null;
}) {
  const initial = useRef(entryId);
  const [finished, setFinished] = useState(-1);
  const fresh = !!entry && !entry.passed && entryId !== initial.current;
  // Opóźnienie salwy zamrażamy przy pierwszym renderze świeżego wpisu: późniejsze zmiany
  // propsa nie mogą przestawić trwających animacji.
  const frozen = useRef<{ id: number; ms: number } | null>(null);
  if (fresh && frozen.current?.id !== entryId) {
    frozen.current = { id: entryId, ms: startMs };
  }
  const lead = fresh && frozen.current ? frozen.current.ms : 0;
  const bolts = fresh
    ? entry.rolls.flatMap((r, ri) => {
        const offset = entry.rolls.slice(0, ri).reduce((n, x) => n + x.count, 0);
        return r.dice.map((d, di) => ({
          hit: d >= r.hitsOn,
          id: `${ri}-${di}`,
          sun: r.baseType === "warsun",
          ship: offset + (di % Math.max(1, r.count)),
        }));
      })
    : [];
  const stagger = from === "orbit" ? STAGGER_ORBIT : STAGGER_GROUND;
  const total =
    (from === "orbit" ? BOMBARD_MS : DEFENSE_MS) + bolts.length * stagger + lead;
  useEffect(() => {
    if (!fresh) return;
    const t = window.setTimeout(() => setFinished(entryId), total);
    return () => window.clearTimeout(t);
  }, [fresh, entryId, total]);
  // Dźwięki salwy — raz na świeży wpis dziennika (bez zależności od zmieniających się propsów).
  const plan = useRef<{ id: number; sounds: StrikeSound[] } | null>(null);
  if (fresh && entry && plan.current?.id !== entryId) {
    plan.current = { id: entryId, sounds: strikeSounds(entry, from, lead) };
  }
  useEffect(() => {
    const sounds = plan.current?.id === entryId ? plan.current.sounds : [];
    if (!fresh || sounds.length === 0) return;
    const pan = from === "orbit" ? 0 : 0.2;
    const timers = sounds.map((s) =>
      window.setTimeout(
        () => playBattleSound(s.name, { pan, gain: s.gain, heavy: s.heavy }),
        s.ms,
      ),
    );
    return () => timers.forEach((t) => window.clearTimeout(t));
  }, [fresh, entryId, from]);

  if (!fresh || finished === entryId) return null;

  const outline = globeOutline(art, globeR);
  const sourceX = (ship: number, n: number) =>
    shipCount > 0 ? shipDx(ship, shipCount) : (spread(n, 1) - 0.5) * 120;

  if (from === "orbit") {
    const rounds = bolts.flatMap((b, n): Round[] => {
      const dx = sourceX(b.ship, n);
      const t0 = lead + n * stagger;
      const lift = b.hit ? 0 : ATMOSPHERE;
      if (b.sun) {
        return [
          { key: b.id, hit: b.hit, sun: true, globeR, dx, rx: 0, t: t0, size: 1, path: shellPath(dx, globeR, lift, outline) },
        ];
      }
      return Array.from({ length: ROUNDS }, (_, r) => {
        const rx = (spread(n, 5 + r) - 0.5) * 30;
        return {
          key: `${b.id}-${r}`,
          hit: b.hit,
          sun: false,
          globeR,
          dx,
          rx,
          t: t0 + r * 150 + spread(n, 3 + r) * 60,
          size: r === 0 ? 1 : 0.6,
          path: shellPath(dx + rx * 1.8, globeR, lift, outline),
        };
      });
    });
    return (
      <div
        className={styles.strikes}
        data-from="orbit"
        data-hits={bolts.some((b) => b.hit) || undefined}
        aria-hidden="true"
      >
        {rounds.map((r) =>
          r.sun ? <SunLance key={r.key} r={r} /> : <Shell key={r.key} r={r} />,
        )}
        <div className={styles.surfaceFx} style={shapeClip(outline)}>
          {rounds
            .filter((r) => r.hit)
            .map((r) => (
              <SurfaceHit key={r.key} r={r} />
            ))}
        </div>
        {rounds.map((r, n) => (
          <AirFx key={r.key} r={r} n={n} />
        ))}
      </div>
    );
  }

  return (
    <div
      className={styles.strikes}
      data-from="ground"
      data-hits={bolts.some((b) => b.hit) || undefined}
      aria-hidden="true"
    >
      {bolts.map((b, n) => {
        const dx = sourceX(n % Math.max(1, shipCount), n);
        const gunDx = (spread(n, 9) - 0.5) * 150;
        const gun = outline && shapeTarget(gunDx, globeR, outline);
        return (
          <span
            key={b.id}
            className={styles.strike}
            data-hit={b.hit || undefined}
            style={vars({
              "--dx": `${dx}px`,
              "--delay": `${lead + n * stagger}ms`,
            })}
          >
            <FlakShot
              n={n}
              targetDx={dx}
              shooterDx={gun?.ax ?? gunDx}
              groundY={gun ? gun.y + HIT_DEPTH : GLOBE_FLOOR - globeR * 1.5}
            />
          </span>
        );
      })}
    </div>
  );
}
