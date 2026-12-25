import { useEffect, useRef, useState, type CSSProperties, type ReactNode } from "react";
import { IconPlayerTrackNext } from "@tabler/icons-react";
import { ESCAPE_PRIORITY, useEscapeLayer } from "@/ds";
import { useActivityFeed, type ActivityPlayer } from "@/api/useBoardEditor";
import { useNetworkMe } from "@/domains/network/useNetworkMe";
import { useDiceStage } from "@/domains/dice/diceStage";
import { lookupCardLore } from "@/entities/lore/lookupLore";
import { getFactionLore } from "@/entities/lore/factionLore";
import { attribution, quoted } from "@/entities/lore/typography";
import { getLeaderById } from "@/entities/lookup/leaders";
import { breakthroughs } from "@/entities/data/breakthroughs";
import { getBreakthroughData } from "@/entities/lookup/breakthroughs";
import { assetUrl } from "@/shared/assets/resolveAsset";
import { TimingText } from "@/shared/rulesText/TimingText";
import { CircularFactionIcon } from "@/shared/ui/CircularFactionIcon";
import { seatColorStyle } from "@/domains/game-shell/components/FactionsInGame/seatColor";
import { useFactions, type FactionInfo } from "@/api/useNewGame";
import { FactionPortraitLayer } from "@/domains/setup/FactionBackdrop";
import { useMotionPolicy } from "@/shared/motion/motionPolicy";
import { useParams } from "react-router-dom";
import { DEFAULT_GAME_ID } from "@/config";
import { useGameState } from "@/api/useGameState";
import { useDiceGate } from "@/domains/dice/diceGate";
import {
  STELLAR_CONVERTER,
  VOID_TETHER,
  keyMomentCaption,
  momentsForEntry,
  signatureMapUnits,
  type KeyMoment,
  type SignatureUnits,
} from "./keyMoments";
import {
  CRIMSON_BOARD_FX,
  ENCORE_BOARD_FX,
  HERO_BOARD_FX,
  RELIC_BOARD_FX,
  DIVE_BOARD_FX,
  OBSIDIAN_BOARD_FX,
  ORCHESTRA_SCENE_MS,
  RALNEL_BOARD_FX,
  TETHER_BOARD_FX,
  TIDE_BOARD_FX,
  TOKEN_BOARD_FX,
  coversForQueue,
  heldSupernovasFor,
  useHeroFx,
  veiledPlanetsForQueue,
} from "./heroBoardFx";
import { heroBattleRecipe, heroMapUnits } from "./heroBattleFx";
import { getPlanetData } from "@/entities/lookup/planets";
import {
  signatureRecipe,
  surfaceRecipe,
  isBattleRecipe,
  type SignatureFx,
} from "./signatureFx";
import type { SignatureRecipe } from "./signatureFx";
import { CardSignature } from "./CardSignature";
import { useBattleSignatureFx } from "@/domains/battle/battleSignatureStore";
import { getRelicData } from "@/entities/lookup/relics";
import { wormholeTokenImage, wormholeTokenName } from "@/entities/lookup/wormholeTokens";
import styles from "./KeyMomentStage.module.css";

/** Czas sceny (ms) bez wygaszania. */
const DURATION: Record<KeyMoment["kind"], number> = {
  hero: 5600,
  fracture: 5200,
  breakthrough: 7000, // enough to read the whole ability text (T-0105)
  custodians: 4200,
  converter: 0, // bez sceny portretu: od razu efekt na planszy
  wormhole: 0, // Creuss wormhole token: board effect only
  tether: 0, // Empyrean Void Tether: board effect only
  tide: 0, // Deepwrought Oceanbound: board effect only
  dive: 0, // Eanautic: board effect only
  crimson: 0, // Crimson Rebellion (breaches, Sever): board effect only
  ralnel: 0, // Ral Nel (Survival Instinct, Last Dispatch): board effect only
  obsidian: 0, // The Blade's Orchestra sets its own length in `durationOf`
  signature: 0, // Faction signature (RULES.md 64.5): board effect only, no scene
};
/** Wygaszanie sceny (zgodne z CSS `.leaving`). */
const LEAVE_MS = 450;
/** The Blade's Orchestra portrait scene (`ORCHESTRA_SCENE_MS`, the CSS keeps the same clock). */
const OBSIDIAN_SCENE_MS = ORCHESTRA_SCENE_MS;
/** Rzut d10 (np. na wejście Fracture) najpierw ląduje i chwilę widać wynik. */
const DICE_READ_MS = 1400;
/** Rzut z `gameState.tableRoll` startuje chwilę po wpisie feedu — dajemy mu czas pojawić się. */
const DICE_GRACE_MS = 600;
/** Nie czekamy na kości dłużej niż tyle. */
const DICE_MAX_WAIT_MS = 7000;
/** Tier B (and the "Short" setting) never holds the board longer than this. */
const MICRO_MS = 1200;
/**
 * A hero that plays AFTER its decision (`HeroFxRecipe.after`): the game state with the opened
 * production may arrive a moment after the feed entry - this long we look for it before
 * deciding there is none and playing at once.
 */
const DEFER_GRACE_MS = 900;
/** While deferred, how often the stage checks whether the decision has closed. */
const DEFER_POLL_MS = 250;

/**
 * React key of one moment's scene (T-0516): unique per moment, not just per entry. Two heroes
 * purged at the end of a round (Ahk-Syl Siven + Darktalon Treilla, T-0302) share one entry
 * `seq` and the `hero` kind, so a `seq-kind` key would make React reuse the first hero's scene
 * DOM node for the second — its entry animations would not restart and the second purge would
 * pass without its scene. The kind's own identity (the hero, the breakthrough, the planet…)
 * is part of the key; the same moment always yields the same key.
 */
export function momentSceneKey(moment: KeyMoment): string {
  const id =
    moment.kind === "hero"
      ? moment.leaderId
      : moment.kind === "breakthrough"
        ? (moment.breakthroughId ?? "")
        : moment.kind === "converter"
          ? moment.planet
          : moment.kind === "wormhole"
            ? `${moment.token}@${moment.position}`
            : moment.kind === "tether"
              ? `${moment.a}-${moment.b}`
              : moment.kind === "tide"
                ? `${moment.card ?? ""}@${moment.position}`
                : moment.kind === "dive"
                  ? `${moment.from}-${moment.to}`
                  : moment.kind === "crimson" || moment.kind === "ralnel" || moment.kind === "obsidian"
                    ? `${moment.fx}@${moment.position}`
                    : moment.kind === "signature"
                      ? moment.ability
                      : moment.kind === "fracture"
                        ? (moment.via ?? "")
                        : ""; // custodians: the player below is the identity
  return `${moment.seq}-${moment.kind}-${moment.player ?? ""}-${id}`;
}

