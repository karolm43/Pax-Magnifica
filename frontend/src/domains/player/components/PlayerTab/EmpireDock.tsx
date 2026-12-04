import { useState } from "react";
import { IconAlertTriangle, IconBolt, IconBulb, IconStar } from "@tabler/icons-react";
import { ComponentCard } from "@/domains/cards/components/ComponentInfo";
import { Named } from "@/domains/game-shell/components/ActivityPanel/Named";
import { ArmyStats } from "@/domains/player/components/ArmyStats";
import { usePlayerCardComputedData } from "@/domains/player/components/PlayerCardShared/usePlayerCardComputedData";
import { SmoothPopover } from "@/shared/ui/SmoothPopover";
import type { PlayerData } from "@/entities/data/types";
import { useGameData } from "@/state/useGameContext";
import { useSettingsStore } from "@/state/appStore";
import type { Tip, TipRef, TipTone } from "./commanderTips";
import type { CompareRow } from "./empireCompare";
import type { EmpireStats } from "./empireStats";
import { ShipyardPanel, VersusPanel } from "./EmpirePanel";
import { TUTORIAL_TARGETS, tutorialTarget } from "@/domains/tutorial/targets";
import styles from "./PlayerTab.module.css";

/*
 * The advisor, after the pieces and visibly not one of them: what the printed table cannot say.
 * The briefing first (what to do now / opponent intel), then the player against the table beside
 * the shipyard calculator and the army strength. No tabs - all of it is always open.
 */

const TONE_ICON: Record<TipTone, typeof IconBolt> = {
  action: IconBolt,
  good: IconStar,
  warn: IconAlertTriangle,
  info: IconBulb,
};

const TONE_LABEL: Record<TipTone, string> = {
  action: "Now",
  good: "Opportunity",
  warn: "Warning",
  info: "Tip",
};

/** Most urgent first: what to do now, then warnings, opportunities and general tips. */
const TONE_ORDER: TipTone[] = ["action", "warn", "good", "info"];

/** A tip reference: name with hover hint; click opens the full card (same as the player panel chips). */
function TipRefLink({ tipRef, idMap }: { tipRef: TipRef; idMap?: Record<number, string> }) {
  const [opened, setOpened] = useState(false);
  const named = <Named kind={tipRef.kind} id={tipRef.id} name={tipRef.name} idMap={idMap} />;
  if (tipRef.kind === "system") return named;
  return (
    <SmoothPopover opened={opened} onChange={setOpened} position="bottom">
      <SmoothPopover.Target>
        <button
          type="button"
          className={styles.refLink}
          aria-expanded={opened}
          title="Click for the full card"
          onClick={() => setOpened((o) => !o)}
        >
          {named}
        </button>
      </SmoothPopover.Target>
      <SmoothPopover.Dropdown p={0}>
        <ComponentCard componentRef={{ kind: tipRef.kind, id: tipRef.id }} />
      </SmoothPopover.Dropdown>
    </SmoothPopover>
  );
}

function TipRow({ tip, idMap }: { tip: Tip; idMap?: Record<number, string> }) {
  const Icon = TONE_ICON[tip.tone];
  return (
    <li className={styles.tip} data-tone={tip.tone}>
      <Icon size={15} aria-label={TONE_LABEL[tip.tone]} className={styles.tipIcon} />
      <span>
        {tip.text}
        {tip.refs?.map((ref, i) => (
          <span key={`${ref.kind}-${ref.id}`} className={styles.ref}>
            {i === 0 ? " " : ", "}
            <TipRefLink tipRef={ref} idMap={idMap} />
          </span>
        ))}
      </span>
    </li>
  );
}

export function Advisor({
  player,
  scouting,
  tips,
  empire,
  compare,
}: {
  player: PlayerData;
  /** Viewing another player than my own seat. */
  scouting: boolean;
  tips: Tip[];
  empire?: EmpireStats;
  /** The shown player against everyone seated. */
  compare?: CompareRow[];
}) {
  const gameData = useGameData();
  const showArmy = useSettingsStore((s) => s.settings.showPlayerAreaArmyStrength);
  const { armyStats } = usePlayerCardComputedData(player);
  const sorted = [...tips].sort((a, b) => TONE_ORDER.indexOf(a.tone) - TONE_ORDER.indexOf(b.tone));

  return (
    <section className={styles.advisor} aria-label="Advisor" {...tutorialTarget(TUTORIAL_TARGETS.advisor)}>
      <header className={styles.advisorHead}>
        <h2>Advisor</h2>
        <small>Calculated from the board</small>
      </header>
      <section className={styles.panel} aria-label={scouting ? "Opponent intel" : "Briefing"}>
        <h3 className={styles.panelTitle}>{scouting ? "Opponent intel" : "Briefing"}</h3>
        {sorted.length > 0 ? (
          <ul className={styles.tips}>
            {sorted.map((tip) => (
              <TipRow key={tip.id} tip={tip} idMap={gameData?.strategyCardIdMap} />
            ))}
          </ul>
        ) : (
          <p className={styles.hint}>All clear.</p>
        )}
      </section>
      <div className={styles.advisorGrid}>
        {compare && compare.length > 0 && <VersusPanel rows={compare} shown={player} />}
        <div className={styles.column}>
          {empire && <ShipyardPanel player={player} stats={empire} />}
          {showArmy && (
            <section className={styles.panel} aria-label="Army strength">
              <h3 className={styles.panelTitle}>Army strength</h3>
              <div className={styles.army}>
                <ArmyStats stats={armyStats} rank={gameData?.armyRankings?.[player.faction]} />
              </div>
            </section>
          )}
        </div>
      </div>
    </section>
  );
}
