import { useEffect, useMemo, useRef, useState, type CSSProperties } from "react";
import { useParams } from "react-router-dom";
import {
  IconCheck,
} from "@tabler/icons-react";
import { DEFAULT_GAME_ID } from "@/config";
import { Tooltip, buttonClass } from "@/ds";
import { useBoardEditor } from "@/api/useBoardEditor";
import { useGameState } from "@/api/useGameState";
import { useGameDocument } from "@/api/usePlayerData";
import type {
  Objective,
  ObjectivePaymentBody,
  PlayerData,
  StatusObjectiveOption,
  StatusPhaseData,
  StatusStepName,
} from "@/entities/data/types";
import { getPublicObjective } from "@/entities/lookup/publicObjectives";
import { ObjectiveReveal } from "@/domains/cards/components/ObjectiveDetailsCard/ObjectiveDetailsCard";
import { getSecretObjectiveData } from "@/entities/lookup/secretObjectives";
import { reasonText } from "@/domains/victory/endReason";
import { getPlayerFactionDisplayName } from "@/entities/game/playerUtils";
import { CircularFactionIcon } from "@/shared/ui/CircularFactionIcon";
import { FleetPoolStatusMeter } from "@/domains/map/components/FleetPoolWarning";
import { CommandPools } from "@/shared/ui/CommandPools/CommandPools";
import { ActiveTechs } from "@/shared/ui/ActiveTechs/ActiveTechs";
import { useDraggablePanel } from "@/hooks/useDraggablePanel";
import { useHeldReveal } from "@/state/revealScreen";
import { useCanActAs } from "@/domains/network/useNetworkMe";
import { useDeskPlayer } from "../TurnControls/useDeskPlayer";
import { ObjectiveSpendForm } from "./ObjectiveSpendForm";
import styles from "./StatusPhasePanel.module.css";
import { PlayerTag } from "@/shared/ui/PlayerTag";
import { useActivityContext } from "@/domains/game-shell/components/ActivityPanel/useActivityContext";
import { tutorialTarget } from "@/domains/tutorial/targets";
import { PHASE_WINDOW } from "@/hooks/useDecisionZone";
import { MoreBelowCue, useMoreBelow } from "@/shared/ui/MoreBelow";

/** Osiem kroków fazy statusu (R_status_phase): krótka etykieta + czy robi to silnik. */
/** Rozdział żetonów dowodzenia w pulach (taktyczna / floty / strategii). */
type Alloc = { t: number; f: number; s: number };

const STEPS: { n: number; label: string; auto: boolean }[] = [
  { n: 1, label: "Score", auto: false },
  { n: 2, label: "Reveal", auto: false },
  { n: 3, label: "Draw", auto: true },
  { n: 4, label: "Clear tokens", auto: true },
  { n: 5, label: "Tokens", auto: false },
  { n: 6, label: "Ready", auto: true },
  { n: 7, label: "Repair", auto: true },
  { n: 8, label: "Return cards", auto: false },
];

const STEP_TITLES = [
  "Score objectives",
  "Reveal public objective",
  "Draw action cards",
  "Remove command tokens",
  "Gain & redistribute all command tokens",
  "Ready cards",
  "Repair units",
  "Return strategy cards",
];

/** Który krok jest teraz bieżący (1–8) dla danego etapu interakcji. */
function currentStepNumber(step: StatusStepName): number {
  if (step === "SCORE_OBJECTIVES") return 1;
  if (step === "REVEAL_OBJECTIVE") return 2;
  if (step === "REDISTRIBUTE") return 5;
  return 8;
}

function allocOf(player: PlayerData): Alloc {
  return { t: player.tacticalCC, f: player.fleetCC, s: player.strategicCC };
}

const SEEN_KEY = "custodian.status.lastReveal";

