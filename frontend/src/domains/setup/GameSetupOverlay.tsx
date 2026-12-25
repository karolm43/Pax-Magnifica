// Game setup window (RULES.md 45, §45.4; user decision 2026-12-14): one screen until setup ends.
//
//  1. HOME + SECRETS together — left: starting technologies (when the faction chooses) and
//     the home planets as planet cards with infantry / mech / PDS / space dock steppers;
//     right: the player's two secret objective candidates (keep one). The player clicks
//     Ready, which sends `/setup/home` then `/setup/secret`. In a single-screen game the
//     screen is passed from player to player behind a gate, also for a network host without
//     a seat; one person against bots in local mode gets no gate. In a network game everyone
//     sees only their own block and the owner's Ready is simultaneous.
//  2. Waiting — after Ready the window shows the player chips of everyone not yet ready.
//  3. Reveal — when the last player is ready the engine has already placed the Custodians
//     token on Mecatol Rex and revealed two Stage I objectives in the same commit; the
//     window shows that reveal (`setup` turns null after this client saw it non-null) with
//     a Begin button that closes it. No speaker clicks for Custodians or the reveal.
//
// The window cannot be dismissed: setup must finish before the strategy phase starts.
// "Skip setup (random)" is a host shortcut only with the "Skip buttons" testing setting.

import { useEffect, useId, useMemo, useRef, useState, type CSSProperties } from "react";
import { createPortal } from "react-dom";
import { useFaction } from "@/api/useNewGame";
import { FullscreenWindow, buttonClass } from "@/ds";
import { useLocation, useParams } from "react-router-dom";
import { DEFAULT_GAME_ID } from "@/config";
import { useGameState } from "@/api/useGameState";
import { useBoardEditor } from "@/api/useBoardEditor";
import { useGameData } from "@/state/useGameContext";
import { assetUrl } from "@/shared/assets/resolveAsset";
import { getSecretObjectiveData } from "@/entities/lookup/secretObjectives";
import { SecretObjectiveCard } from "@/domains/cards/components/SecretObjectiveCard";
import { ObjectiveReveal } from "@/domains/cards/components/ObjectiveDetailsCard/ObjectiveDetailsCard";
import { CircularFactionIcon } from "@/shared/ui/CircularFactionIcon";
import type { GameSetup, GameSetupHome, GameSetupPlayer } from "@/entities/data/types";
import { getTableName } from "@/entities/game/playerUtils";
import { useNetworkMe } from "@/domains/network/useNetworkMe";
import { useSettingsStore } from "@/state/appStore";
import { usePortrait } from "./FactionBackdrop";
import { HomeSetupPanel, homeDraftFrom, validateHomeDraft, type HomeDraft } from "./HomeSetupPanel";
import { fleetCountsByType } from "./fleetUnits";
import styles from "./GameSetupOverlay.module.css";

/** How many Stage I objectives the engine reveals at the end of setup (`REVEALED_AT_SETUP`). */
const REVEAL_COUNT = 2;
const STAGE_SLOTS = 5;

const COLOR_SWATCH: Record<string, string> = {
  red: "#d94a4a",
  green: "#49a14a",
  white: "#e8e8e8",
  blue: "#4a7fd9",
  purple: "#9a4ad9",
  yellow: "#e0c23a",
};

type SetupPlayerView = GameSetupPlayer;

function playerSwatch(player?: GameSetupPlayer): CSSProperties {
  const color = player?.color ? COLOR_SWATCH[player.color] : undefined;
  return color ? ({ "--player": color } as CSSProperties) : {};
}

/**
 * Home setup column: the faction's starting fleet (`/factions/{id}`) gives the ships
 * in space their counts and variant names. Mounted only while a HOME setup is shown,
 * so a closed overlay or a legacy stage never creates or fetches the faction query.
 */
