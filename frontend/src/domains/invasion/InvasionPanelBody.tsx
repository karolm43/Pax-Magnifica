import { useEffect, useRef, useState, type CSSProperties } from "react";
import { useParams } from "react-router-dom";
import { useQueryClient } from "@tanstack/react-query";
import { IconFlag, IconMinus, IconPlus, IconRocket } from "@tabler/icons-react";
import { DEFAULT_GAME_ID } from "@/config";
import { fetchJson } from "@/api/fetchJson";
import { useGameState } from "@/api/useGameState";
import { useBoardEditor } from "@/api/useBoardEditor";
import { useGameData } from "@/state/useGameContext";
import { useAppStore } from "@/state/appStore";
import { getPlanetData } from "@/entities/lookup/planets";
import type { PlayerDataResponse } from "@/entities/data/types";
import { useCanActAsFaction } from "@/domains/network/useNetworkMe";
import { ActiveTechs } from "@/shared/ui/ActiveTechs/ActiveTechs";
import { Unit } from "@/shared/ui/Unit";
import {
  defaultPicks,
  extraByGroup,
  ExtraDicePicker,
  type ExtraDiceGroup,
  type ExtraDicePicks,
} from "@/shared/ui/ExtraDicePicker";
import { HoldRollButton } from "@/domains/dice/HoldRollButton";
import {
  soloHold,
  useDiceStage,
  type DiceThrowInput,
} from "@/domains/dice/diceStage";
import { countDice, volleyStartMs } from "@/domains/battle/diceRoll";
import { useDiceHold } from "@/domains/dice/useDiceHold";
import { useAutoContinue } from "@/domains/game-shell/components/TacticalActionWindow/useAutoContinue";
import { buttonClass } from "@/ds";
import { useMapPick } from "@/domains/strategy/mapPick";
import { tutorialTarget } from "@/domains/tutorial/targets";
import { CustodiansClaim } from "./CustodiansClaim";
import { InvasionPlanetCard, type PlanetActions } from "./InvasionPlanetCard";
import {
  freezeInvasionForces,
  invasionHoldMs,
  usePlayerLook,
} from "./invasionUi";
import {
  bombardItems,
  bumpStage,
  defaultBombardPlan,
  landAll,
  moveBombard,
  remainingOf,
  shiftBombard,
  stageList,
  stageTotal,
  targetKey,
  type BombardPlan,
  type BombardTargets,
  type Stage,
} from "./invasionStage";
import {
  useInvasion,
  useInvasionActions,
  type InvasionPhase,
  type InvasionView,
} from "./useInvasion";
import styles from "./InvasionPanelBody.module.css";
import inv from "./InvasionOverlay.module.css";

const OUTCOME: Record<string, string> = {
  captured: "captured",
  retained: "kept by the defender",
  lost: "not taken",
  already_controlled: "already yours",
  coexisting: "coexisting",
};

const HINT: Record<InvasionPhase, string> = {
  BOMBARDMENT:
    "Choose a planet for each bombarding ship. If you bombard, every unit with Bombardment must be used.",
  COMMIT:
    "Click a planet card to land one unit of the chosen type, drag a unit onto it, or use + / - and All here.",
  SPACE_CANNON_DEFENSE:
    "Space Cannon on the planets you landed on may fire at your ground forces.",
  GROUND_COMBAT:
    "Fight each contested planet in the battle window. You choose the order.",
  ESTABLISH:
    "Control is settled. Structures of the previous owner are destroyed and the planet cards are exhausted.",
};

/* Invasion of a component (Quantum Dissemination): units already committed by the effect,
   no landing from orbit and no Space Cannon Defense (F_yin Ω). */
const COMPONENT_COMMIT_HINT =
  "This ability already committed its units, so ground forces in orbit cannot join. Continue to ground combat.";

function invasionAdvanceLabel(phase: InvasionPhase): string {
  if (phase === "BOMBARDMENT") return "Continue to commit";
  if (phase === "COMMIT") return "Continue";
  if (phase === "SPACE_CANNON_DEFENSE") return "Continue to ground combat";
  if (phase === "ESTABLISH") return "Finish invasion";
  return "Continue to establish control";
}

