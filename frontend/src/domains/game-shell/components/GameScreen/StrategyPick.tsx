import { useCallback, useEffect, useRef, useState, type CSSProperties } from "react";
import { IconHexagons, IconMap2 } from "@tabler/icons-react";
import { create } from "zustand";
import type { StrategyCardState } from "@/api/useBoardEditor";
import { StrategyCardDetailsCard } from "@/domains/cards/components/StrategyCardDetailsCard";
import { useDiceGate } from "@/domains/dice/diceGate";
import { backToMap } from "@/domains/navigation/tableNav";
import { HelpPopover } from "@/domains/tutorial/HelpPopover";
import { TUTORIAL_TARGETS, tutorialTarget } from "@/domains/tutorial/targets";
import { ESCAPE_PRIORITY, useEscapeLayer } from "@/ds/escapeLayer";
import { getStrategyCardById, getStrategyCardByInitiative } from "@/entities/lookup/strategyCards";
import { CircularFactionIcon } from "@/shared/ui/CircularFactionIcon";
import type { StrategyPicker } from "@/shared/ui/StrategyCardPicker/useStrategyPicker";
import { shortName } from "./names";
import styles from "./StrategyPick.module.css";

/** Whether the cards are put aside to see the map; the wheel's "Your pick" brings them back. */
const useAside = create<{ aside: boolean }>(() => ({ aside: false }));
export const showStrategyCards = () => useAside.setState({ aside: false });

/**
 * The strategy pick over the board (T-0867): the cards stand in an arch. The pointer only lifts a card a
 * little; a click opens the game's own window of that card in the hollow of the arch, in the middle of the
 * screen, and there the choice is confirmed. The board dims; the seats, the log and the hand stay.
 */