function HomeSetupColumn({
  home,
  draft,
  onChange,
  faction,
  color,
  disabled,
}: {
  home: GameSetupHome;
  draft: HomeDraft;
  onChange: (next: HomeDraft) => void;
  faction: string | null;
  color: string | null;
  disabled: boolean;
}) {
  const { data: factionInfo } = useFaction(faction);
  const spaceCounts = useMemo(
    () => fleetCountsByType(factionInfo?.starting_units),
    [factionInfo],
  );
  return (
    <HomeSetupPanel
      home={home}
      draft={draft}
      onChange={onChange}
      faction={faction}
      color={color}
      spaceCounts={spaceCounts}
      factionUnits={factionInfo?.units}
      disabled={disabled}
    />
  );
}

/** The player's own faction beside the setup on a wide screen; decoration only. */
function SetupFigure({ faction, leaders }: { faction: string; leaders?: string[] }) {
  const art = usePortrait(faction, leaders);
  return art && art.kind !== "emblem" ? (
    <img className={styles.figure} src={art.src} alt="" aria-hidden />
  ) : null;
}

export function GameSetupOverlay() {
  const params = useParams<{ mapid: string }>();
  const gameId = params.mapid ?? DEFAULT_GAME_ID;
  const { data: gameState, isPending } = useGameState(gameId);
  // Arriving from the wizard: setup is certain, so cover the board before the data lands.
  const newGame = (useLocation().state as { newGame?: boolean } | null)?.newGame === true;
  const gameData = useGameData();
  const { setupHome, setupSecret, setupSkip } = useBoardEditor();
  const { data: me } = useNetworkMe();
  const skipEnabled = useSettingsStore((s) => s.settings.skipPhases);

  const setup = gameState?.setup ?? null;
  const [busy, setBusy] = useState(false);
  const readyHintId = useId();
  // Single-screen gate: the player who confirmed they are the only one looking at the screen.
  const [gatedFor, setGatedFor] = useState<string | null>(null);
  // Local secret pick, keyed by player so a screen hand-off never carries it over.
  const [pickedState, setPickedState] = useState<{
    for: string;
    id: string | null;
  } | null>(null);
  // Show the reveal once this client has seen setup active and it turns null.
  const [sawSetup, setSawSetup] = useState(false);
  const [dismissed, setDismissed] = useState(false);
  const [draft, setDraft] = useState<{ for: string | null } & HomeDraft>({
    for: null,
    placement: {},
    tech: [],
  });
  const prevSetupRef = useRef<GameSetup | null>(null);
  // A different game in the same mount starts from a clean local state.
  useEffect(() => {
    setSawSetup(false);
    setDismissed(false);
    setGatedFor(null);
    setPickedState(null);
    setDraft({ for: null, placement: {}, tech: [] });
    prevSetupRef.current = null;
  }, [gameId]);
  // Show the reveal once this client has seen setup active and it turns null; a new setup
  // starting after a finished one resets the previous reveal dismissal.
  useEffect(() => {
    const hadSetup = prevSetupRef.current !== null;
    prevSetupRef.current = setup;
    if (!setup) return;
    setSawSetup(true);
    if (!hadSetup) setDismissed(false);
  }, [setup]);

  // Seats nobody named ("Player p2") are called by their faction, like everywhere else.
  const players: SetupPlayerView[] = (setup?.players ?? []).map((p) => {
    const seat = gameData?.playerData?.find((d) => d.discordId === p.id);
    return seat ? { ...p, name: getTableName(seat) } : p;
  });
  const readyIds = setup?.ready ?? [];
  const readySet = new Set(readyIds);

  // Network games (simultaneous, strict projection) show only the viewer's own home block;
  // a single screen / host operator sees the current player's block behind the pass-screen gate.
  const isNetwork = setup?.simultaneous === true;
  const mySeat = isNetwork ? (me?.player_id ?? null) : null;
  const singleScreenSubjectId = setup?.chooserId
    ? setup.chooserId
    : (players.find((p) => !readySet.has(p.id))?.id ?? null);
  const subjectId = isNetwork ? mySeat : singleScreenSubjectId;
  const subject = players.find((p) => p.id === subjectId);
  const home = setup?.home ?? null;
  const picked = pickedState?.for === subjectId ? pickedState.id : null;

  if (home && subjectId && draft.for !== subjectId) {
    setDraft({ for: subjectId, ...homeDraftFrom(home) });
  }
  const currentDraft: HomeDraft | null =
    home && subjectId
      ? draft.for === subjectId
        ? draft
        : homeDraftFrom(home)
      : null;
  const draftErrors =
    home && currentDraft ? validateHomeDraft(home, currentDraft) : [];
  const secretOk =
    setup === null ||
    setup.candidates.length === 0 ||
    (picked !== null && setup.candidates.includes(picked));
  const alreadyReady =
    !!home && (home.ready || (subjectId !== null && readySet.has(subjectId)));
  const readyHint = !secretOk
    ? "Choose a secret objective to keep."
    : draftErrors[0];
  const canReady =
    !!home &&
    !!subjectId &&
    !!currentDraft &&
    !alreadyReady &&
    !busy &&
    draftErrors.length === 0 &&
    secretOk;

  const isHost = !me?.network || me?.host === true;
  const canSkip = skipEnabled && isHost;

  const run = (action: () => Promise<void>, after?: () => void) => {
    if (busy) return;
    setBusy(true);
    void action()
      .then(after)
      .catch(() => undefined) // powód błędu pokazuje już `notice` z hooka
      .finally(() => setBusy(false));
  };

  const onReady = () => {
    if (!subjectId || !home || !currentDraft || !canReady) return;
    const placement = currentDraft.placement;
    const startingTech = home.techAmount > 0 ? currentDraft.tech : null;
    const objective = setup && setup.candidates.length > 0 ? picked : null;
    run(
      async () => {
        await setupHome(subjectId, placement, startingTech);
        if (objective) await setupSecret(subjectId, objective);
      },
      () => setPickedState(null),
    );
  };

  if (newGame && isPending) {
    return createPortal(<div className={styles.overlay} aria-busy="true" />, document.body);
  }
  if (!setup && (!sawSetup || dismissed)) return null;

  // Legacy saves keep their old setup stages; only the host shortcut can finish them now.
  if (setup && setup.stage !== "HOME") {
    return (
      <FullscreenWindow
        className={styles.overlay}
        label="Game setup"
        data-fullscreen-overlay=""
      >
        <div className={styles.panel}>
          <header className={styles.header}>
            <p className={styles.kicker}>Game setup</p>
            <h1 className={styles.title}>Game setup</h1>
          </header>
          <div className={styles.body}>
            <p className={styles.lead}>
              This saved game uses an older setup flow.{" "}
              {isHost
                ? "Use Skip setup (random) to finish it."
                : "Waiting for the host to finish setup…"}
            </p>
          </div>
          {isHost && (
            <footer className={styles.footer}>
              <button
                type="button"
                className={buttonClass("default", "lg")}
                disabled={busy}
                onClick={() =>
                  run(
                    () => setupSkip(),
                    () => setDismissed(true),
                  )
                }
              >
                Skip setup (random)
              </button>
            </footer>
          )}
        </div>
      </FullscreenWindow>
    );
  }

  // Setup is over: show the Custodians landing + the two revealed Stage I objectives.
  if (!setup) {
    const revealedKeys = (gameData?.objectives?.stage1Objectives ?? [])
      .filter((o) => o.revealed)
      .map((o) => o.key);
    return (
      <FullscreenWindow
        className={styles.overlay}
        label="Game setup"
        data-fullscreen-overlay=""
      >
        <div className={styles.panel}>
          <header className={styles.header}>
            <p className={styles.kicker}>Game setup</p>
            <h1 className={styles.title}>Public objectives</h1>
          </header>
          <div className={styles.body}>
            <RevealStage revealedKeys={revealedKeys} />
          </div>
          <footer className={styles.footer}>
            <button
              type="button"
              className={buttonClass("primary", "lg")}
              onClick={() => setDismissed(true)}
              autoFocus
            >
              Begin the Strategy Phase
            </button>
          </footer>
        </div>
      </FullscreenWindow>
    );
  }

  // One person against bots on their own computer (a server with `--no-bots`, T-0932) has nobody
  // to pass the screen to. A network host without a seat looks at somebody else's setup.
  const people = players.filter((p) => !p.isBot);
  const alone = me?.network === false && people.length === 1 && people[0].id === subjectId;
  const showGate =
    !isNetwork && !alone && subjectId !== null && gatedFor !== subjectId;
  const figureFaction = showGate ? null : subject?.faction;

  return (
    <FullscreenWindow
      className={styles.overlay}
      label="Game setup"
      data-fullscreen-overlay=""
      data-figure={figureFaction ? "" : undefined}
    >
      {figureFaction && (
        <SetupFigure
          faction={figureFaction}
          leaders={gameData?.playerData
            ?.find((p) => p.discordId === subjectId)
            ?.leaders?.map((leader) => leader.id)}
        />
      )}
      <div className={styles.panel}>
        <header className={styles.header}>
          <p className={styles.kicker}>Game setup</p>
          <h1 className={styles.title}>Home setup</h1>
        </header>

        <div className={styles.body}>
          {showGate ? (
            <PassScreenGate
              player={subject}
              onContinue={() => setGatedFor(subjectId)}
            />
          ) : home && currentDraft && subjectId ? (
            <div className={styles.split}>
              <HomeSetupColumn
                home={home}
                draft={currentDraft}
                onChange={(next) => setDraft({ for: subjectId, ...next })}
                faction={subject?.faction ?? null}
                color={subject?.color ?? null}
                disabled={alreadyReady || busy}
              />
              <section
                className={`${styles.columnPanel} ${styles.secretPanel}`}
                aria-label="Secret objective"
              >
                <h2 className={styles.panelHeading}>Secret objective</h2>
                {setup.candidates.length > 0 ? (
                  <>
                    <p className={styles.lead}>
                      Keep one objective. The other goes back into the deck.
                    </p>
                    <div className={styles.choices}>
                      {setup.candidates.map((id) => {
                        const name = getSecretObjectiveData(id)?.name ?? id;
                        return (
                          <button
                            key={id}
                            type="button"
                            className={`${styles.choice} ${
                              picked === id ? styles.choicePicked : ""
                            }`}
                            aria-pressed={picked === id}
                            aria-label={`Secret objective: ${name}`}
                            disabled={alreadyReady || busy}
                            onClick={() => setPickedState({ for: subjectId, id })}
                          >
                            <SecretObjectiveCard secretId={id} />
                          </button>
                        );
                      })}
                    </div>
                  </>
                ) : (
                  <p className={styles.lead}>
                    You have already kept your secret objective.
                  </p>
                )}
              </section>
            </div>
          ) : (
            <WaitingList players={players} ready={readyIds} selfReady={false} />
          )}
        </div>

        {/* One reserved slot for Ready and, after it, the waiting chips: toggling Ready
            swaps the content in place instead of growing or shrinking the window. */}
        {(alreadyReady || (home && currentDraft && subjectId && !showGate)) && (
          <footer className={`${styles.footer} ${styles.footerSlot}`}>
            <div className={styles.footerBand}>
              {alreadyReady ? (
                <WaitingList players={players} ready={readyIds} selfReady />
              ) : (
                <div className={styles.readyRow}>
                  <span id={readyHintId} role="status" className={styles.readyHint}>
                    {readyHint}
                  </span>
                  <button
                    type="button"
                    className={buttonClass("primary", "lg", styles.ready)}
                    disabled={!canReady}
                    aria-describedby={readyHint ? readyHintId : undefined}
                    onClick={onReady}
                  >
                    Ready
                  </button>
                </div>
              )}
            </div>
          </footer>
        )}

        {canSkip && (
          <footer className={styles.footer}>
            <button
              type="button"
              className={buttonClass("default", "lg")}
              disabled={busy}
              title="Random secret objectives, default home placement, Custodians token placed, two Stage I objectives revealed"
              onClick={() =>
                run(
                  () => setupSkip(),
                  () => {
                    setPickedState(null);
                    setDismissed(true);
                  },
                )
              }
            >
              Skip setup (random)
            </button>
          </footer>
        )}
      </div>
    </FullscreenWindow>
  );
}