/**
 * Tier B and "Short": the mark stays, the scene around it goes - no dim, no sweep, no shadows,
 * at most {@link MICRO_MS}. Nothing here blocks input; the moment is a notification, not a cut.
 * Works for both surfaces (map recipes and in-battle ones, RULES.md 64.5).
 */
function microRecipe<T extends SignatureRecipe>(recipe: T): T {
  const ms = Math.min(recipe.ms, MICRO_MS);
  // The glyphs run on a clock scaled to `ms` (shared/ui/SignatureMarks), so the sounds follow
  // the same compression and still land on their beats.
  const scale = recipe.ms > 0 ? ms / recipe.ms : 1;
  return {
    ...recipe,
    dim: undefined,
    sweep: undefined,
    shadows: undefined,
    quake: undefined,
    sounds: recipe.sounds?.map((sound) => ({ ...sound, at: Math.round(sound.at * scale) })),
    ms,
  } as T;
}

const isHero = (id: string) => getLeaderById(id)?.type === "hero";

/** Board outcomes have their own recipes and always wait for the map to be visible. */
function signatureFor(m: KeyMoment): SignatureFx | undefined {
  if (m.kind !== "signature") return undefined;
  return m.boardMark
    ? { tier: "A", recipe: ENCORE_BOARD_FX[m.boardMark], afterBattle: true }
    : signatureRecipe(m.ability, m.detail);
}
const playsAfterBattle = (m: KeyMoment) => signatureFor(m)?.afterBattle === true;

/** Everything every note of one signature says was placed, summed by base type (a battle mark
 *  shows one unit; Indoctrination's note carries one). */
function mergedUnits(units: SignatureUnits[] | undefined): Record<string, number> | null {
  if (!units?.length) return null;
  const total: Record<string, number> = {};
  for (const entry of units) {
    for (const [baseType, count] of Object.entries(entry.units)) {
      total[baseType] = (total[baseType] ?? 0) + count;
    }
  }
  return total;
}

function diceBusyUntil(): number {
  const roll = useDiceStage.getState().roll;
  return roll ? roll.id + roll.diceMs + DICE_READ_MS : 0;
}

function nameOf(p: ActivityPlayer | undefined, id: string | null): string {
  if (!id) return "";
  return p?.display_name.trim() || p?.faction || id;
}

/** Podpis „kto” — ikona frakcji + nazwa gracza (ten sam chip frakcji co w feedzie). */
function Who({ player, id, prefix }: { player: ActivityPlayer | undefined; id: string | null; prefix?: string }) {
  if (!id) return null;
  return (
    <span className={styles.who}>
      {player?.faction && <CircularFactionIcon faction={player.faction} size={26} />}
      <span>
        {prefix && <small>{prefix} </small>}
        {nameOf(player, id)}
      </span>
    </span>
  );
}

function HeroScene({ moment, player }: { moment: Extract<KeyMoment, { kind: "hero" }>; player: ActivityPlayer | undefined }) {
  const leader = getLeaderById(moment.leaderId);
  const caption = keyMomentCaption(moment, {
    leaderName: (id) => getLeaderById(id)?.name ?? id,
  });
  const { data: factions } = useFactions();
  // Portret frakcji ze sceny wyboru frakcji (ten sam komponent i kadr co ekran zwycięstwa):
  // postać przy lewej i dolnej krawędzi, tekst zaczyna się przy prawej krawędzi sylwetki.
  const factionId = player?.faction ?? leader?.faction ?? "";
  const faction =
    factions?.find((f) => f.id === factionId) ??
    ({ id: factionId, leaders: [moment.leaderId] } as unknown as FactionInfo);
  const [figureCx, setFigureCx] = useState<number | null>(null);
  // The scene always prints the header window with its colon ("At any time:"), as it always has.
  const abilityWindow = leader?.abilityWindow?.trim();
  const timing = abilityWindow
    ? abilityWindow.endsWith(":")
      ? abilityWindow
      : `${abilityWindow}:`
    : null;
  return (
    <>
      <div className={styles.heroGlow} />
      <div
        className={styles.heroPortraitZone}
        style={figureCx !== null ? ({ "--figure-cx": `${figureCx}px` } as CSSProperties) : undefined}
      >
        {factionId && <FactionPortraitLayer faction={faction} onFigureCenter={setFigureCx} softEdge />}
      </div>
      <div
        className={styles.heroCopy}
        style={figureCx !== null ? ({ "--figure-cx": `${figureCx}px` } as CSSProperties) : undefined}
      >
        <span className={styles.eyebrow}>{caption.eyebrow}</span>
        <h2 className={styles.heroName}>{leader?.name ?? moment.leaderId}</h2>
        {leader?.title && <span className={styles.heroTitle}>{leader.title}</span>}
        <span className={styles.rule} />
        {leader?.abilityName && <span className={styles.ability}>{leader.abilityName}</span>}
        {leader?.abilityText && (
          <p className={styles.abilityText}>
            <TimingText timing={timing} text={leader.abilityText} />
          </p>
        )}
        {lookupCardLore("leader", moment.leaderId) && (
          <p className={styles.heroLore}>{lookupCardLore("leader", moment.leaderId)}</p>
        )}
        <Who player={player} id={moment.player} />
      </div>
    </>
  );
}

/** Lore quote of a faction without its quotation marks, and its author. */
function factionQuote(id: string) {
  const lore = getFactionLore(id);
  const quote = lore?.quote?.trim().replace(/^["“”„«»]+|["“”„«»]+$/g, "").trim();
  const author = lore?.quoteAuthor?.trim().replace(/^[—–-]\s*/, "");
  return quote ? `${quoted(quote)}${author ? ` ${attribution(author)}` : ""}` : null;
}

/**
 * The scene's strings (viewBox 0 0 100 100): from the figure off the right edge, one per puppet,
 * all above the copy so no line crosses the text.
 */
function sceneStrings(count: number) {
  const n = Math.max(0, Math.floor(count));
  return Array.from({ length: n }, (_, k) => {
    const y = n > 1 ? 8 + (k * 12) / (n - 1) : 14;
    return { slack: `M 32 30 Q 66 32 100 ${y}`, taut: `M 32 30 L 100 ${y}` };
  });
}

/**
 * The Blade's Orchestra (RULES.md 62.30) - the faction's turning point, in the same three beats as
 * the board (`ORCHESTRA_BEATS`, here on a 6000 ms clock; source: the card text and
 * `cardLore.ts` bladesorchestra "every cut falls in rhythm"):
 * 1. the Firmament portrait (violet galaxy behind the cloaked founders) turns over like a card -
 *    edge-on at 2000 ms the Obsidian portrait (the same figures before a burning vortex) and copy
 *    come up, landing heavily at 2400 ms;
 * 2. the revealed plot cards (`moment.plots`) turn face up in the copy, one after another;
 * 3. one string per puppet runs from the figure off-stage, they snap taut and a single blade
 *    stroke cuts them all on the same beat (4800 ms).
 * Everything is CSS on one clock (no timers), so `/dev/fx` can freeze any frame. `still` (reduced
 * motion) shows only the final picture: the Obsidian portrait and copy with the cards face up.
 */
