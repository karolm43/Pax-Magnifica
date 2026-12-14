import { AutoButton } from "@/shared/ui/AutoButton/AutoButton";
import { useEffect, useLayoutEffect, useRef, type CSSProperties, type RefObject } from "react";
import {
  ExtraDicePicker,
  type ExtraDiceGroup,
  type ExtraDicePicks,
} from "@/shared/ui/ExtraDicePicker";
import {
  IconBolt,
  IconCheck,
  IconDice5,
  IconArrowBackUp,
  IconFlag,
  IconRun,
  IconShield,
  IconTargetArrow,
  IconTrophy,
} from "@tabler/icons-react";
import type {
  BattleLogEntry,
  BattleRoll,
  BattleSide,
  BattleView,
} from "@/api/useBoardEditor";
import { HoldRollButton, type HoldState } from "@/domains/dice/HoldRollButton";
import { BattleRelicTools } from "./BattleRelicTools";
import { BattleSummary } from "./BattleSummary";
import { BattleStatusLine, BattleTrack } from "./BattleStatusLine";
import type { BattleStatus } from "./battleStatus";
import { RetreatCard, type RetreatCargoPick } from "./RetreatCard";
import { getPlanetData } from "@/entities/lookup/planets";
import { buttonClass } from "@/ds";
import { PaxSeal } from "@/shared/ui/PaxCardMark";
import { MoreBelowCue, useMoreBelow } from "@/shared/ui/MoreBelow";
import { tutorialTarget } from "@/domains/tutorial/targets";
import { useBattleDecisionSlot } from "./battleDecisionSlot";
import { BANNER_SLOT_VAR } from "@/domains/game-shell/components/BottomHandDock/ReactionBannerShell";
import styles from "./BattleOverlay.module.css";

/**
 * Roll entries a relic adds to a side's dice, not a ship (T-0230). The engine names them by a
 * `baseType` no unit has (`src/core/battle.py` `_CROWN_ENTRY = "crownDice"`, T-0229). Their line
 * wears the still relic signature: the gold PAX seal by the name and gold-rimmed dice in the
 * relic voice (`--ds-sig-relic`, the T-0193 aura colour). No animation (user decision 2026-12-07).
 */
const RELIC_ROLLS: ReadonlySet<string> = new Set(["crownDice"]);

const isRelicRoll = (roll: Pick<BattleRoll, "baseType">) => RELIC_ROLLS.has(roll.baseType);

function DiceGroup({ rolls }: { rolls: BattleRoll[] }) {
  if (rolls.length === 0) return <span className={styles.noDice}>No dice</span>;
  return (
    <div className={styles.diceGroup}>
      {rolls.map((roll, ri) => (
        <div
          key={`${roll.baseType}-${ri}`}
          className={styles.diceLine}
          data-relic-roll={isRelicRoll(roll) || undefined}
        >
          <span className={styles.diceUnit}>
            {isRelicRoll(roll) && <PaxSeal label="Relic roll" className={styles.relicRollSeal} />}
            {roll.name}{" "}
            <small>
              {roll.hitsOn}+{roll.modifier > 0 ? ` (+${roll.modifier})` : ""}
            </small>
          </span>
          <span className={styles.diceRow}>
            {roll.dice.map((value, di) => {
              const hit = value + roll.modifier >= roll.hitsOn;
              return (
                <span
                  key={di}
                  className={styles.die}
                  data-hit={hit || undefined}
                  style={{ "--i": ri * 5 + di } as CSSProperties}
                  title={hit ? "Hit" : "Miss"}
                >
                  {value}
                </span>
              );
            })}
          </span>
        </div>
      ))}
    </div>
  );
}

/**
 * Połowa panelu rzutu: jedna strona (lewa = atakujący, prawa = obrońca) z własnym przyciskiem
 * rzutu. Po rzucie pokazuje kości i trafienia, zanim rzuci druga strona.
 */