export function StrategyPick({ picker, areas }: { picker: StrategyPicker; areas: boolean }) {
  const aside = useAside((s) => s.aside);
  // A key moment with its dice has the table for itself.
  const scene = useDiceGate((s) => s.scene);
  const [open, setOpen] = useState<number | null>(null);
  const table = useRef<HTMLDivElement | null>(null);
  /** The card opened with the keyboard: its window gets the focus and gives it back. */
  const from = useRef<HTMLElement | null>(null);
  const enter = useCallback((el: HTMLElement | null) => { if (from.current) el?.focus({ preventScroll: true }); }, []);
  const { cards, mayPick, pickerPlayer } = picker;
  // Each new pick starts with the cards in view.
  useEffect(() => { if (mayPick) showStrategyCards(); }, [mayPick]);

  const shown = cards.find((c) => c.initiative === open);
  // Checks and Balances (RULES.md 51.6): the card goes to somebody else, so the pick waits for a name.
  const giving = picker.needsRecipient && mayPick;
  const receiver = picker.recipients.find((p) => p.discordId === picker.recipient);
  const hidden = aside || scene || areas;
  const close = () => {
    setOpen(null);
    from.current?.focus({ preventScroll: true });
    from.current = null;
  };
  useEscapeLayer(ESCAPE_PRIORITY.transient, close, !!shown && !hidden);
  // A press beside the cards and the window closes it.
  useEffect(() => {
    if (open === null) return;
    const outside = (e: PointerEvent) => { if (!(e.target instanceof Node && table.current?.contains(e.target))) setOpen(null); };
    document.addEventListener("pointerdown", outside);
    return () => document.removeEventListener("pointerdown", outside);
  }, [open]);
  if (scene) return null;

  const task = mayPick
    ? giving ? "Choose a card to give away" : "Choose your card"
    : pickerPlayer ? `${shortName(pickerPlayer)} is choosing` : "Waiting for the first pick";
  const mine = pickerPlayer?.scs?.length ?? 0;
  const count = (picker.pickCount ?? 1) > 1 ? `Card ${mine + 1} of ${picker.pickCount}` : "Strategy phase";

  const card = (c: StrategyCardState, i: number) => {
    const n = c.initiative;
    const by = picker.players.find((p) => p.discordId === c.picked_by);
    return (
      // The place never moves, so a lifted card does not slip from under the pointer.
      <div role="listitem" className={styles.place} key={n} style={{ "--o": i - (cards.length - 1) / 2 } as CSSProperties}
        data-chosen={open === n || undefined} data-taken={!!by || undefined}>
        <button type="button" className={styles.card} aria-haspopup="dialog" aria-expanded={open === n}
          aria-label={`${n} ${c.name}${by ? `, taken by ${shortName(by)}` : ""}${c.trade_goods && !by ? `, ${c.trade_goods} trade goods on it` : ""}`}
          onClick={(e) => {
            if (open === n) return close();
            // A click without a pointer (`detail` 0) is Enter or Space.
            from.current = e.detail === 0 ? e.currentTarget : null;
            setOpen(n);
          }}>
          <img src={(getStrategyCardById(c.id) ?? getStrategyCardByInitiative(n))?.imageURL} alt="" />
          {by && <span className={styles.taken}><CircularFactionIcon faction={by.faction} size={24} />{shortName(by)}</span>}
          {c.trade_goods > 0 && !by && <span className={styles.bonus}>+{c.trade_goods} <img src="/tg.png" alt="" /></span>}
        </button>
      </div>
    );
  };
  const confirm = shown && mayPick && !shown.picked_by && (
    <div className={styles.foot} data-give={giving || undefined}>
      {giving && (
        <div role="group" aria-label="Give the card to" className={styles.give}>
          {picker.recipients.map((p) => (
            <button key={p.discordId} type="button" aria-pressed={picker.recipient === p.discordId} onClick={() => picker.setRecipient(p.discordId)}>
              <CircularFactionIcon faction={p.faction} size={20} />{shortName(p)}
            </button>
          ))}
        </div>
      )}
      <button type="button" className={styles.confirm} data-sound="none" data-main disabled={picker.busy || (giving && !receiver)}
        onClick={() => { picker.pick(shown.initiative); close(); }}>
        Confirm choice
        {giving && <small>{receiver ? `${shortName(receiver)} gets ${shown.name}` : "First choose who gets it"}</small>}
      </button>
    </div>
  );

  return (
    <section className={styles.pick} aria-label="Strategy phase" data-chrome style={{ "--n": cards.length } as CSSProperties}>
      {!hidden && <div className={styles.dim} data-open={!!shown || undefined} aria-hidden="true" />}
      <header className={styles.head} data-mine={mayPick || undefined} data-aside={hidden || undefined}>
        {hidden ? (
          (!areas || mayPick) && (
            <button type="button" className={styles.ribbon} onClick={() => { showStrategyCards(); if (areas) backToMap(); }}>
              <span><IconHexagons size={26} stroke={1.4} aria-hidden="true" /><b>{mayPick ? "Choose your strategy card" : "Show the strategy cards"}</b></span>
            </button>
          )
        ) : (
          <>
            <div className={styles.ribbon} role="status">
              <span>
                <span className={styles.mark}>
                  {mayPick || !pickerPlayer ? <IconHexagons size={34} stroke={1.4} aria-hidden="true" /> : <CircularFactionIcon faction={pickerPlayer.faction} size={34} />}
                </span>
                <span><small>{count}</small><b>{task}</b></span>
              </span>
            </div>
            <button type="button" className={`${styles.ribbon} ${styles.look}`} onClick={() => { setOpen(null); useAside.setState({ aside: true }); }} title="Put the cards aside to see the map">
              <span><IconMap2 size={22} stroke={1.4} aria-hidden="true" /><b>See the map</b></span>
            </button>
            <HelpPopover help="strategyPick" className={styles.help} />
          </>
        )}
      </header>
      {!hidden && (
        <div ref={table} className={styles.table} data-decision-zone {...tutorialTarget(TUTORIAL_TARGETS.strategyCards)}>
          <div role="list" aria-label="Strategy cards" className={styles.fan}>{cards.map(card)}</div>
          {/* In the layout and not a floating popover: it can cover neither the opened card nor the hand. */}
          <div className={styles.hollow} data-give={giving || undefined}>
            {shown && (
              <div key={shown.initiative} ref={enter} role="dialog" aria-label={shown.name} className={styles.window} tabIndex={-1}>
                <StrategyCardDetailsCard initiative={shown.initiative} fluid footer={confirm} />
              </div>
            )}
          </div>
        </div>
      )}
    </section>
  );
}