// A spectator can still be reading when the table leaves status. Keep the public
// recap locally, but only persist an acknowledgement, never the game document.
function useStatusReveal(game: string, round: number | undefined, live?: StatusPhaseData | null) {
  const objective = live?.log.find((e) => e.label === "revealed")?.objective;
  const [reading, setReading] = useState<{
    game: string; round: number; key: string; objective: string; status: StatusPhaseData;
  }>();
  const [seen, setSeen] = useState(() => {
    try { return sessionStorage.getItem(SEEN_KEY); } catch { return null; }
  });
  useEffect(() => {
    try {
      if (seen) sessionStorage.setItem(SEEN_KEY, seen);
      else sessionStorage.removeItem(SEEN_KEY);
    } catch { /* Storage disabled: the in-memory acknowledgement still works. */ }
  }, [seen]);

  // Live scoring is a boundary, including Undo and a new game with the same local id.
  // Only an absent status lets a reader keep the previous round's snapshot.
  if (live && typeof objective !== "string") {
    if (seen) setSeen(null);
    if (reading) setReading(undefined);
  } else if (live && round != null && typeof objective === "string") {
    const key = `${game}:${round}:${objective}`;
    if (key !== seen && (key !== reading?.key || live !== reading.status)) {
      setReading({ game, round, key, objective, status: live });
    } else if (key === seen && reading) {
      setReading(undefined);
    }
  }
  if (!reading || reading.game !== game) return null;
  return {
    ...reading,
    proceed: () => {
      setSeen(reading.key);
      setReading(undefined);
    },
  };
}

function revealedCard(key: string, objectives: Map<string, Objective>) {
  const objective = objectives.get(key);
  const data = getPublicObjective(key);
  return {
    objectiveKey: key,
    name: objective?.name ?? data?.name ?? key,
    points: objective?.pointValue ?? data?.points ?? 1,
  };
}

function recap(log: StatusPhaseData["log"], field: "drawn" | "returned") {
  const counts = log.find((entry) => entry[field])?.[field];
  if (!counts) return null;
  const total = Object.values(counts).reduce<number>((sum, n) => sum + Number(n), 0);
  const unit = field === "drawn" ? "action card" : "command token";
  return <div>{total} {unit}{total === 1 ? "" : "s"} {field}</div>;
}

/**
 * Panel fazy statusu — prowadzi przez 8 kroków (RULES.md 41). Interaktywne są krok 1
 * (punktowanie, gracze po kolei wg inicjatywy), krok 2 (the speaker reveals for everybody)
 * i krok 5 (rozdział żetonów); kroki 3–4 i 6–7 wykonuje silnik, krok 8 ogłasza mówca („Next phase"). Panel niczego nie liczy:
 * postęp i gotowość celów przychodzą z backendu (`core/objective_progress`).
 */
