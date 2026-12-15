import { useEffect, useRef, useState } from "react";
import { useParams } from "react-router-dom";
import { useQueryClient } from "@tanstack/react-query";
import { DEFAULT_GAME_ID } from "@/config";
import { useGameState } from "@/api/useGameState";
import {
  defaultPicks,
  extraByGroup,
  ExtraDicePicker,
  type ExtraDiceGroup,
  type ExtraDicePicks,
} from "@/shared/ui/ExtraDicePicker";
import { HoldRollButton } from "@/domains/dice/HoldRollButton";
import { soloHold, useDiceStage } from "@/domains/dice/diceStage";
import { useHitDecider, usePlayerLook } from "@/domains/invasion/invasionUi";
import { decidesForNeutral } from "@/domains/invasion/hitDecider";
import {
  IconBolt,
  IconEye,
  IconEyeOff,
  IconHandStop,
  IconHourglass,
} from "@tabler/icons-react";
import {
  useBoardEditor,
  useSpaceCannon,
  type SpaceCannonSide,
} from "@/api/useBoardEditor";
import { useSettingsStore } from "@/state/appStore";
import { useNetworkMe } from "@/domains/network/useNetworkMe";
import { useDeskPlayer } from "@/domains/game-shell/components/TurnControls/useDeskPlayer";
import { useGameData } from "@/state/useGameContext";
import { ToggleChip, buttonClass } from "@/ds";
import { CircularFactionIcon } from "@/shared/ui/CircularFactionIcon";
import { ActiveTechs } from "@/shared/ui/ActiveTechs/ActiveTechs";
import { Unit } from "@/shared/ui/Unit";
import {
  AssignHits,
  DiceRolls,
  SpaceCannonLog,
  usePlayerLookup,
  zoneLabel,
} from "./SpaceCannonParts";
import styles from "./SpaceCannonStepPanel.module.css";
import { PlayerTag } from "@/shared/ui/PlayerTag";

type Lookup = ReturnType<typeof usePlayerLookup>;

/** Sekcja karty tury z podpisem (Shooters / Modifiers / Target). */
function Block({
  title,
  children,
}: {
  title: string;
  children: React.ReactNode;
}) {
  return (
    <div className={styles.block}>
      <h4 className={styles.blockTitle}>{title}</h4>
      {children}
    </div>
  );
}

/** Czy gracz ma technologie istotne dla Space Cannon (żeby nie rysować pustej sekcji). */
function hasTechs(
  gameData: ReturnType<typeof useGameData>,
  faction: string,
): boolean {
  const p = gameData?.playerData?.find((x) => x.faction === faction);
  return (p?.techEffects ?? []).some((t) => t.contexts.includes("spaceCannon"));
}

/**
 * Why a single target is the only one (R_space_cannon, Offense step 2): the active player may
 * pick any player with ships in the active system; everyone else MUST target the active
 * player's ships there - all of them, not only the ships that moved in.
 */
export function onlyTargetHint(shooterIsActive: boolean): string {
  return shooterIsActive
    ? "only player with ships in the active system"
    : "other players must target the active player's ships in the active system";
}

/**
 * Turn card of the current shooter: their Space Cannon units (threshold, dice, range), the
 * target choice (the active player picks any player with ships in the active system; anyone
 * else targets the active player's ships there) and Fire / Pass. Target state is local - the
 * parent mounts the card keyed by the current shooter.
 */
