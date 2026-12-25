import type { CSSProperties } from "react";
import { Named } from "@/domains/game-shell/components/ActivityPanel/Named";
import { resolveCardName } from "@/domains/game-shell/components/GameEventPanel/eventFormatting";
import { Breakthrough } from "@/domains/player/components/Breakthrough/Breakthrough";
import { PromissoryNote } from "@/domains/player/components/PromissoryNote";
import { Nombox } from "@/domains/player/components/composition/Nombox";
import { OmenDice } from "@/domains/player/components/OmenDice";
import { PlayerCardPlanetsArea } from "@/domains/player/components/PlayerCardPlanetsArea";
import { ObjectivesRack } from "@/domains/player/components/PlayerCardShared/ObjectivesRack";
import { PaxHoldings } from "@/domains/player/components/PlayerCardShared/PaxHoldings";
import { getPlayerCardLayoutFields } from "@/domains/player/components/PlayerCardShared/getPlayerCardLayoutFields";
import { usePlayerCardComputedData } from "@/domains/player/components/PlayerCardShared/usePlayerCardComputedData";
import { PlotCardsList } from "@/domains/player/components/PlotCardsList";
import { StrategyCard } from "@/domains/player/components/StrategyCard";
import { Tech } from "@/domains/player/components/Tech";
import { getBreakthroughSynergy } from "@/domains/player/components/Tech/TechGridShared";
import { getTechData, getTechTier, TECH_TYPE_COLOR } from "@/entities/lookup/tech";
import { TechSkipIcon, type TechType } from "@/shared/ui/TechSkipIcon";
import type { PlayerData } from "@/entities/data/types";
import { useSettingsStore } from "@/state/appStore";
import { useGameData } from "@/state/useGameContext";
import type { EmpireStats } from "./empireStats";
import { HandPanel } from "./HandPanel";
import { Piece } from "./Piece";
import { TUTORIAL_TARGETS, tutorialTarget } from "@/domains/tutorial/targets";
import styles from "./TablePanels.module.css";

/*
 * The front half of the playmat: what lies on the table in front of the faction sheet -
 * technology cards by colour, strategy card(s), planet cards, cards in play (scored secrets,
 * relics, laws, promissory notes, plots, captured units) and the hand. Always open, no tabs;
 * every piece is the shared component, so a click opens the same full card as everywhere else.
 */

const TECH_COLUMNS: { type: string; label: string; skip?: TechType }[] = [
  { type: "BIOTIC", label: "Biotic", skip: "biotic" },
  { type: "PROPULSION", label: "Propulsion", skip: "propulsion" },
  { type: "CYBERNETIC", label: "Cybernetic", skip: "cybernetic" },
  { type: "WARFARE", label: "Warfare", skip: "warfare" },
  { type: "UNITUPGRADE", label: "Unit upgrades" },
];

/** Rows of card places the mat always shows; deeper once a column holds more cards. */
const MIN_TECH_ROWS = 3;

/** Researched technologies of one kind, cheapest prerequisites first. */
function techsOfType(techIds: string[], type: string): string[] {
  const tier = (id: string) => getTechTier(getTechData(id)?.requirements);
  return techIds
    .filter((id) => getTechData(id)?.types[0] === type)
    .sort((a, b) => tier(a) - tier(b));
}

/** The breakthrough with its state in words, and the action cards lying on it (Data Skimmer, RULES.md 62.29). */
function BreakthroughPiece({ player }: { player: PlayerData }) {
  const card = player.breakthrough;
  if (!card?.breakthroughId) return null;
  const skimmed = player.skimmedActionCards ?? [];
  const state = [
    !card.unlocked && "Locked",
    card.exhausted && "Exhausted",
    card.flipped && "On the unit card",
  ].filter(Boolean);
  return (
    <span className={styles.breakthrough}>
      <Breakthrough
        breakthroughId={card.breakthroughId}
        exhausted={card.exhausted}
        tradeGoodsStored={card.tradeGoodsStored}
        unlocked={card.unlocked ?? false}
        flipped={card.flipped ?? false}
      />
      {state.length > 0 && <small>{state.join(", ")}</small>}
      {skimmed.length > 0 && (
        <span className={styles.skimmed} role="group" aria-label="Action cards on Data Skimmer">
          <small>On it:</small>
          {skimmed.map((id, i) => (
            <Named key={`${id}-${i}`} kind="actionCard" id={id} name={resolveCardName("CARD_PLAY_ACTION_CARD", id)} />
          ))}
        </span>
      )}
    </span>
  );
}