type WaitingListProps = {
  players: SetupPlayerView[];
  /** Player ids that already clicked Ready (public `setup.ready`). */
  ready: string[];
  /** Whether this viewer is one of the ready players. */
  selfReady: boolean;
};

function WaitingList({ players, ready, selfReady }: WaitingListProps) {
  const readySet = new Set(ready);
  const waiting = players.filter((p) => !readySet.has(p.id));
  if (waiting.length === 0) {
    return (
      <p className={styles.lead}>
        {selfReady ? "You are ready. " : ""}Everyone is ready — revealing objectives…
      </p>
    );
  }
  return (
    <div className={styles.waiting} role="status">
      <p className={styles.lead}>
        {selfReady ? "You are ready. Waiting for:" : "Waiting for:"}
      </p>
      <ul className={styles.playerChips} aria-label="Waiting for players">
        {waiting.map((p) => (
          <li key={p.id} className={styles.playerChip} style={playerSwatch(p)}>
            {p.faction ? <CircularFactionIcon faction={p.faction} size={24} /> : null}
            <span>{p.name}</span>
          </li>
        ))}
      </ul>
    </div>
  );
}

function PassScreenGate({
  player,
  onContinue,
}: {
  player?: SetupPlayerView;
  onContinue: () => void;
}) {
  const name = player?.name ?? "Player";
  return (
    <div className={styles.gate} style={playerSwatch(player)}>
      {player?.faction ? <CircularFactionIcon faction={player.faction} size={72} /> : null}
      <p className={styles.lead}>
        <b>{name}</b>, set up your home planets and keep one secret objective.
      </p>
      <p className={styles.hint}>Make sure only you can see the screen.</p>
      <button
        type="button"
        className={buttonClass("primary", "lg")}
        onClick={onContinue}
        autoFocus
      >
        I'm {name} — show my setup
      </button>
    </div>
  );
}