export function ObsidianScene({
  moment,
  player,
  still = false,
}: {
  moment: Extract<KeyMoment, { kind: "obsidian" }>;
  player: ActivityPlayer | undefined;
  still?: boolean;
}) {
  const { data: factions } = useFactions();
  const fromId = moment.from ?? "firmament";
  const toId = moment.to ?? "obsidian";
  const factionOf = (id: string) =>
    factions?.find((f) => f.id === id) ?? ({ id, leaders: [] } as unknown as FactionInfo);
  const [figureCx, setFigureCx] = useState<number | null>(null);
  const frame = figureCx !== null ? ({ "--figure-cx": `${figureCx}px` } as CSSProperties) : undefined;
  const plots = Math.max(0, moment.plots ?? 0);
  const strings = still ? [] : sceneStrings(moment.puppets.length);
  const fromQuote = factionQuote(fromId);
  const toQuote = factionQuote(toId);
  return (
    <div className={styles.obsidianScene} data-static={still || undefined}>
      <div className={styles.obsidianGlow} />
      <div className={styles.obsidianPortraitZone} style={frame}>
        {/* The Obsidian side (measured for the copy's left edge) comes up as the portrait turns. */}
        <div className={styles.obsidianTo}>
          <FactionPortraitLayer faction={factionOf(toId)} onFigureCenter={setFigureCx} softEdge />
        </div>
        {!still && (
          <div className={styles.obsidianFrom}>
            <FactionPortraitLayer faction={factionOf(fromId)} softEdge />
          </div>
        )}
      </div>
      {strings.length > 0 && (
        <svg
          className={styles.obsidianStrings}
          viewBox="0 0 100 100"
          preserveAspectRatio="none"
          aria-hidden="true"
          data-strings={strings.length}
        >
          {strings.map((s, k) => (
            <g key={k}>
              <path className={styles.obsidianSlack} d={s.slack} vectorEffect="non-scaling-stroke" />
              <path className={styles.obsidianTaut} d={s.taut} vectorEffect="non-scaling-stroke" />
            </g>
          ))}
          {/* One stroke cuts every string at once (grows from its top end). */}
          <path className={styles.obsidianSlash} d="M 84 2 L 76 30" vectorEffect="non-scaling-stroke" />
        </svg>
      )}
      <div className={styles.heroCopy} style={frame}>
        <div className={styles.obsidianCopyStack}>
          {!still && (
            <div className={styles.obsidianCopyFrom} aria-hidden="true">
              <span className={styles.eyebrow}>Puppets of the Blade</span>
              <h2 className={styles.heroName}>The Firmament</h2>
              <span className={styles.heroTitle}>No More Emperors</span>
              <span className={styles.rule} />
              <span className={styles.ability}>Purge the Firmament</span>
              <p className={styles.abilityText}>
                Purge The Firmament's faction sheet, leaders, planet cards, and promissory note. Then,
                gain all of the faction components for The Obsidian.
              </p>
              {fromQuote && <p className={styles.heroLore}>{fromQuote}</p>}
            </div>
          )}
          <div className={styles.obsidianCopyTo}>
            <span className={styles.eyebrow}>The Blade's Orchestra</span>
            <h2 className={styles.heroName}>The Obsidian</h2>
            <span className={styles.heroTitle}>The Blade Revealed</span>
            <span className={styles.rule} />
            <span className={styles.ability}>Every puppet, revealed</span>
            <p className={styles.abilityText}>
              Every plot card in play is revealed. Each player with a token on a revealed plot is a
              puppet of the Obsidian.
            </p>
            {plots > 0 && (
              <div
                className={styles.obsidianPlots}
                role="img"
                aria-label={`${plots} plot card${plots > 1 ? "s" : ""} revealed`}
              >
                {Array.from({ length: plots }, (_, k) => (
                  <span
                    key={k}
                    className={styles.obsidianPlot}
                    style={{ "--k": Math.min(k * 200, (800 * k) / Math.max(1, plots - 1)) } as CSSProperties}
                  >
                    <span className={styles.obsidianPlotBack} />
                    <span className={styles.obsidianPlotFace} />
                  </span>
                ))}
              </div>
            )}
            {toQuote && <p className={styles.heroLore}>{toQuote}</p>}
          </div>
        </div>
        <Who player={player} id={moment.player} />
      </div>
    </div>
  );
}

/**
 * `/dev/fx`: The Blade's Orchestra portrait scene without a game - the same full-screen stage,
 * letterbox and scene the game shows, for a made-up moment (`puppets` home positions, `plots`).
 */
export function ObsidianScenePreview({
  puppets,
  plots,
  still = false,
}: {
  puppets: string[];
  plots: number;
  still?: boolean;
}) {
  const moment: Extract<KeyMoment, { kind: "obsidian" }> = {
    kind: "obsidian",
    seq: 0,
    player: null,
    fx: "orchestra",
    position: "",
    puppets,
    plots,
    from: "firmament",
    to: "obsidian",
  };
  return (
    <div className={styles.stage} data-kind="obsidian" data-preview role="region" aria-label="Portrait scene">
      <div className={styles.letterbox} data-top />
      <div className={styles.letterbox} />
      <div className={styles.scene}>
        <ObsidianScene moment={moment} player={undefined} still={still} />
      </div>
    </div>
  );
}

/** Scena (ms) — the Obsidian flip has its own portrait scene, other board moments have none. */
function durationOf(moment: KeyMoment): number {
  if (moment.kind === "obsidian" && moment.fx === "orchestra") return OBSIDIAN_SCENE_MS;
  return DURATION[moment.kind];
}

/** Szczelina przez cały ekran (łamana) — rysowana kreską, z poświatą. */
const RIFT_PATH =
  "M -20 340 L 140 318 L 230 372 L 360 300 L 470 352 L 560 262 L 650 330 L 760 286 L 850 352 L 980 296 L 1080 344 L 1220 300";

/** Al'raith's tear: a jagged seam from the top of the screen to the bottom, through the eye. */
const ALRAITH_TEAR =
  "M 600 -20 L 584 90 L 618 170 L 590 250 L 612 320 L 586 400 L 620 470 L 592 560 L 606 660";