export function StatusPhasePanel() {
  const params = useParams<{ mapid: string }>();
  const gameId = params.mapid ?? DEFAULT_GAME_ID;
  const { data: gameState } = useGameState(gameId);
  // Loading = the PAX card texts are not here yet (a page opened just now).
  const { data: webData, isLoading: textsLoading } = useGameDocument(gameId);
  const { statusScore, statusFinishScoring, statusReveal, statusRedistribute } = useBoardEditor();
  const drag = useDraggablePanel("phase");
  // Gra sieciowa (RULES.md 44.3): każdy klient decyduje tylko za siebie; reszta = „czeka na”.
  const canActAs = useCanActAs();
  const desk = useDeskPlayer();
  // PT-11: position -> system name from the live board (same lookup ExcessNotice uses),
  // so the fleet-pool meter names the system instead of printing the raw position.
  const { systemName } = useActivityContext(undefined);
  const [busy, setBusy] = useState(false);
  const [allocs, setAllocs] = useState<Record<string, Alloc>>({});
  // T-0499 (K): the well scrolls on its own; this decides when content hides below it.
  const wellRef = useRef<HTMLDivElement | null>(null);
  const [moreBelow, scrollWellOn] = useMoreBelow(wellRef);

  const live = gameState?.phase.startsWith("status") ? gameState.status : null;
  const reveal = useStatusReveal(webData?.gameName ?? gameId, webData?.gameRound, live);
  const reading = gameState?.winnerId ? null : reveal;
  const status = reading?.status ?? live;
  useHeldReveal(wellRef, {
    round: reading?.round ?? webData?.gameRound,
    faceDown: !gameState?.winnerId && live?.revealStage != null,
    card: reading?.key,
    ready: !textsLoading,
  });
  const players = useMemo(() => webData?.playerData ?? [], [webData?.playerData]);
  const objectivesByKey = useMemo(() => {
    const map = new Map<string, Objective>();
    for (const o of webData?.objectives?.allObjectives ?? []) map.set(o.key, o);
    return map;
  }, [webData?.objectives?.allObjectives]);

  if (!status || !gameState) return null;

  const byId = new Map(players.map((p) => [p.discordId, p]));
  const card = reading && revealedCard(reading.objective, objectivesByKey);
  const nameOf = (id: string) => {
    const player = byId.get(id);
    return player ? getPlayerFactionDisplayName(player) : id;
  };
  const run = (fn: () => Promise<void>) => {
    if (busy) return;
    setBusy(true);
    void fn().finally(() => setBusy(false));
  };

  const dealing = status.log.at(-1)?.label === "action_card_deal_pending";
  const current = reading ? 2 : dealing ? 3 : currentStepNumber(status.step);
  const scoring = current === 1 && !status.log.some((entry) => entry.label === "revealed");
  const winner = gameState.winnerId ? byId.get(gameState.winnerId) : undefined;
  const scorer = players.find((p) => p.color === gameState.activeTurnPlayer);
  const speaker = players.find((p) => p.color === gameState.speaker);
  const revealedBy = status.log.find((entry) => entry.label === "revealed")?.player;
  const waitingTokens = players.filter((p) => !status.done.includes(p.discordId));
  const myTokens = waitingTokens.filter((p) => canActAs(p.discordId));
  const othersTokens = waitingTokens.filter((p) => !canActAs(p.discordId));
  // Match the hand even when a local host can allocate for multiple seats.
  const viewerCard = myTokens.find((p) => p.discordId === desk?.discordId) ?? myTokens[0];
  const orderedSeats = viewerCard
    ? [viewerCard, ...myTokens.filter((player) => player !== viewerCard)]
    : myTokens;

  return (
    <aside
      ref={drag.ref}
      className={styles.panel}
      aria-label="Status phase"
      style={drag.style.left == null ? undefined : {
        "--drag-x": `${drag.style.left}px`,
        "--drag-y": `${drag.style.top}px`,
      } as CSSProperties}
      {...tutorialTarget("status-panel")}
      // Okno fazy (U3): centrum Decisions czeka jako „+N”, dymki mapy go nie zasłaniają.
      {...PHASE_WINDOW}
      data-window-slot="phase"
      data-draggable-panel
      data-dragging={drag.isDragging || undefined}
    >
      <header
        className={styles.header}
        data-grab
        onPointerDown={drag.onHandlePointerDown}
        onDoubleClick={drag.reset}
        title="Drag to move · double-click resets position"
      >
        <span className={styles.label}>Status phase</span>
        <b className={styles.title}>
          {current}. {STEP_TITLES[current - 1]}
        </b>
        <span className={styles.round}>Round {reading?.round ?? webData?.gameRound}</span>
      </header>

      <ol className={styles.steps}>
        {STEPS.map((step) => {
          const state = step.n < current ? "done" : step.n === current ? "now" : "next";
          return (
            <Tooltip
              key={step.n}
              multiline
              w={290}
              openDelay={80}
              position="top"
              label={
                <StepTip
                  n={step.n}
                  state={state}
                  status={status}
                  nameOf={nameOf}
                  objectivesByKey={objectivesByKey}
                  custodiansRemoved={status.custodiansRemoved}
                />
              }
            >
              <li className={styles.step} aria-current={state === "now" ? "step" : undefined} data-state={state} data-auto={step.auto || undefined} tabIndex={0}>
                <span className={styles.stepNo}>
                  {state === "done" ? <IconCheck size={12} aria-hidden="true" /> : step.n}
                </span>
                <span className={styles.stepLabel}>{step.label}</span>
              </li>
            </Tooltip>
          );
        })}
      </ol>

      <div ref={wellRef} className={styles.well}>
        {winner && (
          <p className={styles.winner}>
            <span>
              Game over — <b>{getPlayerFactionDisplayName(winner)}</b> wins.{" "}
              {reasonText(gameState, webData?.vpsToWin ?? 0, webData?.gameRound ?? 0)}
            </span>
          </p>
        )}

        {/* Face down until the state with the revealed card arrives: it turns for everybody at once. */}
        {!winner && status.revealStage && (
          <div className={styles.reveal} key="face-down">
            <ObjectiveReveal points={status.revealStage} />
            <div className={styles.recap}>
              {speaker && canActAs(speaker.discordId) ? (
                <button
                  type="button"
                  className={buttonClass("primary", "lg", styles.finish)}
                  disabled={busy}
                  onClick={() => run(() => statusReveal(speaker.discordId))}
                  {...tutorialTarget("status-reveal")}
                >
                  Reveal
                </button>
              ) : speaker && (
                <WaitingFor ids={[speaker.discordId]} nameOf={nameOf} what="to reveal" />
              )}
            </div>
          </div>
        )}

        {reading && card && (
          <div className={styles.reveal} key={reading.key}>
            {/* Without its PAX text the card stays face down, or it would turn to the official one. */}
            <ObjectiveReveal {...(textsLoading ? { points: card.points } : card)} />
            <div className={styles.recap}>
              <div role="status">
                {typeof revealedBy === "string" && <div>Revealed by {nameOf(revealedBy)}</div>}
                {recap(status.log, "drawn")}
                {recap(status.log, "returned")}
              </div>
              <button type="button" className={buttonClass("primary", "lg", styles.finish)} onClick={reading.proceed} {...tutorialTarget("status-continue")}>
                Continue
              </button>
              <ExcessNotice status={status} nameOf={nameOf} />
            </div>
          </div>
        )}

        {!winner && current === 3 && (
          <p role="status" className={styles.waiting}>A player is deciding how to deal the action cards.</p>
        )}

        {!winner && scoring && scorer && !canActAs(scorer.discordId) && (
          <WaitingFor ids={[scorer.discordId]} nameOf={nameOf} what="to score objectives" />
        )}

        {!winner && scoring && scorer && canActAs(scorer.discordId) && (
          <ScoreStep
            scorer={scorer}
            status={status}
            objectivesByKey={objectivesByKey}
            busy={busy}
            onScore={(kind, id, pay) =>
              run(() => statusScore(scorer.discordId, kind, id, pay))
            }
            onFinish={() => run(() => statusFinishScoring(scorer.discordId))}
          />
        )}

        {!winner && current === 5 && (
          <div className={styles.section}>
            {myTokens.length > 0 && <div
              role="group"
              aria-label="Command token allocations"
              className={`${styles.cards} ${
                myTokens.length === 1 ? styles.solo :
                myTokens.length === 2 || myTokens.length === 4 ? styles.pairs : styles.trios
              }`}
            >
              {orderedSeats.map((player) => {
                  const unassigned = status.unassignedCc[player.discordId] ?? 0;
                  const base = allocOf(player);
                  const alloc = allocs[player.discordId] ?? base;
                  const total = base.t + base.f + base.s + unassigned;
                  const left = total - (alloc.t + alloc.f + alloc.s);
                  const set = (next: Alloc) =>
                    setAllocs((prev) => ({ ...prev, [player.discordId]: next }));
                  const ships = status.fleetShips?.[player.discordId] ?? {};
                  const mine = player.discordId === viewerCard?.discordId;
                  return (
                    <div
                      key={player.discordId}
                      className={styles.card}
                      {...(mine ? tutorialTarget("status-tokens") : {})}
                    >
                      <div className={styles.cardHead}>
                        <CircularFactionIcon faction={player.faction} size={22} />
                        <b title={nameOf(player.discordId)}>{nameOf(player.discordId)}</b>
                        <span className={styles.left} data-ok={left === 0 || undefined}>
                          {left === 0 ? "ready" : `${left} to place`}
                        </span>
                      </div>
                      {/* Hyper Metabolism, Neural Motivator... - dodatkowe żetony/karty w tej fazie. */}
                      <ActiveTechs className={styles.techs} context="status" faction={player.faction} />
                      <div className={styles.poolLayout}>
                        <CommandPools
                          alloc={alloc}
                          total={total}
                          disabled={busy}
                          onChange={set}
                        />
                      </div>
                      {/* Fleet pool (RULES.md 42): podgląd floty względem planowanej puli. */}
                      <FleetPoolStatusMeter pool={alloc.f} ships={ships} systemName={systemName} />
                      <button
                        type="button"
                        className={buttonClass("primary", "lg", styles.finish)}
                        disabled={busy || left !== 0}
                        {...(mine ? tutorialTarget("status-confirm") : {})}
                        onClick={() =>
                          run(async () => {
                            await statusRedistribute(player.discordId, {
                              tactical: alloc.t,
                              fleet: alloc.f,
                              strategic: alloc.s,
                            });
                            setAllocs((prev) => {
                              const next = { ...prev };
                              delete next[player.discordId];
                              return next;
                            });
                          })
                        }
                      >
                        <IconCheck size={15} aria-hidden="true" />
                        <span>Confirm</span>
                      </button>
                    </div>
                  );
                })}
            </div>}
            {othersTokens.length > 0 && (
              <WaitingFor
                ids={othersTokens.map((p) => p.discordId)}
                nameOf={nameOf}
                what="to place their command tokens"
              />
            )}
            <ExcessNotice status={status} nameOf={nameOf} />
          </div>
        )}

        {!winner && !reading && status.step === "COMPLETE" && (
          <div className={styles.section}>
            <p className={styles.note}>
              Cards are readied and units repaired. The phase ends by itself —{" "}
              {status.custodiansRemoved ? "the agenda phase follows." : "a new round follows."}
            </p>
            <ExcessNotice status={status} nameOf={nameOf} />
          </div>
        )}
      </div>

      {/* T-0499 (K): the cue gets its own flex-none row under the well (the DecisionColumn
          pattern), so it never lies over the well's sticky finish bar - "Score nothing" /
          "Done scoring" stays visible at the well's bottom edge, above this row. */}
      {moreBelow ? <MoreBelowCue onClick={scrollWellOn} className={styles.moreBar} /> : null}
    </aside>
  );
}