/* ── Reveal: Custodians token + the two revealed Stage I objectives ───────── */

// Ceremony order (CSS delays in GameSetupOverlay.module.css): the Custodians token drops
// first, then the two Stage I cards flip face up one after the other. The table reads
// symmetric: [Stage I pile] [card] [card] [Stage II pile].
function RevealStage({ revealedKeys }: { revealedKeys: string[] }) {
  const stage1Back = assetUrl("/player_area/cardback_public1.png");
  const stage2Back = assetUrl("/player_area/cardback_public2.png");
  const openKeys = Array.from({ length: REVEAL_COUNT }, (_, i) => revealedKeys[i]);
  return (
    <div className={styles.ceremony}>
      <div className={styles.custodians}>
        <span className={styles.tokenLanding}>
          <img
            className={styles.custodianToken}
            src={assetUrl("/tokens/token_custodian.png")}
            alt="Custodians token"
          />
        </span>
        <p className={styles.lead}>
          <b>The Custodians token</b> lands on Mecatol Rex.
        </p>
        <p className={styles.hint}>
          Landing ground forces on Mecatol Rex requires spending 6 influence and removes
          the token.
        </p>
      </div>

      <div className={styles.objectiveTable}>
        <section className={styles.stageGroup} aria-label="Stage I objectives">
          <DeckPile
            label="Stage I"
            back={stage1Back}
            count={Math.max(STAGE_SLOTS - REVEAL_COUNT, 0)}
          />
          {openKeys.map((key, i) => (
            <ObjectiveReveal key={i} objectiveKey={key} points={1} delay={1 + i * 0.45} />
          ))}
        </section>
        <section className={styles.stageGroup} aria-label="Stage II objectives">
          <DeckPile label="Stage II" back={stage2Back} count={STAGE_SLOTS} />
        </section>
      </div>

      <p className={styles.lead}>
        The first two Stage I objectives are open. The remaining eight stay hidden until
        the Status Phase.
      </p>
    </div>
  );
}

/** A short face-down stack of the objectives that stay hidden. */
function DeckPile({ label, back, count }: { label: string; back: string; count: number }) {
  return (
    <div className={styles.deck}>
      <div className={styles.deckPile}>
        {Array.from({ length: count }, (_, i) => (
          <img
            key={i}
            className={styles.deckCard}
            style={{ "--i": i } as CSSProperties}
            src={back}
            alt=""
            aria-hidden
          />
        ))}
      </div>
      <h2 className={styles.deckLabel}>{label}</h2>
      <span className={styles.deckCount}>{count} face down</span>
    </div>
  );
}

export default GameSetupOverlay;