function TurnCard({
  side,
  lookup,
  busy,
  shooterIsActive,
  onFire,
  onPass,
}: {
  side: SpaceCannonSide;
  lookup: Lookup;
  busy: boolean;
  shooterIsActive: boolean;
  onFire: (target: string, extraDice: ExtraDicePicks | null) => void;
  onPass: () => void;
}) {
  const gameData = useGameData();
  const lookRgb = usePlayerLook();
  const me = { ...lookup(side.faction), rgb: lookRgb(side.faction).rgb };
  const [target, setTarget] = useState<string | null>(
    side.targets.length === 1 ? side.targets[0] : null,
  );
  // Dodatkowe kości („may”): każde źródło (Plasma Scoring, commander Argent, Ambuscade) gracz
  // przypisuje osobno - domyślnie „Auto” (najcelniejsza grupa), może wskazać inną albo zrezygnować.
  const extraSources = side.extraDice ?? [];
  const extraGroups: ExtraDiceGroup[] = side.shooters.map((s) => ({
    key: s.key,
    label: s.name,
    hitsOn: s.hitsOn,
    sub: s.remote ? `from ${s.position}` : zoneLabel(s),
  }));
  const [picks, setPicks] = useState<ExtraDicePicks>(() => defaultPicks(extraSources));
  const plasmaDice = Object.values(extraByGroup(extraSources, extraGroups, picks)).reduce(
    (sum, n) => sum + n,
    0,
  );

  const shooterTechs = hasTechs(gameData, side.faction);
  const totalRolled = side.totalDice + plasmaDice;
  const thresholds = [...new Set(side.shooters.map((s) => s.hitsOn))].sort((a, b) => a - b);
  const hitsOn =
    thresholds.length === 1
      ? `hits on ${thresholds[0]}+`
      : `hits on ${thresholds[0]}-${thresholds[thresholds.length - 1]}+`;

  return (
    <section className={styles.turn} aria-label={`${me.name} may fire`}>
      <header className={styles.turnHead}>
        <CircularFactionIcon faction={side.faction} size={26} />
        <span className={styles.turnWho}>
          <small>Now firing</small>
          <b>{me.name}</b>
        </span>
      </header>

      <div className={styles.stats}>
        <div className={styles.stat}>
          <b>{totalRolled}</b>
          <small>dice</small>
        </div>
        <div className={styles.stat}>
          <b>~{side.expectedHits}</b>
          <small>expected hits</small>
        </div>
        <div className={styles.stat}>
          <b>{side.targets.length}</b>
          <small>{side.targets.length === 1 ? "target" : "targets"}</small>
        </div>
      </div>

      <Block title="Shooters">
        <div className={styles.shooters}>
          <div className={styles.shooterHead} aria-hidden="true">
            <span>Unit</span>
            <span>Hits on</span>
            <span>Dice</span>
          </div>
          {side.shooters.map((s) => (
            <div
              key={`${s.baseType}-${s.position}-${s.zone}`}
              className={styles.shooterRow}
            >
              <div className={styles.icon}>
                <Unit
                  unitType={s.asyncId}
                  colorAlias={me.colorAlias}
                  faction={side.faction}
                  scaleSprite
                />
              </div>
              <span className={styles.shooterName}>
                <b>{s.count}×</b> {s.name}
                {s.remote && (
                  <span
                    className={styles.badge}
                    title="Deep Space Cannon: fires from an adjacent system"
                  >
                    from {s.position}
                  </span>
                )}
              </span>
              <span className={styles.chip} title="Each die hits on this result or higher">
                {s.hitsOn}+
              </span>
              <span className={styles.chip} title="Total dice rolled by this group">
                {s.count * s.dicePerUnit}
              </span>
            </div>
          ))}
        </div>
      </Block>

      {(shooterTechs || extraSources.length > 0) && (
        <Block title="Your modifiers">
          {shooterTechs && (
            <ActiveTechs context="spaceCannon" faction={side.faction} />
          )}
          {extraSources.length > 0 && (
            <ExtraDicePicker
              sources={extraSources}
              groups={extraGroups}
              value={picks}
              onChange={setPicks}
            />
          )}
        </Block>
      )}

      <Block title={side.targets.length > 1 ? "Choose target" : "Target"}>
        <div
          className={styles.targets}
          role={side.targets.length > 1 ? "radiogroup" : undefined}
          aria-label="Choose target"
        >
          {side.targets.map((key) => (
            <div
              key={key}
              role={side.targets.length > 1 ? "radio" : undefined}
              aria-checked={side.targets.length > 1 ? target === key : undefined}
              tabIndex={side.targets.length > 1 ? 0 : undefined}
              className={styles.target}
              data-active={target === key || undefined}
              data-single={side.targets.length === 1 || undefined}
              onClick={() => setTarget(key)}
              onKeyDown={(e) => {
                if (e.key === "Enter" || e.key === " ") {
                  e.preventDefault();
                  setTarget(key);
                }
              }}
            >
              <span className={styles.targetHead}>
                <CircularFactionIcon faction={key} size={18} />
                <b>{lookup(key).name}</b>
                {side.targets.length === 1 && (
                  <small>{onlyTargetHint(shooterIsActive)}</small>
                )}
              </span>
              <ActiveTechs
                context="spaceCannon"
                faction={key}
                className={styles.targetTechs}
              />
            </div>
          ))}
        </div>
      </Block>

      <div className={styles.actions}>
        <HoldRollButton
          className={buttonClass("primary", "md")}
          disabled={busy || target === null}
          onFire={() => target !== null && onFire(target, extraSources.length ? picks : null)}
          onHold={soloHold(side.totalDice + plasmaDice, me.rgb)}
          title={
            target === null
              ? "Pick a target first"
              : "Roll Space Cannon dice (hold to shake the dice, release to throw)"
          }
        >
          <IconBolt size={15} aria-hidden="true" /> Fire Space Cannon ({totalRolled} dice ·{" "}
          {hitsOn})
        </HoldRollButton>
        <button
          type="button"
          className={buttonClass("default", "md")}
          disabled={busy}
          onClick={onPass}
        >
          <IconHandStop size={15} aria-hidden="true" /> Don't fire
        </button>
      </div>
    </section>
  );
}