/**
 * A decision that holds the invasion after ground forces are committed: a pending offer
 * (Viper EX-23 / Research Team coexist choice, whoever owns it) or a reaction pause window.
 * Calling `next` while one is open is rejected (422).
 */
function landingBlocked(
  state: PlayerDataResponse["gameState"] | null | undefined,
): boolean {
  if (!state) return false;
  return (
    state.reactionPause != null ||
    state.heldPlay != null ||
    state.pendingWindow != null ||
    state.activeCombat != null ||
    (state.pendingOffers ?? []).length > 0
  );
}

/**
 * Invasion body (RULES.md 40) rendered inside the fullscreen invasion scene (T-0665).
 * One body for simple, full and component invasions: bombardment, landing (planet cards
 * inside the scene + unit chips), Space Cannon Defense, the ground-combat hand-off and
 * Establish Control. A phase with nothing left to decide is advanced through
 * `POST /tactical/invasion/next` without a button; each real decision has exactly one confirm.
 */
export function InvasionPanelBody() {
  const params = useParams<{ mapid: string }>();
  const gameId = params.mapid ?? DEFAULT_GAME_ID;
  const { data: gameState } = useGameState(gameId);
  const active = gameState?.activeInvasion != null;
  const { data: live } = useInvasion(active);
  const { view, holding } = useDiceHold(
    live,
    invasionHoldMs,
    freezeInvasionForces,
  );
  const actions = useInvasionActions();
  const [busy, setBusy] = useState(false);

  const run = async (fn: () => Promise<void>) => {
    if (busy) return;
    setBusy(true);
    try {
      await fn();
    } catch {
      // The reason (422) is shown by the notice panel (post() -> notice).
    } finally {
      setBusy(false);
    }
  };

  // RULES.md 40.1: the INVASION step is one - once the invasion is closed it cannot reopen.
  if (!active) {
    if (gameState?.invasionResolved === true) {
      return (
        <span className={inv.note}>
          Invasion resolved for this action - go on to the next step.
        </span>
      );
    }
    return (
      <div className={styles.box}>
        <button
          type="button"
          className={buttonClass("primary", "lg")}
          disabled={busy}
          onClick={() => void run(actions.begin)}
        >
          <IconRocket size={14} aria-hidden="true" /> Start invasion
        </button>
        <span className={inv.note}>
          Land ground forces from orbit. Bombardment, Space Cannon and ground
          combat open only when someone defends.
        </span>
      </div>
    );
  }

  if (!view?.active) {
    return <span className={inv.note}>Loading invasion…</span>;
  }

  return (
    <InvasionSession
      key={view.position ?? "invasion"}
      view={view}
      holding={holding}
    />
  );
}

/** Map pick for a simple landing (T-0862): mounted only while a simple invasion waits
 * at COMMIT, so scene/defender surfaces never register a planet pick. Each map click
 * stages 1 unit of the armed type via the parent's ``pickPlanet``. */
function SimpleLandingMapPick({
  targets,
  hue,
  enabled,
  onPick,
}: {
  targets: string[];
  hue?: string;
  enabled: boolean;
  onPick: (planet: string) => void;
}) {
  useMapPick("planet", targets, onPick, { hue, enabled });
  return null;
}