function TechnologiesPanel({ player, empire }: { player: PlayerData; empire?: EmpireStats }) {
  const showFaction = useSettingsStore((s) => s.settings.showPlayerAreaFactionAbilities);
  const { filteredTechs, allNotResearchedFactionTechs } = usePlayerCardComputedData(player);
  const { synergy, breakthroughUnlocked } = getBreakthroughSynergy(player.breakthrough);
  const exhausted = player.exhaustedTechs ?? [];
  const columns = TECH_COLUMNS.map((column) => ({
    ...column,
    techs: techsOfType(filteredTechs, column.type),
  }));
  const depth = Math.max(MIN_TECH_ROWS, ...columns.map((c) => c.techs.length));
  const factionTechs = showFaction ? allNotResearchedFactionTechs : [];
  const notes = showFaction ? (player.customPromissoryNotes ?? []) : [];

  return (
    <Piece label="Technologies" count={player.techs?.length ?? 0} area="tech">
      <div className={styles.techs}>
        {columns.map(({ type, label, skip, techs }) => (
          <div key={type} className={styles.techColumn} role="group" aria-label={label}>
            <h4
              className={styles.techHead}
              style={{ "--k": `var(--gd-${TECH_TYPE_COLOR[type] ?? "gray"})` } as CSSProperties}
            >
              {skip && <TechSkipIcon techType={skip} size={15} />}
              {label}
              {skip && empire && empire.skips[skip] > 0 && (
                <small title={`${empire.skips[skip]} ready planets with a ${skip} specialty`}>
                  +{empire.skips[skip]} from planets
                </small>
              )}
            </h4>
            {techs.map((id) => (
              <Tech
                key={id}
                card
                techId={id}
                isExhausted={exhausted.includes(id)}
                synergy={synergy}
                breakthroughUnlocked={breakthroughUnlocked}
                playerId={player.discordId}
              />
            ))}
            {Array.from({ length: depth - techs.length }, (_, i) => (
              <span key={i} className={styles.recess} aria-hidden="true" />
            ))}
          </div>
        ))}
      </div>
      {(factionTechs.length + notes.length > 0 || player.breakthrough?.breakthroughId) && (
        <div className={styles.loadout} role="group" aria-label="Faction cards">
          <span className={styles.label}>Faction</span>
          <BreakthroughPiece player={player} />
          {factionTechs.map((id) => (
            <Tech
              key={id}
              techId={id}
              synergy={synergy}
              breakthroughUnlocked={breakthroughUnlocked}
              unresearched={(player.notResearchedFactionTechs ?? []).includes(id)}
            />
          ))}
          {notes.map((id) => (
            <PromissoryNote key={id} promissoryNoteId={id} />
          ))}
        </div>
      )}
    </Piece>
  );
}

function StrategyPanel({ player }: { player: PlayerData }) {
  const zeroHolder = useGameData()?.initiativeZero === player.faction;
  const scs = [...(player.scs ?? [])].sort((a, b) => a - b);
  return (
    <Piece
      label="Strategy cards"
      title={scs.length > 1 ? "Strategy cards" : "Strategy card"}
      area="strategy"
    >
      {scs.length === 0 ? (
        <p className={styles.hint}>Picked in the strategy phase.</p>
      ) : (
        <div className={styles.strategy}>
          {scs.map((sc, i) => (
            <StrategyCard
              key={sc}
              art
              initiative={sc}
              isExhausted={(player.exhaustedSCs ?? []).includes(sc)}
              zeroToken={zeroHolder && i === 0}
            />
          ))}
        </div>
      )}
    </Piece>
  );
}

