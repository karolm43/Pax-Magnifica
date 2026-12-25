import { useCallback, useEffect, useRef, useState } from "react";
import { useParams } from "react-router-dom";
import { useAppStore, useSettingsStore, type EffectMove } from "@/state/appStore";
import { useBoardEditor } from "@/api/useBoardEditor";
import { useGameState } from "@/api/useGameState";
import { useGameData } from "@/state/useGameContext";
import { DEFAULT_GAME_ID } from "@/config";
import { lookupUnit } from "@/entities/lookup/units";
import { pickKey, type DraftPick } from "@/domains/movement/routeTypes";
import { heldPiecePx } from "@/domains/presence/HeldPieces";
import { useHeldStore } from "@/domains/presence/heldStore";
import { canActAs, useNetworkMe } from "@/domains/network/useNetworkMe";
import { ESCAPE_PRIORITY, useEscapeLayer } from "@/ds";
import { canActivateNow } from "../../useCanActivateSystem";
import { useUnitHand } from "../../unitHandStore";
import type { DragGhost } from "../UnitDragGhost";
import { clientToLayoutPx, getUiScale } from "@/utils/layoutViewport";
import { isShipUnit } from "../UnitStack/unitType";
import { baseTypeOf, isCargoUnit, isStructureUnit, movesAsCargo } from "../UnitStack/cargo";
import {
  canTakeMoreUnits,
  heldUnits,
  scoopStack,
  stackKey,
  unitStackAt,
} from "../UnitStack/scoop";
import type { MultiSelection } from "../UnitStack/selectionCapacity";

/**
 * Drag-and-drop przeciągania jednostek na mapie (God-Mode, bez reguł).
 *
 * Dwa źródła tarcia, oba rozwiązane tutaj:
 *
 * 1. **Pan mapy łapie gest.** Mapa przewija się biblioteką ``dragscroll``, która
 *    binduje natywny ``mousedown`` (bubbling) na kontenerze ``.dragscroll`` i na nim
 *    startuje przewijanie. React ``stopPropagation`` nie zatrzymuje tego natywnie,
 *    dlatego podpinamy WŁASNE natywne listenery w fazie CAPTURE na elemencie sprite'a
 *    (``mousedown``/``touchstart``) i wołamy ``stopPropagation`` — zdarzenie nie dociera
 *    do kontenera dragscroll, więc chwytając jednostkę NIE przesuwasz planszy.
 *
 * 2. **Tooltip zasłania w trakcie.** Gdy ruch przekroczy próg (``DRAG_THRESHOLD``),
 *    ustawiamy w store ``isDraggingUnit`` — tooltip jednostki nie pokazuje się i jest
 *    chowany na czas przeciągania (patrz useTabsAndTooltips).
 *
 * Krótszy ruch niż próg zostaje zwykłym klikiem (dossier). Cel upuszczenia czytamy z
 * DOM pod kursorem (``elementFromPoint``): kafelek ``id="tile-<pozycja>"``, planeta
 * ``data-search-key="planet:<id>"``, inaczej orbita (``"space"``). Po upuszczeniu na inną
 * strefę: stos >1 → pytanie „ile przenieść" (``beginUnitDrop``), 1 szt. → ruch od razu.
 *
 * While the left button is down the player can scoop up more units of the SAME system (Move Ships
 * step and effect moves): right click +1, Shift + right click as many as fit, or sweeping over a
 * stack with Ctrl. The hand is then the ordinary Ctrl selection (``multiSelect``), so dropping it
 * has one code path. Esc puts everything back.
 */

// Ruch (px ekranu) odróżniający przeciąganie od kliknięcia. Spójny z progiem
// pan-vs-klik w SystemHexTarget (tam 6px) — tu nieco większy, by start dragu był
// zdecydowany i drobne drgnięcie nie blokowało otwarcia dossier.
export const DRAG_THRESHOLD = 8;

/** How to start moving when no system is active yet. */
export const ACTIVATE_FIRST_NOTICE =
  "Activate a system first: drag a command token from your tactic pool onto it, or press Activate system.";

/** Dane przeciąganej jednostki (skąd, co, ile, czyja). */
export type UnitDragData = {
  fromPosition: string;
  fromZone: string; // "space" albo ID planety
  faction: string;
  asyncId: string;
  count: number;
};

/** Grupa zaznaczona Ctrl+klikiem, do której należy przeciągana jednostka (lub null). */
function groupFor(info: UnitDragData): MultiSelection | null {
  const sel = useAppStore.getState().multiSelect;
  if (
    !sel ||
    sel.fromPosition !== info.fromPosition ||
    sel.faction !== info.faction ||
    !sel.items[`${info.asyncId}|${info.fromZone}`]
  ) {
    return null;
  }
  return sel;
}

