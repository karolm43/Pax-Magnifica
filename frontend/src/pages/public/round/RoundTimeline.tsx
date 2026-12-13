/**
 * Illustrated round timeline (T-0482): the four phases of a game round as
 * stations on a track — Strategy → Action → Status → Agenda — built on the
 * DS `Tabs` primitive (`@/ds/forms.tsx`, Base UI underneath), which owns the
 * tablist semantics, roving tabindex, arrow/Home/End handling and the
 * tab↔panel wiring. Panels stay mounted (hidden), so every tab's
 * `aria-controls` always resolves to a real panel.
 *
 * Orientation follows the layout: horizontal on wide screens, vertical under
 * 720 px (the same breakpoint as the CSS track), so ArrowUp/ArrowDown move
 * between stations there. A `matchMedia` listener flips the DS `orientation`
 * prop with the viewport instead of leaving the wrong arrow keys in charge.
 *
 * The panel is deliberately only the station's title + intro line (verbatim
 * from `CHAPTERS` in `tutorialContent.ts`), the art, the rules links and a
 * "Read the full chapter" anchor to the chapter's h2 below (RoundPage) —
 * the full chapters stay below unchanged.
 *
 * Art is the game's own, reused as-is:
 * - Strategy: the strategy-card images (`getStrategyCardByInitiative`), the
 *   same lookup + text-plate fallback as `StrategyCardPicker`.
 * - Action: a command token (`CommandTokenCard`'s asset) and `Unit` sprites
 *   sized through `--unit-fit` on their container.
 * - Status: `ObjectiveDetailsCard` for the `corner` public objective.
 * - Agenda: `AgendaCard` fed from `getAgenda("revolution")`.
 *
 * Rules deep links use `topicHref` (return context preserved); every slug
 * below is a topic in `docs/rules_tirules/` (INDEX.md): R_strategy_phase,
 * R_strategy_card, R_action_phase, R_tactical_action, R_strategic_action,
 * R_status_phase, R_objective_cards, R_agenda_phase, R_agenda_card.
 */
import { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { Tabs } from "@/ds";
import { chapterById, type ChapterId } from "@/domains/tutorial/tutorialContent";
import { topicHref } from "@/domains/rules/topicHref";
import { getStrategyCardByInitiative } from "@/entities/lookup/strategyCards";
import { getAgenda } from "@/entities/lookup/agendas";
import { getColorAlias } from "@/entities/lookup/colors";
import { assetUrl } from "@/shared/assets/resolveAsset";
import { Unit } from "@/shared/ui/Unit";
import { ObjectiveDetailsCard } from "@/domains/cards/components/ObjectiveDetailsCard/ObjectiveDetailsCard";
import { AgendaCard } from "@/domains/agenda/AgendaCard";
import "@/domains/chronicle/chronicleTokens.css";
import "@/shared/ui/Unit/unitSprites.css";
import styles from "./RoundTimeline.module.css";

type RuleLink = { slug: string; label: string };

type Station = {
  id: "strategy" | "action" | "status" | "agenda";
  chapterId: ChapterId;
  ruleLinks: RuleLink[];
};

/** Station order = round order (docs/rules_tirules/R_game_round.md). */
const STATIONS: Station[] = [
  {
    id: "strategy",
    chapterId: "strategy",
    ruleLinks: [
      { slug: "R_strategy_phase", label: "Strategy phase rules" },
      { slug: "R_strategy_card", label: "Strategy Card rules" },
    ],
  },
  {
    id: "action",
    chapterId: "action",
    ruleLinks: [
      { slug: "R_action_phase", label: "Action phase rules" },
      { slug: "R_tactical_action", label: "Tactical action rules" },
      { slug: "R_strategic_action", label: "Strategic action rules" },
    ],
  },
  {
    id: "status",
    chapterId: "status",
    ruleLinks: [
      { slug: "R_status_phase", label: "Status phase rules" },
      { slug: "R_objective_cards", label: "Objective cards rules" },
    ],
  },
  {
    id: "agenda",
    chapterId: "agenda",
    ruleLinks: [
      { slug: "R_agenda_phase", label: "Agenda phase rules" },
      { slug: "R_agenda_card", label: "Agenda Card rules" },
    ],
  },
];

/**
 * Four card faces are enough to read as "the strategy cards" in a fan without
 * crowding the art slot; 1/4/6/8 spreads across low, mid and high initiative
 * (Leadership, Construction, Warfare, Imperial) instead of showing one card.
 */
const FAN_INITIATIVES = [1, 4, 6, 8];

/** Viewport narrower than this: the CSS track stacks vertical, so the tabs do too. */
const NARROW_QUERY = "(max-width: 720px)";

function useNarrowLayout() {
  const [narrow, setNarrow] = useState(
    () => typeof window !== "undefined" && window.matchMedia?.(NARROW_QUERY).matches === true,
  );
  useEffect(() => {
    // jsdom has no matchMedia: stay at the wide default there.
    if (typeof window.matchMedia !== "function") return;
    const query = window.matchMedia(NARROW_QUERY);
    const update = () => setNarrow(query.matches);
    update();
    query.addEventListener?.("change", update);
    return () => query.removeEventListener?.("change", update);
  }, []);
  return narrow;
}

/** One real strategy card face (image, or the initiative plate when art is missing). */
function StrategyCardArt({ initiative }: { initiative: number }) {
  const [failed, setFailed] = useState(false);
  const def = getStrategyCardByInitiative(initiative);
  const name = def?.name ?? `Initiative ${initiative}`;
  return (
    <span className={styles.strategyCard}>
      {def?.imageURL && !failed ? (
        <img
          className={styles.strategyCardImage}
          src={def.imageURL}
          alt={`${initiative} ${name} strategy card`}
          loading="lazy"
          onError={() => setFailed(true)}
        />
      ) : (
        <span
          className={styles.strategyCardPlate}
          role="img"
          aria-label={`${initiative} ${name} strategy card`}
        >
          <span aria-hidden="true">{initiative}</span>
          <span aria-hidden="true">{name}</span>
        </span>
      )}
    </span>
  );
}

function StationArt({ station }: { station: Station }) {
  switch (station.id) {
    case "strategy":
      return (
        <div className={styles.strategyFan}>
          {FAN_INITIATIVES.map((initiative) => (
            <StrategyCardArt key={initiative} initiative={initiative} />
          ))}
        </div>
      );
    case "action":
      return (
        <div className={styles.actionScene}>
          <img
            className={styles.commandToken}
            src={assetUrl("/command_token/command_blu.png")}
            alt="Blue command token"
            loading="lazy"
          />
          <span className={styles.unitRow}>
            <Unit unitType="dn" colorAlias={getColorAlias("blue")} faction="sol" alt="Blue dreadnought" scaleSprite />
            <Unit unitType="cv" colorAlias={getColorAlias("blue")} faction="sol" alt="Blue carrier" scaleSprite />
            <Unit unitType="ff" colorAlias={getColorAlias("red")} faction="l1z1x" alt="Red fighter" scaleSprite />
            <Unit unitType="gf" colorAlias={getColorAlias("red")} faction="l1z1x" alt="Red infantry" scaleSprite />
          </span>
        </div>
      );
    case "status":
      return (
        <div className={styles.objectiveArt}>
          <ObjectiveDetailsCard
            objectiveKey="corner"
            playerData={[]}
            color="orange"
            showFactionProgress={false}
          />
        </div>
      );
    case "agenda": {
      const data = getAgenda("revolution");
      if (!data) return null;
      return (
        <div className={styles.objectiveArt}>
          <AgendaCard
            card={{
              id: data.alias,
              name: data.name,
              type: data.type,
              target: data.target,
              text1: data.text1 || null,
              text2: data.text2 || null,
            }}
          />
        </div>
      );
    }
  }
}

export function RoundTimeline() {
  const [selected, setSelected] = useState<string>("strategy");
  const narrow = useNarrowLayout();
  const [searchParams] = useSearchParams();

  return (
    <section aria-label="The phases of a round">
      <Tabs
        className={styles.root}
        value={selected}
        onChange={(value) => {
          if (value) setSelected(value);
        }}
        orientation={narrow ? "vertical" : "horizontal"}
      >
        <Tabs.List className={styles.tablist} grow aria-label="Round phases">
          {STATIONS.map((entry, index) => (
            <Tabs.Tab
              key={entry.id}
              value={entry.id}
              className={styles.tab}
              // Automatic activation: Base UI arrows move focus but select manual
              // by default (activateOnFocus=false), and the DS Tabs.List wrapper
              // does not forward that prop. Selecting on focus gives the ticket's
              // "arrows move between phases" behaviour on the DS primitive.
              onFocus={() => setSelected(entry.id)}
              leftSection={
                <span className={styles.stationDisc} aria-hidden="true">
                  {index + 1}
                </span>
              }
            >
              {chapterById(entry.chapterId).title}
            </Tabs.Tab>
          ))}
        </Tabs.List>

        {STATIONS.map((station) => {
          const chapter = chapterById(station.chapterId);
          return (
            <Tabs.Panel key={station.id} value={station.id} className={styles.panel}>
              <div className={styles.panelInner}>
                <div className={styles.artSlot}>
                  <StationArt station={station} />
                </div>
                <div className={styles.panelText}>
                  {/* Not a heading: the page's h2 chapter headings come below. */}
                  <p className={styles.panelTitle}>{chapter.title}</p>
                  <p className={styles.panelIntro}>{chapter.intro}</p>
                  <p className={styles.readFull}>
                    <a href={`#round-chapter-${chapter.id}`}>Read the full chapter</a>
                  </p>
                  <nav className={styles.ruleLinks} aria-label={`Rules for the ${chapter.title}`}>
                    {station.ruleLinks.map((link) => (
                      <Link
                        key={link.slug}
                        to={topicHref(link.slug, searchParams)}
                        className={styles.ruleLink}
                      >
                        {link.label}
                      </Link>
                    ))}
                  </nav>
                </div>
              </div>
            </Tabs.Panel>
          );
        })}
      </Tabs>
    </section>
  );
}