/** Co robi dany krok fazy statusu (R_status_phase) — pokazywane w podpowiedzi. */
const STEP_RULES: string[] = [
  "In initiative order each player may score one public and one secret objective whose requirements they meet right now. Spend-type objectives are paid on scoring.",
  "The speaker reveals the next public objective (Stage I first, Stage II only after all Stage I are revealed). With nothing left to reveal the game ends.",
  "In initiative order each player draws one action card. If the deck runs short, the lowest-initiative players draw first, then the discard pile is reshuffled.",
  "Every command token is taken off the board and returned to its owner's reinforcements.",
  "Each player gains new command tokens, then freely splits all of them between the tactic, fleet and strategy pools.",
  "All exhausted planets, technologies, leaders and strategy cards are readied.",
  "All damaged units are repaired, even ones that lost Sustain Damage.",
  "The speaker returns all Strategy Cards. If the Custodians token was removed, the agenda phase follows; otherwise a new round starts.",
];

type Entry = { step: number; label: string; [key: string]: unknown };

function countsText(
  record: unknown,
  nameOf: (id: string) => string,
  unit: string,
): string[] {
  if (!record || typeof record !== "object") return [];
  return Object.entries(record as Record<string, number>)
    .filter(([, n]) => n > 0)
    .map(([id, n]) => `${nameOf(id)}: ${n} ${unit}`);
}