function RollSide({
  side,
  place,
  name,
  rolled,
  editable,
  busy,
  onRoll,
  onHold,
}: {
  side: BattleSide;
  place: "left" | "right";
  name: string;
  rolled: BattleRoll[] | null;
  editable: boolean;
  busy: boolean;
  onRoll: () => void;
  onHold: (state: HoldState) => void;
}) {
  const hits = rolled?.reduce((n, r) => n + r.hits, 0) ?? 0;
  return (
    <section className={styles.rollSide} data-place={place} aria-label={`${name}: combat roll`}>
      <header className={styles.rollSideHead}>
        <b title={name}>{name}</b>
        <small>
          {side.totalDice} {side.totalDice === 1 ? "die" : "dice"}
        </small>
      </header>
      {rolled ? (
        <>
          <span className={styles.hitPill} data-hits={hits > 0 || undefined}>
            {hits} hit{hits === 1 ? "" : "s"}
          </span>
          <DiceGroup rolls={rolled} />
        </>
      ) : editable ? (
        <HoldRollButton
          disabled={busy}
          onFire={onRoll}
          onHold={onHold}
          className={buttonClass("primary", "lg", styles.mainBtn)}
          hint={false}
        >
          <IconBolt size={17} aria-hidden="true" /> Roll
        </HoldRollButton>
      ) : (
        <span className={styles.rollWaiting}>Not rolled yet</span>
      )}
    </section>
  );
}

/** Taca z ostatnią salwą obu stron: kości, próg, trafienia. */
function LastVolley({
  entry,
  attacker,
  defender,
  nameOf,
  rolling,
}: {
  entry: BattleLogEntry;
  attacker: string;
  defender: string;
  nameOf: (key: string) => string;
  /** Kości jeszcze toczą się po stole — wynik w panelu czeka na odsłonięcie. */
  rolling: boolean;
}) {
  return (
    <section
      className={styles.volley}
      aria-label="Last volley"
      data-rolling={rolling || undefined}
    >
      <header className={styles.volleyHead}>
        <IconDice5 size={14} aria-hidden="true" />
        {entry.phase === "AFB"
          ? "Anti-Fighter Barrage"
          : entry.phase === "AMBUSH"
            ? "Ambush"
            : entry.phase === "BOMBARDMENT"
              ? `${entry.label || "Bombardment"} — orbital bombardment`
              : entry.phase === "REWOUND"
                ? `Round ${entry.round} — rolls undone, back to the Roll Dice step`
                : `Round ${entry.round} — combat rolls`}
      </header>
      {[attacker, defender].map((key) => (
        <div key={key} className={styles.volleySide}>
          <div className={styles.volleyWho}>
            <b>{nameOf(key)}</b>
            <span
              className={styles.hitPill}
              data-hits={(entry.hits[key] ?? 0) > 0 || undefined}
            >
              {entry.hits[key] ?? 0} hit
              {(entry.hits[key] ?? 0) === 1 ? "" : "s"}
            </span>
          </div>
          <DiceGroup rolls={entry.rolls[key] ?? []} />
        </div>
      ))}
    </section>
  );
}

/** Decyzja „wskaż jednostkę" w walce (tekst i przyciski w panelu środkowym). */
export type PickNote = {
  key: string;
  title: string;
  /** Pełna nazwa decydującej frakcji. */
  who: string;
  /** Etykieta bieżącego pola z silnika (np. „Your ship to destroy"); ``null`` = wszystko wybrane. */
  label: string | null;
  /** you = moja decyzja; control = steruję tym graczem (lokalnie / tryb testowy); waiting = czekam. */
  mode: "you" | "control" | "waiting";
  /** Czyje jednostki klikać: własne decydującego, przeciwnika (Devotion) czy dowolne (Viscount Unlenn). */
  whose: "own" | "enemy" | "any";
  /** Ile jednostek można wskazać w bieżącym polu (Ambush: do 2). */
  many: number;
  /** Zaznaczone jednostki (pełne nazwy z silnika). */
  chosen: string[];
  /** Zatwierdzenie (gdy wybrano minimum). */
  onConfirm?: () => void;
  /** Odznaczenie wszystkiego. */
  onClear?: () => void;
  /** Rezygnacja (decyzja z „may”). */
  onSkip?: () => void;
};

