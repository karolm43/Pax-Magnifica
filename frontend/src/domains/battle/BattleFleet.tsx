import { GalvanizedIcon } from "@/shared/ui/GalvanizedIcon/GalvanizedIcon";
import {
  useCallback,
  useEffect,
  useLayoutEffect,
  useRef,
  useState,
  type CSSProperties,
} from "react";
import { useGameData } from "@/state/useGameContext";
import { HAND_DOCK_CLEAR } from "@/domains/game-shell/components/BottomHandDock/useHandDockClear";
import {
  clientRectToLayoutRect,
  clientToLayoutPx,
  getUiScale,
  UI_SCALE_EVENT,
  type LayoutRect,
} from "@/utils/layoutViewport";
import { BattleUnitHover } from "./BattleUnitHover";
import type { Box } from "./hoverPlacement";
import { lookupUnit } from "@/entities/lookup/units";
import {
  advancedCarrierLevel,
  cruiserLookOf,
  crystalFighterLevel,
  destroyerLookOf,
  exotriremeLevel,
  infantryLookOf,
  protoWarSunLevel,
  titanLookOf,
  resolveFactionUnit,
  superDreadnoughtLevel,
  type FactionUnit,
} from "@/shared/ui/Unit/factionUnit";
import { playBattleSound, preloadBattleSounds } from "./battleSound";
import {
  allowSound,
  groundKindOf,
  scheduleGroundDeathSounds,
} from "./GroundDeathFx";
import { heavyDeathClassOf, heavyDeathOf, scheduleHeavyDeathSounds } from "./deaths";
import { HeavyDeath } from "./deaths/HeavyDeathLayers";
import { IconShieldHalfFilled, IconSkull } from "@tabler/icons-react";
import { Unit } from "@/shared/ui/Unit";
import { isRelicUnit } from "@/shared/ui/Unit/unitSprites";
import { CircularFactionIcon } from "@/shared/ui/CircularFactionIcon";
import type { BattleSide } from "@/api/useBoardEditor";
import type { Mark, ShipEntity } from "./battleAssign";
import type { ShipView } from "./useBattleFx";
import { tableUnder, type FlightDirector } from "./flightDirector";
import styles from "./BattleOverlay.module.css";
import galvanizeFx from "./galvanizeFx.module.css";
import tyrantFx from "./TyrantLament.module.css";
import { galvanizeEmblem } from "./galvanizeFx";
import { ENGINES, battleScaleOf, engineLengthFactor } from "@/shared/ui/Unit/engines";
import { prefersReducedMotion } from "@/shared/motion/motionPolicy";
import {
  ARC,
  hullRatio,
  planFormation,
  type FormationBox,
  ranks,
  shipSize,
  SPRITE_RATIO,
  wingRank,
  type RankPlan,
} from "./formationLayout";
import { arriveSoundMs, entryTimes, HEAVY_FLY_MS, isHeavy, type EntryShip, type EntryTimes } from "./fleetEntry";
import { useWarSunArrival, type SunArrival } from "./WarSunArrival";
import type { Sides } from "./flightMath";
import { WAR_SUN } from "./warSunEntry";

/** Deterministyczne odchylenie (−max..max) z id okrętu — szyk nie stoi w idealnej linii. */
function jitter(id: string, salt: number, max: number): number {
  let h = salt * 2654435761;
  for (let i = 0; i < id.length; i++) h = (h * 31 + id.charCodeAt(i)) >>> 0;
  return Math.round(((h % 1000) / 1000 - 0.5) * 2 * max);
}


/** Jednostki „ciężkie": inne dźwięki, grubsze działa, specjalna aura (war sun, flagowiec). */
const HEAVY = new Set(["ws", "fs", "dn"]);

const NO_SUNS: string[] = [];

type UnitTag = { kind: "flagship" | "faction"; name: string };

/** „Życie" egzemplarza: 2 punkty (Sustain gotowy), 1 (uszkodzony/zwykły). */
function hpPips(ship: ShipEntity): { full: number; total: number } {
  if (ship.unit.sustain) return { full: ship.damaged ? 1 : 2, total: 2 };
  return { full: 1, total: 1 };
}

/** Stała faza dryfu okrętu (0–1) z jego id — nie zależy od miejsca w szeregu. */
function phaseOf(id: string): number {
  return (jitter(id, 3, 500) + 500) / 1000;
}

/*
 * Wlot floty gra RAZ na bitwę — także gdy okno schowano („Hide") i otwarto ponownie, co
 * montuje pole od nowa. Klucz = system + rodzaj + planeta + strona; czyszczone po walce.
 * Trzymamy CHWILĘ STARTU wlotu (nie samą flagę): ponowny montaż (StrictMode, Hide) dokańcza
 * pozostały czas, zamiast zostawić formację na zawsze „w trakcie wlotu" — wtedy każda zmiana
 * animacji okrętu (trafienie, celowanie) odpalała `fleetFly` od nowa i flota wlatywała znowu.
 */
const ENTRY_START = new Map<string, Arrival>();
type Arrival = {
  at: number;
  times: EntryTimes;
  /** The clock of the war sun: it comes much later than its fleet (`warSunEntry.ts`). */
  sun: SunArrival;
  /** When the window was closed or hidden; null = it is open. */
  left: number | null;
  /** Over for good: a mount that finds it so never plays any of it again, however quickly it comes. */
  done: boolean;
};
const arrivalOf = (at: number, times: EntryTimes, done = false): Arrival => ({
  at,
  times,
  sun: { zero: at },
  left: null,
  done,
});
const NO_FLIGHT: EntryTimes = { of: new Map(), landMs: null, enterMs: 0, empty: true };

/** Arrivals already seen in this browser tab: a reload finds the fleets in formation. */
const SEEN_KEY = "battle:arrived";
function seenArrivals(): string[] {
  try {
    return JSON.parse(sessionStorage.getItem(SEEN_KEY) ?? "[]") as string[];
  } catch {
    return [];
  }
}
for (const key of seenArrivals()) ENTRY_START.set(key, arrivalOf(0, NO_FLIGHT, true));

/** The window is built when so many frames in a row were short; at the latest after `START_BY_MS`. */
const CALM_FRAMES = 3;
const CALM_FRAME_MS = 40;
const START_BY_MS = 1500;
/** The fleet sets out this long after that, when its first flights are laid. */
const START_LEAD_MS = 200;

/** Closed for this long = the window was hidden and opened again; shorter is React's double mount. */
const REOPENED_MS = 300;

/** The window was hidden, during the arrival or after it, or the page was loaded again: the fleet stands in formation. */
function entryDone(key: string, now: number): boolean {
  const known = ENTRY_START.get(key);
  return !!known && (known.done || (known.left !== null && now - known.left >= REOPENED_MS));
}

/** Po zakończeniu walki kolejna bitwa w tym samym miejscu znów ma wlot floty. */
export function resetFleetEntries(): void {
  ENTRY_START.clear();
  sessionStorage.removeItem(SEEN_KEY);
}

/**
 * Free area of the formation (px, without padding) - `planFormation` sizes the ships from it.
 * The unit table below shrinks when a unit type is lost, so the area changes during a battle.
 */