/** Zawartość podpowiedzi kroku: reguła + (gdy już się odbył) co dokładnie się stało. Eksportowana do testów (PT-15). */
export function StepTip({
  n,
  state,
  status,
  nameOf,
  objectivesByKey,
  custodiansRemoved,
}: {
  n: number;
  state: "done" | "now" | "next";
  status: StatusPhaseData;
  nameOf: (id: string) => string;
  objectivesByKey: Map<string, Objective>;
  custodiansRemoved: boolean;
}) {
  const entries = (status.log as Entry[]).filter((e) => e.step === n);
  const lines: string[] = [];
  let card: { objectiveKey: string; name: string; points: number } | null = null;

  for (const entry of entries) {
    if (entry.label === "scored") {
      const key = String(entry.objective);
      const secret = entry.kind === "secret";
      const name = secret
        ? (getSecretObjectiveData(key)?.name ?? key)
        : (objectivesByKey.get(key)?.name ?? key);
      lines.push(`${nameOf(String(entry.player))} scored ${secret ? "a secret objective" : name}${secret ? ` (${name})` : ""}`);
    } else if (entry.label === "revealed") {
      card = revealedCard(String(entry.objective), objectivesByKey);
    } else if (entry.label === "game_end_no_objectives") {
      lines.push("No public objectives left — the game ended.");
    } else if (entry.label === "drew_action_cards") {
      lines.push(...countsText(entry.drawn, nameOf, "action card"));
    } else if (entry.label === "removed_command_tokens") {
      lines.push(...countsText(entry.returned, nameOf, "token returned"));
    } else if (entry.label === "gained_command_tokens") {
      lines.push(...countsText(entry.gained, nameOf, "new token"));
    } else if (entry.label === "redistributed") {
      lines.push(
        `${nameOf(String(entry.player))}: tactic ${Number(entry.tactical)} · fleet ${Number(entry.fleet)} · strategy ${Number(entry.strategic)}`,
      );
    }
  }
  if (n === 1 && state === "done" && lines.length === 0) lines.push("Nobody scored an objective.");
  if (n === 8) {
    lines.push(custodiansRemoved ? "Next: agenda phase." : "Next: new round (strategy phase).");
  }

  return (
    <div className={styles.tip}>
      <b>
        {n}. {STEP_TITLES[n - 1]}
        {STEPS[n - 1].auto && <em> · automatic</em>}
      </b>
      <span>{STEP_RULES[n - 1]}</span>
      {card && (
        <div className={styles.tipCard}>
          <small>Revealed</small>
          <ObjectiveReveal {...card} />
        </div>
      )}
      {lines.length > 0 && (
        <ul>
          {lines.map((line) => (
            <li key={line}>{line}</li>
          ))}
        </ul>
      )}
      {state === "next" && <small className={styles.tipHint}>Not reached yet.</small>}
    </div>
  );
}

