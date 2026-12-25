import { useEffect, useLayoutEffect, useRef, useState } from "react";
import type {
  BattleLogEntry,
  BattleRoll,
  BattleSide,
  BattleView,
} from "@/api/useBoardEditor";
import type { ShipEntity } from "./battleAssign";
import { countDice, diceLandMs, volleyStartMs } from "./diceRoll";
import { weaponOf, type Weapon } from "./SignatureShot";
import type { Sides } from "./flightMath";

/**
 * Efekty wizualne pola bitwy (czysta prezentacja — wynik zawsze pochodzi z silnika).
 *
 * - ``useDyingShips``: egzemplarze, które zniknęły ze stanu, są jeszcze chwilę rysowane
 *   jako „eksplodujące", zanim znikną z pola.
 * - ``useVolley``: gdy w dzienniku pojawia się nowa salwa (AFB/rzuty), przygotowuje listę
 *   pocisków do animacji (strona, tor, trafienie, opóźnienie).
 */

/**
 * Life of a destroyed unit on the field (T-0165): the bolts land at 1.1 s, the flash and the shock
 * follow, and the smoke puff (`.deathSmoke`, 1.2 s from 1.25 s) is the last layer, gone at 2.45 s.
 * Must equal the CSS total (asserted in `unitDeath.test.ts`); the stagger is added per unit.
 */
export const DYING_MS = 2450;
/**
 * Zgony jednej salwy NIE w tej samej chwili: kolejne egzemplarze giną co tyle ms (wybuchy
 * i dźwięki nie nakładają się w jeden huk), najwyżej `DIE_STAGGER_MAX` kroków.
 */
export const DIE_STAGGER_MS = 280;
const DIE_STAGGER_MAX = 6;
const VOLLEY_MS = 5200;
/**
 * After the dice land, how long a round's shots (and the defender's reply) keep the table busy:
 * the next round's volley starts only then - rounds never merge on screen.
 */
const ROUND_TAIL_MS = 2200;
const MAX_BOLTS_PER_SIDE = 22;
/** One side fires within this time, however many dice it has: a volley, then the answer. */
const SIDE_SPREAD_MS = 950;
/** The defender answers this long after the attacker when both roll at once. */
const REPLY_MS = 1150;

const SUSTAIN_MS = 1400;
/** Life of withdrawing ships (`shipRetreat` in the CSS, 2.8 s, plus the delays of the ranks). */
const LEAVING_MS = 5000;

export type ShipView = {
  ship: ShipEntity;
  dying: boolean;
  /** Opóźnienie śmierci tego egzemplarza (ms) — rozłożenie zgonów jednej salwy w czasie. */
  dieDelay: number;
  /** Okręt właśnie WYCOFUJE się z walki (odwrót) — odlatuje zamiast wybuchać. */
  leaving: boolean;
  justSustained: boolean;
};

/**
 * ``leaving`` = jednostki strony przeniesione w OSTATNIM odwrocie (baseType → liczba, z wpisu
 * RETREAT dziennika). Znikające egzemplarze tych typów odlatują; pozostałe (np. myśliwce bez
 * transportu, usunięte przy odwrocie) eksplodują jak zwykle.
 */