function useFormationBox() {
  const formationRef = useRef<HTMLDivElement>(null);
  const [box, setBox] = useState<FormationBox | null>(null);
  useLayoutEffect(() => {
    const el = formationRef.current;
    if (!el) return;
    const measure = () => {
      const cs = getComputedStyle(el);
      const width = el.clientWidth - parseFloat(cs.paddingLeft) - parseFloat(cs.paddingRight);
      const height = el.clientHeight - parseFloat(cs.paddingTop) - parseFloat(cs.paddingBottom);
      const under = tableUnder(el);
      const end = el.offsetTop + parseFloat(cs.paddingTop) + height;
      const table = under
        ? { width: under.width, height: Math.max(0, end - under.top) }
        : { width: 0, height: 0 };
      setBox((prev) =>
        prev?.table &&
        [prev.width - width, prev.height - height, prev.table.width - table.width, prev.table.height - table.height]
          .every((d) => Math.abs(d) < 2)
          ? prev
          : { width, height, table },
      );
    };
    measure();
    const observer = new ResizeObserver(measure);
    observer.observe(el);
    const under = el.parentElement?.querySelector("[data-roster]");
    if (under) observer.observe(under);
    return () => observer.disconnect();
  }, []);
  return { formationRef, box };
}

/**
 * Środek okrętu w układzie szyku BEZ transformacji (offset*, nie getBoundingClientRect):
 * drganie pola przy salwach, dryf szeregu i trwające dosuwanie nie fałszują pomiaru.
 */
function layoutCenter(node: HTMLElement, root: HTMLElement): { x: number; y: number } {
  let x = node.offsetWidth / 2;
  let y = node.offsetHeight / 2;
  let el: HTMLElement | null = node;
  while (el && el !== root) {
    x += el.offsetLeft;
    y += el.offsetTop;
    el = el.offsetParent as HTMLElement | null;
  }
  return { x, y };
}

/** Bieżące przesunięcie trwającego dosuwania (``translate`` z animacji) w px. */
function currentShift(node: HTMLElement): { x: number; y: number } {
  const [x = "0", y = "0"] = getComputedStyle(node).translate.split(" ");
  return { x: parseFloat(x) || 0, y: parseFloat(y) || 0 };
}

/**
 * DOMYKANIE SZYKU (FLIP): gdy egzemplarz znika z pola (wrak po wybuchu), pozostałe nie
 * przeskakują na nowe miejsca, tylko płynnie się do nich dosuwają (Web Animations na
 * `translate`) i dorastają do nowej skali szyku (`scale`; mniej okrętów = większe). Druga zmiana w trakcie
 * dosuwania (np. skład, a zaraz potem skala) KONTYNUUJE ruch z bieżącego miejsca.
 */
function useCloseRanks(
  formationRef: React.RefObject<HTMLDivElement | null>,
  views: ShipView[],
  layoutKey: string,
  active: boolean,
) {
  const last = useRef(new Map<string, { x: number; y: number; size: number }>());
  const glides = useRef(new Map<string, Animation>());
  const signature = views.map((v) => v.ship.id).join(",");
  useLayoutEffect(() => {
    const el = formationRef.current;
    if (!el) return;
    // The director closes the ranks: no need to lay out the page for it here.
    if (!active) return last.current.clear();
    const centers = new Map<string, { x: number; y: number; size: number }>();
    el.querySelectorAll<HTMLElement>("[data-ship-id]").forEach((node) => {
      const id = node.dataset.shipId ?? "";
      const now = { ...layoutCenter(node, el), size: node.offsetWidth };
      centers.set(id, now);
      const before = last.current.get(id);
      if (!before || !active || node.hasAttribute("data-dying") || prefersReducedMotion()) return;
      if (typeof node.animate !== "function") return;
      const running = glides.current.get(id);
      const shift =
        running && running.playState === "running" ? currentShift(node) : { x: 0, y: 0 };
      const dx = before.x - now.x + shift.x;
      const dy = before.y - now.y + shift.y;
      if (Math.abs(before.x - now.x) + Math.abs(before.y - now.y) < 2) return;
      running?.cancel();
      const grow = now.size > 0 ? before.size / now.size : 1;
      const frames = [
        { translate: `${dx}px ${dy}px`, scale: grow.toFixed(3) },
        { translate: "0 0", scale: "1" },
      ];
      const glide = node.animate(frames, {
        duration: 750,
        easing: "cubic-bezier(0.2, 0.7, 0.2, 1)",
      });
      glides.current.set(id, glide);
    });
    last.current = centers;
  }, [signature, layoutKey, active, formationRef]);
}

/**
 * The place of the sprite in each hull (`--ex` / `--ey`) and its stern (`--rear`). All are read first and
 * written after that: written one by one, every ship would make the browser lay out the page again.
 */
function measureHulls(hulls: Map<HTMLElement, number>) {
  const found = [...hulls].flatMap(([hull, hullScale]) => {
    const img = hull.querySelector<HTMLElement>(".unit-sprite, img");
    if (!img) return [];
    // Measured against the `.emerge` layer, which the grid centres on the hull: a war sun on its way moves
    // that layer and the sprite together, so the way cancels out (T-0168).
    const frame = hull.querySelector<HTMLElement>(`.${styles.emerge}`) ?? hull;
    const h = frame.getBoundingClientRect();
    const r = img.getBoundingClientRect();
    // Layout px (T-0703): rect diffs are client px, --ex/--ey position parts in layout px.
    const x = clientToLayoutPx(r.left + r.width / 2 - (h.left + h.width / 2));
    const y = clientToLayoutPx(r.top + r.height / 2 - (h.top + h.height / 2));
    // The hull may be turned at this moment (`flightDirector.ts`); its parts turn with it.
    const turned = (-(parseFloat(getComputedStyle(hull).rotate) || 0) * Math.PI) / 180;
    const [cos, sin] = [Math.cos(turned), Math.sin(turned)];
    // Obrazek obrócony ~45°: kadłub leży wzdłuż przekątnej; rufa ≈ 0,5 × przekątnej boku.
    const side = (img.offsetWidth + img.offsetHeight) / 2;
    // A larger faction unit (battle scale) has its stern further back.
    return [{ hull, ex: x * cos - y * sin, ey: x * sin + y * cos, rear: side * 0.5 * hullScale }];
  });
  hulls.clear();
  for (const { hull, ex, ey, rear } of found) {
    hull.style.setProperty("--ex", `${(ex || 0).toFixed(1)}px`);
    hull.style.setProperty("--ey", `${(ey || 0).toFixed(1)}px`);
    hull.style.setProperty("--rear", `${rear.toFixed(1)}px`);
  }
}

