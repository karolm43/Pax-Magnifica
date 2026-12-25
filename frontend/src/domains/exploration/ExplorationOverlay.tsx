import { useEffect, useState, type CSSProperties } from "react";
import { createPortal } from "react-dom";
import { FullscreenWindow, SceneHeading, buttonClass } from "@/ds";
import { tutorialTarget } from "@/domains/tutorial/targets";
import { useParams } from "react-router-dom";
import { useQueryClient } from "@tanstack/react-query";
import { IconCheck, IconCompass, IconMinimize } from "@tabler/icons-react";
import { DEFAULT_GAME_ID } from "@/config";
import { useGameState } from "@/api/useGameState";
import { useAfterDice } from "@/domains/dice/diceGate";
import { useGameData } from "@/state/useGameContext";
import { useCanActAsFaction } from "@/domains/network/useNetworkMe";
import { getTileById } from "@/entities/lookup/systems";
import { getPlanetData } from "@/entities/lookup/planets";
import { CircularFactionIcon } from "@/shared/ui/CircularFactionIcon";
import { usePlayerLook } from "@/domains/invasion/invasionUi";
import {
  useExploration,
  useExplorationActions,
  type ExploreCard,
  type ExploreLogItem,
  type ExploreOption,
  type ExplorationView,
} from "./useExploration";
import styles from "./ExplorationOverlay.module.css";
import { lookupLoreOr } from "@/entities/lore/lookupLore";

const DECK_LABEL: Record<string, string> = {
  frontier: "Frontier",
  cultural: "Cultural",
  hazardous: "Hazardous",
  industrial: "Industrial",
};

const planetName = (id: string) => getPlanetData(id)?.name ?? id;

/** What became of a resolved exploration card, one line (T-0929). */
function fateLine(entry: ExploreLogItem): string {
  switch (entry.fate) {
    case "attached":
      return `Attached to ${planetName(entry.planet)}`;
    case "kept":
      return `Kept: ${entry.card.name}`;
    case "purged":
      return `Purged: ${entry.card.name}`;
    default:
      return entry.summary
        ? `Discarded: ${entry.card.name} - ${entry.summary}`
        : `Discarded: ${entry.card.name}`;
  }
}

/** Karta eksploracji: kolor talii, nazwa, treść i cytat (karta jest jawna dla wszystkich). */
export function CardFace({ card, planet }: { card: ExploreCard; planet?: string }) {
  const flavor = lookupLoreOr("exploration", card.cardId, card.flavorText);
  return (
    <article className={styles.card} data-deck={card.deck.toLowerCase()}>
      <header className={styles.cardHead}>
        <span className={styles.deckTag}>
          {DECK_LABEL[card.deck] ?? card.deck} · {card.resolution}
        </span>
        {planet && <span className={styles.cardPlanet}>{planetName(planet)}</span>}
      </header>
      <h3 className={styles.cardName}>{card.name}</h3>
      <p className={styles.cardText}>{card.text}</p>
      {flavor && <p className={styles.flavor}>{flavor}</p>}
    </article>
  );
}