export function useDyingShips(
  ships: ShipEntity[],
  leaving: Record<string, number> | null = null,
): ShipView[] {
  const previous = useRef<ShipEntity[]>(ships);
  const latest = useRef<ShipEntity[]>(ships);
  latest.current = ships;
  const leavingRef = useRef(leaving);
  leavingRef.current = leaving;
  const [dying, setDying] = useState<ShipEntity[]>([]);
  const [delays, setDelays] = useState<Map<string, number>>(new Map());
  const placement = useRef<string[]>(ships.map((s) => s.id));
  const [departing, setDeparting] = useState<Set<string>>(new Set());
  // Egzemplarze, które WŁAŚNIE przyjęły Sustain Damage (były całe, teraz uszkodzone) —
  // błyskają tarczą przez chwilę, potem wracają do zwykłego wyglądu uszkodzonego.
  const [sustained, setSustained] = useState<Set<string>>(new Set());
  // Stabilna sygnatura składu floty: efekt reaguje tylko na realną zmianę egzemplarzy
  // (tablica ``ships`` jest nowa przy każdym renderze — zależność od niej kasowałaby timer).
  const signature = ships.map((s) => `${s.id}:${s.damaged ? 1 : 0}`).join(",");

  // Before the paint: a wiped fleet must not vanish until its wrecks are drawn.
  useLayoutEffect(() => {
    const ships = latest.current;
    const prev = previous.current;
    const current = new Set(ships.map((s) => s.id));
    const gone = prev.filter((s) => !current.has(s.id));
    const wasWhole = new Set(prev.filter((s) => !s.damaged).map((s) => s.id));
    const freshSustain = ships
      .filter((s) => s.damaged && wasWhole.has(s.id))
      .map((s) => s.id);
    previous.current = ships;
    if (freshSustain.length > 0) {
      setSustained((set) => new Set([...set, ...freshSustain]));
      window.setTimeout(() => {
        setSustained((set) => {
          const next = new Set(set);
          for (const id of freshSustain) next.delete(id);
          return next;
        });
      }, SUSTAIN_MS);
    }
    if (gone.length === 0) return;
    // Podział znikających: odlatujące (budżet z odwrotu wg typu) vs zniszczone.
    const budget = { ...(leavingRef.current ?? {}) };
    const leavingIds: string[] = [];
    for (const ship of gone) {
      if ((budget[ship.baseType] ?? 0) > 0) {
        budget[ship.baseType] -= 1;
        leavingIds.push(ship.id);
      }
    }
    if (leavingIds.length > 0) {
      setDeparting((set) => new Set([...set, ...leavingIds]));
    }
    // Kolejność zgonów: od pierwszej linii (indeks w szyku), co DIE_STAGGER_MS.
    const dyingNow = gone.filter((s) => !leavingIds.includes(s.id));
    const stagger = new Map(
      dyingNow.map((s, k) => [s.id, Math.min(k, DIE_STAGGER_MAX) * DIE_STAGGER_MS]),
    );
    setDelays((map) => new Map([...map, ...stagger]));
    const longest = Math.max(0, ...stagger.values());
    setDying((list) => [...list.filter((s) => !current.has(s.id)), ...gone]);
    window.setTimeout(() => {
      setDying((list) => list.filter((s) => !gone.some((g) => g.id === s.id)));
      setDeparting((set) => {
        const next = new Set(set);
        for (const id of leavingIds) next.delete(id);
        return next;
      });
      setDelays((map) => {
        const next = new Map(map);
        for (const g of gone) next.delete(g.id);
        return next;
      });
    }, leavingIds.length > 0 ? LEAVING_MS : DYING_MS + longest);
  }, [signature]);

  const alive = new Set(ships.map((s) => s.id));
  const views = new Map<string, ShipView>();
  for (const ship of ships) {
    views.set(ship.id, {
      ship,
      dying: false,
      dieDelay: 0,
      leaving: false,
      justSustained: sustained.has(ship.id),
    });
  }
  for (const ship of dying) {
    if (alive.has(ship.id)) continue;
    const leaves = departing.has(ship.id);
    views.set(ship.id, {
      ship,
      dying: !leaves,
      dieDelay: delays.get(ship.id) ?? 0,
      leaving: leaves,
      justSustained: false,
    });
  }
  // Konający okręt zostaje na SWOIM miejscu w szyku (nie przeskakuje na koniec szeregu):
  // kolejność z poprzedniego renderu, nowe egzemplarze na końcu. Przestawienie elementu
  // w DOM restartowałoby też jego animacje CSS (np. wlot floty).
  const order = [
    ...placement.current.filter((id) => views.has(id)),
    ...[...views.keys()].filter((id) => !placement.current.includes(id)),
  ];
  placement.current = order;
  return order.map((id) => views.get(id)!);
}