/** Everything the drag of ``info`` carries: its Ctrl group, or just the whole stack. */
function carriedBy(info: UnitDragData): MultiSelection {
  const { fromPosition, fromZone, faction, asyncId, count } = info;
  return (
    groupFor(info) ?? {
      fromPosition,
      faction,
      items: { [stackKey({ asyncId, zone: fromZone })]: { asyncId, fromZone, count } },
    }
  );
}

/**
 * Klucz stosu w otwartym ruchu z efektu (``UnitMovesField``) albo null, gdy tego stosu ten
 * ruch nie dotyczy (wtedy przeciąganie działa jak zwykle).
 */
function effectKeyOf(effect: EffectMove | null, info: UnitDragData): string | null {
  if (!effect || info.faction !== effect.faction) return null;
  const base = baseTypeOf(info.asyncId);
  if (info.fromZone === "space") {
    const plain = `${info.fromPosition}|${base}`;
    if (effect.dests[plain]) return plain;
  }
  const zoned = `${info.fromPosition}|${info.fromZone}|${base}`;
  return effect.dests[zoned] ? zoned : null;
}

/**
 * Scale the map is drawn at, read from a node inside it (1 where there is no layout).
 * The rect/offset ratio is client/layout = mapZoom x uiScale; dividing out the UI
 * scale (T-0703) leaves the map zoom, which is what the drag ghost sizes by.
 */
export function renderedScale(node: HTMLElement): number {
  const { width } = node.getBoundingClientRect();
  return width > 0 && node.offsetWidth > 0 ? width / node.offsetWidth / getUiScale() : 1;
}

/** The right button outlived the drag: its context menu must not open on the map. */
function swallowNextContextMenu() {
  const controller = new AbortController();
  const options = { capture: true, signal: controller.signal };
  window.addEventListener(
    "contextmenu",
    (e) => {
      e.preventDefault();
      e.stopPropagation();
      controller.abort();
    },
    options,
  );
  window.addEventListener("pointerdown", () => controller.abort(), options);
}

type RawZone = { position: string; zone: string; label: string } | null;

/** Surowa strefa pod kursorem (kafelek + planeta/orbita), bez reguł umiejscowienia. */
export function rawZoneAt(clientX: number, clientY: number): RawZone {
  const el = document.elementFromPoint(clientX, clientY);
  if (!el) return null;
  const tile = el.closest<HTMLElement>('[id^="tile-"]');
  if (!tile) return null;
  const position = tile.id.slice("tile-".length);
  // Planeta pod kursorem? Koła planet są wyżej niż hex-target i niosą search-key.
  const planetEl = el.closest<HTMLElement>('[data-search-key^="planet:"]');
  if (planetEl) {
    const planetId = planetEl
      .getAttribute("data-search-key")!
      .slice("planet:".length);
    return { position, zone: planetId, label: planetId };
  }
  return { position, zone: "space", label: "Space" };
}

/** Rozstrzygnięty cel: strefa po regule umiejscowienia + czy ruch dozwolony. */
type ResolvedTarget = {
  position: string;
  zone: string;
  label: string;
  valid: boolean;
} | null;

/**
 * Nakłada regułę umiejscowienia (RULES.md 26) na surowy cel pod kursorem:
 * - STATEK upuszczony na planetę → trafia w ORBITĘ tego samego kafelka (gracz wskazał
 *   system) — wygodne mapowanie gestu, zawsze dozwolone.
 * - SIŁA NAZIEMNA/STRUKTURA upuszczona na orbitę → brak sensownej planety-celu →
 *   niedozwolone (``valid=false``), front nie wykona ruchu.
 * - Upuszczenie w tę samą strefę co źródło → niedozwolone (brak ruchu).
 */
/* Siły naziemne transportowalne jako ładunek (piechota/mech). Myśliwiec (ff) jest
   statkiem (orbita), więc nie podlega wyjątkowi „naziemne w przestrzeni". */
const GROUND_CARGO_ASYNC = new Set(["gf", "mf"]);