function ExplorationWindow({ view }: { view: ExplorationView }) {
  const gameData = useGameData();
  const look = usePlayerLook();
  const actions = useExplorationActions();
  const [hidden, setHidden] = useState(false);
  const [busy, setBusy] = useState(false);
  // Opcja czekająca na parametr (np. wybór puli żetonu).
  const [pending, setPending] = useState<ExploreOption | null>(null);

  const player = view.player ? look(view.player) : null;
  const tile = view.position ? gameData?.tiles?.[view.position] : undefined;
  const systemName = tile
    ? (getTileById(tile.systemId)?.name ?? view.position)
    : view.position;

  const run = async (fn: () => Promise<void>) => {
    if (busy) return;
    setBusy(true);
    try {
      await fn();
      setPending(null);
    } catch {
      // Powód (422) pokazuje panel komunikatów (post() → notice).
    } finally {
      setBusy(false);
    }
  };

  // Several frontier tokens wait (Multiverse Shift): the order is a decision picked ON THE MAP
  // (offers dock), so the full-screen window steps aside until the next card is revealed.
  const awaitingMapPick =
    !view.current && view.queue.length === 0 && (view.frontierPending ?? 0) > 0;
  // Unfinished exploration is a blocking scene (T-0490): strategy windows wait for it
  // even while it steps aside for the map pick, and even while the player hid it to
  // the "Exploration - show" button below - the exploration is still unfinished.
  if (awaitingMapPick) return <span hidden data-blocking-scene="" />;

  if (hidden) {
    return createPortal(
      <button
        type="button"
        data-blocking-scene=""
        className={buttonClass("primary", "lg", styles.restore)}
        onClick={() => setHidden(false)}
      >
        <IconCompass size={16} aria-hidden="true" /> Exploration - show
      </button>,
      document.body,
    );
  }

  const current = view.current;
  const nextUp = view.queue.length;
  const choose = (option: ExploreOption) => {
    if (option.params.length > 0) setPending(option);
    else void run(() => actions.resolve(option.id));
  };

  return (
    <FullscreenWindow
      layout="scene"
      sceneZ="var(--z-exploration-overlay)"
      className={styles.overlay}
      // Okno pełnoekranowe: dok ręki zwija się do paska, a okno rezerwuje pod nim miejsce.
      data-fullscreen-overlay=""
      data-blocking-scene=""
      label={`Exploration of ${systemName ?? ""}`}
      style={{ "--att-rgb": player?.rgb ?? "148 163 184" } as CSSProperties}
    >
      <div className={styles.panel}>
        <SceneHeading
          className={styles.head}
          title="Exploration"
          subtitle={systemName}
          who={
            view.player ? (
              <>
                <CircularFactionIcon faction={view.player} size={22} />
                {player?.name}
              </>
            ) : undefined
          }
          whoTitle="Exploring player"
        >
          <button
            type="button"
            className={buttonClass("default", "sm")}
            onClick={() => setHidden(true)}
            title="Hide the exploration and look at the map"
          >
            <IconMinimize size={14} aria-hidden="true" /> Hide
          </button>
        </SceneHeading>

        {nextUp > 0 && (
          <section
            className={styles.queue}
            aria-label="Exploration order"
            {...(current ? {} : tutorialTarget("exploration-draw"))}
          >
            <h4>
              {current
                ? "Next in line"
                : nextUp > 1
                  ? "Choose which planet to explore first"
                  : "Explore this planet"}
            </h4>
            <ol>
              {view.queue.map((q, index) => (
                <li key={q.planet} className={styles.queueItem}>
                  <b className={styles.order}>
                    {current ? index + 2 : index + 1}
                  </b>
                  <span className={styles.queueName}>{planetName(q.planet)}</span>
                  <span className={styles.traits}>
                    {q.traits.map((t) => DECK_LABEL[t] ?? t).join(" / ")}
                  </span>
                  {q.traits.map((trait) => (
                    <span
                      key={trait}
                      role="group"
                      aria-label={`Draw ${DECK_LABEL[trait] ?? trait}`}
                      style={{ display: "inline-flex", gap: 6, flexWrap: "wrap" }}
                    >
                      {(q.extraDraw ? [false, true] : [false]).map((extra) => (
                        <button
                          key={`${trait}-${extra}`}
                          type="button"
                          className={buttonClass("default", "lg")}
                          disabled={busy || current != null}
                          title={
                            extra
                              ? "Distant Suns: draw 1 additional card, then choose 1 to resolve"
                              : current
                                ? "Resolve the revealed card first"
                                : undefined
                          }
                          onClick={() =>
                            void run(() =>
                              actions.draw(
                                q.planet,
                                q.traits.length > 1 ? trait : undefined,
                                extra,
                              ),
                            )
                          }
                        >
                          {extra ? "Draw 2, keep 1" : q.extraDraw ? "Draw 1" : "Draw"}
                          {q.traits.length > 1 ? ` ${DECK_LABEL[trait] ?? trait}` : ""}
                          {extra ? " (Distant Suns)" : ""}
                        </button>
                      ))}
                    </span>
                  ))}
                </li>
              ))}
            </ol>
          </section>
        )}

        {current && (current.candidates?.length ?? 0) > 0 && (
          <section
            className={styles.candidates}
            aria-label="Distant Suns"
            {...tutorialTarget("exploration-choice")}
          >
            <h4>Distant Suns: choose 1 card to resolve, discard the rest</h4>
            {current.candidates?.map((card) => (
              <div key={card.cardId} className={styles.optionRow}>
                <CardFace card={card} planet={current.planet} />
                <button
                  type="button"
                  className={buttonClass("default", "lg")}
                  disabled={busy}
                  onClick={() => void run(() => actions.choose(card.cardId))}
                >
                  Resolve {card.name}
                </button>
              </div>
            ))}
          </section>
        )}

        {current && !(current.candidates?.length ?? 0) && (
          <section className={styles.stage}>
            <CardFace card={current.card} planet={current.planet} />
            <div className={styles.options} {...tutorialTarget("exploration-choice")}>
              <h4>How do you resolve it?</h4>
              {pending ? (
                <>
                  <p className={styles.hint}>{pending.label}</p>
                  <div className={styles.paramRow}>
                    {pending.params.map((p) => (
                      <button
                        key={p.id}
                        type="button"
                        className={buttonClass("default", "lg")}
                        disabled={busy}
                        onClick={() =>
                          void run(() => actions.resolve(pending.id, p.id))
                        }
                      >
                        {p.label}
                      </button>
                    ))}
                    <button
                      type="button"
                      className={buttonClass("default", "lg")}
                      onClick={() => setPending(null)}
                    >
                      Back
                    </button>
                  </div>
                </>
              ) : (
                current.options.map((o) => (
                  <div key={o.id} className={styles.optionRow}>
                    <button
                      type="button"
                      className={buttonClass(o.id === "skip" ? "subtle" : "default", "lg")}
                      disabled={busy || !o.enabled}
                      onClick={() => choose(o)}
                    >
                      {o.label}
                    </button>
                    {!o.enabled && o.reason && (
                      <span className={styles.reason}>{o.reason}</span>
                    )}
                  </div>
                ))
              )}
            </div>
          </section>
        )}

        {view.log.length > 0 && (
          <section className={styles.log} aria-label="Resolved explorations">
            <h4>Resolved</h4>
            <ul>
              {view.log.map((entry, i) => (
                <li key={`${entry.card.cardId}-${i}`} data-deck={entry.deck}>
                  <CardFace card={entry.card} planet={entry.planet} />
                  <p className={styles.outcome}>{fateLine(entry)}</p>
                </li>
              ))}
            </ul>
          </section>
        )}

        {view.done && (
          <footer className={styles.footer}>
            <button
              type="button"
              className={buttonClass("primary", "lg")}
              disabled={busy}
              onClick={() => void run(actions.finish)}
            >
              <IconCheck size={14} aria-hidden="true" /> Done
            </button>
          </footer>
        )}
      </div>
    </FullscreenWindow>
  );
}