/**
 * The Fracture opened by Al'raith Ix Ianovar (`cabalbt`, T-0147) - no die, its own scene. Source: the
 * card flavour (`cardLore.ts` "cabalbt"): "Long before the violet tear split the sky above Acheron,
 * every long-range transponder in the sector began broadcasting a low, grinding static ... call it
 * Al'Raith Ix Ianovar." Transponder static rolls over the screen around the Cabal's eye ring
 * (`assets/factions/cabal.png`), then a violet tear splits the sky top to bottom through the eye -
 * not the generic crack across the screen that follows a roll.
 */
function AlraithFractureScene({ moment, player }: { moment: Extract<KeyMoment, { kind: "fracture" }>; player: ActivityPlayer | undefined }) {
  const caption = keyMomentCaption(moment);
  return (
    <>
      <div className={styles.alraithStatic} data-part="static">
        {Array.from({ length: 9 }, (_, i) => (
          <i key={i} style={{ "--i": i } as CSSProperties} />
        ))}
      </div>
      <div className={styles.alraithEye} data-part="eye" />
      <div className={styles.riftFlash} />
      <svg className={styles.rift} viewBox="0 0 1200 640" preserveAspectRatio="none" aria-hidden="true">
        <path className={styles.riftGlow} d={ALRAITH_TEAR} />
        <path className={styles.riftCore} d={ALRAITH_TEAR} />
      </svg>
      <div className={styles.centerCopy}>
        <span className={styles.eyebrow}>{caption.eyebrow}</span>
        <h2 className={styles.fractureTitle} data-text="The Fracture">
          {caption.title}
        </h2>
        <span className={styles.subline}>{caption.detail}</span>
        <Who player={player} id={moment.player} prefix="Opened by" />
      </div>
    </>
  );
}

export function FractureScene({ moment, player }: { moment: Extract<KeyMoment, { kind: "fracture" }>; player: ActivityPlayer | undefined }) {
  if (moment.via) return <AlraithFractureScene moment={moment} player={player} />;
  const caption = keyMomentCaption(moment);
  return (
    <>
      <div className={styles.riftFlash} />
      <svg className={styles.rift} viewBox="0 0 1200 640" preserveAspectRatio="none" aria-hidden="true">
        <path className={styles.riftGlow} d={RIFT_PATH} />
        <path className={styles.riftCore} d={RIFT_PATH} />
      </svg>
      <div className={styles.shards}>
        {Array.from({ length: 14 }, (_, i) => (
          <i key={i} style={{ "--i": i } as CSSProperties} />
        ))}
      </div>
      <div className={styles.centerCopy}>
        <span className={styles.eyebrow}>{caption.eyebrow}</span>
        <h2 className={styles.fractureTitle} data-text="The Fracture">
          {caption.title}
        </h2>
        <span className={styles.subline}>{caption.detail}</span>
        <Who player={player} id={moment.player} prefix="Opened by" />
      </div>
    </>
  );
}

/** The gained breakthrough, named by the fact's card id; old entries fall back to the faction. */
export function BreakthroughScene({ moment, player }: { moment: Extract<KeyMoment, { kind: "breakthrough" }>; player: ActivityPlayer | undefined }) {
  const bt =
    (moment.breakthroughId ? getBreakthroughData(moment.breakthroughId) : undefined) ??
    breakthroughs.find((b) => b.faction === player?.faction);
  const caption = keyMomentCaption(moment, {
    breakthroughName: () => bt?.displayName ?? bt?.name ?? null,
  });
  return (
    <>
      <div className={styles.rings}>
        <i />
        <i />
        <i />
      </div>
      <div className={styles.centerCopy}>
        <span className={styles.eyebrow}>{caption.eyebrow}</span>
        <h2 className={styles.centerTitle}>{caption.title}</h2>
        {bt?.text && (
          <p className={styles.abilityText} data-center data-full>
            {bt.text}
          </p>
        )}
        <Who player={player} id={moment.player} />
      </div>
    </>
  );
}

function CustodiansScene({ moment, player }: { moment: Extract<KeyMoment, { kind: "custodians" }>; player: ActivityPlayer | undefined }) {
  const caption = keyMomentCaption(moment);
  return (
    <>
      <div className={styles.rings} data-gold>
        <i />
        <i />
      </div>
      <div className={styles.centerCopy}>
        <img className={styles.token} src={assetUrl("/tokens/token_custodianvp.png")} alt="" />
        <span className={styles.eyebrow}>{caption.eyebrow}</span>
        <h2 className={styles.centerTitle}>{caption.title}</h2>
        <span className={styles.subline}>{caption.detail}</span>
        <Who player={player} id={moment.player} />
      </div>
    </>
  );
}

/**
 * Stellar Converter nie ma sceny portretu — efekt gra na planszy, a u góry ekranu wisi podpis:
 * nazwa reliktu, zniszczona planeta i kto go użył (bez przyciemniania ekranu, nieklikalny).
 */
function ConverterCaption({ moment, player }: { moment: Extract<KeyMoment, { kind: "converter" }>; player: ActivityPlayer | undefined }) {
  const relic = getRelicData(STELLAR_CONVERTER);
  const caption = keyMomentCaption(moment, {
    planetName: (id) => getPlanetData(id)?.name ?? id,
    relicName: relic?.name,
  });
  return (
    <div
      className={styles.boardCaption}
      style={player?.color ? seatColorStyle(player.color) : undefined}
      role="status"
      aria-live="polite"
    >
      <span className={styles.eyebrow}>{caption.eyebrow}</span>
      <h2 className={styles.captionTitle}>{caption.title}</h2>
      <span className={styles.subline}>{caption.detail}</span>
      <Who player={player} id={moment.player} />
    </div>
  );
}

/**
 * Creuss wormhole token (RULES.md 62.19): no portrait scene — the vortex opens on the board and
 * a small caption names the token (image from the token data) and who placed or moved it.
 */
function WormholeCaption({ moment, player }: { moment: Extract<KeyMoment, { kind: "wormhole" }>; player: ActivityPlayer | undefined }) {
  const image = wormholeTokenImage(moment.token);
  // A unit's wormhole (Hil Colish's delta) is not a token: "Delta wormhole", moving with the ship.
  // The caption words (incl. that distinction) come from `keyMomentCaption`.
  const caption = keyMomentCaption(moment, { wormholeName: wormholeTokenName });
  return (
    <div
      className={styles.boardCaption}
      style={player?.color ? seatColorStyle(player.color) : undefined}
      role="status"
      aria-live="polite"
    >
      <span className={styles.eyebrow}>{caption.eyebrow}</span>
      <h2 className={styles.captionTitle}>
        {image && <img src={assetUrl(image)} alt="" width={28} height={28} style={{ verticalAlign: "middle", marginRight: 8 }} />}
        {caption.title}
      </h2>
      <span className={styles.subline}>{caption.detail}</span>
      <Who player={player} id={moment.player} />
    </div>
  );
}