export type Bolt = {
  id: string;
  weapon?: Weapon;
  /** Strona strzelająca: lewa (atakujący) albo prawa (obrońca). */
  from: "left" | "right";
  hit: boolean;
  /** Typ jednostki, która oddała strzał (pocisk startuje z okrętu tego typu). */
  baseType: string;
  /** Indeks pocisku w obrębie typu — rozdziela strzały między egzemplarze. */
  shot: number;
  delayMs: number;
};

export type Volley = {
  id: number;
  phase: BattleLogEntry["phase"];
  bolts: Bolt[];
  /** Rzuty obu stron (do fizycznej animacji kostek na stole). */
  rolls: { left: BattleRoll[]; right: BattleRoll[] };
  /** Kiedy kości leżą już na stole (ms od początku salwy) — wtedy dopiero ruszają strzały. */
  diceMs: number;
  /** Shots that waited for a war sun on its way; their dice were thrown with an earlier volley. */
  late?: boolean;
  /** The war suns of these sides are still on their way when the shots begin: they are no targets yet. */
  sunless?: ("left" | "right")[];
  /** A Proxima Targeting VI roll (T-0147): drawn by `ProximaVolley`, not by `VolleyLayer`. */
  proxima?: ProximaRoll;
};

/**
 * One Proxima Targeting VI BOMBARDMENT roll (RULES.md 62.27, `technologies:proxima`): `own` = the
 * "identical roll against your own ground forces"; `cancelled` = hits the target's galvanized units
 * cancelled ("Cancel 1 hit ... for each of your galvanized units present").
 */
export type ProximaRoll = { own: boolean; cancelled: number };

/** The label the engine gives both Proxima rolls (`src/core/hooks/factions/bastion.py`). */
export const PROXIMA_LABEL = "Proxima Targeting VI";
const PROXIMA_OWN = "(own forces)";

/**
 * The Proxima roll a log entry records, or null for any other entry. The engine sends the roll's
 * target ("own"/"enemy") and the hits galvanized units cancelled after modifiers (T-0156); an old
 * save carries neither, so the target is read from the label and the cancelled hits are the dice
 * that hit minus the hits the roll kept.
 */
export function proximaOf(entry: BattleLogEntry): ProximaRoll | null {
  if (entry.phase !== "BOMBARDMENT" || !entry.label?.startsWith(PROXIMA_LABEL)) return null;
  // Only the two engine values are a fact: an old save still holds the target player id.
  const target = entry.target === "own" || entry.target === "enemy" ? entry.target : null;
  const own = target ? target === "own" : entry.label.includes(PROXIMA_OWN);
  if (typeof entry.cancelled === "number") {
    return { own, cancelled: Math.max(0, entry.cancelled) };
  }
  let rolled = 0;
  let kept = 0;
  for (const [side, rolls] of Object.entries(entry.rolls)) {
    if (rolls.length === 0) continue;
    rolled += rolls.reduce(
      (n, roll) => n + roll.dice.filter((d) => d + roll.modifier >= roll.hitsOn).length,
      0,
    );
    kept += entry.hits[side] ?? 0;
  }
  return { own, cancelled: Math.max(0, rolled - kept) };
}