/**
 * Okno EKSPLORACJI (RULES.md 46) - pojawia się samo po Establish Control, gdy gracz przejął
 * planetę niczyją (``gameState.activeExploration``). Gracz dobiera kartę przyciskiem Draw
 * (przy kilku cechach wybiera talię), rozstrzyga ją w całości, widzi kartę i jej los, potem
 * następna planeta i jedno Done (T-0929). Boty i przykryte miejsca idą dalej jak dawniej.
 */
export function ExplorationOverlay() {
  const params = useParams<{ mapid: string }>();
  const gameId = params.mapid ?? DEFAULT_GAME_ID;
  const { data: gameState } = useGameState(gameId);
  const queryClient = useQueryClient();
  // Podczas produkcji z karty (Freelancers) okno produkcji ma pierwszeństwo.
  const explorationOpen = gameState?.activeExploration != null;
  const active = explorationOpen && gameState.productionGrant == null;
  const { data: view } = useExploration(gameId, explorationOpen, active);
  // Only the exploring player decides - watchers see the result in the Activity feed.
  const canActAsFaction = useCanActAsFaction();

  // Każda zmiana stanu gry odświeża widok eksploracji.
  useEffect(() => {
    if (active) void queryClient.invalidateQueries({ queryKey: ["exploration"] });
  }, [gameState, active, queryClient]);

  // Waits until a key moment (hero, Fracture...) has played (``diceGate``).
  const ready = useAfterDice(active && view?.active ? `${view.player}@${view.position}` : "");

  if (!active || !view?.active || !canActAsFaction(view.player) || !ready) return null;
  return <ExplorationWindow key={view.position} view={view} />;
}

export default ExplorationOverlay;