/**
 * Empyrean Void Tether (RULES.md 62.20): no portrait scene — the seam seals the border on the
 * board and a small caption names the token and who placed or moved it.
 */
function TetherCaption({ moment, player }: { moment: Extract<KeyMoment, { kind: "tether" }>; player: ActivityPlayer | undefined }) {
  const caption = keyMomentCaption(moment);
  return (
    <div
      className={styles.boardCaption}
      style={player?.color ? seatColorStyle(player.color) : undefined}
      role="status"
      aria-live="polite"
    >
      <span className={styles.eyebrow}>{caption.eyebrow}</span>
      <h2 className={styles.captionTitle}>
        <img src={assetUrl("/borders/void_tether.png")} alt="" width={28} height={28} style={{ verticalAlign: "middle", marginRight: 8 }} />
        {caption.title}
      </h2>
      <span className={styles.subline}>{caption.detail}</span>
      <Who player={player} id={moment.player} />
    </div>
  );
}

/** Crimson Rebellion (RULES.md 62.28): board effect with a small caption. */
function CrimsonCaption({
  moment,
  player,
}: {
  moment: Extract<KeyMoment, { kind: "crimson" }>;
  player: ActivityPlayer | undefined;
}) {
  const caption = keyMomentCaption(moment);
  return (
    <div
      className={styles.boardCaption}
      style={player?.color ? seatColorStyle(player.color) : undefined}
      role="status"
      aria-live="polite"
    >
      <span className={styles.eyebrow}>{caption.eyebrow}</span>
      <h2 className={styles.captionTitle}>
        {caption.title}
        {moment.count > 1 ? ` × ${moment.count}` : ""}
      </h2>
      <span className={styles.subline}>{caption.detail}</span>
      <Who player={player} id={moment.player} />
    </div>
  );
}

/** Ral Nel Consortium (RULES.md 62.29): board effect with a small caption. */
function RalNelCaption({
  moment,
  player,
}: {
  moment: Extract<KeyMoment, { kind: "ralnel" }>;
  player: ActivityPlayer | undefined;
}) {
  const caption = keyMomentCaption(moment);
  return (
    <div
      className={styles.boardCaption}
      style={player?.color ? seatColorStyle(player.color) : undefined}
      role="status"
      aria-live="polite"
    >
      <span className={styles.eyebrow}>{caption.eyebrow}</span>
      <h2 className={styles.captionTitle}>
        {caption.title}
        {moment.count > 1 ? ` × ${moment.count}` : ""}
      </h2>
      <span className={styles.subline}>{caption.detail}</span>
      <Who player={player} id={moment.player} />
    </div>
  );
}

/** The Obsidian (RULES.md 62.30): board effect with a small caption. */
function ObsidianCaption({
  moment,
  player,
}: {
  moment: Extract<KeyMoment, { kind: "obsidian" }>;
  player: ActivityPlayer | undefined;
}) {
  const caption = keyMomentCaption(moment);
  return (
    <div
      className={styles.boardCaption}
      style={player?.color ? seatColorStyle(player.color) : undefined}
      role="status"
      aria-live="polite"
    >
      <span className={styles.eyebrow}>{caption.eyebrow}</span>
      <h2 className={styles.captionTitle}>{caption.title}</h2>
      <span className={styles.subline}>{caption.detail}</span>
      <Who player={player} id={moment.player} />
    </div>
  );
}

/** Deepwrought Oceanbound / Eanautic (RULES.md 62.26): board effect with a small caption. */
function OceanCaption({ moment, player }: { moment: Extract<KeyMoment, { kind: "tide" | "dive" }>; player: ActivityPlayer | undefined }) {
  const caption = keyMomentCaption(moment, {
    planetName: (id) => getPlanetData(id)?.name ?? id,
  });
  return (
    <div
      className={styles.boardCaption}
      style={player?.color ? seatColorStyle(player.color) : undefined}
      role="status"
      aria-live="polite"
    >
      <span className={styles.eyebrow}>{caption.eyebrow}</span>
      <h2 className={styles.captionTitle}>{caption.title}</h2>
      <span className={styles.subline}>{caption.detail}</span>
      <Who player={player} id={moment.player} />
    </div>
  );
}

/**
 * Kluczowe momenty gry (RULES.md 64): użycie bohatera, wejście The Fracture, zdobyty przełom,
 * zdjęcie żetonu Custodians. Każdy NOWY wpis feedu Activity z takim faktem odtwarza krótką
 * scenę u WSZYSTKICH graczy (także u sprawcy). Sceny idą w kolejce; „Skip” / Esc ją pomija.
 * Warstwa nie blokuje planszy (`pointer-events: none` poza przyciskiem). `adminFastMode` wyłącza.
 */