function ShipToken({
  unmeasured,
  view,
  rank,
  index,
  count,
  side,
  colorAlias,
  faction,
  factionUnit = null,
  tag,
  mark,
  selectable,
  onToggle,
  onHover,
  fit,
  plan,
  place,
  pickable,
  picked = false,
  pickLabel,
  onPick,
  landMs,
}: {
  /** Hulls of a new size, with their battle scale (`measureHulls`). */
  unmeasured: Map<HTMLElement, number>;
  /** The ship stands in its place this long after the start of the entrance (`fleetEntry.ts`). */
  landMs?: number;
  /** Okręt zaznaczony w bieżącej decyzji „wskaż jednostkę”. */
  picked?: boolean;
  view: ShipView;
  /** Układ szeregu (klin kolumny, szachownica, klucz eskadry). */
  plan: RankPlan;
  /** Pozycja w szeregu myśliwców i numer eskadry (tylko układ "wing"). */
  place?: { x: number; y: number; sq: number };
  /** Okręt można WSKAZAĆ dla decyzji (np. ofiara Assault Cannon) — klik zamiast formularza. */
  pickable: boolean;
  pickLabel?: string;
  onPick?: (ship: ShipEntity) => void;
  /** Skala szyku (`planFormation`): mała flota wypełnia pole, duża się w nim mieści. */
  fit: number;
  /** Podpis jednostki wyjątkowej (flagowiec) lub frakcyjnej; brak = zwykła jednostka. */
  tag: UnitTag | null;
  /** Najechanie / zjechanie kursorem — karta opisu jednostki jak na planszy. */
  onHover: (ship: ShipEntity | null, el?: HTMLElement) => void;
  rank: number;
  index: number;
  /** Liczba okrętów w szeregu — do ułożenia szyku w łuk (klin). */
  count: number;
  side: "left" | "right";
  colorAlias: string;
  faction: string;
  /** Faction unit + version of this ship (rule U1): its own engines, entrance and salvo. */
  factionUnit?: FactionUnit | null;
  mark: Mark | undefined;
  selectable: boolean;
  onToggle: (ship: ShipEntity) => void;
}) {
  const { ship, dying, leaving, justSustained, dieDelay } = view;
  // Lines further back are a little smaller and darker (depth of the field).
  const size = Math.round(shipSize(ship.asyncId) * fit * plan.depth);
  const pips = hpPips(ship);
  const label = `${ship.name}${ship.galvanized ? " (galvanized)" : ""}${ship.damaged ? " (damaged)" : ""}`;
  // Szyk-klin: okręty skrajne szeregu cofnięte względem środkowych (łuk ku wrogowi).
  // Szachownica i klucz eskadry mają własny układ (bez łuku).
  const middle = (count - 1) / 2;
  const spread = Math.abs(index - middle) - middle / 2;
  const arcX =
    plan.layout === "column" ? (side === "left" ? -1 : 1) * Math.round(spread * ARC * fit) : 0;
  const stagger = (index % plan.cols) % 2 === 1 ? plan.stagger : 0;
  const hullHeight = place ? size : Math.round(size * hullRatio(ship.asyncId));
  const badge = Math.round(Math.min(22, Math.max(12, size * 0.13)));
  const heavy = HEAVY.has(ship.asyncId);
  // Heavy-death recipe by class (T-0173, `deaths/`): null = the shared flash-and-gone. The
  // class itself is always carried (`data-death`), also while its slot is still null (T-0177).
  const deathClass = heavyDeathClassOf(ship.asyncId);
  const heavyDeath = heavyDeathOf(ship.asyncId);
  const deathRecipe = heavyDeath?.recipe ?? null;
  const groundKind = groundKindOf(ship.asyncId);
  const engines = ENGINES[ship.asyncId];
  // Super Dreadnought I/II (L1Z1X, rule U1, T-0138): red engines (II hotter and longer), its own
  // entrance and salvo, II's optical array glow. Told apart by motion only; the sprite stays plain.
  const sdn = superDreadnoughtLevel(factionUnit);
  const engineLength = (engines?.length ?? 0) * engineLengthFactor(factionUnit);
  // Size step in the battle window only (`FACTION_MOTION.battleScale`, CSS `--sdn-scale`).
  const hullScale = battleScaleOf(factionUnit);
  // U1 faction infantry (T-0141): Letani Warrior / Crimson Legionnaire / Spec Ops, "look:level".
  const inf = infantryLookOf(factionUnit);
  // U1 faction destroyers (T-0142): Strike Wing Alpha / Exile / Linkship, "look:level".
  const dd = destroyerLookOf(factionUnit);
  // U1 faction cruisers (T-0144): Saturn Engine I/II and the Corsair, "se:1" | "se:2" | "corsair".
  const ca = cruiserLookOf(factionUnit);
  // U1 Hel-Titan (T-0144): the Titans PDS fighting as a ground force, "ht:1" | "ht:2".
  const pd = titanLookOf(factionUnit);
  // U1 heavy ships (T-0145): Exotrireme I/II (Sardakk dreadnought) and Prototype War Sun I/II
  // (Muaat; from the resolver, so a battle without player data shows version I, not II).
  const exo = exotriremeLevel(factionUnit);
  const proto = ship.asyncId === "ws" ? protoWarSunLevel(factionUnit) : null;
  // U1 carrier and fighter (T-0146): Advanced Carrier I/II (Sol) and Hybrid Crystal Fighter I/II (Naalu).
  const cv = advancedCarrierLevel(factionUnit);
  const hcf = crystalFighterLevel(factionUnit);
  // PAX relic Tyrant's Lament (T-0179): drops out of warp instead of flying in.
  const tyrant = ship.asyncId === "tyrantslament";
  // Oś kadłuba MIERZONA z wyrenderowanego sprite'a (grafiki mają różne marginesy): środek
  // obrazka względem kadłuba (--ex/--ey) i odległość rufy od środka (--rear).
  const hullRef = useRef<HTMLSpanElement>(null);
  // In one go for the whole side (`measureHulls`), before the paint.
  useLayoutEffect(() => {
    if (hullRef.current) unmeasured.set(hullRef.current, hullScale);
  }, [size, hullScale, unmeasured]);
  // Dźwięki zdarzeń okrętu: Sustain Damage i zniszczenie (wybuch opóźniony jak animacja).
  // Mech przyjmuje trafienie na pancerz (metaliczny łomot), okręt na tarczę energetyczną.
  useEffect(() => {
    if (!justSustained) return;
    const pan = side === "left" ? -0.5 : 0.5;
    if (groundKind === "mech") playBattleSound("armorHit", { pan });
    else playBattleSound("sustain", { pan, heavy });
  }, [justSustained, side, heavy, groundKind]);
  useEffect(() => {
    if (!dying) return;
    // Infantry and mechs keep their own samples (a cry; a ground blast), at the same flash.
    if (groundKind) {
      return scheduleGroundDeathSounds(
        groundKind,
        side === "left" ? -0.5 : 0.5,
        dieDelay,
      );
    }
    // A heavy-death recipe brings its own sounds (small blasts, then the reactor).
    if (deathRecipe) {
      return scheduleHeavyDeathSounds(deathRecipe, side === "left" ? -0.5 : 0.5, dieDelay);
    }
    // Wybuchy rozłożone w czasie (`dieDelay`); gdy ginie cała eskadra, najwyżej 2 zwykłe
    // wybuchy na pół sekundy (reszta tylko widać) — ciężkie okręty zawsze słychać.
    const t = window.setTimeout(() => {
      if (!heavy && !allowSound("explosion", 2, 500)) return;
      playBattleSound(heavy ? "explosionHeavy" : "explosion", {
        pan: side === "left" ? -0.5 : 0.5,
        heavy,
        gain: heavy ? 0.9 : 0.6,
      });
    }, 1100 + dieDelay);
    return () => window.clearTimeout(t);
  }, [dying, side, heavy, groundKind, dieDelay, deathRecipe]);
  const style = {
    "--rank": rank,
    "--i": index,
    "--dir": side === "left" ? -1 : 1,
    "--jx": place
      ? `${place.x}px`
      : `${jitter(ship.id, 1, Math.max(5 * fit, plan.loose.x)) + arcX}px`,
    "--jy": place
      ? `${place.y}px`
      : `${jitter(ship.id, 2, Math.max(3 * fit, plan.loose.y)) + stagger}px`,
    "--slot": `${size}px`,
    "--hull-h": `${hullHeight}px`,
    // Faza dryfu z id (nie z miejsca w szeregu) — po zniknięciu wraku nie skacze.
    "--ph": phaseOf(ship.id),
    "--light": (0.55 + 0.45 * plan.depth).toFixed(3),
    "--sq": place?.sq ?? 0,
    ...(landMs !== undefined && { "--arrive-at": `${Math.round(landMs)}ms` }),
    "--die-delay": `${dieDelay}ms`,
    "--ship-size": `${Math.round(size * SPRITE_RATIO)}px`,
    ...((sdn || inf || dd || ca || pd || exo || proto || cv || hcf) && { "--sdn-scale": hullScale }),
  } as CSSProperties;
  const common = {
    className: styles.ship,
    style,
    "data-side": side,
    "data-base": ship.asyncId,
    // PAX relic unit (T-0177): its own look reads this id (the shot kind, the death slot); the
    // hull class never names it.
    "data-relic": isRelicUnit(ship.asyncId) ? ship.asyncId : undefined,
    "data-ship-id": ship.id,
    // Jednostki naziemne giną inaczej niż okręty: piechota pada, mech wybucha i zostaje wrak.
    "data-ground": groundKind ?? undefined,
    "data-damaged": ship.damaged || undefined,
    // Galvanize (T-0147): the volley finds the units whose standard flares / whose ward holds.
    "data-galvanized": ship.galvanized || undefined,
    "data-heavy": heavy || undefined,
    "data-proto": proto || undefined,
    "data-exo": exo || undefined,
    "data-cv": cv || undefined,
    "data-hcf": hcf || undefined,
    "data-sdn": sdn || undefined,
    "data-inf": inf ?? undefined,
    "data-dd": dd ?? undefined,
    "data-ca": ca ?? undefined,
    "data-pd": pd ?? undefined,
    "data-faction-unit": factionUnit ? `${factionUnit.unitId}:${factionUnit.level}` : undefined,
    "data-sustained": justSustained || undefined,
    "data-mark": mark,
    "data-wing": place ? "" : undefined,
    "data-squad": place?.sq,
    // Cel pocisków salwy — warstwa animacji mierzy położenia po tych atrybutach. Także
    // egzemplarze eksplodujące (np. myśliwce zestrzelone przez AFB w tej samej salwie):
    // pociski do nich dolatują, zanim wybuchną (wybuch jest opóźniony w CSS).
    "data-ship-side": side,
    "data-ship-base": ship.baseType,
    // Only a pointer that MOVES points at something: a squadron that flies under a resting one
    // must not stop the fleet.
    onMouseMove: (e: React.MouseEvent<HTMLElement>) => {
      if (e.movementX !== 0 || e.movementY !== 0) onHover(ship, e.currentTarget);
    },
    onMouseLeave: () => onHover(null),
  };
  const content = (
    <>
      <span className={styles.hull} ref={hullRef} data-hull="">
        {proto && (
          // Prototype War Sun corona (T-0145): I a rough, flickering thermal glare that sheds cinders;
          // II a smooth bright core inside a fast tilted containment ring (pws2 "containment core").
          <span className={styles.corona} data-pws-corona={proto} aria-hidden="true">
            <span className={styles.coronaRing} />
            {proto === 2 && <span className={styles.pwsContain} data-pws-contain="" />}
            {[0, 1, 2, 3, 4].map((k) => (
              <span key={k} className={styles.cinder} style={{ "--k": k } as CSSProperties} />
            ))}
          </span>
        )}
        {proto && (
          // Prototype War Sun entrance (::before, I glare / II gantry breaking) and II slag (::after).
          <span className={styles.pwsFx} data-pws-fx={proto} aria-hidden="true" />
        )}
        {exo && (
          // U1 Exotrireme (T-0145): bow-shock entrance (::before) and the II collision vector (::after).
          <span className={styles.exoFx} data-exo-fx={exo} aria-hidden="true" />
        )}
        {cv === 2 && (
          // U1 Advanced Carrier II (T-0146): the lit drop-bay below the hull (the entrance is the drive).
          <span className={styles.cvFx} data-cv-fx={cv} aria-hidden="true" />
        )}
        {hcf && (
          // U1 Hybrid Crystal Fighter (T-0146): the wing's unison glow (::before entrance, ::after II aura).
          <span className={styles.hcfFx} data-hcf-fx={hcf} aria-hidden="true" />
        )}
        {sdn === 2 && (
          // Super Dreadnought II: the Mindnet's faint red field under the hull.
          <span className={styles.sdnAura} data-sdn-aura="" aria-hidden="true" />
        )}
        {inf && (
          // U1 infantry (T-0141): entrance on landing (::before) and the II aura (::after).
          <span className={styles.infFx} data-inf-fx={inf} aria-hidden="true" />
        )}
        {dd && (
          // U1 destroyers (T-0142): entrance as it settles (::before) and the II aura (::after).
          <span className={styles.ddFx} data-dd-fx={dd} aria-hidden="true" />
        )}
        {ca && (
          // U1 cruisers (T-0144): entrance as it settles (::before) and the aura (::after).
          <span className={styles.caFx} data-ca-fx={ca} aria-hidden="true" />
        )}
        {pd && (
          // U1 Hel-Titan (T-0144): the monolith wakes (::before) and the II aura (::after).
          <span className={styles.pdFx} data-pd-fx={pd} aria-hidden="true" />
        )}
        {!groundKind && ship.asyncId !== "ws" && (
          // Main drive: nozzles and plume together, lit by the thrust (`flightDirector.ts`).
          <span className={styles.drive} data-jet="drive" aria-hidden="true">
            <span className={styles.wake} />
            {engines?.offsets.map((off, k) => (
              <span
                key={k}
                className={styles.engine}
                style={
                  {
                    "--off": off,
                    "--k": k,
                    "--el": engineLength,
                    "--eh": `${(engines.height * Math.max(1, fit)).toFixed(1)}px`,
                  } as CSSProperties
                }
              />
            ))}
          </span>
        )}
        {!groundKind &&
          ship.asyncId !== "ff" &&
          // Thrusters: on the bow to brake, four on the sides to slide and to turn.
          (["bow", "ft", "fb", "at", "ab"] as const).map((jet) => (
            <span key={jet} className={styles.jet} data-jet={jet} aria-hidden="true" />
          ))}
        {ship.damaged && !dying && !groundKind && (
          <span className={styles.trail} aria-hidden="true">
            {[0, 1, 2, 3].map((k) => (
              <i key={k} style={{ "--k": k } as CSSProperties} />
            ))}
          </span>
        )}
        {/* .emerge: nieobracana warstwa wyłaniania (war sun z wormhole, bokiem do przodu). The
            Tyrant's Lament drops out of warp on this layer too (T-0179, `data-ty-hull`). */}
        <span className={styles.emerge} data-emerge="" data-ty-hull={tyrant ? "" : undefined}>
          <span className={styles.shipSprite}>
            <Unit
              unitType={ship.asyncId}
              colorAlias={colorAlias}
              faction={faction}
              scaleSprite
            />
            {sdn === 2 && (
              // The Mindnet's red optical array (sdn2 flavour text) glowing slowly on the bow.
              <span className={styles.sdnArray} data-sdn-array="" aria-hidden="true" />
            )}
          </span>
        </span>
        {/* Saturn Engine entrance (T-0170): blurred copies of the ship's own sprite trail behind the
            stern and close onto the hull as it brakes (II two). After `.emerge`, so the hull
            measurement above still finds the real sprite first; drawn under it (z-index -1). */}
        {ca?.startsWith("se") &&
          Array.from({ length: ca === "se:2" ? 2 : 1 }, (_, k) => (
            <span
              key={`ca-ghost-${k}`}
              className={styles.caGhost}
              data-ca-ghost={k + 1}
              aria-hidden="true"
            >
              <span className={styles.caGhostSprite}>
                <Unit unitType={ship.asyncId} colorAlias={colorAlias} faction={faction} scaleSprite />
              </span>
            </span>
          ))}
        {/* Super Dreadnought entrance: the optical array sweeps the hull as it arrives (II twice). */}
        {sdn &&
          Array.from({ length: sdn }, (_, k) => (
            <span
              key={`sweep-${k}`}
              className={styles.sdnArrive}
              data-sweep={k + 1}
              aria-hidden="true"
            />
          ))}
      </span>
      {tag && (
        <span className={styles.unitTag} title={tag.name}>
          {tag.kind === "flagship" && <b>Flagship</b>}
          {tag.name}
        </span>
      )}
      {ship.galvanized && !dying && (
        <>
          {/* Galvanize (T-0147): the white iron standard behind the unit (galvanizeFx.module.css). */}
          <span className={galvanizeFx.standard} data-galv-standard="" aria-hidden="true">
            <span
              className={galvanizeFx.emblem}
              data-galv-emblem=""
              style={{ "--galv-emblem": galvanizeEmblem() } as CSSProperties}
            />
          </span>
          <GalvanizedIcon size={16} className={styles.galvanizedMark} />
        </>
      )}
      <span
        className={styles.pips}
        aria-label={`${pips.full} of ${pips.total} hit points`}
      >
        {Array.from({ length: pips.total }, (_, i) => (
          <span
            key={i}
            className={styles.pip}
            data-full={i < pips.full || undefined}
          />
        ))}
      </span>
      {mark && (
        <span className={styles.markBadge} data-mark={mark}>
          {(mark === "sustain" || mark === "both") && (
            <IconShieldHalfFilled size={badge} />
          )}
          {(mark === "destroy" || mark === "both") && <IconSkull size={badge} />}
        </span>
      )}
      {justSustained && (
        <span className={styles.sustainFx} aria-hidden="true" />
      )}
      {justSustained &&
        Array.from({ length: 10 }, (_, i) => (
          <span
            key={`s${i}`}
            className={styles.sustainSpark}
            aria-hidden="true"
            style={
              {
                "--dx": `${jitter(ship.id, 200 + i, size * 0.7)}px`,
                "--dy": `${jitter(ship.id, 230 + i, size * 0.7)}px`,
              } as CSSProperties
            }
          />
        ))}
      {ship.damaged && !dying && (
        <span className={styles.damageFx} aria-hidden="true">
          {Array.from({ length: heavy ? 7 : 4 }, (_, i) => (
            <span
              key={i}
              className={styles.spark}
              style={
                {
                  "--x": `${50 + jitter(ship.id, 100 + i, 26)}%`,
                  "--y": `${50 + jitter(ship.id, 130 + i, 18)}%`,
                  "--sx": `${jitter(ship.id, 160 + i, 18)}px`,
                  "--d": `${(jitter(ship.id, 190 + i, 1500) + 1500) / 1000}s`,
                } as CSSProperties
              }
            />
          ))}
          {Array.from({ length: heavy ? 3 : 2 }, (_, i) => (
            <span
              key={`m${i}`}
              className={styles.smoke}
              style={
                {
                  "--x": `${50 + jitter(ship.id, 300 + i, 20)}%`,
                  "--y": `${50 + jitter(ship.id, 330 + i, 14)}%`,
                  "--d": `${(jitter(ship.id, 360 + i, 1800) + 1800) / 1000}s`,
                } as CSSProperties
              }
            />
          ))}
        </span>
      )}
      {tyrant && !dying && (
        // Tyrant's Lament entrance (T-0179): the warp slit astern and its course line; drawn only
        // while the fleet comes in (`TyrantLament.module.css`), at rest they are never seen.
        <>
          <span className={tyrantFx.course} data-ty-arrive="course" aria-hidden="true" />
          <span className={tyrantFx.slit} data-ty-arrive="slit" aria-hidden="true" />
        </>
      )}
      {/* Unit death (T-0165): one flash and the unit is gone - fireball, core flash, shock ring,
          a thin smoke puff; heavy hulls add ONE secondary pop. Ground units use the same recipe. */}
      {/* Heavy death by class (T-0173, `deaths/`): blasts, the reactor, nothing - replaces the
          shared layers below for that class. */}
      {dying && heavyDeath && <HeavyDeath kind={heavyDeath.kind} shipId={ship.id} />}
      {dying && !heavyDeath && <span className={styles.explosion} aria-hidden="true" />}
      {dying && !heavyDeath && <span className={styles.deathSmoke} aria-hidden="true" />}
      {dying && heavy && !heavyDeath && (
        <span
          className={styles.chain}
          aria-hidden="true"
          style={
            {
              "--x": `${50 + jitter(ship.id, 400, 28)}%`,
              "--y": `${50 + jitter(ship.id, 430, 20)}%`,
            } as CSSProperties
          }
        />
      )}
    </>
  );

  // ZAWSZE ten sam element (div): zamiana div ↔ button przy zmianie kroku przemontowywała
  // okręt i odtwarzała jego animacje. Klikalność = rola przycisku + klawiatura.
  const alive = !dying && !leaving;
  const picking = pickable && alive && onPick !== undefined;
  const interactive = (selectable && alive) || picking;
  const activate = () => {
    if (picking) onPick?.(ship);
    else if (selectable && alive) onToggle(ship);
  };
  return (
    <div
      {...common}
      className={[styles.ship, tyrant && tyrantFx.tyrant, dying && deathRecipe?.shipClass]
        .filter(Boolean)
        .join(" ")}
      data-dying={dying || undefined}
      data-death={(dying && deathClass) || undefined}
      data-leaving={leaving || undefined}
      data-selectable={interactive || undefined}
      data-pick={(picking && !picked) || undefined}
      data-picked={(picking && picked) || undefined}
      role={interactive ? "button" : undefined}
      tabIndex={interactive ? 0 : undefined}
      aria-pressed={
        picking ? picked : selectable && alive ? mark !== undefined : undefined
      }
      aria-label={interactive ? label : undefined}
      onClick={interactive ? activate : undefined}
      onKeyDown={
        interactive
          ? (e) => {
              if (e.key === "Enter" || e.key === " ") {
                e.preventDefault();
                activate();
              }
            }
          : undefined
      }
      title={
        picking
          ? picked
            ? `${label} — selected (click to unselect)`
            : `${label} — click: ${pickLabel ?? "choose this unit"}`
          : selectable && alive
            ? `${label} — click to ${ship.canSustain ? "use Sustain Damage / destroy" : "destroy"}`
            : label
      }
    >
      {content}
    </div>
  );
}