/**
 * Krok SPACE CANNON akcji taktycznej — panel Offense (RULES.md 38). Prowadzi okno
 * czasowe: kolejka graczy (od aktywnego, zgodnie z zegarem), karta bieżącego strzelca,
 * wynik rzutu z kośćmi, przypisanie strat przez gracza-cel i dziennik. Strzelać może
 * KAŻDY gracz z Space Cannon w zasięgu, nie tylko aktywny; zasięg (Deep Space Cannon,
 * PDS II) wynika z danych i jest widoczny w soczewce mapy „Space Cannon range".
 */
export function SpaceCannonStepPanel() {
  const { data: panel } = useSpaceCannon(true);
  const gameData = useGameData();
  // Graviton Laser System (RULES.md 57): gracz ŚWIADOMIE wyczerpuje go przed strzałem.
  const [useGls, setUseGls] = useState(false);
  const { spaceCannonFire, spaceCannonPass, spaceCannonAssign } =
    useBoardEditor();
  const lookup = usePlayerLookup();
  const showRange = useSettingsStore((s) => s.settings.showPDSLayer);
  const toggleRange = useSettingsStore((s) => s.handlers.togglePdsMode);
  const [busy, setBusy] = useState(false);
  const look = usePlayerLook();
  const throwDice = useDiceStage((s) => s.throwDice);
  const { data: me } = useNetworkMe();
  const desk = useDeskPlayer();
  // Network game: only the shooter's own seat fires; locally the operator plays every seat.
  const isMine = (faction: string) => !me?.network || desk?.faction === faction;
  // Who plans the losses of a targeted hit group: its owner, or the SPEAKER for neutral ships
  // (R_neutral_units notes/10.1). Network game: only that seat sees the panel; others wait.
  const decideHits = useHitDecider();
  const params = useParams<{ mapid: string }>();
  const { data: gameState } = useGameState(params.mapid ?? DEFAULT_GAME_ID);
  // Another seat's shot / hit assignment only reaches this browser as a game-state patch; the
  // panel is its own query (refreshed after OUR posts only), so refetch it on every state change.
  const queryClient = useQueryClient();
  useEffect(() => {
    void queryClient.invalidateQueries({ queryKey: ["spaceCannon"] });
  }, [gameState, queryClient]);
  const turnColor = gameState?.activeTurnPlayer ?? gameState?.activePlayer ?? null;
  const activeFaction =
    gameData?.playerData?.find((p) => p.color === turnColor)?.faction ?? null;

  // Map first: while shooters are firing, the Space Cannon range lens is on by itself (and
  // turned off again only if this panel turned it on).
  const firing = panel?.isOpen === true;
  const lensByPanel = useRef(false);
  useEffect(() => {
    if (firing && !useSettingsStore.getState().settings.showPDSLayer) {
      useSettingsStore.getState().handlers.togglePdsMode();
      lensByPanel.current = true;
    }
    if (!firing && lensByPanel.current) {
      lensByPanel.current = false;
      if (useSettingsStore.getState().settings.showPDSLayer) {
        useSettingsStore.getState().handlers.togglePdsMode();
      }
    }
  }, [firing]);
  useEffect(
    () => () => {
      if (lensByPanel.current && useSettingsStore.getState().settings.showPDSLayer) {
        useSettingsStore.getState().handlers.togglePdsMode();
      }
    },
    [],
  );

  // Nowy rzut: fizyczne kości na wspólnej scenie, a wynik w panelu odsłania się, gdy leżą.
  const pendingNow = panel?.pending ?? null;
  const rollKey = pendingNow
    ? `${pendingNow.roller}>${pendingNow.target}:${pendingNow.hits}:${panel?.log.length ?? 0}`
    : "";
  const seenKey = useRef<string | undefined>(undefined);
  const [revealed, setRevealed] = useState("");
  const revealTimer = useRef<number | undefined>(undefined);
  useEffect(() => {
    if (!panel) return;
    if (seenKey.current === undefined) {
      seenKey.current = rollKey; // rzut sprzed otwarcia panelu nie jest nowością
      setRevealed(rollKey);
      return;
    }
    if (rollKey === seenKey.current) return;
    seenKey.current = rollKey;
    if (!pendingNow) return;
    const { pauseMs } = throwDice({
      left: pendingNow.rolls.map((r) => ({
        dice: r.dice,
        // Antimass Deflectors celu (-1 do wyniku) widać też na scenie kości.
        modifier: r.modifier ?? 0,
        hitsOn: r.hitsOn,
      })),
      leftRgb: look(pendingNow.roller).rgb,
    });
    window.clearTimeout(revealTimer.current);
    revealTimer.current = window.setTimeout(
      () => setRevealed(rollKey),
      pauseMs,
    );
  }, [panel, rollKey, pendingNow, look, throwDice]);
  useEffect(() => () => window.clearTimeout(revealTimer.current), []);
  const rolling = rollKey !== "" && revealed !== rollKey;

  const run = async (fn: () => Promise<void>) => {
    if (busy) return;
    setBusy(true);
    try {
      await fn();
    } catch {
      // Powód odrzucenia (422) pokazał już panel komunikatów (post() → notice).
    } finally {
      setBusy(false);
    }
  };

  // The turn card is the move to make, but on a short window the tactical panel's scroll leaves
  // it under the fold (T-0437, review N4: only a sliver under "Your Space Cannon" showed). When a
  // shooter's turn opens here, scroll the window just enough to bring the card into view.
  // Keyed on the shooter AND on whether this seat owns the turn: a late flip of `mine` (the desk
  // seat or network state arriving after the panel) still mounts the card and scrolls to it.
  const turnRef = useRef<HTMLDivElement | null>(null);
  const turnKey =
    panel?.isOpen && !panel.pending && !panel.paused ? (panel.current ?? "") : "";
  const turnMine = turnKey !== "" && isMine(turnKey);
  useEffect(() => {
    const el = turnRef.current;
    if (!turnMine || !el || typeof el.scrollIntoView !== "function") return;
    el.scrollIntoView({ block: "nearest", inline: "nearest" });
  }, [turnKey, turnMine]);

  if (!panel) return <span className={styles.note}>Loading Space Cannon…</span>;

  const nameOf = (key: string) => lookup(key).name;
  // Strzelec i cel z logo frakcji i kolorem gracza (``PlayerTag``), nie sama nazwa.
  const factionTag = (faction: string, name: string) => {
    const player = gameData?.playerData?.find((p) => p.faction === faction);
    return player ? (
      <PlayerTag playerId={player.discordId} size={16} known={{ name }} />
    ) : (
      <b>{name}</b>
    );
  };
  const current = panel.sides.find((s) => s.faction === panel.current);
  const mine = current !== undefined && isMine(current.faction);
  // The backend decides whether the OFFICIAL GLS exhaust is legal (it is off when the content
  // set replaced the technology): the panel must not offer a move that would be rejected.
  const glsAvailable = current?.glsExhaustAvailable === true;
  const pending = panel.pending;
  const hitsOwner = pending ? decideHits(pending.target) : null;
  const myHits = hitsOwner?.mine === true;
  const pendingKey = pending
    ? `${pending.roller}>${pending.target}:${pending.hits}:${panel.log.length}`
    : "";
  // Trwający rzut jest już w dzienniku (dopisany przy strzale) — nie pokazuj go dwa razy.
  const history = pending ? panel.log.slice(0, -1) : panel.log;

  return (
    <div className={styles.root}>
      <div className={styles.topBar}>
        <span className={styles.title}>Space Cannon Offense</span>
        <button
          type="button"
          className={styles.lens}
          aria-pressed={showRange}
          onClick={toggleRange}
          title="Highlight systems under Space Cannon fire (key P)"
        >
          {showRange ? <IconEyeOff size={13} /> : <IconEye size={13} />}
          Range
        </button>
      </div>

      {!panel.isOpen && !panel.resolved && (
        <p className={styles.note}>
          Nothing can fire here: no Space Cannon units in range, or no one to
          hit. Space Cannon needs units in this system, or PDS II (Deep Space
          Cannon) in an adjacent one.
        </p>
      )}
      {!panel.isOpen && panel.resolved && (
        <p className={styles.done}>
          Space Cannon resolved — continue with Next step.
        </p>
      )}

      {panel.isOpen && (
        <ol className={styles.queue} aria-label="Firing order">
          {panel.queue.map((key) => {
            const state = panel.responded.includes(key)
              ? "done"
              : key === panel.current
                ? "now"
                : "wait";
            return (
              <li key={key} className={styles.queueItem} data-state={state}>
                <CircularFactionIcon faction={key} size={18} />
                <span>{nameOf(key)}</span>
              </li>
            );
          })}
        </ol>
      )}

      {panel.isOpen && current && !pending && panel.paused && (
        <p className={styles.banner} role="status">
          <IconHourglass size={15} aria-hidden="true" /> Waiting for the
          destruction offer to be answered
        </p>
      )}

      {panel.isOpen && current && !pending && !panel.paused && (
        <p className={styles.banner} data-mine={mine || undefined} role="status">
          {mine ? (
            <>
              <IconBolt size={15} aria-hidden="true" /> Your Space Cannon —{" "}
              {factionTag(current.faction, nameOf(current.faction))}
            </>
          ) : (
            <>
              <IconHourglass size={15} aria-hidden="true" /> Waiting for{" "}
              {factionTag(current.faction, nameOf(current.faction))} to fire or pass
            </>
          )}
        </p>
      )}

      {pending ? (
        <div style={{ visibility: rolling ? "hidden" : "visible" }}>
          <header className={styles.shotHead}>
            <span>
              {factionTag(pending.roller, nameOf(pending.roller))} fires on{" "}
              {factionTag(pending.target, nameOf(pending.target))}
            </span>
            <span
              className={styles.hitCount}
              data-hits={pending.hits > 0 || undefined}
            >
              {pending.hits} hit{pending.hits === 1 ? "" : "s"}
            </span>
          </header>
          <span
            className={styles.beam}
            data-hits={pending.hits > 0 || undefined}
          />
          <DiceRolls rolls={pending.rolls} />
          {myHits ? (
            <AssignHits
              key={pendingKey}
              pending={pending}
              ships={panel.targetShips}
              targetName={nameOf(pending.target)}
              colorAlias={lookup(pending.target).colorAlias}
              faction={pending.target}
              busy={busy}
              onConfirm={(plan) =>
                void run(() => spaceCannonAssign(pending.target, plan))
              }
            />
          ) : (
            pending.required > 0 &&
            hitsOwner && (
              <p className={styles.banner} role="status">
                <IconHourglass size={15} aria-hidden="true" /> Waiting for{" "}
                {factionTag(hitsOwner.decider, nameOf(hitsOwner.decider))}
                {decidesForNeutral(pending.target, hitsOwner.decider) &&
                  " (Speaker, deciding for the neutral units)"}{" "}
                to assign {pending.required} hit
                {pending.required === 1 ? "" : "s"}
              </p>
            )
          )}
        </div>
      ) : (
        current &&
        mine &&
        !panel.paused && (
          <div
            ref={turnRef}
            className={styles.turnSlot}
            role="group"
            aria-label={`Your Space Cannon turn: ${nameOf(current.faction)}`}
          >
            {glsAvailable && (
              <ToggleChip
                size="xs"
                label="Exhaust Graviton Laser System (hits must go to non-fighter ships)"
                checked={useGls}
                onChange={(event) => setUseGls(event.currentTarget.checked)}
                disabled={busy}
              />
            )}
            <TurnCard
              key={current.faction}
              side={current}
              lookup={lookup}
              busy={busy}
              shooterIsActive={current.faction === activeFaction}
              onFire={(target, extraDice) =>
                void run(async () => {
                  await spaceCannonFire(
                    current.faction,
                    target,
                    glsAvailable && useGls,
                    extraDice,
                  );
                  setUseGls(false);
                })
              }
              onPass={() => void run(() => spaceCannonPass(current.faction))}
            />
          </div>
        )
      )}

      {history.length > 0 && (
        <details className={styles.logBox}>
          <summary>Results so far ({history.length})</summary>
          <SpaceCannonLog log={history} nameOf={nameOf} />
        </details>
      )}
    </div>
  );
}