/** Gracze, na których decyzję czeka ten klient (sieć: cudze decyzje nie są tu klikalne). */
function WaitingFor({
  ids,
  nameOf,
  what,
}: {
  ids: string[];
  nameOf: (id: string) => string;
  what: string;
}) {
  return (
    <p className={styles.waiting} role="status">
      <span>Waiting for</span>
      {ids.map((id) => (
        <PlayerTag key={id} playerId={id} size={14} fallback={nameOf(id)} />
      ))}
      <span>{what}</span>
    </p>
  );
}

function ExcessNotice({
  status,
  nameOf,
}: {
  status: StatusPhaseData;
  nameOf: (id: string) => string;
}) {
  const { systemName } = useActivityContext(undefined);
  const entries = Object.entries(status.fleetExcess);
  const waiting = status.deferredDraws ?? [];
  if (entries.length === 0 && waiting.length === 0) return null;
  return (
    <>
      {waiting.length > 0 && (
        <div className={styles.warn} role="status" aria-label="Action card draw waiting">
          <div>
            <b>Action card deck ran out</b>
            <span>
              Players dealt its last cards discard down to the hand limit first; then the discard
              pile is shuffled and{" "}
              {waiting.map((id, i) => (
                <span key={id}>
                  {i > 0 && ", "}
                  <PlayerTag playerId={id} size={14} fallback={nameOf(id)} />
                </span>
              ))}{" "}
              draw{waiting.length === 1 ? "s" : ""}.
            </span>
          </div>
        </div>
      )}
      {entries.length > 0 && (
    <div className={styles.warn} role="status">
      <div>
        <b>Fleet pool exceeded</b>
        {entries.map(([playerId, systems]) => (
          <span key={playerId}>
            <PlayerTag playerId={playerId} size={14} fallback={nameOf(playerId)} />: remove{" "}
            {Object.entries(systems)
              .map(([position, n]) => `${n} ship${n === 1 ? "" : "s"} in ${systemName(position)}`)
              .join(", ")}
          </span>
        ))}
      </div>
    </div>
      )}
    </>
  );
}

