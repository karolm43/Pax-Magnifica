import { useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { useGameState } from "@/api/useGameState";
import { postHeld, postReactionPause, postTakeBack, useActionCardPlayability } from "@/api/useActionCard";
import { usePromissoryPlayability } from "@/api/useFactionComponents";
import { cardPicture } from "@/domains/game-shell/components/ActivityPanel/cardPicture";
import { Named, type NamedKind } from "@/domains/game-shell/components/ActivityPanel/Named";
import { PlayerNames } from "@/domains/game-shell/components/ActivityPanel/PlayerNames";
import {
  reactionPlayables,
  useDismissedReactionKeys,
  type ReactionComponent,
  type ReactionPlayableRow,
} from "@/domains/game-shell/components/BottomHandDock/reactionPlayables";
import { MoreTimeButton } from "@/domains/game-shell/components/BottomHandDock/reactionWindowParts";
import { ReactionQuickPass } from "@/domains/game-shell/components/BottomHandDock/ReactionQuickPass";
import { useAutoMoreTime, useWindowRelease } from "@/domains/game-shell/components/BottomHandDock/useWindowRelease";
import {
  reopenedLine,
  useWindowStoryResolvers,
  windowPassLine,
  windowStory,
} from "@/domains/game-shell/components/BottomHandDock/windowStory";
import { usePlayerHand } from "@/domains/game-shell/components/SecretHand/usePlayerHand";
import { DICE_GRACE_MS, useAfterDice, useDiceGate } from "@/domains/dice/diceGate";
import { tutorialTarget } from "@/domains/tutorial/targets";
import { buttonClass } from "@/ds";
import type { HeldPlayData, PlayerData, QueuedPlayData, ReactionPauseData } from "@/entities/data/types";
import { resolvePromissoryNoteText } from "@/entities/game/playerUtils";
import { getActionCard } from "@/entities/lookup/actionCards";
import { getPromissoryNoteData } from "@/entities/lookup/promissoryNotes";
import { getStrategyCardByInitiative } from "@/entities/lookup/strategyCards";
import { useFactionColors } from "@/hooks/useFactionColors";
import { RulesText } from "@/domains/player/components/PlayerTab/board/RulesText";
import { DecisionFrame } from "@/shared/ui/DecisionFrame";
import { PlayerTag } from "@/shared/ui/PlayerTag";
import { useAppStore } from "@/state/appStore";
import { useGameData } from "@/state/useGameContext";
import styles from "./ReactionDecision.module.css";

/*
 * Reaction windows as decisions (RULES.md 54.10-54.17, `docs/plans/notices-and-decisions.md` 2 and
 * 3): the protective pause and the Sabotage window. Only a player the window asks sees anything
 * here, and only their own cards; nobody learns who else is asked, who passed or that a play waits.
 */

type TimedWindow = {
  /** Client identity: the same window opened again, or restored, is a new one (54.11). */
  id: string;
  eligible: boolean;
  /** The window waits for this viewer: they have a card, or a play to keep. */
  deciding: boolean;
  /** Also for a player the engine has passed for: only clicks may close a timed window early. */
  canPass: boolean;
  /** Longest possible time in s; null = no limit (alone against bots). */
  longest: number | null;
  asked: boolean;
  extensions: number;
};

type Payload = Pick<HeldPlayData, "eligible" | "passed" | "answered" | "askedForTime" | "extensions">;

function timedWindow(id: string, longest: number | null, w: Payload, viewer: string | null): TimedWindow {
  const eligible = viewer !== null && w.eligible.includes(viewer);
  const deciding = eligible && !w.passed.includes(viewer);
  return {
    id,
    eligible,
    deciding,
    canPass: deciding || (eligible && longest !== null && !(w.answered ?? []).includes(viewer)),
    longest,
    asked: viewer !== null && (w.askedForTime ?? []).includes(viewer),
    extensions: w.extensions ?? 0,
  };
}

/** One Pass per window, however often the button is hit, until the server refuses or answers it. */
function usePass(open: TimedWindow | null, send: () => Promise<boolean>): () => void {
  const sent = useRef(false);
  const id = open?.canPass ? open.id : null;
  useEffect(() => {
    sent.current = false;
  }, [id]);
  return () => {
    if (sent.current || id === null) return;
    sent.current = true;
    void Promise.resolve(send()).then((ok) => {
      if (ok === false) sent.current = false;
    });
  };
}

/** Skipped cards and the opened one, only on this computer and only while this window asks. */
function useOpenCard(open: TimedWindow | null) {
  const id = open?.deciding ? open.id : null;
  const [state, setState] = useState<{ skipped: readonly string[]; card: string | null }>({ skipped: [], card: null });
  // A window that opens again, or comes back with an Undo, shows every card again.
  useEffect(() => setState({ skipped: [], card: null }), [id]);
  const pick = (cards: readonly ReactionPlayableRow[]) => {
    const left = cards.filter((c) => !state.skipped.includes(c.key));
    return { card: left.find((c) => c.key === state.card) ?? left[0] ?? null, left };
  };
  return {
    pick,
    skip: (key: string) => setState((s) => ({ skipped: [...s.skipped, key], card: null })),
    openCard: (key: string) => setState((s) => ({ skipped: s.skipped.filter((k) => k !== key), card: key })),
  };
}

/**
 * The open reaction windows and their requests. It runs in the Decisions center all the time, also
 * for a player who is not asked: every client asks the server whether the window is over.
 */
export function useReactionWindows(gameId: string, viewer: string | null, playing: boolean) {
  const { data: gameState } = useGameState(gameId);
  const held = gameState?.heldPlay ?? null;
  const pause = gameState?.reactionPause ?? null;
  // The viewer's own (54.17): the server sends nobody else's.
  const waiting = (viewer !== null && gameState?.queuedPlays?.[0]) || null;

  const heldWindow = held
    ? timedWindow(`${held.cardId}:${held.openedAt}:${held.restores ?? 0}`, held.holdSeconds, held, viewer)
    : null;
  const pauseWindow = pause ? timedWindow(`${pause.key}:${pause.openedAt}`, pause.pauseSeconds, pause, viewer) : null;

  // The release is claimed by the viewer; a client without a seat never asks in somebody else's name.
  useWindowRelease(viewer !== null && heldWindow && (heldWindow.longest !== null || !heldWindow.deciding) ? heldWindow.id : null, () => {
    if (viewer) void postHeld("release", viewer, held?.key ?? null);
  });
  // While a Sabotage window is open the routes of the pause are closed (422): ask again after it.
  useWindowRelease(
    viewer !== null && pauseWindow && !held && (pauseWindow.longest !== null || !pauseWindow.deciding) ? pauseWindow.id : null,
    () => {
      if (viewer) void postReactionPause("release", viewer, pause?.key ?? null);
    },
  );
  const wantsTime = (w: TimedWindow | null) => playing && w?.eligible && w.longest !== null && !w.asked;
  useAutoMoreTime(heldWindow && wantsTime(heldWindow) ? heldWindow.id : null, () => {
    if (viewer) void postHeld("wait", viewer);
  });
  useAutoMoreTime(pauseWindow && !held && wantsTime(pauseWindow) ? pauseWindow.id : null, () => {
    if (viewer) void postReactionPause("wait", viewer);
  });

  const passHeld = usePass(heldWindow, () => postHeld("pass", viewer ?? ""));
  const passPause = usePass(pauseWindow, () => postReactionPause("pass", viewer ?? ""));
  const heldCards = useOpenCard(heldWindow);
  const pauseCards = useOpenCard(pauseWindow);

  // A window after a roll must not tell the result before the dice land; a scene never holds it.
  const id = [held && heldWindow?.id, pauseWindow?.id].filter(Boolean).join("|");
  const landed = useAfterDice(id, DICE_GRACE_MS, false);
  const rolling = useDiceGate((s) => s.until) > Date.now();

  // A window that opens again keeps its key: a form opened in it can still be used.
  const asking = [
    held && heldWindow?.deciding ? `held:${held.key ?? held.cardId}` : null,
    pause && pauseWindow?.deciding ? `pause:${pause.key}` : null,
  ].filter((key): key is string => key !== null);

  const shows = (w: TimedWindow | null) => Boolean(w?.eligible && (w.deciding || w.longest !== null));
  const asksHeld = shows(heldWindow);
  const asksPause = !held && shows(pauseWindow);
  return {
    held: asksHeld ? held : null,
    pause: asksPause ? pause : null,
    waiting,
    heldWindow,
    pauseWindow,
    passHeld,
    passPause,
    heldCards,
    pauseCards,
    landed,
    rolling,
    /** Keys of the windows this viewer may still play in, the one on top first. */
    asking,
    /** Something to show to this viewer: the panel stays open whatever else is on the screen. */
    live: (asksHeld || asksPause || waiting !== null) && (landed || rolling),
  };
}

export type ReactionWindows = ReturnType<typeof useReactionWindows>;

type ReactionPlay = { tab: "actions" | "notes"; id: string; name: string; seq?: number };

/** The viewer's own cards, notes and components for the open window, with their catalogue texts. */
function useViewerPlayables(
  gameId: string,
  viewer: PlayerData,
  components: readonly ReactionComponent[],
  onPlayCard: (play: ReactionPlay) => void,
  onUseComponent: (component: ReactionComponent) => void,
) {
  const id = viewer.discordId;
  const { data: hand } = usePlayerHand(gameId, { ignoreAuthGate: true, player: id });
  const { data: actions } = useActionCardPlayability(id, (hand?.actionCards.length ?? 0) > 0);
  const { data: notes } = usePromissoryPlayability(id, (hand?.promissoryNotes.length ?? 0) > 0);
  const dismissedKeys = useDismissedReactionKeys(id, gameId);
  const colors = useFactionColors();
  const players = useGameData()?.playerData;
  const nameOfCard = (cardId: string) => getActionCard(cardId)?.name;
  const nameOfNote = (noteId: string) => getPromissoryNoteData(noteId, colors)?.displayName;
  const cards = reactionPlayables({
    viewerId: id,
    actions,
    notes,
    components,
    mutedCards: viewer.reactionPrefs?.mutedCards,
    dismissedKeys,
    nameOfCard,
    nameOfNote,
    textOfCard: (cardId) => getActionCard(cardId)?.text,
    textOfNote: (noteId) => {
      const note = getPromissoryNoteData(noteId, colors);
      return note
        ? resolvePromissoryNoteText(note.noteData.text, { color: note.color, faction: note.faction }, players)
        : undefined;
    },
    onPlayCard: (tab, cardId, seq) =>
      onPlayCard({ tab, id: cardId, name: (tab === "notes" ? nameOfNote(cardId) : nameOfCard(cardId)) || cardId, seq }),
    onUseComponent,
  });
  // One card per window (54.17): the engine says which others could be played but for the waiting one.
  const after = (reason: string | null | undefined) => reason?.startsWith("You already have a play queued") ?? false;
  const later = [
    ...Object.values(actions ?? {}).filter((r) => after(r.reason)).map((r) => nameOfCard(r.card_id) ?? r.card_id),
    ...Object.values(notes ?? {}).filter((r) => after(r.reason)).map((r) => nameOfNote(r.note_id) ?? r.note_id),
  ];
  return { cards, later: [...new Set(later)] };
}

const CARD_KIND: Record<ReactionPlayableRow["kind"], (row: ReactionPlayableRow) => NamedKind> = {
  card: () => "actionCard",
  note: () => "promissory",
  component: (row) => (row.component?.kind === "technology" ? "tech" : (row.component?.kind ?? "ability")),
};

export function ReactionDecision({
  gameId,
  viewer,
  windows,
  components,
  onPlayCard,
  onUseComponent,
}: {
  gameId: string;
  viewer: PlayerData;
  windows: ReactionWindows;
  components: readonly ReactionComponent[];
  onPlayCard: (play: ReactionPlay) => void;
  onUseComponent: (component: ReactionComponent) => void;
}) {
  const { held, pause, waiting, heldWindow, pauseWindow, landed } = windows;
  const { data: gameState } = useGameState(gameId);
  const resolvers = useWindowStoryResolvers();
  const { cards, later } = useViewerPlayables(gameId, viewer, components, onPlayCard, onUseComponent);
  const inCombat = Boolean(gameState?.activeCombat);
  const id = viewer.discordId;

  if (!landed) {
    const timed = held ? heldWindow : pause ? pauseWindow : null;
    return (
      <Reaction label="Reaction window">
        <Quiet line="A reaction window is open. The dice are still rolling.">
          {timed && timed.longest !== null && (
            <MoreTimeButton
              asked={timed.asked}
              onAsk={() => void (held ? postHeld("wait", id) : postReactionPause("wait", id))}
            />
          )}
        </Quiet>
      </Reaction>
    );
  }

  const keeps = waiting !== null && pause !== null && pause.reopened === true && Boolean(pauseWindow?.deciding);
  return (
    <>
      {held && heldWindow && (
        <Reaction label="Sabotage window">
          <WindowDecision
            kind="Sabotage window"
            window={heldWindow}
            happened={<HeldStory held={held} mine={held.playerId === id} />}
            passLine={windowPassLine("sabotage", Boolean(held.counter))}
            fromHand={
              held.counter
                ? "Use Instinct Training to cancel the Sabotage, or pass."
                : "Drag Sabotage from your hand to cancel it, or pass."
            }
            cards={cards}
            open={windows.heldCards}
            onPass={windows.passHeld}
            onMoreTime={() => void postHeld("wait", id)}
            quickPass={<ReactionQuickPass me={viewer} category="sabotage" inCombat={inCombat} onPassed={windows.passHeld} />}
          />
        </Reaction>
      )}
      {pause && pauseWindow && (keeps || !waiting) && (
        <Reaction label="Reaction window">
          <WindowDecision
            kind="Reaction window"
            window={pauseWindow}
            happened={
              <>
                {pause.reopened && <span><PlayerNames text={reopenedLine(pause.reopenedAfter, resolvers)} /></span>}
                {pause.reopened ? <span className={styles.known}><PauseStory pause={pause} /></span> : <PauseStory pause={pause} />}
              </>
            }
            passLine={windowPassLine(`${pause.event}/${pause.moment ?? ""}`, false, pause.facts)}
            fromHand="You can react: play a card from your hand, or pass."
            cards={cards}
            open={windows.pauseCards}
            onPass={windows.passPause}
            onMoreTime={() => void postReactionPause("wait", id)}
            quickPass={<ReactionQuickPass me={viewer} category={pause.category} inCombat={inCombat} onPassed={windows.passPause} />}
            waiting={keeps ? waiting : null}
            takeBack={<TakeBack viewer={id} />}
          />
        </Reaction>
      )}
      {waiting && !keeps && (
        <Reaction label="Your waiting card">
          <Quiet line={<span><b>{waiting.name}</b> waits for its turn.</span>}>
            <TakeBack viewer={id} />
          </Quiet>
          {later.length > 0 && (
            <ul className={styles.later} aria-label="Your other cards">
              {later.map((name) => (
                <li key={name} aria-disabled="true">
                  {name} <small>can be played after it</small>
                </li>
              ))}
            </ul>
          )}
        </Reaction>
      )}
    </>
  );
}

/** One reaction in the panel: announced to screen readers, and the mark other code finds it by. */
function Reaction({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div role="status" aria-live="polite" aria-label={label} data-reaction-window="" {...tutorialTarget("reaction-window")}>
      {children}
    </div>
  );
}

/** Always in the text, unseen until somebody asks: a window that gets longer wraps nothing. */
function Extended({ window: w, children }: { window: TimedWindow; children: string }) {
  if (w.longest === null) return null;
  return <span title="Someone asked for more time." style={{ visibility: w.extensions > 0 ? "visible" : "hidden" }}>{children}</span>;
}

/** The small picture of the open card; a missing file leaves no gap. */
function Picture({ src }: { src: string }) {
  const [missing, setMissing] = useState(false);
  return missing ? null : <img src={src} alt="" onError={() => setMissing(true)} />;
}

/** A small row: something runs, but there is no card to open. */
function Quiet({ line, children }: { line: ReactNode; children?: ReactNode }) {
  return (
    <div className={styles.quiet}>
      <span className={styles.lines}>{line}</span>
      {children}
    </div>
  );
}

function WindowDecision({
  kind,
  window: w,
  happened,
  passLine,
  fromHand,
  cards,
  open,
  onPass,
  onMoreTime,
  quickPass,
  waiting = null,
  takeBack,
}: {
  kind: string;
  window: TimedWindow;
  happened: ReactNode;
  passLine: string;
  /** What to do when no card has a button of its own. */
  fromHand: string;
  cards: readonly ReactionPlayableRow[];
  open: ReturnType<typeof useOpenCard>;
  onPass: () => void;
  onMoreTime: () => void;
  quickPass: ReactNode;
  /** The viewer's play that is next: they keep it or take it back. */
  waiting?: QueuedPlayData | null;
  takeBack?: ReactNode;
}) {
  const moreTime = w.longest !== null && <MoreTimeButton asked={w.asked} onAsk={onMoreTime} />;
  const pass = (
    <button type="button" className={buttonClass("default", "sm")} onClick={onPass}>
      Pass
    </button>
  );

  if (!w.deciding) {
    return (
      <Quiet
        line={
          <>
            {happened}
            <span>
              {w.canPass ? "You have nothing to play." : "You've passed. The window will close on its own."}
              <Extended window={w}> Time extended.</Extended>
            </span>
          </>
        }
      >
        {moreTime}
        {w.canPass && pass}
      </Quiet>
    );
  }

  const limit = w.longest !== null && (
    <span title="The window closes by itself at a hidden moment."> - up to {w.longest} s</span>
  );
  const heading = <>{kind}{limit}<Extended window={w}>, extended</Extended></>;
  if (waiting) {
    return (
      <DecisionFrame
        ariaLabel={`${kind}: ${waiting.name}`}
        kind={heading}
        pinned
        shortcuts={false}
        title={<span className={styles.lines}>{happened}</span>}
        actions={<>{moreTime}{takeBack}</>}
        onUse={onPass}
        useLabel="Keep"
      >
        <div className={styles.card}><h3>Your {waiting.name} is next</h3></div>
      </DecisionFrame>
    );
  }

  const { card, left } = open.pick(cards);
  const cardKind = card && CARD_KIND[card.kind](card);
  const picture = card && cardKind && cardPicture(cardKind, card.id);
  return (
    <DecisionFrame
      ariaLabel={`${kind}: ${card?.name ?? "your answer"}`}
      kind={heading}
      pinned
      // Enter / Esc would play or pass by accident in the middle of somebody else's turn.
      shortcuts={false}
      title={<span className={styles.lines}>{happened}</span>}
      actions={
        <>
          {moreTime}
          {pass}
        </>
      }
      below={
        <details className={styles.dontAsk}>
          <summary>Don't ask me...</summary>
          {quickPass}
        </details>
      }
      steady={cards.length > 1}
      onSkip={card ? () => (left.length > 1 ? open.skip(card.key) : onPass()) : undefined}
      skipLabel="Skip"
      onUse={card?.onPlay}
      useLabel={card?.label}
    >
      {cards.length > 1 && (
        <div className={styles.cards} role="group" aria-label="Cards you can play">
          {cards.map((c) => (
            <button
              key={c.key}
              type="button"
              aria-pressed={c.key === card?.key}
              data-skipped={!left.includes(c) || undefined}
              onClick={() => open.openCard(c.key)}
            >
              {c.name}
            </button>
          ))}
        </div>
      )}
      {card && cardKind ? (
        <div className={styles.card} data-several={cards.length > 1 || undefined}>
          {picture && <Picture key={picture} src={picture} />}
          <h3><Named kind={cardKind} id={card.id} name={card.name} /></h3>
          <RulesText text={card.text ?? ""} className={styles.cardText} />
        </div>
      ) : (
        <p className={styles.pass}>{fromHand}</p>
      )}
      <p className={styles.pass}>{passLine}</p>
    </DecisionFrame>
  );
}

/** Takes the waiting play back into the hand (54.17); a refusal - it is on the table - is told. */
function TakeBack({ viewer }: { viewer: string }) {
  const [busy, setBusy] = useState(false);
  const setNotice = useAppStore((s) => s.setNotice);
  return (
    <button
      type="button"
      className={buttonClass("default", "sm")}
      disabled={busy}
      onClick={() => {
        setBusy(true);
        void postTakeBack(viewer).then((error) => {
          setBusy(false);
          if (error) setNotice(error, "error");
        });
      }}
    >
      Take back
    </button>
  );
}

/** "X played Y on Z", with the card's text on hover; and the Sabotage that waits on top of it. */
function HeldStory({ held, mine }: { held: HeldPlayData; mine: boolean }) {
  const resolvers = useWindowStoryResolvers();
  const card = <Named kind="actionCard" id={held.cardId} name={held.cardName} />;
  const story = held.facts ? windowStory("sabotage", held.facts, "Sabotage window", resolvers) : "";
  const at = story.indexOf(held.cardName);
  return (
    <>
      <span>
        {at >= 0 ? (
          <><PlayerNames text={story.slice(0, at)} />{card}<PlayerNames text={story.slice(at + held.cardName.length)} /></>
        ) : (
          <>{mine ? "You play" : "Played"}: {card}</>
        )}
      </span>
      {held.counter && (
        <span>
          Played: {held.counter.cardName}. This cancels the card above unless it is cancelled first.
        </span>
      )}
    </>
  );
}

/** What the paused window is about: the strategy card, the engine's facts, or its label. */
function PauseStory({ pause }: { pause: ReactionPauseData }) {
  const resolvers = useWindowStoryResolvers();
  const idMap = useGameData()?.strategyCardIdMap;
  const strategy = useMemo(
    () => (pause.strategyCard != null ? getStrategyCardByInitiative(pause.strategyCard, idMap) : undefined),
    [pause.strategyCard, idMap],
  );
  if (strategy && pause.playedBy) {
    // A secondary: its player follows the holder of the card.
    const holder = pause.strategyAbility === "secondary" && pause.cardOwnerId !== pause.playedBy ? pause.cardOwnerId : null;
    return (
      <span>
        <PlayerTag playerId={pause.playedBy} size={14} />{" "}
        {holder ? <>follows <PlayerTag playerId={holder} size={14} />'s </> : "played "}
        <Named kind="strategy" id={String(strategy.initiative)} idMap={idMap} />
      </span>
    );
  }
  if (pause.facts) {
    return <span><PlayerNames text={windowStory(`${pause.event}/${pause.moment ?? ""}`, pause.facts, pause.label, resolvers)} /></span>;
  }
  return (
    <span>
      {pause.label}
      {pause.subject && <> <PlayerTag playerId={pause.subject} size={14} /></>}
    </span>
  );
}
