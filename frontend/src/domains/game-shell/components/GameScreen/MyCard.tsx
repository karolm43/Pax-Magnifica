import { useState, type CSSProperties } from "react";
import { StrategyCardDetailsCard } from "@/domains/cards/components/StrategyCardDetailsCard";
import type { TurnActions } from "@/domains/game-shell/components/TurnControls/useTurnActions";
import { TUTORIAL_TARGETS, tutorialTarget } from "@/domains/tutorial/targets";
import { SC_HUES } from "@/entities/data/strategyCardColors";
import type { PlayerData } from "@/entities/data/types";
import { getStrategyCardByInitiative } from "@/entities/lookup/strategyCards";
import { SmoothPopover } from "@/shared/ui/SmoothPopover";
import { useGameData } from "@/state/useGameContext";
import { cardName } from "./names";
import styles from "./MyCard.module.css";

/**
 * The picked strategy card lies on the table as the printed card. It turns over only when it is used
 * and when it is readied, never under the pointer. Pressing it opens its text and, while the wheel
 * would play it too, a Play button on the card.
 */
export function MyCard({ desk, turn }: { desk: PlayerData; turn: TurnActions | null }) {
  const ids = useGameData()?.strategyCardIdMap;
  const [open, setOpen] = useState<number | null>(null);
  if (!desk.scs?.length) return null;
  return (
    <section className={styles.mine} aria-label="Your strategy card" data-cards={Math.min(desk.scs.length, 2)} data-chrome data-hud-side="left" {...tutorialTarget(TUTORIAL_TARGETS.ownStrategyCard)}>
      {desk.scs.map((n) => {
        const used = desk.exhaustedSCs?.includes(n);
        const card = getStrategyCardByInitiative(n, ids);
        const playable = !used && !!turn?.can.strategy && turn.myCards.some((c) => c.initiative === n && !c.exhausted);
        return (
          <figure key={n} data-used={used || undefined}>
            <SmoothPopover opened={open === n} onChange={(on) => setOpen(on ? n : null)} position="top-start" offset={16} armed>
              {/* The target holds both buttons, so pressing Play is not a click outside. */}
              <SmoothPopover.Target>
                <div className={styles.spot}>
                  <button type="button" className={styles.flip} aria-expanded={open === n} onClick={() => setOpen(open === n ? null : n)}
                    aria-label={`${n} ${cardName(n)}${used ? ", used" : ""}: open its text`}>
                    <span><img src={card?.imageURL} alt="" /><CardBack n={n} /></span>
                  </button>
                  {open === n && playable && (
                    <button type="button" className={styles.play} data-sound="confirm" onClick={() => { setOpen(null); turn.playStrategyCard(n); }}
                      aria-label={`Play ${cardName(n)}`} title="Play it: your action for this turn"><span>Play</span></button>
                  )}
                </div>
              </SmoothPopover.Target>
              <SmoothPopover.Dropdown p={0}><StrategyCardDetailsCard initiative={n} /></SmoothPopover.Dropdown>
            </SmoothPopover>
          </figure>
        );
      })}
    </section>
  );
}

const EDGE = "M47 0H379L400 25V499H166L0 58Z";

/** Redrawn from assets/emojis/cards/SC<n>Back.png: that file is 128 px and turns soft at this size. */
function CardBack({ n }: { n: number }) {
  const id = `sc-back-${n}`;
  return (
    <svg className={styles.back} viewBox="0 0 400 499" aria-hidden="true" style={{ "--sc": SC_HUES[n] } as CSSProperties}>
      <defs>
        <clipPath id={id}><path d={EDGE} /></clipPath>
        <radialGradient id={`${id}-g`} cx="0.6" cy="0.44" r="0.62"><stop className={styles.glow} /><stop offset="1" className={styles.dark} /></radialGradient>
      </defs>
      <g clipPath={`url(#${id})`}>
        <path d={EDGE} fill={`url(#${id}-g)`} />
        <g className={styles.lines}>
          <circle cx="242" cy="222" r="90" /><circle cx="242" cy="222" r="126" strokeWidth="4" />
          <circle cx="242" cy="222" r="168" strokeDasharray="106 26" /><circle cx="242" cy="222" r="204" strokeDasharray="70 90" />
          <path d="M0 222H152M332 222H400M400 222 330 150M400 222 330 294M224 348V499M262 348V499M224 96V0M262 96V0M262 0 400 250M400 210 214 499M20 60 130 130M20 390 142 312M354 340 400 372M354 104 400 72" />
          <path d="M160 499Q300 430 400 440" />
        </g>
        <path d={EDGE} className={styles.rim} />
      </g>
      <text x="242" y="222">{n}</text>
    </svg>
  );
}