/** „one of the highlighted enemy ships” / „up to 2 of …” - opis, co klikać. */
function pickHint(note: PickNote): string {
  const whose =
    note.whose === "any" ? "" : note.whose === "enemy" ? "enemy " : note.mode === "you" ? "your " : `${note.who}'s `;
  const howMany = note.many > 1 ? `up to ${note.many} of the` : "one of the";
  return `click ${howMany} highlighted ${whose}units (click again to unselect)`;
}

/**
 * The "more below" cue of the centre column (T-0436, review item 6): an opaque strip with the shared
 * ds button (`shared/ui/MoreBelow`) that scrolls on. It is the first row of the sticky footer (Close
 * battle, assign hits) or, without one, its own sticky dock at the column's end - in flow, so it
 * never lies over a heading, row or button (T-0494, WINDOWS_VERIFY B).
 */
function ScrollCue({ onClick }: { onClick: () => void }) {
  return <MoreBelowCue onClick={onClick} className={styles.scrollCue} buttonClassName={styles.scrollCueBtn} />;
}

/** CSS var on `.center`: how far its top must drop to clear the reaction banner (T-0494, A). */
const BANNER_CLEAR_VAR = "--banner-clear";

/**
 * The reaction / held-play banner owns the top slot (layout rule 2026-12-09) and over a full-screen
 * window it sits on the title bar (`HeldPlayBanner.module.css`), growing down over the field. The
 * banner publishes its bottom edge as `--banner-slot-h` on `<html>`; this writes the part of it that
 * reaches into the field as `--banner-clear` on the column, so the Round title and the step track
 * start below the banner instead of under it. `0px` without a banner.
 */
function useBannerClearance(ref: RefObject<HTMLElement | null>) {
  useLayoutEffect(() => {
    const el = ref.current;
    const field = el?.parentElement;
    if (!el || !field) return;
    const root = document.documentElement;
    const write = () => {
      const bottom = Number.parseFloat(root.style.getPropertyValue(BANNER_SLOT_VAR));
      const clear =
        Number.isFinite(bottom) && bottom > 0
          ? Math.max(0, Math.ceil(bottom + 8 - field.getBoundingClientRect().top))
          : 0;
      el.style.setProperty(BANNER_CLEAR_VAR, `${clear}px`);
    };
    write();
    // The banner writes the var on `<html>`'s style attribute when it opens, grows or closes.
    const watch = new MutationObserver(write);
    watch.observe(root, { attributes: true, attributeFilter: ["style"] });
    const resize = typeof ResizeObserver !== "undefined" ? new ResizeObserver(write) : null;
    resize?.observe(field);
    window.addEventListener("resize", write);
    return () => {
      watch.disconnect();
      resize?.disconnect();
      window.removeEventListener("resize", write);
    };
  }, [ref]);
}

/**
 * Środek pola bitwy: tor kroków, zdanie „co się dzieje / na kogo czekamy” (`battleStatus`, nigdy
 * puste), główna akcja bieżącego kroku, przypisanie strat (licznik + Auto/Clear/Confirm), ostatnia
 * salwa oraz ekran wyniku.
 */