export function KeyMomentStage() {
  const { data: feed } = useActivityFeed();
  const { data: me } = useNetworkMe();
  // Setting "Faction animations" (RULES.md 64.5): `off` drops signatures, `short` plays them
  // as tier-B marks. Fast mode already forces `off`; OS reduced motion does the same as `short`.
  const { reduced, fast: adminFastMode, factionFx } = useMotionPolicy();
  const seen = useRef<number | null>(null);
  const [queue, setQueue] = useState<KeyMoment[]>([]);
  /** Map and card signatures kept until the battle window closes (`SignatureFx.afterBattle`). */
  const [parked, setParked] = useState<KeyMoment[]>([]);
  const [payments, setPayments] = useState<Extract<KeyMoment, { kind: "signature" }>[]>([]);
  const settledPayment = useRef(0);
  // wait -> on (scena) -> leaving (wygaszanie) -> [board: efekt bohatera na mapie] -> następny.
  const [shown, setShown] = useState<"wait" | "on" | "leaving" | "board">("wait");
  const playFx = useHeroFx((s) => s.play);
  const stopFx = useHeroFx((s) => s.stop);
  // Signatures that resolve in a battle are drawn inside the battle window, not on the map (F2).
  const playBattleFx = useBattleSignatureFx((s) => s.play);
  const stopBattleFx = useBattleSignatureFx((s) => s.stop);
  // A hero whose effect is a production it opens plays once that production has closed.
  const params = useParams<{ mapid: string }>();
  const { data: gameState } = useGameState(params.mapid ?? DEFAULT_GAME_ID);
  const grantRef = useRef<string | null>(null);
  grantRef.current = gameState?.productionGrant?.system ?? null;
  const [deferring, setDeferring] = useState(false);
  /** Systems the deferred hero's production went through - where its board effect lands. */
  const [produced, setProduced] = useState<string[]>([]);

  // Release before intake so a player undo that closes combat prunes these too.
  const battleOpen = gameState?.activeCombat != null || gameState?.activeInvasion != null;
  useEffect(() => {
    if (battleOpen || !parked.length) return;
    setQueue(cur => [...cur, ...parked]);
    setParked(cur => cur.slice(parked.length));
  }, [battleOpen, parked]);

  useEffect(() => {
    if (!feed || me === undefined) return;
    const latest = feed.entries.at(-1)?.seq ?? 0;
    const through = feed.current_seq ?? latest;
    // Host undo retains a redo tail; player undo replaces the branch at a higher seq.
    const live = new Set(feed.entries.filter(e => e.seq <= through).map(e => e.seq));
    const kept = (m: KeyMoment) => live.has(m.seq) &&
      (m.kind !== "signature" || m.paymentSeq === undefined || live.has(m.paymentSeq));
    const prune = <T extends KeyMoment,>(cur: T[]) => cur.every(kept) ? cur : cur.filter(kept);
    setQueue(prune);
    setParked(prune);
    setPayments(prune);
    if (seen.current === null || latest < seen.current) {
      settledPayment.current = 0;
      seen.current = latest; // pierwszy odczyt / nowa gra — stare wpisy nie są nowością
      return;
    }
    const since = seen.current;
    seen.current = Math.max(since, latest);
    if (adminFastMode) return;
    const archive = Object.keys(feed.players).find(id => feed.players[id].faction === "deepwrought");
    const fresh = feed.entries
      .flatMap((e, i) => e.seq > since && e.seq <= through
        ? momentsForEntry(e, isHero, feed.entries.slice(0, i), archive) : [])
      .filter((m) => m.kind !== "signature" || (factionFx !== "off" &&
        (m.paymentSeq === undefined || m.paymentSeq > settledPayment.current)));
    const select = fresh.filter((m): m is Extract<KeyMoment, { kind: "signature" }> =>
      m.kind === "signature" && m.boardMark === "visionaria");
    const paid = select.filter(m => m.detail === "payment");
    if (select.length) {
      const answered = new Set(select.filter(m => m.detail !== "payment").map(m => m.paymentSeq));
      setPayments(cur => [...cur, ...paid].filter(p => !answered.has(p.seq)));
    }
    // Keep covered signatures out of the way of in-battle effects.
    const later = fresh.filter(m => playsAfterBattle(m) && !(m.kind === "signature" && paid.includes(m)));
    const now = fresh.filter((m) => !playsAfterBattle(m));
    if (later.length > 0) setParked((cur) => [...cur, ...later]);
    if (now.length > 0) setQueue((cur) => [...cur, ...now]);
  }, [feed, me, adminFastMode, factionFx]);

  // The participant may decline research or have nothing legal to research. Wait for
  // the public choice to close and allow the separate Activity query to catch up.
  const researching = gameState?.pendingOffers?.some(o => o.label === "Visionaria Select: research");
  useEffect(() => {
    if (!payments.length || researching) return;
    const timer = window.setTimeout(() => {
      settledPayment.current = payments[payments.length - 1].seq;
      setParked(cur => [...cur, ...payments]);
      setPayments(cur => cur.slice(payments.length));
    }, DEFER_GRACE_MS);
    return () => window.clearTimeout(timer);
  }, [payments, researching]);

  const current = queue[0];

  // Wymieniony kafel (Nova Seed) czeka pod starym obrazem, aż efekt na planszy go odsłoni.
  const setCovers = useHeroFx((s) => s.setCovers);
  useEffect(() => {
    setCovers(coversForQueue(queue));
  }, [queue, setCovers]);
  useEffect(() => () => setCovers({}), [setCovers]);
  // Żeton zniszczonej planety (Stellar Converter) czeka, aż efekt na planszy go odsłoni.
  const setVeiledPlanets = useHeroFx((s) => s.setVeiledPlanets);
  useEffect(() => {
    setVeiledPlanets(veiledPlanetsForQueue(queue));
  }, [queue, setVeiledPlanets]);
  useEffect(() => () => setVeiledPlanets({}), [setVeiledPlanets]);
  // Scena reliktu (RelicRevealWatcher) czeka, aż kolejka momentów się opróżni.
  // A hero waiting for its own decision is not on stage yet: nothing waits for it.
  const setStageBusy = useHeroFx((s) => s.setStageBusy);
  useEffect(() => {
    setStageBusy(queue.length > 0 && !deferring);
  }, [queue, deferring, setStageBusy]);
  useEffect(() => () => setStageBusy(false), [setStageBusy]);

  // Start sceny: najpierw niech wyląduje kość (rzut d10 na Fracture), potem scena.
  useEffect(() => {
    if (!current) return;
    setShown("wait");
    const after = current.kind === "hero" ? HERO_BOARD_FX[current.leaderId]?.after : undefined;
    setDeferring(after !== undefined);
    setProduced([]);
    let began = Date.now();
    let timer = 0;
    let sawGrant = false;
    const visited: string[] = [];
    // Deferred hero: play once the production it opened has closed (everyone sees the result).
    const awaitDecision = () => {
      const system = grantRef.current;
      if (system) {
        sawGrant = true;
        if (!visited.includes(system)) visited.push(system);
        timer = window.setTimeout(awaitDecision, DEFER_POLL_MS);
      } else if (!sawGrant && Date.now() - began < DEFER_GRACE_MS) {
        timer = window.setTimeout(awaitDecision, DEFER_POLL_MS);
      } else {
        setProduced(visited);
        setDeferring(false);
        began = Date.now();
        tryStart();
      }
    };
    const tryStart = () => {
      const waited = Date.now() - began;
      const busy = diceBusyUntil() - Date.now();
      // Al'raith Ix Ianovar opens The Fracture without a roll: no die to wait for (T-0147).
      if (waited < DICE_GRACE_MS && current.kind === "fracture" && !current.via) {
        timer = window.setTimeout(tryStart, DICE_GRACE_MS - waited);
      } else if (busy > 0 && waited < DICE_MAX_WAIT_MS) {
        timer = window.setTimeout(tryStart, Math.min(busy, 400));
      } else {
        const boardOnly =
          current.kind === "obsidian"
            ? false
            : current.kind === "hero" && current.battleOnly
              ? true
              : [
                  "converter", "wormhole", "tether", "tide", "dive", "crimson", "ralnel",
                  "signature",
                ].includes(current.kind);
        setShown(boardOnly ? "board" : "on");
      }
    };
    if (after === "production") awaitDecision();
    else tryStart();
    return () => window.clearTimeout(timer);
  }, [current]);

  const signature = current && signatureFor(current);
  // A Prototype War Sun II supernova keeps its lasting map look back until its signature plays.
  const setHeldSupernovas = useHeroFx((s) => s.setHeldSupernovas);
  useEffect(() => {
    setHeldSupernovas(
      heldSupernovasFor([...queue, ...parked], shown === "board" ? (current ?? null) : null),
    );
  }, [queue, parked, current, shown, setHeldSupernovas]);
  useEffect(() => () => setHeldSupernovas({}), [setHeldSupernovas]);
  // Przepis efektu na planszy (bohaterowie z wpisem w HERO_BOARD_FX, relikty z RELIC_BOARD_FX).
  // A hero that resolves inside a combat (Lyra Keen, Ipswitch - T-0162) draws over the battle
  // field while the window is open, on the map otherwise. A `battleOnly` hero moment (Sleeper
  // Cell's ships taken, T-0172) is a continuation: only the battle layer, never the map.
  const baseRecipe =
    current?.kind === "hero"
      ? current.battleOnly
        ? heroBattleRecipe(current.leaderId, battleOpen)
        : (heroBattleRecipe(current.leaderId, battleOpen) ?? HERO_BOARD_FX[current.leaderId])
      : current?.kind === "converter"
        ? RELIC_BOARD_FX[STELLAR_CONVERTER]
        : current?.kind === "wormhole"
          ? TOKEN_BOARD_FX[current.token]
          : current?.kind === "tether"
            ? TETHER_BOARD_FX
            : current?.kind === "tide"
              ? TIDE_BOARD_FX
              : current?.kind === "dive"
                ? DIVE_BOARD_FX
                : current?.kind === "crimson"
                    ? CRIMSON_BOARD_FX[current.fx]
                    : current?.kind === "ralnel"
                      ? RALNEL_BOARD_FX[current.fx]
                      : current?.kind === "obsidian"
                        ? OBSIDIAN_BOARD_FX[current.fx]
                        : current?.kind === "signature"
                          ? surfaceRecipe(signature, battleOpen)
                          : undefined;
  // Tier B never dims and never blocks; "Short" / reduced motion play tier A the same way.
  const micro =
    signature !== undefined && (signature.tier === "B" || reduced || factionFx === "short");
  const recipe = baseRecipe && micro ? microRecipe(baseRecipe) : baseRecipe;
  /** A tier-A signature dims the board like any effect; a tier-B mark must not interrupt play.
   *  A `battleOnly` hero moment (the Sleeper Cell weld, T-0172) never blocks: the battle window
   *  is open and the weld must not hold a decision behind it. */
  const blocks =
    !micro &&
    !(current?.kind === "hero" && current.battleOnly);
  const owner = current?.player ? feed?.players[current.player] : undefined;

  // New decision windows wait while a blocking moment plays (``diceGate``): the player who used
  // the hero sees its animation first, then its window. A tier-B mark, and a hero still waiting
  // for its own decision, hold nothing.
  const setScene = useDiceGate((s) => s.setScene);
  const sceneOn = Boolean(current) && blocks && !deferring;
  useEffect(() => {
    setScene(sceneOn);
  }, [sceneOn, setScene]);
  useEffect(() => () => setScene(false), [setScene]);

  const effectMs = recipe?.ms;
  useEffect(() => {
    if (!current || shown === "wait") return;
    const next = () => setQueue((cur) => cur.slice(1));
    let timer: number;
    if (shown === "on") timer = window.setTimeout(() => setShown("leaving"), durationOf(current));
    else if (shown === "leaving")
      timer = window.setTimeout(() => (effectMs !== undefined ? setShown("board") : next()), LEAVE_MS);
    else timer = window.setTimeout(next, effectMs ?? 0);
    return () => window.clearTimeout(timer);
  }, [current, shown, effectMs]);

  // Efekt na mapie trwa tylko w stanie „board”; zdjęcie (koniec / Skip / nowa gra) czyści warstwę.
  useEffect(() => {
    if (shown !== "board" || !current || !recipe || "card" in recipe) return;
    // In-battle signature (F2): the battle window draws it over its own field, not the map.
    if (isBattleRecipe(recipe)) {
      const victimId =
        current.kind === "signature" || current.kind === "hero" ? current.victim : undefined;
      const victim = victimId ? feed?.players[victimId] : undefined;
      playBattleFx({
        component:
          current.kind === "signature"
            ? current.ability
            : current.kind === "hero"
              ? `leaders:${current.leaderId}`
              : current.kind,
        recipe,
        faction: owner?.faction ?? null,
        color: owner?.color ?? null,
        units: current.kind === "signature" ? mergedUnits(current.units) : null,
        hitShip: current.kind === "signature" ? current.hitShip : undefined,
        lost:
          current.kind === "signature" || current.kind === "hero" ? (current.lost ?? null) : null,
        victim: victim
          ? { faction: victim.faction, color: victim.color }
          : null,
      });
      return () => {
        stopFx();
        stopBattleFx();
      };
    }
    if (current.kind === "hero") {
      const heroVictim = current.victim ? feed?.players[current.victim] : undefined;
      playFx({
        heroId: current.leaderId,
        recipe,
        faction: owner?.faction ?? null,
        color: owner?.color ?? null,
        replaced: current.replaced,
        planets: current.planets,
        heroUnits: current.heroUnits,
        heroShips: current.heroShips,
        heroTechs: current.heroTechs,
        // A combat hero on the map (T-0162): the pieces it took, in the victim's colour.
        units: heroMapUnits(current.leaderId, current.lost),
        lost: current.lost ?? null,
        victim: heroVictim ? { faction: heroVictim.faction, color: heroVictim.color } : null,
        // A deferred hero (Arborec production) lands where its production happened.
        areas: [
          ...(current.areas ?? []),
          ...produced.map((position) => ({ position, self: true, kind: "gain" as const })),
        ],
      });
    } else if (current.kind === "converter") {
      playFx({
        heroId: STELLAR_CONVERTER,
        recipe,
        faction: owner?.faction ?? null,
        color: owner?.color ?? null,
        planets: [current.planet],
      });
    } else if (current.kind === "wormhole") {
      playFx({
        heroId: current.token,
        recipe,
        faction: owner?.faction ?? null,
        color: owner?.color ?? null,
        areas: [
          { position: current.position, self: true, kind: "gain" },
          ...(current.from ? [{ position: current.from, self: true, kind: "loss" as const }] : []),
        ],
      });
    } else if (current.kind === "tether") {
      playFx({
        heroId: VOID_TETHER,
        recipe,
        faction: owner?.faction ?? null,
        color: owner?.color ?? null,
        areas: [
          { position: current.a, self: true, kind: "gain" },
          { position: current.b, self: true, kind: "gain" },
          ...(current.from ?? []).map((position) => ({ position, self: true, kind: "loss" as const })),
        ],
      });
    } else if (current.kind === "tide" || current.kind === "dive") {
      const spots =
        current.kind === "tide" ? [current.position] : [current.from, current.to];
      playFx({
        heroId: current.kind,
        recipe,
        faction: owner?.faction ?? null,
        color: owner?.color ?? null,
        areas: spots.map((position) => ({ position, self: true, kind: "gain" as const })),
      });
    } else if (current.kind === "crimson") {
      playFx({
        // The layer reads the breach's stage and side from the run's id.
        heroId: `${current.fx}:${current.side ?? ""}`,
        recipe,
        faction: owner?.faction ?? null,
        color: owner?.color ?? null,
        areas: [{ position: current.position, self: true, kind: "gain" }],
      });
    } else if (current.kind === "obsidian") {
      // The Blade's Orchestra: the flipped home first, then the puppeted homes (the strings).
      playFx({
        heroId: `obsidian_${current.fx}`,
        recipe,
        faction: owner?.faction ?? null,
        color: owner?.color ?? null,
        replaced: current.replaced,
        plots: current.plots,
        areas: [current.position, ...current.puppets].map((position) => ({
          position,
          self: true,
          kind: "gain" as const,
        })),
      });
    } else if (current.kind === "ralnel") {
      // Survival Instinct flies from the adjacent system into the active one (areas in that order).
      const spots = current.from ? [current.from, current.position] : [current.position];
      playFx({
        heroId: current.fx,
        recipe,
        faction: owner?.faction ?? null,
        color: owner?.color ?? null,
        areas: spots.map((position) => ({ position, self: true, kind: "gain" as const })),
      });
    } else if (current.kind === "signature") {
      // The note names the systems and planets (RULES.md 64.5); with none, the recipe's own
      // target decides. A planet puts the mark on it, the rest keep the system centre. The
      // victim is resolved from the feed, so the mark shows that player's piece and colour.
      const victim = current.victim ? feed?.players[current.victim] : undefined;
      playFx({
        heroId: current.ability,
        recipe,
        faction: owner?.faction ?? null,
        color: owner?.color ?? null,
        planets: current.planets,
        units: signatureMapUnits(current),
        lost: current.lost,
        detail: current.detail,
        victim: victim ? { faction: victim.faction, color: victim.color } : null,
        areas: [
          ...current.positions.map((position) => ({ position, self: true, kind: "gain" as const })),
          ...(current.sourcePosition ? [{ position: current.sourcePosition, self: true, kind: "loss" as const }] : []),
        ],
      });
    } else return;
    return () => {
      stopFx();
      stopBattleFx();
    };
    // Zależności celowo tylko [shown, current]: jeden start na wejście w „board”.
  }, [shown, current]);

  // Skip / Esc: ze sceny przechodzi do efektu na planszy (albo dalej), z planszy kończy moment.
  const skip = () => {
    if (shown === "board") setQueue((cur) => cur.slice(1));
    else setShown("leaving");
  };
  const skipRef = useRef(skip);
  skipRef.current = skip;
  useEscapeLayer(
    ESCAPE_PRIORITY.cinematic,
    () => skipRef.current(),
    Boolean(current) && (shown === "on" || (shown === "board" && blocks)),
  );

  // A blocking moment is a blocking scene for the DOM-marker windows too (T-0521): from the
  // dice wait before the portrait scene, through the scene itself, to the board effect, the
  // marker stays in the DOM for the whole `sceneOn` span - the same span the `diceGate` holds
  // new windows for - so strategy windows, pills and the Technology overlay wait it out
  // instead of painting over the hero dice moment or its board effect. Tier B / micro moments
  // (`sceneOn` false) and deferred heroes waiting for their own decision never mark.
  const blockingMarker = sceneOn ? <span hidden data-blocking-scene="" /> : null;

  if (!current) return null;
  if (shown === "wait") return blockingMarker;
  const player = owner;
  if (shown === "board") {
    // Sama plansza gra efekt — zostaje dyskretny „Skip” (i podpis reliktu, który nie ma sceny).
    return (
      <>
        {blockingMarker}
        {current.kind === "signature" && recipe && "card" in recipe && (
          <CardSignature key={`${current.seq}-${recipe.mark}-${current.player}`} recipe={recipe} detail={current.detail}
            local={me?.player_id === current.player} player={nameOf(player, current.player)}
            other={nameOf(current.victim ? feed?.players[current.victim] : undefined, current.victim)} />
        )}
        {current.kind === "converter" && (
          <ConverterCaption moment={current} player={player} />
        )}
        {current.kind === "wormhole" && <WormholeCaption moment={current} player={player} />}
        {current.kind === "tether" && <TetherCaption moment={current} player={player} />}
        {(current.kind === "tide" || current.kind === "dive") && (
          <OceanCaption moment={current} player={player} />
        )}
        {current.kind === "crimson" && <CrimsonCaption moment={current} player={player} />}
        {current.kind === "ralnel" && <RalNelCaption moment={current} player={player} />}
        {current.kind === "obsidian" && <ObsidianCaption moment={current} player={player} />}
        {blocks && (
          <button type="button" className={styles.skip} data-board onClick={skip} aria-label="Skip">
            {!(current.kind === "signature" && current.boardMark) && "Skip"} <IconPlayerTrackNext size={14} />
          </button>
        )}
      </>
    );
  }
  let scene: ReactNode;
  switch (current.kind) {
    case "hero":
      // A continuation (Sleeper Cell's ships taken) has no portrait scene at all. A
      // battle-only moment never blocks (`sceneOn` false), so the marker is `null` here.
      if (current.battleOnly) return blockingMarker;
      scene = <HeroScene moment={current} player={player} />;
      break;
    case "fracture":
      scene = <FractureScene moment={current} player={player} />;
      break;
    case "breakthrough":
      scene = <BreakthroughScene moment={current} player={player} />;
      break;
    case "custodians":
      scene = <CustodiansScene moment={current} player={player} />;
      break;
    case "converter":
    case "wormhole":
    case "tether":
    case "tide":
    case "dive":
    case "crimson":
    case "ralnel":
    case "signature":
      // Board-only kinds pass through here on their way to `board`:
      // the blocking marker must stay up for the whole `sceneOn` span - returning `null`
      // dropped it for the leaving beat and windows popped back over the effect (T-0521
      // attempt 2).
      return blockingMarker; // od razu plansza (`board`)
    case "obsidian":
      scene = <ObsidianScene moment={current} player={player} still={reduced} />;
      break;
  }
  return (
    <div
      key={momentSceneKey(current)}
      className={styles.stage}
      data-kind={current.kind}
      data-blocking-scene={sceneOn ? "" : undefined}
      data-via={current.kind === "fracture" ? current.via : undefined}
      data-leaving={shown === "leaving" || undefined}
      style={player?.color ? seatColorStyle(player.color) : undefined}
      role="status"
      aria-live="polite"
    >
      <div className={styles.letterbox} data-top />
      <div className={styles.letterbox} />
      <div className={styles.scene}>{scene}</div>
      <button type="button" className={styles.skip} onClick={skip}>
        Skip <IconPlayerTrackNext size={14} />
      </button>
    </div>
  );
}