function resolveTarget(
  data: UnitDragData,
  clientX: number,
  clientY: number,
  activeSystem: string | null,
  freeDrag: boolean,
  group: boolean,
): ResolvedTarget {
  const raw = rawZoneAt(clientX, clientY);
  if (!raw) return null;
  // Grupa (Ctrl+zaznaczenie) jedzie zawsze walidowanym ruchem do przestrzeni
  // aktywnego systemu — niezależnie od tego, co jest przeciągane z grupy.
  if (group) {
    return {
      position: raw.position,
      zone: "space",
      label: "Space",
      valid: activeSystem !== null && raw.position === activeSystem,
    };
  }
  // Bez swobodnego draggingu (God-Mode wyłączony) wolno tylko ruch taktyczny do
  // przestrzeni aktywnego systemu; reszta reguł poniżej (ładunek itd.) zostaje.
  if (!freeDrag && (activeSystem === null || raw.position !== activeSystem)) {
    return {
      position: raw.position,
      zone: raw.zone,
      label: raw.label,
      valid: false,
    };
  }
  const ship = isShipUnit(data.asyncId);
  const inTactical = activeSystem !== null;
  let zone = raw.zone;
  let label = raw.label;
  let valid = true;
  if (ship && zone !== "space") {
    // Statek na planetę → orbita tego kafelka.
    zone = "space";
    label = "Space";
  } else if (!ship && zone === "space") {
    // Siła naziemna/struktura w przestrzeni jest zabroniona w stanie spoczynkowym,
    // ALE podczas akcji taktycznej piechota/mech jadą jako ŁADUNEK i stoją w
    // przestrzeni AKTYWNEGO systemu aż do Commit Ground Forces (RULES.md 26 wyjątek
    // transportu / 32.3). Dopuszczamy je TYLKO na orbitę aktywnego systemu (załadunek
    // z przestrzeni) — ale realny transport z planety robi okno „Load transport".
    const isCargoToActive =
      inTactical &&
      raw.position === activeSystem &&
      GROUND_CARGO_ASYNC.has(data.asyncId);
    if (!isCargoToActive) {
      valid = false;
    }
  } else if (!ship && zone !== "space" && inTactical) {
    // RULES.md 32.3/R_invasion: podczas ruchu NIE wolno przenosić sił naziemnych
    // planeta→planeta — lądowanie na planecie to osobny krok Commit Ground Forces.
    // Zdejmowanie piechoty z planety na statek robi okno „Load transport", nie drag.
    valid = false;
  }
  // Brak ruchu, gdy cel = źródło.
  if (
    valid &&
    raw.position === data.fromPosition &&
    zone === data.fromZone
  ) {
    valid = false;
  }
  return { position: raw.position, zone, label, valid };
}