/**
 * Jedna pozycja celu: nazwa + wymaganie + postęp + przycisk zdobycia. Eksportowana -
 * ten sam pasek postępu używa okno Imperial (spójny wygląd punktowania celów).
 */
export function ObjectiveRow({
  name,
  text,
  points,
  option,
  stage,
  scored,
  busy,
  onScore,
}: {
  name: string;
  text?: string;
  points: number;
  option: StatusObjectiveOption;
  stage: "orange" | "blue" | "red";
  scored: boolean;
  busy: boolean;
  onScore: (payment?: ObjectivePaymentBody) => void;
}) {
  // Cele „Spend…": zamiast zdobywać od razu, otwieramy okno wyboru płatności.
  const [paying, setPaying] = useState(false);
  const hasMeter = option.progress != null && option.threshold > 0;
  const fill = hasMeter ? Math.min(1, (option.progress ?? 0) / option.threshold) : 0;
  const can = option.ready && !scored;
  return (
    <div className={styles.row} data-stage={stage} data-ready={can || undefined}>
      <div className={styles.rowText}>
        <span className={styles.rowName}>{name}</span>
        {text && <span className={styles.rowReq}>{text}</span>}
      </div>
      <div className={styles.meter} data-manual={option.manual || undefined}>
        {hasMeter ? (
          <>
            <span className={styles.count}>
              {option.progress}
              <i>/{option.threshold}</i>
            </span>
            <span className={styles.bar} style={{ "--fill": fill } as CSSProperties} />
          </>
        ) : option.manual ? (
          <span className={styles.manual} title="The game does not track this condition — you confirm it">
            confirm manually
          </span>
        ) : null}
      </div>
      <button
        type="button"
        className={buttonClass("default", "sm", styles.score)}
        disabled={busy || !can}
        {...(can ? tutorialTarget("status-score") : {})}
        onClick={() => (option.spend ? setPaying((open) => !open) : onScore())}
        title={
          can
            ? "Requirements met — score it"
            : scored
              ? "You already scored an objective of this type this phase"
              : "Requirements not met yet"
        }
      >
        {!can
          ? "Not yet"
          : points === 0
            ? option.spend
              ? "Pay & place a plot"
              : "Score - place a plot"
            : option.spend
              ? `Pay & score +${points}`
              : `Score +${points}`}
      </button>
      {can && paying && option.spend && (
        <ObjectiveSpendForm spend={option.spend} busy={busy} onConfirm={(pay) => onScore(pay)} />
      )}
    </div>
  );
}

