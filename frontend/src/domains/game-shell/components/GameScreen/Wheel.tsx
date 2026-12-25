import { createContext, useContext, useId, useState, type CSSProperties, type ReactNode } from "react";
import { IconArrowsExchange, IconCompass, IconHexagons, IconPlayerSkipForward, IconSparkles, IconTarget, type Icon } from "@tabler/icons-react";
import { ReactionSettings } from "@/domains/game-shell/components/TurnControls/ReactionSettings";
import type { TurnActions } from "@/domains/game-shell/components/TurnControls/useTurnActions";
import { HelpPopover } from "@/domains/tutorial/HelpPopover";
import { TUTORIAL_TARGETS, tutorialTarget, type TutorialTargetId } from "@/domains/tutorial/targets";
import { CircularFactionIcon } from "@/shared/ui/CircularFactionIcon";
import { SmoothPopover } from "@/shared/ui/SmoothPopover";
import type { StrategyPicker } from "@/shared/ui/StrategyCardPicker/useStrategyPicker";
import { cardName, phaseName, shortName } from "./names";
import { showStrategyCards } from "./StrategyPick";
import styles from "./Wheel.module.css";

/** Six cells round the seal, always in the same place: `x` in widths, `y` in rows. */
const at = (x: number, y: number) => ({ "--x": x, "--y": y }) as CSSProperties;

/** The plate over the wheel that says what a button does, or why it cannot be pressed now. */
const Hint = createContext<{ id: string; say: (hint: { label: string; why?: string } | null) => void }>({ id: "", say: () => {} });

/** A blocked button stays reachable, so that its reason can be read with the pointer and the keyboard. */
function useAction(label: string, on: boolean, why: string | undefined, press: () => void) {
  const { id, say } = useContext(Hint);
  const show = () => say({ label, why });
  const hide = () => say(null);
  return {
    type: "button" as const,
    "aria-disabled": !on || undefined,
    "aria-describedby": why ? id : undefined,
    onClick: () => { if (on) press(); },
    onPointerEnter: show, onFocus: show, onPointerLeave: hide, onBlur: hide,
  };
}

type HexProps = {
  x: number; y: number; icon: Icon; label: string; on: boolean; why?: string; press: () => void;
  next?: boolean; lit?: boolean; target?: TutorialTargetId;
};
function Hex({ x, y, icon: Glyph, label, on, why, press, next, lit, target }: HexProps) {
  return (
    <button {...useAction(label, on, why, press)} className={styles.hex} style={at(x, y)}
      data-next={(on && next) || undefined} data-sound={on && next ? "confirm" : undefined} data-lit={lit || undefined} aria-pressed={lit} {...(target ? tutorialTarget(target) : {})}>
      <span><Glyph aria-hidden="true" stroke={1.4} /><b>{label}</b></span>
    </button>
  );
}

/** The player's actions, with the seal (Pass / End turn / Finish turn, or whose move it is) in the middle. */
export function Wheel({ t, picker }: { t: TurnActions; picker: StrategyPicker }) {
  const id = useId();
  const [hint, say] = useState<{ label: string; why?: string } | null>(null);
  const { can, why } = t;
  const picking = t.phase === "strategy" && !picker.allPicked;
  return (
    <nav className={styles.wheel} aria-label="Your actions" data-chrome data-hud-side="right" {...tutorialTarget(TUTORIAL_TARGETS.turnControls)}>
      <Hint value={{ id, say }}>
        <Hex x={0.5} y={0} icon={IconTarget} label="Activate system" on={can.activate} why={why.activate} press={t.toggleActivateMode}
          lit={t.activateMode} next={!can.endTurn} target={TUTORIAL_TARGETS.activateSystem} />
        {/* An agenda opened by hand has no strategy card to play; its host moves on without passing. */}
        {t.looseAgenda
          ? <Hex x={1.5} y={0} icon={IconPlayerSkipForward} label="Next player" on={!t.busy} why="The next player acts; this one does not pass" press={t.nextPlayer} />
          : <StrategyHex t={t} />}
        <Hex x={0} y={1} icon={IconSparkles} label="Component" on={can.component} why={why.component} press={() => t.setDialog("component")} target={TUTORIAL_TARGETS.component} />
        <Hex x={2} y={1} icon={IconArrowsExchange} label="Transaction" on={can.transaction} why={why.transaction} press={() => t.setTransactionOpen(true)} target={TUTORIAL_TARGETS.transaction} />
        <Hex x={0.5} y={2} icon={IconCompass} label="Expedition" on={can.expedition && t.hasFreeExpedition}
          why={t.hasFreeExpedition ? why.expedition : "Every slice of the expedition is claimed"} press={() => t.setDialog("expedition")} />
        <div className={`${styles.hex} ${styles.prefs}`} style={at(1.5, 2)}>
          <span>
            <ReactionSettings player={t.active} inCombat={Boolean(t.gameState?.activeCombat)}
              othersTurn={t.inAction && t.gameState?.activeTurnPlayer != null && !t.isTurnPlayer} />
          </span>
        </div>
        <Seal t={t} picker={picking ? picker.pickerPlayer : undefined} myPick={picking && picker.mayPick} />
      </Hint>
      <HelpPopover help="wheel" position="top-end" className={styles.help} />
      <p id={id} className={styles.why} data-on={hint ? "" : undefined} data-bare={hint && !hint.why ? "" : undefined}><b aria-hidden="true">{hint?.label}</b>{hint?.why}</p>
    </nav>
  );
}

