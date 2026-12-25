import { useEffect, useRef, type KeyboardEvent } from "react";
import { ESCAPE_PRIORITY, useEscapeLayer } from "@/ds/escapeLayer";
import { jumpToArea } from "@/domains/navigation/tableNav";
import type { PlayerData } from "@/entities/data/types";
import { useAppStore } from "@/state/appStore";
import { shortName } from "./names";
import styles from "./PlayerMenu.module.css";

const TOPICS = [["Message", "message"], ["Trade", "trade"], ["Promise", "promise"], ["Ask for a boost", "boost"]] as const;

/** Everything two players can settle, from a click on the other one's portrait (T-0889). */
export function PlayerMenu({ player, onClose, onEscape }: {
  player: PlayerData;
  onClose: () => void;
  /** Closed by the key: the focus goes back to the portrait. */
  onEscape: () => void;
}) {
  // A bot reads no messages and never closes a promise (docs/plans/promises-and-deals.md, 5).
  const topics = player.controlType === "BOT" ? TOPICS.filter(([, topic]) => topic === "trade" || topic === "boost") : TOPICS;
  const talkTo = useAppStore((s) => s.talkTo);
  const menu = useRef<HTMLDivElement>(null);
  const items = () => [...(menu.current?.querySelectorAll<HTMLButtonElement>("[role=menuitem]") ?? [])];
  useEffect(() => menu.current?.querySelector<HTMLButtonElement>("[role=menuitem]")?.focus(), []);
  // On the shared stack: a pending decision must not take this Escape as its Skip.
  useEscapeLayer(ESCAPE_PRIORITY.transient, onEscape);

  const onKeyDown = (event: KeyboardEvent) => {
    const all = items();
    const at = all.indexOf(document.activeElement as HTMLButtonElement);
    const next = { ArrowDown: at + 1, ArrowUp: at - 1, Home: 0, End: all.length - 1 }[event.key];
    if (next === undefined) return;
    event.preventDefault();
    all[(next + all.length) % all.length].focus();
  };
  const choose = (action: () => void) => () => {
    onClose();
    action();
  };

  return (
    <div ref={menu} className={styles.menu} role="menu" aria-label={shortName(player)} onKeyDown={onKeyDown}>
      {topics.map(([label, topic]) => (
        <button key={topic} type="button" role="menuitem" onClick={choose(() => talkTo(player.discordId, topic))}>{label}</button>
      ))}
      <button type="button" role="menuitem" data-apart onClick={choose(() => jumpToArea(player.faction))}>Show their area</button>
    </div>
  );
}