function boltsFor(
  rollsOf: BattleRoll[],
  from: "left" | "right",
  volleyId: number,
  startMs: number,
  /** Odpowiedź obrońcy po atakującym — tylko, gdy obie strony strzelają w jednej salwie. */
  replyMs: number,
  /**
   * Types of the units that side has on the field, or null for a phase whose lances do not leave a
   * hull (BOMBARDMENT). A roll entry of no such type is not a ship's roll - The Crown of Thalnos
   * joins the owner's dice with `baseType` "crownDice", and a bolt from it would otherwise be fired
   * by an arbitrary ship. Its dice stay in `rolls` (the dice table and the roll label), but it
   * makes no bolt.
   */
  unitTypes: ReadonlySet<string> | null,
): Bolt[] {
  const dice = rollsOf
    .filter((roll) => !unitTypes || unitTypes.has(roll.baseType))
    .flatMap((roll) => {
      const weapon = weaponOf(roll);
      return roll.dice.map((value, shot) => ({
        baseType: roll.baseType,
        weapon,
        shot,
        hit: value + roll.modifier >= roll.hitsOn,
      }));
    });
  // Trafienia najpierw, żeby przy limicie pocisków zawsze były widoczne.
  const ordered = [
    ...dice.filter((d) => d.hit),
    ...dice.filter((d) => !d.hit),
  ].slice(0, MAX_BOLTS_PER_SIDE);
  return ordered.map((die, i) => ({
    id: `${volleyId}-${from}-${i}`,
    from,
    hit: die.hit,
    baseType: die.baseType,
    weapon: die.weapon,
    shot: die.shot,
    // Strzały ruszają dopiero, gdy kości leżą na stole.
    delayMs:
      startMs + (from === "right" ? replyMs : 0) + i * Math.min(190, SIDE_SPREAD_MS / ordered.length) +
      Math.random() * 60,
  }));
}

/** A war sun this close (ms) only delays the shots of a volley; a later one holds them back. */
const SUN_GRACE_MS = 1200;
const SUNS_THERE: Sides<number> = { left: 0, right: 0 };

/**
 * A war sun that is still in its wormhole neither fires nor is hit (T-0904). Its own shots, and the
 * shots at a fleet that is nothing but war suns, wait for it; everybody else fires on time. `due` = ms
 * until the suns of a side are there.
 */
export function awaitSuns(
  bolts: Bolt[],
  due: Sides<number>,
  onlySuns: Sides<boolean>,
): { bolts: Bolt[]; held: { bolts: Bolt[]; until: ("left" | "right")[] }[] } {
  const ready: Bolt[] = [];
  const held: { bolts: Bolt[]; until: ("left" | "right")[] }[] = [];
  for (const from of ["left", "right"] as const) {
    const enemy = from === "left" ? "right" : "left";
    for (const own of [true, false]) {
      const group = bolts.filter((b) => b.from === from && (b.baseType === "warsun") === own);
      if (group.length === 0) continue;
      const until = (["left", "right"] as const).filter((s) => (own && s === from) || (onlySuns[enemy] && s === enemy));
      const first = Math.min(...group.map((b) => b.delayMs));
      const lag = Math.max(0, ...until.map((side) => due[side])) - first;
      if (lag > SUN_GRACE_MS) held.push({ bolts: group.map((b) => ({ ...b, delayMs: b.delayMs - first })), until });
      else ready.push(...group.map((b) => (lag > 0 ? { ...b, delayMs: b.delayMs + lag } : b)));
    }
  }
  return { bolts: ready, held };
}

/**
 * Salwy w toku. Każda strona rzuca SAMA (kości + strzały niezależnie od drugiej): salwa rusza
 * przy rzucie strony (``sideRolls``), a gdy rzuci druga — tylko jej własna salwa. Wpisy dziennika
 * AFB / Ambush / bombardowania animują obie strony naraz. Both sides of ONE round may overlap;
 * a volley of another round (or another log entry) is queued until the previous one has finished
 * (bots roll quickly - rounds must not merge on screen). Every new log entry is animated, also
 * when several arrive in one state update.
 */