/** Plays the strategy card; with two unplayed cards (three or four players) it asks which one. */
function StrategyHex({ t }: { t: TurnActions }) {
  const [asking, ask] = useState(false);
  const left = t.myCards.filter((c) => !c.exhausted);
  const on = t.can.strategy && left.length > 0;
  const label = left.length > 1 ? "Play a strategy card" : left.length ? `Play ${cardName(left[0].initiative)}` : "Strategy";
  const why = left.length ? t.why.strategy : t.myCards.length ? "Your strategy card is already played" : "You have no strategy card";
  const several = useAction(label, on, why, () => ask(!asking));
  if (left.length < 2) return <Hex x={1.5} y={0} icon={IconHexagons} label={label} on={on} why={why} press={() => t.playStrategyCard(left[0].initiative)} />;
  return (
    <SmoothPopover opened={asking && on} onChange={ask} position="top-end" offset={10} armed>
      <SmoothPopover.Target>
        <button {...several} className={styles.hex} style={at(1.5, 0)} aria-expanded={asking && on}>
          <span><IconHexagons aria-hidden="true" stroke={1.4} /><b>{label}</b></span>
        </button>
      </SmoothPopover.Target>
      <SmoothPopover.Dropdown p={0}>
        <div className={styles.which} role="group" aria-label="Which strategy card">
          {left.map((c) => (
            <button key={c.initiative} type="button" onClick={() => { ask(false); t.playStrategyCard(c.initiative); }}>
              <b>{c.initiative}</b> Play {cardName(c.initiative)}
            </button>
          ))}
        </div>
      </SmoothPopover.Dropdown>
    </SmoothPopover>
  );
}

type SealKind = "pass" | "end-turn" | "pick";
const SEAL_TARGET: Partial<Record<SealKind, TutorialTargetId>> = { pass: TUTORIAL_TARGETS.pass, "end-turn": TUTORIAL_TARGETS.endTurn };

/** The button in the middle. `last` = nothing else is left to do this turn: it pulses quietly. */
function SealButton({ kind, label, on, act, why, note, last }: {
  kind: SealKind; label: string; on: boolean; act: () => void; why?: string; note?: string; last?: boolean;
}) {
  const target = SEAL_TARGET[kind];
  return (
    <button {...useAction(label, on, why, act)} className={styles.seal} data-kind={on ? kind : "blind"} data-last={last || undefined} data-sound={on && kind === "end-turn" ? "confirm" : undefined} {...(target ? tutorialTarget(target) : {})}>
      <span><b>{label}</b>{!on && note && <small>{note}</small>}</span>
    </button>
  );
}

function Seal({ t, picker, myPick }: { t: TurnActions; picker?: TurnActions["active"]; myPick: boolean }) {
  const { can, why } = t;
  const plain = (content: ReactNode) => <div className={styles.seal} data-kind="blind" role="status"><span>{content}</span></div>;
  const whose = (p: TurnActions["active"], what: string) =>
    plain(<><CircularFactionIcon faction={p.faction} size={34} /><b>{shortName(p)}</b><small>{what}</small></>);
  const endTurn = (note?: string, on = false, label = t.endLabel) =>
    <SealButton kind="end-turn" label={label} on={on} act={t.endTurn} why={why.endTurn} note={note} last={on && !t.canAct} />;

  if (myPick) return <SealButton kind="pick" label="Your pick" on act={showStrategyCards} why="Show the strategy cards" />;
  if (picker) return whose(picker, "is choosing");
  // Phases a host opened by hand (God-Mode) move on from here.
  if (t.looseStatus) return <SealButton kind="end-turn" label="Next player" on={!t.busy} act={t.phaseStep} why="Finish your Status step and pass to the next player" />;
  if (t.looseAgenda) return <SealButton kind="pass" label="Pass" on={!t.busy} act={t.phaseStep} why="Pass - decline your reaction/vote this agenda" />;
  if (!t.inAction) return plain(<b>{phaseName(t.phase)}</b>);
  if (!t.isAction) {
    const turn = t.players.find((p) => p.color === t.gameState?.activeTurnPlayer);
    return turn ? whose(turn, t.reactionOpen ? "waits for reactions" : "is acting") : plain(<b>{phaseName(t.phase)}</b>);
  }
  if (t.reactionOpen) return endTurn("Waiting for reactions");
  // During a tactical action the panel's own next step is the one to press; once the turn's action
  // is spent, the next step is the end of the turn, even while something still holds it back.
  if (t.inTacticalAction) return endTurn("Finish the action");
  if (t.turnEndWindowOpen) return endTurn(t.myEffects ? "Use or decline your effects" : "Others are deciding", false, "End of turn");
  if (t.windowOpen) return endTurn("Others are deciding");
  // The server refuses the end of the turn while the primary ability waits for a choice.
  if (t.gameState?.pendingStrategy) return endTurn("Resolve your card");
  if (can.endTurn || t.tookAction || t.hasPassed || t.turnEndedEarly) return endTurn(undefined, can.endTurn);
  return <SealButton kind="pass" label="Pass" on={can.pass} act={() => t.setDialog("pass")} why={why.pass} note={t.canPassNow ? undefined : "Play your card first"} />;
}