export function ScoreStep({
  scorer,
  status,
  objectivesByKey,
  busy,
  onScore,
  onFinish,
}: {
  scorer: PlayerData;
  status: StatusPhaseData;
  objectivesByKey: Map<string, Objective>;
  busy: boolean;
  onScore: (
    kind: "public" | "secret" | "plot",
    objectiveId: string,
    payment?: ObjectivePaymentBody,
  ) => void;
  onFinish: () => void;
}) {
  const id = scorer.discordId;
  const byReady = (a: StatusObjectiveOption, b: StatusObjectiveOption) =>
    Number(b.ready) - Number(a.ready);
  const publics = [...(status.publicOptions[id] ?? [])].sort(byReady);
  const secrets = [...(status.secretOptions[id] ?? [])].sort(byReady);
  const plotSecrets = [...(status.plotOptions?.[id] ?? [])].sort(byReady);
  const scoredPublic = status.scoredPublic.includes(id);
  const scoredSecret = status.scoredSecret.includes(id);
  const homeOk = status.homeControlled[id] !== false;

  return (
    <div className={`${styles.section} ${styles.scoring}`} {...tutorialTarget("status-objectives")}>
      <div className={styles.cardHead}>
        <CircularFactionIcon faction={scorer.faction} size={24} />
        <b>{getPlayerFactionDisplayName(scorer)}</b>
        <span className={styles.left}>{scorer.totalVps} VP</span>
      </div>

      <div className={styles.group}>
        <h4>
          Public objectives
          <small>{scoredPublic ? "scored this phase" : "score up to one"}</small>
        </h4>
        {!homeOk && (
          <p className={styles.warnLine}>
            You do not control every planet in your home system — public objectives are locked.
          </p>
        )}
        {publics.length === 0 && <span className={styles.empty}>No revealed objectives left to score.</span>}
        {publics.map((option) => {
          const objective = objectivesByKey.get(option.key);
          const points = objective?.pointValue ?? 1;
          return (
            <ObjectiveRow
              key={option.key}
              name={objective?.name ?? option.key}
              text={getPublicObjective(option.key)?.text}
              points={points}
              option={option}
              stage={points >= 2 ? "blue" : "orange"}
              scored={scoredPublic}
              busy={busy}
              onScore={(pay) => onScore("public", option.key, pay)}
            />
          );
        })}
      </div>

      <div className={styles.group}>
        <h4>
          Secret objectives
          <small>{scoredSecret ? "scored this phase" : "score up to one"}</small>
        </h4>
        {secrets.length === 0 && <span className={styles.empty}>No secret objectives to score in the status phase.</span>}
        {secrets.map((option) => {
          const data = getSecretObjectiveData(option.key);
          return (
            <ObjectiveRow
              key={option.key}
              name={data?.name ?? option.key}
              text={data?.text}
              points={data?.points ?? 1}
              option={option}
              stage="red"
              scored={scoredSecret}
              busy={busy}
              onScore={(pay) => onScore("secret", option.key, pay)}
            />
          );
        })}
      </div>

      {plotSecrets.length > 0 && (
        <div className={styles.group}>
          <h4>
            Other players&apos; secret objectives
            <small>Plots Within Plots: no victory point - place a plot card instead</small>
          </h4>
          {plotSecrets.map((option) => {
            const data = getSecretObjectiveData(option.key);
            return (
              <ObjectiveRow
                key={`plot-${option.key}`}
                name={data?.name ?? option.key}
                text={data?.text}
                points={0}
                option={option}
                stage="red"
                scored={false}
                busy={busy}
                onScore={(pay) => onScore("plot", option.key, pay)}
              />
            );
          })}
        </div>
      )}

      {/* Sticky footer of the scrolling well (T-0437, review N6): the button never sits under
          the window's bottom edge, however many objectives the list holds. */}
      <div className={styles.finishBar} role="group" aria-label="Finish scoring">
        <button type="button" className={buttonClass("primary", "lg", styles.finish)} disabled={busy} onClick={onFinish} {...tutorialTarget("status-finish")}>
          <IconCheck size={15} aria-hidden="true" />
          <span>{scoredPublic || scoredSecret ? "Done scoring" : "Score nothing"}</span>
        </button>
      </div>
    </div>
  );
}