function InvasionSession({
  view,
  holding,
}: {
  view: InvasionView;
  holding: boolean;
}) {
  const params = useParams<{ mapid: string }>();
  const gameId = params.mapid ?? DEFAULT_GAME_ID;
  const { data: gameState } = useGameState(gameId);
  const gameData = useGameData();
  const queryClient = useQueryClient();
  const look = usePlayerLook();
  const canActAsFaction = useCanActAsFaction();
  // Seat gate: only the attacker's seat drives bombardment, landing, combats and closing;
  // involved defenders get the same body for their own hit assignment / Space Cannon Defense.
  const isAttacker = canActAsFaction(view.attacker);
  const setBattleHidden = useAppStore((s) => s.setBattleHidden);
  const setNotice = useAppStore((s) => s.setNotice);
  const { battleStart } = useBoardEditor();
  const actions = useInvasionActions();
  const [busy, setBusy] = useState(false);
  const [stage, setStage] = useState<Stage>({});
  // A landing confirm committed its units but the follow-up `next` waited for a decision
  // (commit choice / reaction pause); auto-continue advances once the decision resolves.
  const [advanceOwed, setAdvanceOwed] = useState(false);
  const [armedType, setArmedType] = useState<string | null>(null);
  const [userPlan, setUserPlan] = useState<BombardPlan | null>(null);
  const [dragging, setDragging] = useState(false);
  const [extraPicks, setExtraPicks] = useState<ExtraDicePicks>({});
  const [targetPicks, setTargetPicks] = useState<BombardTargets>({});

  const phase = view.phase ?? "BOMBARDMENT";
  const attacker = view.attacker ? look(view.attacker) : null;
  const planetName = (id: string) => getPlanetData(id)?.name ?? id;

  // New log entries = a fresh roll: dice on the shared stage (physical throw); the result
  // and effect volley wait until the dice land. Derived in render (no flicker).
  const throwDice = useDiceStage((s) => s.throwDice);
  const [seenLen, setSeenLen] = useState(view.log.length);
  const [rollBatch, setRollBatch] = useState({ from: view.log.length, ms: 0 });
  const [queuedThrow, setQueuedThrow] = useState<DiceThrowInput | null>(null);
  const thrown = useRef(false);
  if (view.log.length !== seenLen) {
    setSeenLen(view.log.length);
    if (view.log.length < seenLen) {
      setRollBatch({ from: view.log.length, ms: 0 }); // undo
    } else {
      const fresh = view.log.slice(seenLen).filter((e) => !e.passed);
      const groupsOf = (kind: "BOMBARDMENT" | "DEFENSE") =>
        fresh
          .filter((e) => e.phase === kind)
          .flatMap((e) =>
            e.rolls.map((r) => ({
              dice: r.dice,
              modifier: r.modifier ?? 0,
              hitsOn: r.hitsOn,
            })),
          );
      const bombRolls = groupsOf("BOMBARDMENT");
      const defRolls = groupsOf("DEFENSE");
      const defKey = fresh.find((e) => e.phase === "DEFENSE")?.defender ?? "";
      const attRgb = attacker?.rgb ?? "148 163 184";
      const defRgb = look(defKey).rgb;
      let input: DiceThrowInput | null = null;
      if (bombRolls.length > 0 && defRolls.length > 0) {
        input = {
          left: bombRolls,
          right: defRolls,
          leftRgb: attRgb,
          rightRgb: defRgb,
          solo: false,
        };
      } else if (bombRolls.length > 0) {
        input = { left: bombRolls, leftRgb: attRgb };
      } else if (defRolls.length > 0) {
        input = { left: defRolls, leftRgb: defRgb };
      }
      setRollBatch({
        from: seenLen,
        ms: input
          ? volleyStartMs(countDice(input.left), countDice(input.right ?? []))
          : 0,
      });
      setQueuedThrow(input ? { ...input, startedAt: Date.now() } : null);
    }
  }
  useEffect(() => {
    if (!queuedThrow) {
      thrown.current = false;
      return;
    }
    if (thrown.current) return; // StrictMode double effect: one throw per roll
    thrown.current = true;
    throwDice(queuedThrow);
    setQueuedThrow(null);
  }, [queuedThrow, throwDice]);

  const run = async (fn: () => Promise<void>) => {
    if (busy) return;
    setBusy(true);
    try {
      await fn();
    } catch {
      // The reason (422) is shown by the notice panel (post() -> notice).
    } finally {
      setBusy(false);
    }
  };

  const bombard = view.bombard;
  const plan = userPlan ?? defaultBombardPlan(bombard.groups, bombard.targets);
  const canBombard = bombard.groups.length > 0 && !bombard.done;
  const items = bombardItems(plan, bombard.defenders ?? {}, targetPicks);
  // Assignments with at least one ship - candidates for the extra die unit.
  const plasmaOptions = bombard.groups.flatMap((g) =>
    Object.entries(plan[g.baseType] ?? {})
      .filter(([, n]) => n > 0)
      .flatMap(([planet, n]) => {
        const base = `${g.baseType}|${planet}`;
        if (!bombard.defenders?.[planet]) {
          return [{ key: base, group: g, planet, target: "" }];
        }
        const chosen = new Set(
          Array.from(
            { length: n },
            (_, i) => targetPicks[targetKey(g.baseType, planet, i)],
          ),
        );
        return [...chosen]
          .filter(Boolean)
          .map((target) => ({ key: `${base}|${target}`, group: g, planet, target }));
      }),
  );
  const extraSources = bombard.extraDice ?? [];
  const extraGroups: ExtraDiceGroup[] = plasmaOptions.map((o) => ({
    key: o.key,
    label: o.group.name,
    hitsOn: o.group.hitsOn,
    sub: o.target
      ? `${planetName(o.planet)} · ${look(o.target).name}`
      : planetName(o.planet),
  }));
  const picks: ExtraDicePicks = { ...defaultPicks(extraSources), ...extraPicks };
  const extraRolled = Object.values(
    extraByGroup(extraSources, extraGroups, picks),
  ).reduce((sum, n) => sum + n, 0);

  // Landing: the armed unit type is a chip and the target planet is picked inside the scene
  // on the planet cards (click or drag); + / - and "All here" stay on the card. One confirm
  // ("Land N units") commits and moves on.
  const cargo = view.cargo;
  const custodians = view.custodians;
  const armed =
    cargo.find(
      (u) => u.baseType === armedType && remainingOf(cargo, stage, u.baseType) > 0,
    ) ?? cargo.find((u) => remainingOf(cargo, stage, u.baseType) > 0);

  // Simple tactical invasion (nobody defending, T-0862): land by clicking the glowing
  // planets on the map - each click stages 1 unit of the armed type (auto-armed when a
  // single type is in space, via the fallback above). No planet cards, no scene.
  const simpleLanding =
    view.simple === true && !view.source && phase === "COMMIT" && isAttacker;
  const pickPlanet = (planet: string) => {
    if (!armed || busy) return;
    if (view.inCombat || gameState?.activeCombat != null) return;
    if (view.custodians?.blockedPlanets.includes(planet)) return;
    setStage((s) => bumpStage(s, cargo, planet, armed.baseType, 1));
  };
  // The map pick itself lives in ``SimpleLandingMapPick`` below, mounted only for a
  // simple landing - other invasion surfaces never touch the map-pick registry.

  const cardActions: PlanetActions = {
    busy,
    stage,
    rollBatch,
    bombardPlan: canBombard ? plan : {},
    bombardTargets: targetPicks,
    onPickTarget: (key: string, faction: string) =>
      setTargetPicks((prev) => ({ ...prev, [key]: faction })),
    dragging,
    onDrag: setDragging,
    bombardEditable: canBombard && bombard.targets.length > 1,
    onBombardMove: (
      planet: string,
      baseType: string,
      from: string | null,
      all: boolean,
    ) =>
      setUserPlan(moveBombard(plan, baseType, bombard.targets, planet, from, all)),
    onBump: (planet: string, baseType: string, delta: number) =>
      setStage((s) => bumpStage(s, view.cargo, planet, baseType, delta)),
    onLandAll: (planet: string) =>
      setStage((s) => landAll(s, view.cargo, planet)),
    onPickPlanet: pickPlanet,
    onFight: (planet: string) =>
      void run(async () => {
        setBattleHidden(false);
        await battleStart(planet);
      }),
    onDeclare: (planet: string, faction: string) =>
      void run(async () => {
        await actions.declareCombat(planet, faction);
        setBattleHidden(false);
        await battleStart(planet);
      }),
    onDefenseFire: (planet: string, extraDice: ExtraDicePicks | null) =>
      void run(() => actions.defenseFire(planet, extraDice)),
    onDefensePass: (planet: string) => void run(() => actions.defensePass(planet)),
    onAssignBombard: (
      planet: string,
      faction: string,
      p: Parameters<typeof actions.assignBombard>[2],
    ) => void run(() => actions.assignBombard(planet, faction, p)),
    onAssignDefense: (
      planet: string,
      faction: string,
      p: Parameters<typeof actions.assignDefense>[2],
    ) => void run(() => actions.assignDefense(planet, faction, p)),
  };

  const total = stageTotal(stage);
  const mustLand = custodians?.claimed === true && total === 0;

  const announceResults = async () => {
    const after = await fetchJson<InvasionView>(
      "/bot/tactical/invasion",
      "invasion",
    );
    // An already-closed invasion (a simple ESTABLISH auto-finish just closed it) reports
    // no results - the landing outcome was announced at the commit. Saying "No landing."
    // here would overwrite it with a false notice (T-0857 Attempt 2).
    if (!after.active) return;
    const text = after.results
      .map(
        (r) =>
          `${getPlanetData(r.planet)?.name ?? r.planet}: ${OUTCOME[r.outcome]}`,
      )
      .join(" · ");
    if (after.results.some((r) => r.explore)) {
      setNotice(`${text} · explore the captured planets`, "info");
      return;
    }
    setNotice(text || "No landing.", "info");
  };

  const landing = async () => {
    const cargoBefore = cargo.reduce((sum, u) => sum + u.count, 0);
    if (total > 0) {
      await actions.commit(stageList(stage));
      // The landing is done as soon as the commit succeeded - clear the stage before the
      // optional `next` so already-landed units are never staged or re-sent.
      setStage({});
    }
    // The commit may open a decision (Viper EX-23, Research Team) or a reaction pause that
    // holds the invasion; `next` would be rejected with 422. `actions.commit` awaited the
    // fresh game state, so read it to decide whether to advance now or after the decision.
    const fresh = queryClient.getQueryData<PlayerDataResponse>([
      "playerData",
      gameId,
    ]);
    if (landingBlocked(fresh?.gameState ?? gameState)) {
      // No cargo left after this landing (or "Land nothing"): advance on its own once the
      // decision resolves. With cargo left the panel stays at COMMIT to land more first.
      setAdvanceOwed(total === 0 || cargoBefore - total === 0);
      return;
    }
    setAdvanceOwed(false);
    await actions.next();
    await announceResults();
  };

  const allDefenseDone = view.defense.every((d) => d.status === "resolved");
  const optionalCombats = view.optionalCombats ?? {};
  const hasOptionalCombats =
    phase === "GROUND_COMBAT" && Object.keys(optionalCombats).length > 0;
  const nothingToDecide =
    phase === "BOMBARDMENT"
      ? !canBombard && bombard.pending.length === 0
      : phase === "SPACE_CANNON_DEFENSE"
        ? allDefenseDone
        : phase === "GROUND_COMBAT"
          ? !view.inCombat &&
            view.combatPlanets.length === 0 &&
            !hasOptionalCombats
          : // A simple invasion (T-0857) has nothing left to decide at Establish either:
            // after landing (and exploration, gated below) it finishes by itself and the
            // tactical action goes straight on to production - no "Finish invasion" click.
            phase === "ESTABLISH"
            ? view.simple
            : false;
  // The landing confirm is done once units are committed on the server and no cargo is left
  // in orbit. Deriving the owed advance from the view (not only local state) lets a fresh
  // mount / reload mid-decision recover once the decision resolves. Component invasions
  // already committed by their ability keep their explicit confirm.
  const committedOnServer = view.planets.some((p) =>
    Object.values(p.committed).some((n) => n > 0),
  );
  const cargoLeft = cargo.some((u) => u.count > 0);
  const serverAdvanceOwed =
    phase === "COMMIT" &&
    isAttacker &&
    !view.source &&
    committedOnServer &&
    !cargoLeft;
  const owedAdvance = advanceOwed || serverAdvanceOwed;

  const activePlayerColor =
    gameState?.activeTurnPlayer ?? gameState?.activePlayer ?? null;
  const activeSeat = gameData?.playerData?.find(
    (p) => p.color === activePlayerColor,
  );
  const ownOffer = (gameState?.pendingOffers ?? []).some(
    (offer) => offer.playerId === activeSeat?.discordId,
  );
  // Any pending offer (the attacker's or a defender's) can hold the invasion decision.
  const anyOffer = (gameState?.pendingOffers ?? []).length > 0;
  const flowWait =
    gameState?.reactionPause != null ||
    gameState?.heldPlay != null ||
    gameState?.pendingWindow != null ||
    gameState?.activeCombat != null ||
    ownOffer ||
    anyOffer;
  const autoStatus = useAutoContinue({
    enabled:
      view.active &&
      (nothingToDecide || owedAdvance) &&
      !busy &&
      !holding &&
      !flowWait &&
      gameState?.activeExploration == null,
    stepKey: `${view.position ?? ""}:${phase}${owedAdvance ? ":commit-next" : ""}`,
    activePlayerColor,
    onNext: async () => {
      await actions.next();
      setAdvanceOwed(false);
      await announceResults();
    },
  });

  const exploring = gameState?.activeExploration != null;
  // A landing committed on the server with nothing left in orbit: the panel has nothing to land
  // or say, it waits for `next` to answer (T-0929). Only a failed automatic advance brings the
  // manual fallback button back; the empty "Land nothing" bar is never drawn in between.
  const landingDone =
    phase === "COMMIT" && isAttacker && serverAdvanceOwed && !flowWait;
  if (landingDone && autoStatus !== "failed") return null;

  return (
    <div
      className={view.simple === true && !view.source ? styles.quick : styles.body}
      data-landing-panel={phase === "COMMIT" && isAttacker && view.cargo.length > 0 ? "" : undefined}
      style={
        { "--att-rgb": attacker?.rgb ?? "148 163 184" } as CSSProperties
      }
    >
      {simpleLanding && (
        <SimpleLandingMapPick
          targets={view.planets
            .map((p) => p.planet)
            .filter(
              (planet) => !view.custodians?.blockedPlanets.includes(planet),
            )}
          hue={attacker?.css}
          enabled={armed != null && !busy}
          onPick={pickPlanet}
        />
      )}
      <div className={styles.brief}>
      <p className={inv.hint}>
        {view.source && phase === "COMMIT"
          ? COMPONENT_COMMIT_HINT
          : simpleLanding
            ? armed
              ? `Click a glowing planet on the map to land one ${armed.name}.`
              : "Every unit has its planet."
            : HINT[phase]}
      </p>
      {/* Attacker's and defenders' technologies that act during the invasion. */}
      <div className={inv.techRow}>
        <ActiveTechs context="invasion" faction={view.attacker} label="Attacker" />
        {[...new Set(view.planets.map((p) => p.owner))]
          .filter(
            (owner): owner is string =>
              owner != null && owner !== view.attacker,
          )
          .map((owner) => (
            <ActiveTechs
              key={owner}
              context="invasion"
              faction={owner}
              label="Defender"
            />
          ))}
      </div>

      </div>
      {isAttacker &&
        view.custodians &&
        (phase === "BOMBARDMENT" || phase === "COMMIT") &&
        (view.custodians.onBoard || view.custodians.claimed) && (
          <div className={inv.custodians}>
            <CustodiansClaim
              view={view.custodians}
              busy={busy}
              onClaim={(planets, tradeGoods, commodities) =>
                actions.claimCustodians(planets, tradeGoods, commodities)
              }
              onReturn={() => actions.returnCustodians()}
            />
          </div>
        )}

      {phase === "BOMBARDMENT" && canBombard && !isAttacker && (
        <span className={inv.note}>Waiting for the attacker to bombard.</span>
      )}
      {phase === "BOMBARDMENT" && canBombard && isAttacker && (
        <div className={inv.bombardList}>
          {bombard.groups.map((g) => (
            <div className={inv.bombardRow} key={g.baseType}>
              <span
                className={inv.bombardName}
                draggable={bombard.targets.length > 1 || undefined}
                title={
                  bombard.targets.length > 1
                    ? "Drag onto a planet to move a ship there (Shift = all)"
                    : undefined
                }
                onDragStart={(e) => {
                  e.dataTransfer.effectAllowed = "move";
                  e.dataTransfer.setData(
                    "text/x-bombard",
                    JSON.stringify({ baseType: g.baseType, from: null }),
                  );
                  setDragging(true);
                }}
                onDragEnd={() => setDragging(false)}
              >
                <b>{g.count}×</b> {g.name}
                <small>
                  Bombardment {g.hitsOn}+
                  {g.dicePerUnit > 1 ? ` ×${g.dicePerUnit}` : ""} · ~
                  {g.expectedHits} hits
                </small>
              </span>
              <span className={inv.targets}>
                {bombard.targets.map((t) => (
                  <span className={inv.target} key={t}>
                    {bombard.targets.length > 1 && (
                      <button
                        type="button"
                        className={inv.stepBtn}
                        aria-label={`Bombard ${planetName(t)} with one fewer ${g.name}`}
                        onClick={() =>
                          setUserPlan(
                            shiftBombard(plan, g, bombard.targets, t, -1),
                          )
                        }
                      >
                        <IconMinus size={18} />
                      </button>
                    )}
                    <span>
                      {planetName(t)} <b>{plan[g.baseType]?.[t] ?? 0}</b>
                    </span>
                    {bombard.targets.length > 1 && (
                      <button
                        type="button"
                        className={inv.stepBtn}
                        aria-label={`Bombard ${planetName(t)} with one more ${g.name}`}
                        onClick={() =>
                          setUserPlan(
                            shiftBombard(plan, g, bombard.targets, t, 1),
                          )
                        }
                      >
                        <IconPlus size={18} />
                      </button>
                    )}
                  </span>
                ))}
              </span>
            </div>
          ))}
          {extraSources.length > 0 && extraGroups.length > 0 && (
            <ExtraDicePicker
              sources={extraSources}
              groups={extraGroups}
              value={picks}
              onChange={setExtraPicks}
              disabled={busy}
            />
          )}
          <div className={inv.dockActions}>
            <HoldRollButton
              className={buttonClass("primary", "lg")}
              disabled={busy || items === null}
              title="Roll bombardment (hold to shake the dice, release to throw)"
              onFire={() =>
                void run(() =>
                  actions.bombard(
                    items ?? [],
                    extraSources.length ? picks : null,
                  ),
                )
              }
              onHold={soloHold(
                bombard.groups.reduce(
                  (n, g) =>
                    n +
                    Object.values(plan[g.baseType] ?? {}).reduce(
                      (a, b) => a + b,
                      0,
                    ) *
                      g.dicePerUnit,
                  0,
                ) + extraRolled,
                attacker?.rgb ?? "148 163 184",
              )}
              hint={false}
            >
              <IconRocket size={14} /> Roll bombardment
            </HoldRollButton>
            <button
              type="button"
              className={buttonClass("default", "lg")}
              disabled={busy || bombard.pending.length > 0}
              title="Bombard nothing and go on to landing"
              onClick={() => void run(actions.next)}
            >
              Skip bombardment
            </button>
          </div>
        </div>
      )}
      {phase === "BOMBARDMENT" && !canBombard && (
        <span className={inv.empty}>
          {bombard.done
            ? "Bombardment resolved."
            : "Nothing can bombard here."}
        </span>
      )}

      {phase === "COMMIT" && !isAttacker && (
        <span className={inv.note}>
          Waiting for the attacker to land ground forces.
        </span>
      )}
      {phase === "COMMIT" && isAttacker && (
        <div className={styles.box} data-tour-landing={total} role="group" aria-label="Landing controls">
          {view.cargo.length === 0 && (
            <span className={inv.note}>No ground forces left in orbit.</span>
          )}
          {view.cargo.length > 0 && (
            <>
              {/* The simple landing's hint lives once, in the brief above (T-0862 attempt 2). */}
              {!simpleLanding && (
                <span className={inv.note}>
                  Click a planet card to land one unit, or drag a unit onto it.
                </span>
              )}
              <div
                className={styles.armedRow}
                role="group"
                aria-label="Unit to land"
              >
                {cargo.map((u) => {
                  const left = remainingOf(cargo, stage, u.baseType);
                  return (
                    <button
                      type="button"
                      key={u.baseType}
                      className={simpleLanding ? styles.unit : styles.armed}
                      aria-pressed={armed?.baseType === u.baseType}
                      disabled={left === 0}
                      draggable={left > 0}
                      onDragStart={(e) => {
                        e.dataTransfer.effectAllowed = "move";
                        e.dataTransfer.setData("text/x-basetype", u.baseType);
                        setDragging(true);
                      }}
                      onDragEnd={() => setDragging(false)}
                      onClick={() => setArmedType(u.baseType)}
                      title={
                        simpleLanding
                          ? "Click to arm, then click a glowing planet on the map"
                          : "Drag onto a planet card (Shift = all), or click to arm and click a planet"
                      }
                    >
                      {simpleLanding && (
                        <span className={styles.sprite} aria-hidden="true">
                          <Unit unitType={u.asyncId} colorAlias={attacker?.colorAlias ?? "gry"} faction={view.attacker ?? undefined} scaleSprite />
                        </span>
                      )}
                      {simpleLanding ? <><span>{u.name}</span> <b>({left} left)</b></> : `${u.name} (${left} left)`}
                    </button>
                  );
                })}
              </div>
            </>
          )}
          {/* What goes where: every planet has its line from the start, so nothing moves while units are placed. */}
          {simpleLanding && view.cargo.length > 0 && (
            <ul className={styles.orders} aria-label="Staged landing">
              {view.planets.map(({ planet }) => {
                const items = stageList(stage).filter((item) => item.planet === planet);
                return (
                  <li key={planet}>
                    <span>{planetName(planet)}</span>
                    {items.length === 0 && (
                      <small>{view.custodians?.blockedPlanets.includes(planet) ? "guarded by the Custodians" : "no landing"}</small>
                    )}
                    {items.map((item) => {
                      const unit = cargo.find((u) => u.baseType === item.baseType);
                      const unitName = unit?.name ?? item.baseType;
                      return (
                        <button
                          type="button"
                          key={item.baseType}
                          className={styles.staged}
                          aria-label={`Remove one ${unitName} from ${planetName(planet)}`}
                          title={`Take one ${unitName} back`}
                          disabled={busy}
                          onClick={() => setStage((s) => bumpStage(s, cargo, planet, item.baseType, -1))}
                        >
                          <b>{item.count}</b>
                          <span className={styles.sprite} aria-hidden="true">
                            <Unit unitType={unit?.asyncId ?? item.baseType} colorAlias={attacker?.colorAlias ?? "gry"} faction={view.attacker ?? undefined} scaleSprite />
                          </span>
                          <IconMinus size={15} aria-hidden="true" />
                        </button>
                      );
                    })}
                  </li>
                );
              })}
            </ul>
          )}
          <button
            type="button"
            className={buttonClass(simpleLanding && total === 0 ? "default" : "primary", "lg")}
            {...tutorialTarget("invasion-land")}
            disabled={busy || mustLand}
            title={
              mustLand
                ? "Land at least one ground force on Mecatol Rex."
                : undefined
            }
            onClick={() => void run(landing)}
          >
            <IconFlag size={14} aria-hidden="true" />{" "}
            {total > 0
              ? `Land ${total} unit${total === 1 ? "" : "s"}`
              : "Land nothing"}
          </button>
        </div>
      )}

      {phase === "GROUND_COMBAT" &&
        isAttacker &&
        hasOptionalCombats &&
        !view.inCombat && (
          <button
            type="button"
            className={buttonClass("default", "lg")}
            disabled={busy}
            onClick={() => void run(actions.next)}
          >
            Stay in coexistence - continue
          </button>
        )}

      {phase === "ESTABLISH" && (
        <div className={styles.box}>
          <span className={inv.note}>
            {exploring
              ? "Resolve the exploration cards to continue."
              : "Control is settled."}
          </span>
          {/* Simple invasions auto-finish above (T-0857); the manual fallback button at the
              bottom of the body appears only if that auto advance fails. */}
          {isAttacker && !view.simple && (
            <button
              type="button"
              className={buttonClass("primary", "lg")}
              disabled={busy || exploring}
              onClick={() => void run(actions.next)}
            >
              <IconFlag size={14} aria-hidden="true" /> Finish invasion
            </button>
          )}
        </div>
      )}

      {view.inCombat && (
        <span className={inv.note}>
          Ground combat in progress. Resolve it in the battle window.
        </span>
      )}

      {!simpleLanding && (
        <div className={styles.targets}>
          {view.planets.map((info) => (
            <InvasionPlanetCard
              key={info.planet}
              view={view}
              info={info}
              actions={cardActions}
              canAct={isAttacker}
            />
          ))}
        </div>
      )}

      {isAttacker &&
        (nothingToDecide || owedAdvance) &&
        autoStatus === "failed" && (
          <button
            type="button"
            className={buttonClass("default", "lg")}
            disabled={busy}
            onClick={() => void run(owedAdvance ? landing : actions.next)}
          >
            {invasionAdvanceLabel(phase)}
          </button>
        )}
    </div>
  );
}