export function BattleCenter({
  view,
  status,
  nameOf,
  colorOf,
  busy,
  absorbed,
  ready: readyProp,
  cancels = 1,
  pickNotes = [],
  targetNote = null,
  onAfb,
  onAfbExtra,
  afbEditable = () => true,
  onRoll,
  rollEditable = () => true,
  canDecide = () => true,
  onAuto,
  onClearMarks,
  canSustainNow = false,
  onSustainNow,
  onConfirmAssign,
  onClose,
  onAnnounce,
  onRetreat,
  systemLabel,
  rolling,
  onHold,
  decisionsPending = false,
  reactionLabel = null,
}: {
  /** Przypisanie dodatkowych kości AFB strony (klucz strony walki). */
  onAfbExtra?: (side: string, picks: ExtraDicePicks) => void;
  /** Czy ten klient może ustawić kości strony (gra sieciowa: tylko własnej). */
  afbEditable?: (side: string) => boolean;
  /** ``side`` = strona, która trzyma rzut (brak = rzut obu stron, np. AFB). */
  onHold: (state: HoldState, side?: string) => void;
  /** Czekają decyzje graczy (np. Salvage Operations) - silnik nie zamknie walki (RULES.md 54.9). */
  decisionsPending?: boolean;
  /** Trwa pauza ochronna (RULES.md 54.10): etykieta okna, w którym gracze mogą reagować. */
  reactionLabel?: string | null;
  view: BattleView;
  /** What happens now or who everyone waits for; null = the result plate says it. */
  status: BattleStatus | null;
  nameOf: (key: string) => string;
  /** Alias koloru strony (ikony jednostek w podsumowaniu). */
  colorOf: (key: string) => string;
  busy: boolean;
  /** Trwa rzut kośćmi na stole (panel strat czeka, wynik w tacy ukryty). */
  rolling: boolean;
  absorbed: number;
  /** Znaczniki pokrywają wymagane trafienia (z regułą ostatniej tarczy przy ``cancels > 1``). */
  ready: boolean;
  /** Ile trafień anuluje tarcza strony przypisującej (Non-Euclidean Shielding: 2). */
  cancels?: number;
  /** Decyzje „wskaż okręt" (np. ofiara Assault Cannon) — po jednej na stronę, która decyduje. */
  pickNotes?: PickNote[];
  /** Wymuszony cel trafień przypisującego (Devotion: statek wskazany przez Yin). */
  targetNote?: string | null;
  onAfb: () => void;
  /** Rzut jednej strony (klucz frakcji) — każdy gracz klika własny. */
  onRoll: (side: string) => void;
  /** Czy ten klient może rzucić za stronę (gra sieciowa: tylko własną). */
  rollEditable?: (side: string) => boolean;
  /**
   * Whether this client decides for the side (network game: only its own). Announce, retreat
   * and hit-assignment controls are shown only to that side; the other one sees a waiting note.
   */
  canDecide?: (side: string) => boolean;
  onAuto: () => void;
  onClearMarks: () => void;
  /** Exactly one shield marked, hits not directed: that ship sustains now (Direct Hit window). */
  canSustainNow?: boolean;
  onSustainNow?: () => void;
  onConfirmAssign: () => void;
  onClose: () => void;
  onAnnounce: (announce: boolean) => void;
  /** ``ionStormToken`` = wybór wormholu przy Ion Storm (tylko gdy opcja ma ``ionStormChoice``). */
  onRetreat: (
    destination: string,
    ionStormToken?: boolean,
    cargo?: RetreatCargoPick[],
    tokenPool?: string,
  ) => void;
  systemLabel: (position: string) => string;
}) {
  const setDecisionNode = useBattleDecisionSlot((s) => s.setNode);
  const setHandledDecisions = useBattleDecisionSlot((s) => s.setHandled);
  // The notes drawn below with their own buttons: the panel leaves these decisions to them.
  const handled = view.resolving
    ? ""
    : pickNotes.filter((n) => n.mode !== "waiting").map((n) => n.key).join("|");
  useEffect(() => {
    setHandledDecisions(handled ? handled.split("|") : []);
  }, [handled, setHandledDecisions]);
  const attacker = view.attacker?.faction ?? "";
  const defender = view.defender?.faction ?? "";
  // Salwa jeszcze leci: żadnych akcji kolejnego kroku (nie zdradzają wyniku przed kośćmi).
  const step = view.resolving ? null : view.step;
  // Taca kości: ostatnia SALWA (wpis odwrotu nie ma rzutów).
  const last =
    [...view.log].reverse().find((e) => e.phase !== "RETREAT") ?? null;
  const announcing = view.announcing;
  const announceOptions = announcing
    ? (view.retreatOptions[announcing] ?? [])
    : [];
  const retreater = view.retreating[0] ?? null;
  const retreatOptions = retreater
    ? (view.retreatOptions[retreater] ?? [])
    : [];
  const retreatedEntries = Object.entries(view.retreated);
  const assigning = view.assigning;
  const required = assigning ? (view.required[assigning] ?? 0) : 0;
  const ready = assigning !== null && readyProp;
  const centerRef = useRef<HTMLDivElement>(null);
  const [moreBelow, scrollOn] = useMoreBelow(centerRef);
  useBannerClearance(centerRef);
  const assignCard = step === "ASSIGN" && assigning !== null && canDecide(assigning);
  // The sticky footer that carries the cue; without one the cue docks at the column's bottom.
  const footer = step === "DONE" || assignCard;
  const cue = moreBelow ? <ScrollCue onClick={scrollOn} /> : null;

  return (
    <div
      ref={centerRef}
      className={styles.center}
      data-rolling={rolling || undefined}
      data-more-below={moreBelow || undefined}
    >
      <div className={styles.roundBadge}>
        <small>
          {view.kind === "ground" ? "Ground combat" : "Space combat"}
        </small>
        <b>Round {view.round}</b>
      </div>

      {(view.step !== "DONE" || view.resolving) && <BattleTrack view={view} />}
      {status && <BattleStatusLine status={status} />}

      {/* Decisions of the players (DecisionCenter) are docked here, clear of both fleets. */}
      <div ref={setDecisionNode} className={styles.decisionSlot} />

      {view.nebula && (
        <p className={styles.notice}>
          Nebula: the defender adds +1 to each combat roll.
        </p>
      )}

      {!view.resolving && (
        <BattleRelicTools view={view} nameOf={nameOf} busy={busy} canDecide={canDecide} />
      )}

      {!view.resolving &&
        pickNotes.map((note) => (
          <div key={note.key} className={styles.actionCard} data-pick>
            <p>
              <b className={styles.pickTitle}>
                <IconTargetArrow size={15} aria-hidden="true" /> {note.title}
              </b>
              {note.chosen.length > 0 && (
                <>Chosen: {note.chosen.join(", ")}. </>
              )}
              {note.mode !== "waiting" && note.label && (
                <>
                  {note.mode === "you" ? "Your decision" : <><b>{note.who}</b> decides</>}
                  {" — "}
                  {note.label.toLowerCase()}: {pickHint(note)}.
                </>
              )}
              {note.mode !== "waiting" && !note.label && <>Confirm your choice.</>}
              {note.mode === "waiting" && (
                <>
                  Waiting for <b>{note.who}</b> to decide.
                </>
              )}
            </p>
            {note.mode !== "waiting" && (
              <div className={styles.assignBtns}>
                {note.onSkip && (
                  <button type="button" className={buttonClass("default", "lg")} disabled={busy} onClick={note.onSkip}>
                    Skip
                  </button>
                )}
                {note.onClear && (
                  <button type="button" className={buttonClass("default", "lg")} disabled={busy} onClick={note.onClear}>
                    Clear
                  </button>
                )}
                <button
                  type="button"
                  className={buttonClass("primary", "lg", styles.mainBtn)}
                  disabled={busy || !note.onConfirm}
                  onClick={note.onConfirm}
                >
                  Confirm
                </button>
              </div>
            )}
          </div>
        ))}

      {step === "AFB" && (
        <div className={styles.actionCard}>
          <p>
            Before the first round, units with <b>Anti-Fighter Barrage</b> fire
            at enemy fighters. Both sides roll at once; Sustain Damage cannot
            cancel these hits.
          </p>
          {onAfbExtra &&
            Object.entries(view.afbExtra ?? {})
              .filter(([side]) => afbEditable(side))
              .map(([side, sources]) => {
                const units = [view.attacker, view.defender].find((s) => s?.faction === side)?.units ?? [];
                const groups: ExtraDiceGroup[] = units
                  .filter((u) => u.afbHitsOn !== null)
                  .map((u) => ({ key: u.baseType, label: u.name, hitsOn: u.afbHitsOn ?? 10 }));
                return (
                  <div key={side} aria-label={`${nameOf(side)}: extra dice`}>
                    <small>{nameOf(side)}</small>
                    <ExtraDicePicker
                      sources={sources}
                      groups={groups}
                      value={Object.fromEntries(sources.map((s) => [s.key, s.pick]))}
                      onChange={(next) => onAfbExtra(side, next)}
                      disabled={busy}
                    />
                  </div>
                );
              })}
          {(canDecide(attacker) || canDecide(defender)) && (
            <HoldRollButton
              disabled={busy}
              onFire={onAfb}
              onHold={(s) => onHold(s)}
              className={buttonClass("primary", "lg", styles.mainBtn)}
            >
              <IconTargetArrow size={17} aria-hidden="true" /> Fire barrage
            </HoldRollButton>
          )}
        </div>
      )}

      {step === "ANNOUNCE" && announcing && (
        <div className={styles.actionCard} data-retreat>
          <p>
            <b>{nameOf(announcing)}</b> may announce a retreat. Ships still
            fight this round and withdraw after losses are assigned.
            {announcing === defender &&
              " If the defender retreats, the attacker cannot retreat this round."}
          </p>
          <p className={styles.retreatTargets}>
            Can withdraw to:{" "}
            {announceOptions.map((o) => systemLabel(o.position)).join(", ")}
          </p>
          {canDecide(announcing) && (
          <div className={styles.retreatBtns}>
            <button
              type="button"
              className={buttonClass("default", "lg")}
              disabled={busy}
              onClick={() => onAnnounce(false)}
            >
              <IconShield size={16} aria-hidden="true" /> Stand and fight
            </button>
            <button
              type="button"
              className={buttonClass("default", "lg")}
              disabled={busy}
              onClick={() => onAnnounce(true)}
            >
              <IconRun size={16} aria-hidden="true" /> Announce retreat
            </button>
          </div>
          )}
        </div>
      )}

      {step === "RETREAT" && retreater && canDecide(retreater) && (
        <RetreatCard
          key={`${retreater}:${view.round}`}
          name={nameOf(retreater)}
          faction={retreater}
          colorAlias={colorOf(retreater)}
          load={view.retreatLoad?.faction === retreater ? view.retreatLoad : null}
          options={retreatOptions}
          busy={busy}
          systemLabel={systemLabel}
          onRetreat={onRetreat}
        />
      )}

      {step === "ROLL" && view.retreating.length > 0 && (
        <p className={styles.retreatNote}>
          <IconRun size={14} aria-hidden="true" /> {nameOf(view.retreating[0])}{" "}
          will retreat after this round.
        </p>
      )}

      {step === "ROLL" && (
        <div className={styles.actionCard} data-roll>
          <p>
            Each player rolls their own dice — in any order, or both at once.
            A die at or above the unit's combat value is a hit.
          </p>
          <div className={styles.rollSides}>
            {[view.attacker, view.defender].map((side, i) =>
              side ? (
                <RollSide
                  key={side.faction}
                  side={side}
                  place={i === 0 ? "left" : "right"}
                  name={nameOf(side.faction)}
                  rolled={view.sideRolls?.[side.faction] ?? null}
                  editable={rollEditable(side.faction)}
                  busy={busy}
                  onRoll={() => onRoll(side.faction)}
                  onHold={(state) => onHold(state, side.faction)}
                />
              ) : null,
            )}
          </div>
          <small className={styles.holdHint}>
            Tap to roll · hold to shake the dice, release to throw
          </small>
        </div>
      )}

      {/* Sticky at the column's bottom (T-0436, N1): dice tools and offers above it scroll, the
          hit count and Auto / Clear / Confirm losses stay in view. */}
      {assignCard && assigning && (
        <div className={styles.actionCard} data-assign role="group" aria-label="Assign hits">
          {cue}
          <p>
            <b>{nameOf(assigning)}</b> covers <b>{required}</b> hit
            {required === 1 ? "" : "s"}. Click your{" "}
            {view.kind === "ground" ? "units" : "ships"}:{" "}
            <span className={styles.legendShield}>shield</span> = Sustain Damage
            (cancels {cancels === 1 ? "a hit" : `${cancels} hits`}),{" "}
            <span className={styles.legendSkull}>skull</span> = destroyed.
          </p>
          {targetNote && (
            <p className={styles.notice} data-target-note>
              <IconTargetArrow size={15} aria-hidden="true" /> {targetNote}
            </p>
          )}
          <div className={styles.assignMeter} data-ready={ready || undefined}>
            <span
              style={{
                width: `${required ? (absorbed / required) * 100 : 0}%`,
              }}
            />
            <b>
              {absorbed} / {required}
            </b>
          </div>
          <div className={styles.assignBtns} {...tutorialTarget("battle-assign")}>
            <AutoButton disabled={busy} onClick={onAuto} className={styles.autoBtn} />
            <button
              type="button"
              className={buttonClass("default", "lg")}
              disabled={busy || absorbed === 0}
              onClick={onClearMarks}
            >
              Clear
            </button>
            <button
              type="button"
              className={buttonClass("primary", "lg", styles.mainBtn)}
              disabled={busy || !ready}
              onClick={onConfirmAssign}
            >
              <IconCheck size={16} aria-hidden="true" /> Confirm losses
            </button>
            {onSustainNow && !targetNote && canSustainNow && (
              <button
                type="button"
                className={buttonClass("default", "lg", styles.sustainNowBtn)}
                disabled={busy}
                onClick={onSustainNow}
                title="Use this ship's Sustain Damage now - the other hits are assigned after reactions (Direct Hit)"
              >
                <IconShield size={16} aria-hidden="true" /> Sustain now
              </button>
            )}
          </div>
        </div>
      )}

      {step === "DONE" && (
        <div className={styles.result} data-outcome={view.outcome ?? undefined}>
          {view.outcome === "winner" && view.winner ? (
            <>
              <IconTrophy size={34} aria-hidden="true" />
              <small>Victory</small>
              <b data-side={view.winner === attacker ? "left" : "right"}>{nameOf(view.winner)}</b>
              <span>
                {retreatedEntries.length > 0
                  ? "holds the system"
                  : `wins the ${view.kind === "ground" ? "ground" : "space"} combat`}
              </span>
              {retreatedEntries.map(([key, pos]) => (
                <span key={key} className={styles.retreatResult}>
                  <IconArrowBackUp size={14} aria-hidden="true" /> {nameOf(key)}{" "}
                  withdrew to {systemLabel(pos)}
                </span>
              ))}
            </>
          ) : (
            <>
              <IconFlag size={34} aria-hidden="true" />
              <b>Draw</b>
              <span>No units remain on either side</span>
            </>
          )}
          <BattleSummary
            view={view}
            nameOf={nameOf}
            colorOf={colorOf}
            where={
              (view.kind === "ground" && view.planet
                ? getPlanetData(view.planet)?.name
                : undefined) ?? systemLabel(view.position ?? "")
            }
          />
          {/* Opaque sticky footer (T-0436, item 4): the summary scrolls above it, never under it. */}
          <div className={styles.closeBar}>
            {cue}
            <button
              type="button"
              className={buttonClass("primary", "lg", styles.mainBtn)}
              disabled={busy || decisionsPending || Boolean(reactionLabel)}
              onClick={onClose}
              title={
                decisionsPending
                  ? "Players still have decisions from this combat - see Decisions"
                  : "Closing the battle ends the “after the combat” timing window"
              }
            >
              Close battle
            </button>
            {/* The status line above names the players; these are the fallback without it. */}
            {!status && decisionsPending && (
              <span>Waiting for decisions from this combat (see Decisions)</span>
            )}
            {!status && !decisionsPending && reactionLabel && (
              <span>Players may react ({reactionLabel}) - up to 10 seconds</span>
            )}
          </div>
        </div>
      )}

      {last && step !== "DONE" && !view.sideRolls?.[attacker] && !view.sideRolls?.[defender] && (
        <LastVolley
          entry={last}
          attacker={attacker}
          defender={defender}
          nameOf={nameOf}
          rolling={rolling}
        />
      )}

      {!footer && cue && <div className={styles.cueDock}>{cue}</div>}
    </div>
  );
}