export function useUnitDrag(data: UnitDragData | null) {
  const params = useParams<{ mapid: string }>();
  const gameId = params.mapid ?? DEFAULT_GAME_ID;
  const { data: gameState } = useGameState(gameId);
  const gameData = useGameData();
  const beginUnitDrop = useAppStore((s) => s.beginUnitDrop);
  const setDraggingUnit = useAppStore((s) => s.setDraggingUnit);
  const setDragOver = useAppStore((s) => s.setDragOver);
  const openLoadTransport = useAppStore((s) => s.openLoadTransport);
  const setDragLoadTarget = useAppStore((s) => s.setDragLoadTarget);
  const { moveUnit, moveShips } = useBoardEditor();
  const freeDrag = useSettingsStore((s) => s.settings.freeUnitDrag);
  const freeDragRef = useRef(freeDrag);
  freeDragRef.current = freeDrag;
  const [ghost, setGhost] = useState<DragGhost | null>(null);

  // playerData w ref — do sprawdzenia capacity statku pod kursorem (lookupUnit)
  // w natywnych listenerach bez przebudowy domknięcia.
  const playersRef = useRef(gameData?.playerData);
  playersRef.current = gameData?.playerData;

  // Najświeższe dane jednostki w ref — natywne listenery nie łapią ich przez domknięcie.
  const dataRef = useRef<UnitDragData | null>(data);
  dataRef.current = data;

  // Aktywny system w ref (dla wyjątku transportu w ``resolveTarget``) — natywne
  // listenery czytają świeżą wartość bez przebudowy domknięcia.
  const activeSystemRef = useRef<string | null>(gameState?.activeSystem ?? null);
  activeSystemRef.current = gameState?.activeSystem ?? null;
  const gameStateRef = useRef(gameState);
  gameStateRef.current = gameState;
  const { data: networkMe } = useNetworkMe();
  const networkMeRef = useRef(networkMe);
  networkMeRef.current = networkMe;
  const tacticalStepRef = useRef<string | null>(gameState?.tacticalStep ?? null);
  tacticalStepRef.current = gameState?.tacticalStep ?? null;

  // Statek-nosiciel pod kursorem, na który upuszczenie DANEGO ładunku otworzy okno
  // załadunku (ten sam warunek dla feedbacku w ``onMove`` i akcji w ``endDrag``).
  // Zwraca ``{asyncId, position}`` albo null. Warunki: akcja taktyczna, przeciągany
  // ładunek, statek tej samej frakcji w TYM SAMYM systemie, inny niż ładunek, z capacity.
  const loadShipAt = useCallback(
    (clientX: number, clientY: number, info: UnitDragData) => {
      if (activeSystemRef.current === null || !isCargoUnit(info.asyncId)) return null;
      const ship = unitStackAt(clientX, clientY);
      if (
        !ship ||
        ship.faction !== info.faction ||
        ship.position !== info.fromPosition ||
        ship.asyncId === info.asyncId
      ) {
        return null;
      }
      const player = playersRef.current?.find((p) => p.faction === info.faction);
      const unit = player ? lookupUnit(ship.asyncId, info.faction, player) : null;
      // Nosiciel = STATEK z capacity. Struktury (space dock, PDS) mają capacity w
      // danych, ale NIE przewożą jednostek — wykluczamy je (bug: ładowanie do doku).
      const cap = unit?.capacityValue ?? 0;
      const isStructure = unit?.isStructure === true || ship.asyncId === "sd" || ship.asyncId === "pd";
      return cap > 0 && !isStructure
        ? { asyncId: ship.asyncId, position: ship.position }
        : null;
    },
    [],
  );

  // Stan jednego aktywnego przeciągania (ref — bez re-renderów na mousemove).
  const drag = useRef<{
    startX: number;
    startY: number;
    active: boolean; // czy przekroczono próg (realne przeciąganie)
    scale: number; // map zoom of the grabbed stack
    /** Stack under the pointer that Ctrl already swept (one scoop per entry). */
    swept: string | null;
    /** The right button is down: its context menu must not open on the map. */
    rightDown: boolean;
  } | null>(null);
  /** Removes the window listeners of the gesture under way. */
  const stopListening = useRef<(() => void) | null>(null);
  // Klik po udanym dragu musi być zgaszony (inaczej otworzyłby dossier).
  const justDragged = useRef(false);
  // Sprzątanie natywnych listenerów sprite'a (ustawiane w dragRef).
  const cleanupRef = useRef<(() => void) | null>(null);

  const endDrag = useCallback(
    (clientX: number, clientY: number, committed: boolean) => {
      const d = drag.current;
      const info = dataRef.current;
      drag.current = null;
      stopListening.current?.();
      stopListening.current = null;
      if (d?.rightDown) swallowNextContextMenu();
      if (d?.active) {
        useHeldStore.getState().clearHeld();
        useUnitHand.getState().setHand(null);
      }
      setGhost(null);
      setDraggingUnit(false);
      setDragOver(null);
      setDragLoadTarget(null);
      document.body.classList.remove("dragging-unit");
      useAppStore.getState().setEffectMoveDrag(null);
      if (!d || !d.active || !committed || !info) return;
      justDragged.current = true;

      // Ruch z efektu (okno decyzji): upuszczenie na legalny cel planuje ruch w tym oknie;
      // poza celem - nic (żadnego ruchu God-Mode jednostką, którą okno właśnie przenosi).
      const effect = useAppStore.getState().effectMove;
      const effectKey = effectKeyOf(effect, info);
      if (effect && effectKey) {
        const raw = rawZoneAt(clientX, clientY);
        // Zaznaczona grupa (Ctrl) jedzie cała, inaczej przeciągany stos.
        const group = groupFor(info);
        const items = group
          ? Object.values(group.items)
              .filter((it) => it.fromZone === "space")
              .map((it) => ({
                key: `${group.fromPosition}|${baseTypeOf(it.asyncId)}`,
                count: it.count,
              }))
          : [{ key: effectKey, count: info.count }];
        const legal = raw
          ? items.filter((it) => effect.dests[it.key]?.includes(raw.position))
          : [];
        if (raw && legal.length > 0) {
          effect.onDrop(legal, raw.position);
          if (group) useAppStore.getState().clearMultiSelect();
        }
        return;
      }

      // GRUPA (Ctrl+zaznaczenie): jedna walidowana komenda ruchu dla wszystkich
      // zaznaczonych — statki jako ``ships``, myśliwce/piechota/mechy jako ``cargo``.
      const group = groupFor(info);
      if (group) {
        const gt = resolveTarget(
          info,
          clientX,
          clientY,
          activeSystemRef.current,
          freeDragRef.current,
          true,
        );
        if (!gt || !gt.valid || gt.position === group.fromPosition) return;
        const ships: { baseType: string; count: number }[] = [];
        const cargo: { baseType: string; count: number; fromZone: string }[] = [];
        for (const it of Object.values(group.items)) {
          if (
            movesAsCargo(
              it.asyncId,
              group.faction,
              playersRef.current?.find((p) => p.faction === group.faction),
            )
          ) {
            cargo.push({
              baseType: baseTypeOf(it.asyncId),
              count: it.count,
              fromZone: it.fromZone,
            });
          } else if (!isStructureUnit(it.asyncId)) {
            ships.push({ baseType: baseTypeOf(it.asyncId), count: it.count });
          }
        }
        useAppStore.getState().clearMultiSelect();
        // Move Ships step: the group does not fly yet, it joins the flight plan (T-0879).
        if (tacticalStepRef.current === "MOVEMENT") {
          const picks: Record<string, DraftPick> = {};
          for (const s of ships) {
            const pick: DraftPick = {
              kind: "ship",
              position: group.fromPosition,
              zone: "space",
              baseType: s.baseType,
              count: s.count,
              max: s.count,
            };
            picks[pickKey(pick)] = pick;
          }
          for (const c of cargo) {
            const pick: DraftPick = {
              kind: "cargo",
              position: group.fromPosition,
              zone: c.fromZone,
              baseType: c.baseType,
              count: c.count,
              max: c.count,
            };
            picks[pickKey(pick)] = pick;
          }
          useAppStore.getState().openMoveDraftWith(group.fromPosition, group.faction, picks);
          return;
        }
        void moveShips({
          fromPosition: group.fromPosition,
          faction: group.faction,
          ships,
          cargo,
        });
        return;
      }

      // „Wkładanie do statku": upuszczenie ŁADUNKU NA statek-nosiciela z capacity →
      // otwórz okno załadunku (ekwipunek statku) z preselekcją tej jednostki.
      const loadShip = loadShipAt(clientX, clientY, info);
      if (loadShip) {
        openLoadTransport({
          fromPosition: loadShip.position,
          faction: info.faction,
          shipAsyncId: loadShip.asyncId,
          preselect: { asyncId: info.asyncId, fromZone: info.fromZone, count: 1 },
        });
        return;
      }

      const target = resolveTarget(
        info,
        clientX,
        clientY,
        activeSystemRef.current,
        freeDragRef.current,
        false,
      );
      if (!target || !target.valid) return; // niedozwolony cel = brak ruchu

      // Ruch TAKTYCZNY (walidowany): cel = aktywny system podczas akcji taktycznej.
      // Idzie przez /tactical/move (reguły + capacity). Poza tym — God-Mode /units/move.
      const toActive =
        activeSystemRef.current !== null &&
        target.position === activeSystemRef.current &&
        target.zone === "space";

      // Move Ships step: a plain drag puts the whole stack into the flight plan, like Ctrl + drag.
      if (toActive && tacticalStepRef.current === "MOVEMENT") {
        // Already in the active system: nothing flies (same as the Ctrl group above).
        if (info.fromPosition === target.position) return;
        const asCargo =
          info.fromZone !== "space" ||
          movesAsCargo(
            info.asyncId,
            info.faction,
            playersRef.current?.find((p) => p.faction === info.faction),
          );
        const pick: DraftPick = {
          kind: asCargo ? "cargo" : "ship",
          position: info.fromPosition,
          zone: info.fromZone,
          baseType: baseTypeOf(info.asyncId),
          count: info.count,
          max: info.count,
        };
        useAppStore
          .getState()
          .openMoveDraftWith(info.fromPosition, info.faction, { [pickKey(pick)]: pick });
        return;
      }

      if (info.count <= 1) {
        if (toActive) {
          const baseType = baseTypeOf(info.asyncId);
          // Myśliwiec z Fighter II ma własny ruch - rusza sam, bez nosiciela.
          const asCargo = movesAsCargo(
            info.asyncId,
            info.faction,
            playersRef.current?.find((p) => p.faction === info.faction),
          );
          void moveShips({
            fromPosition: info.fromPosition,
            faction: info.faction,
            ...(asCargo
              ? { cargo: [{ baseType, count: 1 }] }
              : { baseType, count: 1 }),
          });
        } else {
          void moveUnit({
            fromPosition: info.fromPosition,
            fromZone: info.fromZone,
            toPosition: target.position,
            toZone: target.zone,
            faction: info.faction,
            asyncId: info.asyncId,
            count: 1,
          });
        }
        return;
      }
      beginUnitDrop({
        fromPosition: info.fromPosition,
        fromZone: info.fromZone,
        toPosition: target.position,
        toZone: target.zone,
        toLabel: target.label,
        faction: info.faction,
        asyncId: info.asyncId,
        available: info.count,
        tactical: toActive,
      });
    },
    [
      beginUnitDrop,
      moveUnit,
      moveShips,
      openLoadTransport,
      loadShipAt,
      setDraggingUnit,
      setDragOver,
      setDragLoadTarget,
    ],
  );

  /** Scooping works where a group can be moved: the Move Ships step and effect moves. */
  const canScoop = (info: UnitDragData) => {
    const effect = useAppStore.getState().effectMove;
    if (effect?.onPick) return false;
    return (
      effectKeyOf(effect, info) !== null ||
      (tacticalStepRef.current === "MOVEMENT" &&
        activeSystemRef.current !== null &&
        info.fromPosition !== activeSystemRef.current &&
        !isStructureUnit(info.asyncId))
    );
  };

  /** Publishes the current hand: ``heldStore`` (what), ``unitHandStore`` (from where, HUD). */
  const showHand = (info: UnitDragData, scale: number) => {
    const selection = carriedBy(info);
    const pieces = heldUnits(selection);
    useHeldStore.getState().setHeld(info.faction, pieces);
    if (useAppStore.getState().effectMove?.onPick) {
      // Direct picking (Ahk Ravin cargo): no flotilla hand, no capacity badge at the pointer.
      useUnitHand.getState().setHand(null);
      return;
    }
    useUnitHand.getState().setHand({
      selection,
      canTakeMore:
        canScoop(info) &&
        canTakeMoreUnits(selection, playersRef.current, useAppStore.getState().effectMove),
      reach: Math.max(...pieces.map((p) => heldPiecePx(p, scale))) / 2,
    });
  };

  /** The press became a drag: the units are in the hand now. */
  const pickUp = (d: NonNullable<typeof drag.current>, info: UnitDragData) => {
    d.active = true;
    setDraggingUnit(true); // chowa tooltip
    // Globalnie wyłącz zaznaczanie tekstu/grafiki na czas gestu — szarpnięcie
    // poza sprite nie zaznacza wtedy sąsiednich kafelków „jak w przeglądarce".
    document.body.classList.add("dragging-unit");
    showHand(info, d.scale);
    const { effectMove, setNotice } = useAppStore.getState();
    if (
      activeSystemRef.current !== null ||
      freeDragRef.current ||
      effectKeyOf(effectMove, info) !== null ||
      !isShipUnit(info.asyncId)
    ) {
      return;
    }
    // Own ships, no active system: nothing can move yet - say how to start.
    const owner = playersRef.current?.find((p) => p.faction === info.faction);
    if (
      canActAs(networkMeRef.current, owner?.discordId) &&
      canActivateNow(owner, gameStateRef.current)
    ) {
      setNotice(ACTIVATE_FIRST_NOTICE, "info");
    }
  };

  /** Takes units of the stack under the pointer along; ``sweep`` = passing over it with Ctrl. */
  const scoopAt = (x: number, y: number, all: boolean, sweep: boolean) => {
    const d = drag.current;
    const info = dataRef.current;
    const stack = unitStackAt(x, y);
    if (!d || !info || !stack || !canScoop(info)) return;
    const result = scoopStack(
      carriedBy(info),
      stack,
      all,
      playersRef.current,
      useAppStore.getState().effectMove,
    );
    if ("refusal" in result) {
      // A sweep crosses many stacks on its way: only a full cargo hold is worth a word.
      if (!sweep || result.reason === "capacity") useUnitHand.getState().refuse(result.refusal);
      return;
    }
    useAppStore.setState({ multiSelect: result.selection });
    showHand(info, d.scale);
  };

  /** Follows the pointer: the hand, the drop target, the ship that would take the cargo. */
  const track = (x: number, y: number) => {
    const d = drag.current;
    const info = dataRef.current;
    if (!d || !info) return;
    const { pieces } = useHeldStore.getState();
    const effect = useAppStore.getState().effectMove;
    const effectKey = effectKeyOf(effect, info);
    if (effect && effectKey) {
      // Ruch z efektu: świecą cele jednostki, kafelek pod kursorem zielony/czerwony.
      // Ghost position is layout px (T-0703); x/y stay client px for hit-testing below.
      setGhost({ x: clientToLayoutPx(x), y: clientToLayoutPx(y), pieces, scale: d.scale });
      if (useAppStore.getState().effectMoveDrag !== effectKey) {
        useAppStore.getState().setEffectMoveDrag(effectKey);
      }
      const raw = rawZoneAt(x, y);
      setDragOver(
        raw
          ? {
              position: raw.position,
              zone: "space",
              valid: effect.dests[effectKey].includes(raw.position),
            }
          : null,
      );
      return;
    }
    // Czy pod kursorem jest statek-nosiciel do załadunku? (feedback „włóż do statku").
    const group = groupFor(info);
    // W trybie grupy nie ma „włóż do statku" — cała grupa jedzie do aktywnego systemu.
    const loadShip = group ? null : loadShipAt(x, y, info);
    setGhost({
      x: clientToLayoutPx(x),
      y: clientToLayoutPx(y),
      pieces,
      scale: d.scale,
      loading: loadShip !== null,
    });
    setDragLoadTarget(loadShip);
    // Podświetl kafelek-cel pod kursorem (planszówkowy feedback „tu upuścisz").
    // Gdy celujemy w statek-nosiciela, NIE pokazujemy zwykłego drop-highlightu
    // (załadunek ma własny sygnał na statku + duchu).
    const target = loadShip
      ? null
      : resolveTarget(info, x, y, activeSystemRef.current, freeDragRef.current, group !== null);
    setDragOver(
      target ? { position: target.position, zone: target.zone, valid: target.valid } : null,
    );
  };

  const onPointerMove = (e: PointerEvent) => {
    const d = drag.current;
    const info = dataRef.current;
    if (!d || !info) return;
    // Left button let go while the right one is still down: no ``pointerup`` comes for that.
    if (d.active && e.pointerType === "mouse" && (e.buttons & 1) === 0) {
      endDrag(e.clientX, e.clientY, true);
      return;
    }
    const travel = Math.hypot(
      clientToLayoutPx(e.clientX - d.startX),
      clientToLayoutPx(e.clientY - d.startY),
    );
    if (!d.active && travel < DRAG_THRESHOLD) return;
    if (!d.active) pickUp(d, info);
    e.preventDefault();
    const under = unitStackAt(e.clientX, e.clientY);
    const underKey = under ? `${under.position}|${under.faction}|${stackKey(under)}` : null;
    if (underKey !== d.swept) {
      d.swept = null;
      if (underKey && (e.ctrlKey || e.metaKey)) {
        d.swept = underKey;
        scoopAt(e.clientX, e.clientY, true, true);
      }
    }
    track(e.clientX, e.clientY);
  };

  /** Right button during the drag: take units along instead of opening the system window. */
  const onRightDown = (e: MouseEvent) => {
    const d = drag.current;
    const info = dataRef.current;
    if (e.button !== 2 || !d || !info) return;
    e.preventDefault();
    e.stopPropagation();
    d.rightDown = true;
    if (!d.active) pickUp(d, info);
    scoopAt(e.clientX, e.clientY, e.shiftKey, false);
    track(e.clientX, e.clientY);
  };

  // The window listeners live only during a gesture (every stack on the map has this hook) and
  // call the newest closures through this ref. On window: the pointer leaves the sprite at once.
  const gesture = useRef({ onPointerMove, onRightDown, endDrag });
  gesture.current = { onPointerMove, onRightDown, endDrag };

  const listen = useCallback(() => {
    stopListening.current?.();
    const controller = new AbortController();
    const { signal } = controller;
    stopListening.current = () => controller.abort();
    window.addEventListener("pointermove", (e) => gesture.current.onPointerMove(e), {
      passive: false,
      signal,
    });
    window.addEventListener(
      "pointerup",
      (e) => gesture.current.endDrag(e.clientX, e.clientY, true),
      { signal },
    );
    window.addEventListener("pointercancel", () => gesture.current.endDrag(0, 0, false), {
      signal,
    });
    window.addEventListener("mousedown", (e) => gesture.current.onRightDown(e), {
      capture: true,
      signal,
    });
    window.addEventListener(
      "contextmenu",
      (e) => {
        e.preventDefault();
        e.stopPropagation();
        if (drag.current) drag.current.rightDown = false;
      },
      { capture: true, signal },
    );
  }, []);

  // Esc: everything goes back where it was, nothing moves.
  useEscapeLayer(
    ESCAPE_PRIORITY.transient,
    () => {
      endDrag(0, 0, false);
      useAppStore.getState().clearMultiSelect();
      justDragged.current = true; // the button is still down: letting it go is not a click
    },
    ghost !== null,
  );

  // The stack can vanish under the hand (a new game state): do not leave the hand behind.
  useEffect(
    () => () => {
      if (drag.current) gesture.current.endDrag(0, 0, false);
    },
    [],
  );

  // Callback ref: podpina natywne listenery startu gestu w fazie CAPTURE na sprite'cie.
  // Capture + stopPropagation blokuje dragscroll (pan) ZANIM złapie mousedown.
  const dragRef = useCallback((node: HTMLElement | null) => {
    const cleanup = cleanupRef.current;
    if (cleanup) {
      cleanup();
      cleanupRef.current = null;
    }
    if (!node) return;

    const start = (clientX: number, clientY: number) => {
      const info = dataRef.current;
      if (!info) return;
      // Spectator (T-0475): read-only — no tactical or god-mode unit drag at all.
      if (networkMeRef.current?.spectator) return;
      justDragged.current = false;
      drag.current = {
        startX: clientX,
        startY: clientY,
        active: false,
        scale: renderedScale(node),
        // The pointer starts on the grabbed stack: that is not "entering" it.
        swept: `${info.fromPosition}|${info.faction}|${info.asyncId}|${info.fromZone}`,
        rightDown: false,
      };
      listen();
    };
    const onMouseDown = (e: MouseEvent) => {
      if (e.button !== 0 || !dataRef.current) return;
      e.stopPropagation(); // nie pozwól dragscroll zacząć pana
      start(e.clientX, e.clientY);
    };
    const onTouchStart = (e: TouchEvent) => {
      if (!dataRef.current || e.touches.length !== 1) return;
      e.stopPropagation();
      start(e.touches[0].clientX, e.touches[0].clientY);
    };
    // Natywny HTML5 drag obrazka (``<img>`` sprite'a) tworzy „ducha obrazka"
    // przeglądarki i przejmuje gest — tłumimy go twardo.
    const onDragStart = (e: DragEvent) => e.preventDefault();
    node.addEventListener("mousedown", onMouseDown, { capture: true });
    node.addEventListener("touchstart", onTouchStart, {
      capture: true,
      passive: true,
    });
    node.addEventListener("dragstart", onDragStart);
    cleanupRef.current = () => {
      node.removeEventListener("mousedown", onMouseDown, { capture: true });
      node.removeEventListener("touchstart", onTouchStart, { capture: true });
      node.removeEventListener("dragstart", onDragStart);
    };
  }, [listen]);

  // Gasi klik tuż po udanym przeciąganiu (jednorazowo) — dossier się nie otwiera.
  const ctrlPickUnit = useAppStore((s) => s.ctrlPickUnit);
  const setNotice = useAppStore((s) => s.setNotice);
  const onClickCapture = useCallback(
    (event: React.MouseEvent) => {
      if (justDragged.current) {
        justDragged.current = false;
        event.preventDefault();
        event.stopPropagation();
        return;
      }
      // Ctrl+klik: dodaj 1 sztukę stosu do zaznaczenia grupy (ruch taktyczny).
      const info = dataRef.current;
      if (!info) return;
      const effect = useAppStore.getState().effectMove;
      if (effect?.onPick) {
        // Direct pick (Ahk Ravin cargo): a click (with or without Ctrl) takes 1 unit along,
        // Shift takes as many as fit, from planets and space alike - no activation needed.
        const key = effectKeyOf(effect, info);
        if (key) {
          event.preventDefault();
          event.stopPropagation();
          if (isStructureUnit(info.asyncId)) return;
          effect.onPick(key, event.shiftKey ? Number.POSITIVE_INFINITY : 1);
          return;
        }
      }
      if (!(event.ctrlKey || event.metaKey)) return;
      event.preventDefault();
      event.stopPropagation();
      if (isStructureUnit(info.asyncId)) return;
      // Ruch z efektu (bohater, przełom, karta): Ctrl+klik zaznacza jednostki tego ruchu także
      // poza akcją taktyczną - okno ruchu czyta to samo zaznaczenie.
      if (effect && effectKeyOf(effect, info)) {
        ctrlPickUnit({
          fromPosition: info.fromPosition,
          faction: info.faction,
          asyncId: info.asyncId,
          fromZone: info.fromZone,
          max: info.count,
        });
        return;
      }
      const active = activeSystemRef.current;
      if (active === null) {
        setNotice(ACTIVATE_FIRST_NOTICE, "info");
        return;
      }
      if (info.fromPosition === active) return; // z aktywnego systemu nie ruszamy
      ctrlPickUnit({
        fromPosition: info.fromPosition,
        faction: info.faction,
        asyncId: info.asyncId,
        fromZone: info.fromZone,
        max: info.count,
      });
    },
    [ctrlPickUnit, setNotice],
  );

  // Prawy przycisk: zdejmuje 1 sztukę stosu z zaznaczenia Ctrl (odwrotność Ctrl+klik).
  // Działa na stosie już zaznaczonym albo z wciśniętym Ctrl; poza tym zostaje menu kafelka.
  const ctrlUnpickUnit = useAppStore((s) => s.ctrlUnpickUnit);
  const onContextMenuCapture = useCallback(
    (event: React.MouseEvent) => {
      const info = dataRef.current;
      if (!info) return;
      const effect = useAppStore.getState().effectMove;
      if (effect?.onPick) {
        const key = effectKeyOf(effect, info);
        if (key) {
          event.preventDefault();
          event.stopPropagation();
          if (isStructureUnit(info.asyncId)) return;
          effect.onPick(key, event.shiftKey ? Number.NEGATIVE_INFINITY : -1);
          return;
        }
      }
      const sel = useAppStore.getState().multiSelect;
      const picked =
        sel !== null &&
        sel.fromPosition === info.fromPosition &&
        sel.faction === info.faction &&
        Boolean(sel.items[`${info.asyncId}|${info.fromZone}`]);
      if (!picked && !(event.ctrlKey || event.metaKey)) return;
      event.preventDefault();
      event.stopPropagation();
      if (picked) {
        ctrlUnpickUnit({
          fromPosition: info.fromPosition,
          faction: info.faction,
          asyncId: info.asyncId,
          fromZone: info.fromZone,
        });
      }
    },
    [ctrlUnpickUnit],
  );

  return { ghost, dragRef, onClickCapture, onContextMenuCapture };
}