/**
 * The caption of an empty side ("Fleet withdrew to …", "Fleet destroyed"). One line, cut with an
 * ellipsis inside its own fleet column and the full text on hover, so it never runs under the
 * centre plate into the other side's caption (T-0436, review item 5).
 */
export function WipedCaption({ text }: { text: string }) {
  return (
    <span role="status" className={styles.wiped} title={text}>
      {text}
    </span>
  );
}

/**
 * Kolumna jednej strony: nagłówek (frakcja, rola, kości, oczekiwane trafienia, pasek
 * życia), szyk bitewny (szeregi od pierwszej linii — myśliwce z przodu, okręty liniowe z
 * tyłu; wejście armady z boku) i spis jednostek z wartościami bojowymi. W kroku
 * przypisania strat okręty strony stają się klikalne.
 */
export function BattleFleet({
  side,
  views,
  align,
  name,
  colorAlias,
  maxHp,
  isWinner,
  skipEntry,
  sunsRush = false,
  sunsAt,
  retreat,
  assigning,
  assignable,
  marks,
  onToggle,
  entryKey,
  pick,
  kind,
  flight,
  hold,
}: {
  /** Flies the units (null = motion is off: they stay in formation). */
  flight: FlightDirector | null;
  /** The viewer is about to click units of this side: back in formation and stand still. */
  hold: boolean;
  /** Rodzaj walki — tło w ruchu pod jednostkami (`BattleAmbience`). */
  kind: "space" | "ground";
  /** Tożsamość bitwy dla tej strony — wlot floty gra raz (także po Hide → powrót). */
  entryKey: string;
  /** Decyzja „wskaż okręt" (Assault Cannon, Devotion): które egzemplarze kliknąć i akcja. */
  pick?: {
    can: (ship: ShipEntity) => boolean;
    /** Okręt jest zaznaczony w tej decyzji (ponowny klik odznacza). */
    picked?: (ship: ShipEntity) => boolean;
    label: string;
    onPick: (ship: ShipEntity) => void;
  } | null;
  side: BattleSide;
  views: ShipView[];
  align: "left" | "right";
  name: string;
  colorAlias: string;
  maxHp: number;
  isWinner: boolean;
  /** Walka już ruszyła (rzut / straty) — wlot floty jest zakończony, okręty zostają na polu. */
  skipEntry: boolean;
  /** The combat dice that count are thrown (`sunsHurry`), or the viewer has to click a ship: a war sun
   * still on its way comes at once. The same for both sides, so two wormholes open together. */
  sunsRush?: boolean;
  /** When the war suns are there, for the shots at them (`useVolley`). */
  sunsAt?: Sides<number>;
  /** Odwrót strony (RULES.md 39.5): ogłoszony w tej rundzie, wykonywany teraz albo wykonany. */
  retreat: {
    state: "announced" | "withdrawing" | "withdrew";
    to: string | null;
  } | null;
  assigning: boolean;
  /** Które egzemplarze wolno oznaczyć przy przypisaniu (wymuszony cel: Devotion, Impulse Core). */
  assignable?: (ship: ShipEntity) => boolean;
  marks: Record<string, Mark>;
  onToggle: (ship: ShipEntity) => void;
}) {
  // Wejście armady gra tylko raz na bitwę — ponowne otwarcie okna (Hide) go nie powtarza.
  const [entered, setEntered] = useState(() => skipEntry || entryDone(entryKey, performance.now()));
  // The war sun has its own gate: the rest of the fleet does not wait for it. With reduced motion it is there.
  const [emerged, setEmerged] = useState(
    () => skipEntry || prefersReducedMotion() || entryDone(entryKey, performance.now()),
  );
  // Every ship has its moment: fighters and escorts in formation, the capital ships one by one.
  const [arrival] = useState((): Arrival => {
    const known = ENTRY_START.get(entryKey);
    if (known) return known;
    const ships: EntryShip[] = ranks(views).flatMap(({ list }, rank) =>
      list.map((v, index) => ({ id: v.ship.id, asyncId: v.ship.asyncId, rank, index, phase: phaseOf(v.ship.id) })),
    );
    return arrivalOf(performance.now(), entryTimes(ships, kind, align === "left"));
  });
  const [late] = useState(entered);
  // Mounting a big battle takes a few long frames: the fleet sets out after them, so none of its flight is
  // skipped. Until then nobody is seen (`data-started`), and nothing sets the clock again later.
  // `lead` = from the start of the CSS entrances to the start of the arrival (null = not started): the
  // director, the sounds and `--arrive-at` all count from `arrival.at`.
  const [lead, setLead] = useState<number | null>(() =>
    late || kind === "ground" || prefersReducedMotion() || ENTRY_START.has(entryKey)
      ? arrival.at - performance.now()
      : null,
  );
  const started = lead !== null;
  useEffect(() => {
    if (started) return;
    let [frame, calm, first, last] = [0, 0, 0, 0];
    const watch = (t: number) => {
      first ||= t;
      calm = last && t - last < CALM_FRAME_MS ? calm + 1 : 0;
      last = t;
      if (calm < CALM_FRAMES && t - first < START_BY_MS) {
        frame = requestAnimationFrame(watch);
        return;
      }
      // The time of the frame: both fleets start together.
      arrival.at = t + START_LEAD_MS;
      arrival.sun.zero = arrival.at;
      setLead(START_LEAD_MS);
    };
    frame = requestAnimationFrame(watch);
    return () => cancelAnimationFrame(frame);
  }, [started, arrival]);
  const { formationRef, box } = useFormationBox();
  const [unmeasured] = useState(() => new Map<HTMLElement, number>());
  // After the effects of the ships, before the director reads the formation.
  useLayoutEffect(() => {
    if (unmeasured.size > 0) measureHulls(unmeasured);
  });
  const gameData = useGameData();
  const player = gameData?.playerData?.find((p) => p.faction === side.faction);
  // Faction unit + version per ship type (rule U1): keys the engines, entrance and shot motion.
  const factionUnitFor = (asyncId: string) => resolveFactionUnit(asyncId, side.faction, player);
  const proto = protoWarSunLevel(factionUnitFor("ws"));
  // Podpisy: flagowiec zawsze; inne jednostki, gdy dane mają je jako frakcyjne (asset JSON).
  const tagKind = (asyncId: string): UnitTag["kind"] | null => {
    if (asyncId === "fs") return "flagship";
    return lookupUnit(asyncId, side.faction, player)?.faction ? "faction" : null;
  };
  const plan = planFormation(views, box, tagKind);
  const { fit } = plan;
  const tagOf = (asyncId: string, name: string): UnitTag | null => {
    const kind = plan.labels ? tagKind(asyncId) : null;
    return kind && { kind, name };
  };
  const layoutKey = [
    fit,
    plan.rankGap,
    ...[...plan.ranks.values()].map((r) => `${r.cols}/${r.rowGap}/${r.clear}`),
  ].join(" ");
  const arrived = entered || skipEntry;
  /** `--arrive-at` of a ship: its landing on the clock of the CSS entrances. */
  const landOf = (id: string) => {
    const flown = arrived ? undefined : arrival.times.of.get(id);
    return flown && flown.land + (lead ?? START_LEAD_MS);
  };
  // While a sun is on its way `cameThrough` keeps its sound: it fades long after the sun has stopped.
  const suns = kind === "space" ? views.filter((v) => v.ship.asyncId === "ws").map((v) => v.ship.id) : NO_SUNS;
  const [cameThrough] = useState(() => !emerged && suns.length > 0);
  const onEmerged = useCallback(() => setEmerged(true), []);
  useCloseRanks(formationRef, views, layoutKey, arrived && !flight);
  const roster = views
    .map((v) => `${v.ship.id}${v.dying ? "x" : v.leaving ? "r" : v.ship.damaged ? "d" : ""}`)
    .join(",");
  useLayoutEffect(() => {
    // Not before the formation is measured: the first layout has other places.
    if (!flight || !box || !started || !formationRef.current) return;
    flight.sync(align, formationRef.current, arrived, late ? null : { at: arrival.at, of: arrival.times.of });
  }, [flight, align, roster, layoutKey, box, started, arrived, late, arrival, formationRef]);
  // After the director has read the formation, so it knows the ships that make room for the wormhole.
  const wormholes = useWarSunArrival({
    arrival: box && started && cameThrough ? arrival.sun : null,
    ids: emerged ? NO_SUNS : suns,
    align,
    proto,
    formationRef,
    layout: `${layoutKey} ${box?.width} ${box?.height}`,
    flight,
    sunsAt,
    rush: sunsRush,
    onDone: onEmerged,
  });
  // Everybody is in place, also the war suns.
  const over = entered && (emerged || !cameThrough);
  useEffect(() => {
    if (over) arrival.done = true;
  }, [over, arrival]);
  // Somebody rolled during the entrance: it is over for good (also after Undo), the ships hurry in.
  useLayoutEffect(() => {
    if (!skipEntry || !started) return;
    setEntered(true);
    flight?.hurry(align);
  }, [flight, align, skipEntry, started]);
  useLayoutEffect(() => flight?.setHold(align, hold), [flight, align, hold]);
  useEffect(() => {
    if (!started) return;
    const now = performance.now();
    const { times } = arrival;
    const first = !ENTRY_START.has(entryKey);
    if (first) {
      ENTRY_START.set(entryKey, arrival);
      sessionStorage.setItem(SEEN_KEY, JSON.stringify([...new Set([...seenArrivals(), entryKey])]));
    }
    const close = () => {
      arrival.left = performance.now();
    };
    const elapsed = now - arrival.at;
    if (late || (!first && entryDone(entryKey, now))) {
      setEntered(true);
      setEmerged(true);
      arrival.left = null;
      return close;
    }
    arrival.left = null;
    const t = window.setTimeout(() => setEntered(true), times.enterMs - elapsed);
    // Dźwięki w chwilach liczonych od STARTU wlotu: ponowny montaż w trakcie (StrictMode)
    // dogrywa tylko te, które jeszcze nie padły; natychmiastowe (0 ms) grają raz.
    const timers: number[] = [];
    const at = (ms: number, play: () => void) => {
      if (ms === 0 ? first : ms > elapsed) {
        timers.push(window.setTimeout(play, Math.max(0, ms - elapsed)));
      }
    };
    // Dźwięk: narastający pomruk lotu floty, a w chwili osiadania ciężki łoskot
    // (głębszy, gdy w szyku jest war sun / flagowiec / dreadnought).
    preloadBattleSounds();
    const pan = align === "left" ? -0.6 : 0.6;
    const hasHeavy = views.some((v) => HEAVY.has(v.ship.asyncId));
    // Walka naziemna: obrońcy już stoją w szyku, atakujący SPADAJĄ z orbity — bez lotu floty.
    const ground =
      views.length > 0 &&
      views.every((v) => v.ship.asyncId === "gf" || v.ship.asyncId === "mf");
    if (ground) {
      // Atakujący: świst spadających kapsuł, potem uderzenie w ziemię każdego szeregu (chwile
      // zgodne z `groundDrop` w CSS: start 0,5 s + 0,35 s na szereg, przyziemienie po ~1,05 s);
      // mechy dodatkowo ciężko przysiadają. Obrońca: mechy stają w gotowości.
      const hasMech = views.some((v) => v.ship.asyncId === "mf");
      if (align === "left") {
        at(250, () => playBattleSound("dropPod", { pan, gain: 0.4 }));
        ranks(views).forEach(({ list }, rank) => {
          const land = 1550 + rank * 350;
          at(land, () => playBattleSound("podLand", { pan, gain: 0.5 }));
          if (list[0]?.ship.asyncId === "mf") {
            at(land + 160, () => playBattleSound("mechStep", { pan, gain: 0.5 }));
          }
        });
      } else if (hasMech) {
        at(500, () => playBattleSound("mechStep", { pan, gain: 0.45 }));
      }
    } else if (!times.empty) {
      at(0, () => playBattleSound("fleetEnter", { pan, gain: 0.3 }));
      // The capital ships share one low rumble, as the first of them leans on its bow thrusters.
      const heavies = views.filter((v) => isHeavy(v.ship) && v.ship.asyncId !== "ws");
      const landings = heavies.flatMap((v) => times.of.get(v.ship.id)?.land ?? []);
      if (landings.length > 0) {
        at(Math.min(...landings) - HEAVY_FLY_MS * 0.62, () =>
          playBattleSound("fleetEnter", { pan, heavy: true, rate: 0.62, gain: 0.42 }),
        );
      }
      // The heavy "settled" sound follows the computed landing of the last wave.
      const arrive = arriveSoundMs(times);
      // A war sun alone brings a sound of its own: `arriveSoundMs` says null.
      if (arrive !== null) {
        at(arrive, () => playBattleSound(hasHeavy ? "arriveHeavy" : "arrive", { pan, gain: 0.4 }));
      }
    }
    return () => {
      close();
      window.clearTimeout(t);
      timers.forEach((d) => window.clearTimeout(d));
    };
    // Once, when the entrance starts: wejście floty gra raz.
  }, [started]);
  // Unit description card on hover - one fixed place under the centre column, never over the
  // ships, dice or buttons (`BattleUnitHover`, T-0785).
  const fleetRef = useRef<HTMLElement>(null);
  // Layout px (T-0703): BattleUnitHover places its card in layout space.
  const [hover, setHover] = useState<{
    ship: ShipEntity;
    panel: LayoutRect;
    slot?: Box;
  } | null>(null);
  // The fleet panel and the free space under the centre column (`.center` is a sibling in `.field`).
  const measure = (panelEl: HTMLElement) => {
    const scale = getUiScale();
    const field = panelEl.parentElement;
    const center = field?.querySelector<HTMLElement>(`.${styles.center}`);
    const c = center && clientRectToLayoutRect(center.getBoundingClientRect(), scale);
    const f = field && clientRectToLayoutRect(field.getBoundingClientRect(), scale);
    // The field runs on behind the hand.
    const hand = parseFloat(document.documentElement.style.getPropertyValue(HAND_DOCK_CLEAR)) || 0;
    return {
      panel: clientRectToLayoutRect(panelEl.getBoundingClientRect(), scale),
      slot: c && f ? { left: c.left, top: c.bottom, right: c.right, bottom: f.bottom - hand } : undefined,
    };
  };
  const onHover = (ship: ShipEntity | null, el?: HTMLElement) =>
    setHover((prev) =>
      ship && prev?.ship.id === ship.id
        ? prev
        : ship && el
        ? { ship, ...measure(fleetRef.current ?? el) }
        : null,
    );
  // While a card is shown, re-measure when the centre column grows (dice, hit assignment), the
  // window resizes or the UI scale changes - else the card would cover the new content.
  const hoverShipId = hover?.ship.id;
  useEffect(() => {
    const panelEl = fleetRef.current;
    if (!hoverShipId || !panelEl) return;
    const refresh = () => setHover((prev) => (prev ? { ...prev, ...measure(panelEl) } : prev));
    const observer = new ResizeObserver(refresh);
    const center = panelEl.parentElement?.querySelector(`.${styles.center}`);
    if (center) observer.observe(center);
    window.addEventListener("resize", refresh);
    window.addEventListener(UI_SCALE_EVENT, refresh);
    return () => {
      observer.disconnect();
      window.removeEventListener("resize", refresh);
      window.removeEventListener(UI_SCALE_EVENT, refresh);
    };
    // `measure` only reads refs and the DOM: re-subscribe per hovered ship only.
  }, [hoverShipId]);
  // A ship that blew up under the pointer sends no "mouse leave".
  const hovered =
    hover !== null && views.some((v) => v.ship.id === hover.ship.id && !v.dying && !v.leaving);
  useEffect(() => flight?.setHover(align, hovered), [flight, align, hovered]);
  const hoverUnitId = hover && hovered
    ? lookupUnit(hover.ship.asyncId, side.faction, player)?.id
    : undefined;
  // The unit table keeps its height until the wrecks are gone: the formation above must not jump
  // while units are still blowing up; then the survivors glide to their larger places.
  const rosterRef = useRef<HTMLDivElement>(null);
  const [rosterHeight, setRosterHeight] = useState(0);
  const settling = views.some((v) => v.dying || v.leaving);
  const rows = side.units.length;
  useEffect(() => {
    if (settling) return;
    // Delayed: the unit list changes one render before `useDyingShips` reports the wrecks.
    const t = window.setTimeout(
      () => setRosterHeight(rosterRef.current?.firstElementChild?.clientHeight ?? 0),
      300,
    );
    return () => window.clearTimeout(t);
  }, [settling, rows, box]);
  const hpRatio = maxHp > 0 ? Math.max(0, side.hp / maxHp) : 0;
  return (
    <section
      ref={fleetRef}
      className={styles.fleet}
      data-align={align}
      data-assigning={assigning || undefined}
      data-retreat={retreat?.state}
      data-winner={isWinner || undefined}
      aria-label={`${side.role === "attacker" ? "Attacker" : "Defender"}: ${name}`}
    >
      <header className={styles.fleetHead}>
        <CircularFactionIcon faction={side.faction} size={46} />
        <div className={styles.fleetWho}>
          <span className={styles.role}>
            {side.role === "attacker" ? "Attacker" : "Defender"}
            {isWinner && <b className={styles.victor}>Victor</b>}
            {retreat && (
              <b className={styles.retreatTag} data-state={retreat.state}>
                {retreat.state === "announced"
                  ? "Retreat announced"
                  : retreat.state === "withdrawing"
                    ? "Withdrawing"
                    : "Withdrew"}
              </b>
            )}
          </span>
          <b className={styles.fleetName}>{name}</b>
          <span className={styles.fleetStats}>
            {side.unitCount} unit{side.unitCount === 1 ? "" : "s"} ·{" "}
            {side.totalDice} dice · ~{side.expectedHits} hits
          </span>
        </div>
      </header>

      <div
        className={styles.hpBar}
        role="meter"
        aria-valuenow={side.hp}
        aria-valuemax={maxHp}
      >
        <span
          className={styles.hpFill}
          style={{ width: `${hpRatio * 100}%` }}
        />
        <span className={styles.hpText}>
          {side.hp} / {maxHp} HP
        </span>
      </div>

      <div
        ref={formationRef}
        className={styles.formation}
        style={{ "--fit": fit, "--rank-gap": `${plan.rankGap}px`, "--emerge-clear": `${WAR_SUN.exitMs}ms` } as CSSProperties}
        data-formation={align}
        data-started={started || undefined}
        data-entered={(started && arrived) || undefined}
        data-emerged={emerged || suns.length === 0 || undefined}
      >
        {wormholes}
        {views.length === 0 && (
          <WipedCaption
            text={
              retreat?.state === "withdrew"
                ? `Fleet withdrew${retreat.to ? ` to ${retreat.to}` : ""}`
                : kind === "ground"
                  ? "Ground forces destroyed"
                  : "Fleet destroyed"
            }
          />
        )}
        {ranks(views).map(({ no, list: rankViews }, rank) => {
          const rankPlan = plan.ranks.get(no)!;
          const token = (
            view: ShipView,
            i: number,
            count: number,
            place?: { x: number; y: number; sq: number },
          ) => (
            <ShipToken
              key={view.ship.id}
              unmeasured={unmeasured}
              view={view}
              rank={rank}
              index={i}
              count={count}
              side={align}
              colorAlias={colorAlias}
              faction={side.faction}
              factionUnit={factionUnitFor(view.ship.asyncId)}
              tag={tagOf(view.ship.asyncId, view.ship.name)}
              onHover={onHover}
              mark={marks[view.ship.id]}
              selectable={assigning && (assignable?.(view.ship) ?? true)}
              onToggle={onToggle}
              fit={fit}
              plan={rankPlan}
              place={place}
              landMs={landOf(view.ship.id)}
              pickable={pick?.can(view.ship) ?? false}
              picked={pick?.picked?.(view.ship) ?? false}
              pickLabel={pick?.label}
              onPick={pick?.onPick}
            />
          );
          // Okręty są ZAWSZE bezpośrednimi dziećmi szeregu o stałym kluczu (numer z RANK):
          // zmiana układu (klucz ↔ kolumna) czy przegrupowanie eskadr nie przemontowuje ich.
          const wing =
            rankPlan.layout === "wing"
              ? wingRank(rankViews, fit, align, rankPlan.cols)
              : null;
          const rankStyle = {
            "--rank": rank,
            // Positive delay (T-0160): the sway starts from rest after the landing, no jump to a
            // mid-cycle offset; every rank gets its own phase (six ranks: 0 .. 3.25 s).
            "--cruise-delay": `${(no * 650) / 1000}s`,
            "--cols": rankPlan.cols,
            "--cell": `${rankPlan.cell}px`,
            "--row-gap": `${rankPlan.rowGap}px`,
            "--stagger": `${rankPlan.stagger}px`,
            width: rankPlan.width,
            marginBottom: rankPlan.clear,
            ...(wing ? { height: wing.height } : {}),
          } as CSSProperties;
          return (
            <div
              key={no}
              className={styles.rank}
              data-layout={rankPlan.layout}
              style={rankStyle}
            >
              {rankViews.map((view, i) =>
                token(view, i, rankViews.length, wing?.places.get(view.ship.id)),
              )}
            </div>
          );
        })}
      </div>

      {hover && hoverUnitId && (
        <BattleUnitHover
          unitId={hoverUnitId}
          color={player?.color}
          slot={hover.slot}
          avoid={hover.panel}
          side={align}
        />
      )}

      <div
        ref={rosterRef}
        className={styles.rosterHold}
        data-roster
        style={{ "--table-h": `${rosterHeight}px` } as CSSProperties}
      >
      <table className={styles.roster} hidden={rows === 0}>
        <thead>
          <tr>
            <th>Unit</th>
            <th title="Hits on X+ × dice per unit">Combat</th>
            {kind === "space" && <th title="Anti-Fighter Barrage">AFB</th>}
            <th title="Sustain Damage">Sustain</th>
          </tr>
        </thead>
        <tbody>
          {side.units.map((u) => (
            <tr key={u.baseType}>
              <td title={u.name}>
                <span className={styles.rosterIcon} aria-hidden="true">
                  <Unit
                    unitType={u.asyncId}
                    colorAlias={colorAlias}
                    faction={side.faction}
                    scaleSprite
                  />
                </span>
                <b>{u.count}×</b> {u.name}
                {u.damaged > 0 && (
                  <span className={styles.dmgTag}>{u.damaged} dmg</span>
                )}
                {(u.galvanized ?? 0) > 0 && (
                  <span className={styles.modTag} title="Each rolls 1 additional die">
                    {u.galvanized} galvanized
                  </span>
                )}
                {u.shield && (
                  <span className={styles.modTag} title="Cancels hits against your ships with Sustain Damage - it does not fight">
                    shield
                  </span>
                )}
                {u.championName && (
                  <span className={styles.modTag} title={`1 ship fights as ${u.championName}`}>
                    1 × {u.championHitsOn}+ ×{u.championDice}
                  </span>
                )}
              </td>
              <td>
                {u.shield ? "—" : `${u.hitsOn}+ ×${u.dicePerUnit}`}
                {u.modifier > 0 && (
                  <span className={styles.modTag}>+{u.modifier}</span>
                )}
              </td>
              {kind === "space" && <td>{u.afbHitsOn !== null ? `${u.afbHitsOn}+ ×${u.afbDice}` : "—"}</td>}
              <td>{u.sustain ? `${u.sustainable}/${u.count}` : "—"}</td>
            </tr>
          ))}
        </tbody>
      </table>
      </div>
    </section>
  );
}