export function useVolley(view: BattleView | undefined, sunsAt: Sides<number> = SUNS_THERE): Volley[] {
  // Shots that wait for a war sun; looked at only while there are any.
  const waiting = useRef<{ id: number; bolts: Bolt[]; until: ("left" | "right")[] }[]>([]);
  const watch = useRef(0);
  /** The volleys that are queued and those on the table; nothing of them outlives the window. */
  const [timers] = useState(() => new Set<number>());
  const later = (act: () => void, ms: number) => {
    const timer = window.setTimeout(() => {
      timers.delete(timer);
      act();
    }, ms);
    timers.add(timer);
  };
  useEffect(
    () => () => {
      window.clearInterval(watch.current);
      timers.forEach((timer) => window.clearTimeout(timer));
      timers.clear();
    },
    [timers],
  );
  const seen = useRef<number | null>(null);
  const sideSeen = useRef<Set<string> | null>(null);
  const lastId = useRef(0);
  // Queue: when the table is free again (ms, Date.now()) and which round played last.
  const busyUntil = useRef(0);
  const lastRound = useRef<string | null>(null);
  const latest = useRef(view);
  latest.current = view;
  const [volleys, setVolleys] = useState<Volley[]>([]);
  const length = view?.log.length ?? 0;
  const round = view?.round ?? 0;
  const sideKey = Object.keys(view?.sideRolls ?? {}).sort().join(",");

  const launch = (
    phase: BattleLogEntry["phase"],
    left: BattleRoll[],
    right: BattleRoll[],
    /** Same key = same round (the other side's own roll may overlap); other key = queued. */
    roundKey: string,
    proxima: ProximaRoll | null = null,
  ) => {
    const view = latest.current;
    if (!view?.attacker || !view.defender) return;
    if (left.length === 0 && right.length === 0) return;
    const now = Date.now();
    const wait = roundKey === lastRound.current ? 0 : Math.max(0, busyUntil.current - now);
    lastRound.current = roundKey;
    const id = Math.max(now + wait, lastId.current + 1);
    lastId.current = id;
    const diceMs = diceLandMs(countDice(left), countDice(right));
    const startMs = volleyStartMs(countDice(left), countDice(right));
    busyUntil.current = Math.max(busyUntil.current, now + wait + startMs + ROUND_TAIL_MS);
    // The ships a side has when it rolls: relic dice (The Crown of Thalnos) are not a ship's roll.
    // A BOMBARDMENT is different on purpose: its lances fall from orbit (and Proxima draws one
    // strike per die), so every die there keeps its bolt whatever the entry's type.
    const types = (side: BattleSide | null) =>
      new Set((side?.units ?? []).map((unit) => unit.baseType));
    const [leftTypes, rightTypes] =
      phase === "BOMBARDMENT" ? [null, null] : [types(view.attacker), types(view.defender)];
    if (wait > 0) {
      later(
        () => play(id, phase, left, right, diceMs, startMs, proxima, leftTypes, rightTypes),
        wait,
      );
    } else {
      play(id, phase, left, right, diceMs, startMs, proxima, leftTypes, rightTypes);
    }
  };

  const play = (
    id: number,
    phase: BattleLogEntry["phase"],
    left: BattleRoll[],
    right: BattleRoll[],
    diceMs: number,
    startMs: number,
    proxima: ProximaRoll | null,
    leftTypes: ReadonlySet<string> | null,
    rightTypes: ReadonlySet<string> | null,
  ) => {
    const both = left.length > 0 && right.length > 0;
    const all = [
      ...boltsFor(left, "left", id, startMs, 0, leftTypes),
      ...boltsFor(right, "right", id, startMs, both ? REPLY_MS : 0, rightTypes),
    ];
    const due = (side: "left" | "right") => Math.max(0, sunsAt[side] - performance.now());
    const onlySuns = (types: ReadonlySet<string> | null) => types?.size === 1 && types.has("warsun");
    const { bolts, held } =
      phase === "COMBAT" || phase === "AMBUSH"
        ? awaitSuns(all, { left: due("left"), right: due("right") }, { left: onlySuns(leftTypes), right: onlySuns(rightTypes) })
        : { bolts: all, held: [] };
    if (held.length > 0) {
      waiting.current.push(...held.map((h) => ({ ...h, id })));
      window.clearInterval(watch.current);
      watch.current = window.setInterval(() => release(phase, due), 100);
    }
    const opens = Math.min(...bolts.map((b) => b.delayMs));
    const sunless = (["left", "right"] as const).filter((side) => due(side) > opens);
    setVolleys((list) => [
      ...list,
      {
        id,
        phase,
        rolls: { left, right },
        diceMs,
        ...(sunless.length > 0 ? { sunless } : {}),
        ...(proxima ? { proxima } : {}),
        bolts,
      },
    ]);
    later(
      () => setVolleys((list) => list.filter((v) => v.id !== id)),
      VOLLEY_MS + startMs,
    );
  };

  /** The sun is there: the shots that waited for it. */
  const release = (phase: BattleLogEntry["phase"], due: (side: "left" | "right") => number) => {
    const ripe = waiting.current.filter((w) => w.until.every((side) => due(side) === 0));
    if (ripe.length === 0) return;
    waiting.current = waiting.current.filter((w) => !ripe.includes(w));
    if (waiting.current.length === 0) window.clearInterval(watch.current);
    const id = Math.max(Date.now(), lastId.current + 1);
    lastId.current = id;
    setVolleys((list) => [
      ...list,
      { id, phase, late: true, rolls: { left: [], right: [] }, diceMs: 0, bolts: ripe.flatMap((w) => w.bolts) },
    ]);
    later(() => setVolleys((list) => list.filter((v) => v.id !== id)), VOLLEY_MS);
  };

  // Zależność tylko od długości dziennika (nowa salwa), nie od obiektu widoku — inaczej
  // każdy odczyt stanu kasowałby timer animacji.
  useEffect(() => {
    const view = latest.current;
    if (!view?.attacker || !view.defender) return;
    if (seen.current === null) {
      seen.current = length; // pierwszy odczyt: nie animuj tego, co już było
      return;
    }
    if (length <= seen.current) {
      seen.current = length;
      return;
    }
    const from = seen.current;
    seen.current = length;
    // Every new entry, in order (two rounds may arrive in one update - each gets its volley).
    for (const entry of view.log.slice(from, length)) {
      // Strony, które rzuciły wcześniej osobno (``early``), mają już swoją salwę.
      const early = new Set(entry.early ?? []);
      const side = (key: string) => (early.has(key) ? [] : (entry.rolls[key] ?? []));
      const proxima = proximaOf(entry);
      launch(
        entry.phase,
        side(view.attacker.faction),
        side(view.defender.faction),
        // Proxima's roll at its own forces waits for the first one to land ("if you do, make an
        // identical roll", T-0147): its own key queues it.
        `${entry.phase === "COMBAT" ? "C" : entry.phase}:${entry.round}${proxima?.own ? ":own" : ""}`,
        proxima,
      );
    }
  }, [length]);

  // Rzut jednej strony, zanim rzuci druga.
  useEffect(() => {
    const view = latest.current;
    if (!view?.attacker || !view.defender) return;
    const rolled = view.sideRolls ?? {};
    if (sideSeen.current === null) {
      // Pierwszy odczyt: to, co już leży, nie jest animowane od nowa.
      sideSeen.current = new Set(Object.keys(rolled).map((k) => `${round}:${k}`));
      return;
    }
    for (const [faction, rolls] of Object.entries(rolled)) {
      const key = `${round}:${faction}`;
      if (sideSeen.current.has(key)) continue;
      sideSeen.current.add(key);
      if (faction === view.attacker.faction) launch("COMBAT", rolls, [], `C:${round}`);
      else launch("COMBAT", [], rolls, `C:${round}`);
    }
  }, [sideKey, round]);

  return volleys;
}

/** Najwyższe widziane „życie" strony (pasek HP = bieżące / startowe). */
export function useMaxHp(key: string, hp: number): number {
  const best = useRef<{ key: string; hp: number }>({ key, hp });
  if (best.current.key !== key) best.current = { key, hp };
  if (hp > best.current.hp) best.current.hp = hp;
  return best.current.hp;
}
