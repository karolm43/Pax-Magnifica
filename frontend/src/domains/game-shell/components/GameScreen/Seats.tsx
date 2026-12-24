import { useEffect, useState, type CSSProperties } from "react";
import { IconCheck, IconChevronLeft, IconCrown, IconUsers } from "@tabler/icons-react";
import { useParams } from "react-router-dom";
import { useGameState } from "@/api/useGameState";
import { DEFAULT_GAME_ID } from "@/config";
import { jumpToArea, jumpToSeatOnBoard } from "@/domains/navigation/tableNav";
import { getTurnOrder } from "@/domains/objectives/hooks/useOrderedFactions";
import { CoachSection } from "@/domains/tutorial/CoachSection";
import { TUTORIAL_TARGETS, tutorialTarget } from "@/domains/tutorial/targets";
import { getPrimaryColorCSS } from "@/entities/lookup/colors";
import { useViewerSeat } from "@/hooks/useViewerSeat";
import { CircularFactionIcon } from "@/shared/ui/CircularFactionIcon";
import { assetUrl } from "@/shared/assets/resolveAsset";
import { faceCrop } from "@/shared/ui/factionPortrait";
import { useStrategyPicker } from "@/shared/ui/StrategyCardPicker/useStrategyPicker";
import { useGameData } from "@/state/useGameContext";
import { useColumnFold, useFoldFocus } from "./columnFold";
import { EdgeTab } from "./EdgeTab";
import { cardName, phaseName, phaseStep, shortName } from "./names";
import { TableStatus } from "./TableStatus";
import styles from "./Seats.module.css";

/**
 * Everyone at the table: in pick order while strategy cards are picked, otherwise by initiative. Folded, the
 * whole panel slides out to the left and a tab stays at the edge.
 */
export function Seats() {
  const gameId = useParams<{ mapid: string }>().mapid ?? DEFAULT_GAME_ID;
  const { data: state } = useGameState(gameId);
  const game = useGameData();
  const viewer = useViewerSeat();
  const picker = useStrategyPicker();
  const [folded, toggle] = useColumnFold("seats");
  const { fold, tab, flip } = useFoldFocus(folded, toggle);
  const picking = state?.phase === "strategy" && !picker.allPicked;
  const seats = picking ? picker.pickOrder : getTurnOrder(game?.playerData ?? []);
  const now = picking ? state?.activePlayer : (state?.activeTurnPlayer ?? state?.activePlayer);
  // Nobody leads before the first point; a tie has several leaders.
  const best = Math.max(0, ...seats.map((p) => p.totalVps ?? 0));
  const step = phaseStep(state);

  return (
    <>
    <section className={styles.seats} aria-label="Players" data-hud-side="left" data-fold={folded ? "away" : "open"} inert={folded} data-chrome {...(folded ? {} : tutorialTarget(TUTORIAL_TARGETS.phasePanel))}>
      <h2>
        <span>{phaseName(state?.phase)}{step && <i>{step}</i>}</span>
        <small>Round {game?.gameRound ?? 1}</small>
        <button ref={fold} type="button" aria-expanded={!folded} aria-label="Fold the players" title="Fold the players away" onClick={flip}>
          <IconChevronLeft size={17} aria-hidden="true" />
        </button>
      </h2>
      {!folded && <TableStatus />}
          <ol>
            {seats.map((p) => {
              const points = p.totalVps ?? 0;
              const leads = points > 0 && points === best;
              const owes = p.unfollowedSCs ?? [];
              return (
                <li key={p.color} data-turn={p.color === now || undefined} data-passed={p.passed || undefined}
                  aria-current={p.color === now ? "true" : undefined} style={{ "--pc": getPrimaryColorCSS(p.color) } as CSSProperties}>
                  <button type="button" title={`Go to ${shortName(p)}'s player area (Shift: their field on the board)`}
                    onClick={(e) => (e.shiftKey ? jumpToSeatOnBoard(p.faction) : jumpToArea(p.faction))}>
                    <Face faction={p.faction} />
                    <span className={styles.who}>
                      <b>
                        {shortName(p)}{p.discordId === viewer?.discordId && <i> (you)</i>}
                        {p.color === state?.speaker && <img src={assetUrl("/tokens/token_speaker.png")} alt="Speaker" title="Speaker" />}
                      </b>
                      {/* Who still has to answer a played strategy card comes before what they hold. */}
                      {owes.length > 0
                        ? <small data-owes>Still to answer {owes.map(cardName).join(", ")}</small>
                        : (
                          <small>
                            {p.passed ? "Passed" : (p.scs ?? []).map((n) => {
                              const used = p.exhaustedSCs?.includes(n);
                              return <span key={n}>{n} {cardName(n)}{used && <IconCheck size={13} stroke={2.6} aria-label="played" />}</span>;
                            })}
                          </small>
                        )}
                    </span>
                    <Points points={points} leads={leads} />
                  </button>
                </li>
              );
            })}
          </ol>
          {state?.galacticEvent && <p>Galactic event: <b>{state.galacticEvent.replace(/_/g, " ")}</b></p>}
          <CoachSection />
    </section>
    {folded && <EdgeTab ref={tab} side="left" title="Show the players" icon={<IconUsers size={18} aria-hidden="true" />} target={TUTORIAL_TARGETS.phasePanel} onOpen={flip}>Players</EdgeTab>}
    {folded && <TableStatus float="tab" />}
    </>
  );
}

/** Victory points as engraved numerals; the leader's in a gold hexagon under a crown. */
export function Points({ points, leads, toWin }: { points: number; leads: boolean; toWin?: number }) {
  const notes = [leads && "in the lead", toWin !== undefined && points === toWin - 1 && "one point from victory"].filter(Boolean).join(", ");
  return (
    <span className={styles.vp} data-leads={leads || undefined} role="img"
      aria-label={`${points} victory points${notes && `, ${notes}`}`} title={`${points} victory points${notes && `: ${notes}`}`}>
      {leads && <IconCrown size={15} stroke={2} aria-hidden="true" />}
      <b>{points}</b>
    </span>
  );
}

/** The portrait round the face; the emblem when the faction has no picture. */
export function Face({ faction }: { faction: string }) {
  const src = `/faction_portraits/${faction}.png`;
  const [missing, setMissing] = useState(false);
  useEffect(() => {
    setMissing(false);
    const probe = new Image();
    probe.onerror = () => setMissing(true);
    probe.src = src;
    return () => { probe.onerror = null; };
  }, [src]);
  return missing
    ? <span className={styles.face} aria-hidden="true"><CircularFactionIcon faction={faction} size={34} /></span>
    : <span className={styles.face} style={faceCrop(src, faction)} aria-hidden="true" />;
}