function PlanetsPanel({ player, empire }: { player: PlayerData; empire?: EmpireStats }) {
  const planets = player.planets ?? [];
  const pseudoPlanets = player.pseudoPlanets ?? [];
  return (
    <Piece
      label="Planets"
      count={planets.length}
      area="planets"
      aside={
        empire && (
          <span className={styles.note}>
            {empire.planets.ready} ready · {empire.planets.total - empire.planets.ready} exhausted
          </span>
        )
      }
    >
      {planets.length === 0 && pseudoPlanets.length === 0 ? (
        <p className={styles.hint}>No planets controlled.</p>
      ) : (
        <div className={styles.flow}>
          <PlayerCardPlanetsArea
            planets={planets}
            pseudoPlanets={pseudoPlanets}
            exhaustedPlanets={player.exhaustedPlanets}
            playerId={player.discordId}
          />
        </div>
      )}
    </Piece>
  );
}

function CardsInPlayPanel({
  player,
  players,
  own,
}: {
  player: PlayerData;
  players: PlayerData[];
  own: boolean;
}) {
  const fields = getPlayerCardLayoutFields(player);
  const { promissoryNotes } = usePlayerCardComputedData(player);
  // Notes with tokens sit in PaxHoldings with their token counts; the rack keeps the rest.
  const tokenNoteIds = new Set(
    Object.entries(fields.promissoryTokens ?? {})
      .filter(([, holders]) => holders.length > 0)
      .map(([noteId]) => noteId),
  );
  const rackNotes = promissoryNotes.filter((noteId) => !tokenNoteIds.has(noteId));
  const captured = Boolean(fields.nombox && Object.keys(fields.nombox).length > 0);
  const plots = Array.isArray(fields.plotCards) ? fields.plotCards : [];
  // Unscored secrets lie in the hand piece; here only those everybody (or this viewer) has seen.
  const seenSecrets = own ? {} : (fields.knownUnscoredSecrets ?? {});
  const hasRack =
    (fields.lawsOwned?.length ?? 0) > 0 ||
    Object.keys(fields.secretsScored ?? {}).length > 0 ||
    Object.keys(seenSecrets).length > 0 ||
    (fields.relics?.length ?? 0) > 0 ||
    (fields.placedRelics?.length ?? 0) > 0 ||
    promissoryNotes.length > 0;
  const omen = (player.omenDice?.length ?? 0) > 0;
  return (
    <Piece label="Cards in play" area="play">
      {!hasRack && plots.length === 0 && !captured && !omen && (
        <p className={styles.hint}>No secrets, relics, laws or promissory notes in play.</p>
      )}
      {hasRack && (
        <ObjectivesRack
          flow
          secretsScored={fields.secretsScored ?? {}}
          knownUnscoredSecrets={seenSecrets}
          promissoryNotes={rackNotes}
          relics={fields.relics ?? []}
          relicCopies={fields.relicCopies}
          laws={fields.lawsOwned}
          exhaustedRelics={fields.exhaustedRelics}
        />
      )}
      <PaxHoldings player={player} players={players} />
      {plots.length > 0 && (
        <div role="group" aria-label="Plots">
          <span className={styles.label}>Plots</span>
          <PlotCardsList plotCards={plots} faction={player.faction} keyPrefix="tab-plot" />
        </div>
      )}
      {captured && (
        <div role="group" aria-label="Captured units">
          <span className={styles.label}>Captured units</span>
          <Nombox capturedUnits={fields.nombox} ownerFaction={player.faction} />
        </div>
      )}
      <OmenDice dice={player.omenDice} />
    </Piece>
  );
}

/** Everything in front of the faction sheet, on the same mat. */
export function TablePieces({
  gameId,
  player,
  players,
  own,
  empire,
}: {
  gameId: string;
  player: PlayerData;
  /** Every seated player, so token holders can be named. */
  players: PlayerData[];
  /** The shown player is the desk player (their hand is visible). */
  own: boolean;
  empire?: EmpireStats;
}) {
  return (
    <div
      className={styles.table}
      role="group"
      aria-label="On the table"
      {...tutorialTarget(TUTORIAL_TARGETS.playmatCards)}
    >
      <div className={styles.techRow}>
        <TechnologiesPanel player={player} empire={empire} />
        <StrategyPanel player={player} />
      </div>
      <div className={styles.cardRow}>
        <PlanetsPanel player={player} empire={empire} />
        <CardsInPlayPanel player={player} players={players} own={own} />
        <HandPanel gameId={gameId} player={player} own={own} />
      </div>
    </div>
  );
}
