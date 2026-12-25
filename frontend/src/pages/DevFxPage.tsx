/**
 * /dev/fx - every faction animation on one page (T-0043): signatures, heroes, tokens, special
 * moments and the relic, played by the PRODUCTION layers (`HeroBoardFxLayer`,
 * `BattleSignatureFx`) over a real map excerpt or a mock of the battle field. No game is needed;
 * the backend only serves the graphics.
 *
 * Still mode for repeatable pictures: `/dev/fx?fx=<id>&at=<ms>` freezes the animation at that
 * time (`data-frozen` on the stage tells a script it is ready). `&camera=board` shows the whole
 * excerpt, `&short=1` the "Short" version, `&side=right` the battle owner as the defender.
 * `&clean=1` drops the dev UI and gives the stage the whole 1920x1080 window - the trailer harness
 * (`frontend/trailer/`) screenshots that frame by frame (T-0247).
 *
 * Only the board effect plays here, not the hero's portrait scene or the caption of a moment
 * (`KeyMomentStage` needs a game for those). Exception: an entry with `portrait` (The Blade's
 * Orchestra) shows its portrait scene with `&scene=1` - full screen, as in the game - and its
 * reduced-motion picture with `&still=1`.
 */
import { useEffect, useLayoutEffect, useMemo, useRef, useState, type CSSProperties } from "react";
import { createPortal } from "react-dom";
import { useSearchParams } from "react-router-dom";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import cx from "clsx";
import { Button, Group, Switch } from "@/ds";
import { useFactions } from "@/api/useNewGame";
import { DEFAULT_GAME_ID } from "@/config";
import { BattleSignatureFx } from "@/domains/battle/BattleSignatureFx";
import { useBattleSignatureFx } from "@/domains/battle/battleSignatureStore";
import { BATTLE_BACKGROUND } from "@/domains/battle/BattleVolley";
import { SignatureShot, type Weapon } from "@/domains/battle/SignatureShot";
import { getUnitData } from "@/entities/lookup/units";
import {
  ORCHESTRA_SCENE_MS,
  useHeroFx,
  type HeroFxRecipe,
} from "@/domains/game-shell/components/KeyMoments/heroBoardFx";
import { ObsidianScenePreview } from "@/domains/game-shell/components/KeyMoments/KeyMomentStage";
import type { SignatureUnits } from "@/domains/game-shell/components/KeyMoments/keyMoments";
import {
  isBattleRecipe,
  type SignatureRecipe,
} from "@/domains/game-shell/components/KeyMoments/signatureFx";
import { HeroBoardFxLayer } from "@/domains/map/components/layers/HeroBoardFxLayer";
import { MapTile } from "@/domains/map/components/MapTile";
import { TILE_HEIGHT, TILE_WIDTH } from "@/entities/geometry/tilePositioning";
import { getColorAlias } from "@/entities/lookup/colors";
import type { GameData } from "@/entities/game/types";
import { usePageThemeClass } from "@/hooks/usePageThemeClass";
import { CircularFactionIcon } from "@/shared/ui/CircularFactionIcon";
import { Unit } from "@/shared/ui/Unit";
import { GameDataContext } from "@/state/GameContextProvider";
import { DevBackLink } from "./DevBackLink";
import { OWNER_COLOR, RIVAL_COLOR, fxBoard, fxDocument, rivalOf } from "./DevFxPage.board";
import { CardSignature } from "@/domains/game-shell/components/KeyMoments/CardSignature";
import { FX_CATALOG, fxByFaction, fxEntry, type FxEntry } from "./DevFxPage.catalog";
import styles from "./DevFxPage.module.css";

/** Logical size of the map stage and of the battle field at 1600 x 900 (both scaled to fit). */
const STAGE = { width: 960, height: 600 };
const BATTLE = { width: 1560, height: 975 };
/**
 * `&clean=1` (T-0247): the stage alone in the 1920x1080 window the trailer renders - the same
 * 16:9 box as the video file, so the browser paints the board at video resolution.
 */
const CLEAN_STAGE = { width: 1920, height: 1080 };
/** Free space around the framed systems (board px). */
const MARGIN = 70;
/** Tier B / "Short" length; mirrors `microRecipe` of KeyMomentStage, which is private to it. */
const SHORT_MS = 1200;
/** A reveal timer that never fires: the still shows the board before the flash. */
const NEVER_MS = 2 ** 31 - 1;

/** The recipe as "Short" plays it: the mark without the scene around it, compressed. */
function shortRecipe<T extends SignatureRecipe>(recipe: T): T {
  const ms = Math.min(recipe.ms, SHORT_MS);
  const scale = ms / recipe.ms;
  return {
    ...recipe,
    dim: undefined,
    sweep: undefined,
    shadows: undefined,
    quake: undefined,
    sounds: recipe.sounds?.map((s) => ({ ...s, at: Math.round(s.at * scale) })),
    ms,
  };
}

type Playback = {
  /** Frozen at this time (ms), or `null` when the animation runs. */
  at: number | null;
  speed: number;
  short: boolean;
  sound: boolean;
  /** `?units=` override of what the signature placed: `destroyer`, `fighter:2`; `""` = nothing. */
  units?: string | null;
};

/**
 * What the layer is given: the table's recipe, with the parts driven by timers (sounds, the tile
 * reveal) moved to the playback speed. The CSS part is slowed by the Web Animations API instead.
 */
function playedRecipe(recipe: SignatureRecipe, { at, speed, short, sound }: Playback): SignatureRecipe {
  const base = short ? shortRecipe(recipe) : recipe;
  const sounds =
    sound && at === null ? base.sounds?.map((s) => ({ ...s, at: s.at / speed })) : undefined;
  if ("card" in base) return base;
  if (isBattleRecipe(base)) return { ...base, sounds };
  const map: HeroFxRecipe = { ...base, sounds };
  if (map.revealAt !== undefined) {
    map.revealAt = at === null ? map.revealAt / speed : at >= map.revealAt ? 0 : NEVER_MS;
  }
  return map;
}

/**
 * The units a still should show instead of the catalogue's default (RULES.md 64.5): `?units=`
 * is `baseType[:count]` pairs separated by commas; an empty value means nothing was placed. For a
 * signature that names one planet the units belong to it, otherwise to the whole system.
 */
function unitsOverride(entry: FxEntry, raw: string | null | undefined): SignatureUnits[] | undefined {
  if (raw === undefined || raw === null) return undefined;
  const planets = entry.run.planets ?? [];
  const planet = planets.length === 1 ? planets[0] : null;
  return [{ planet, units: parseCounts(raw) }];
}

function parseCounts(raw: string): Record<string, number> {
  const counts: Record<string, number> = {};
  for (const part of raw.split(",")) {
    const [key, rawCount] = part.split(":");
    const count = rawCount === undefined || rawCount === "" ? 1 : Number(rawCount);
    if (!key || !Number.isFinite(count) || count <= 0) continue;
    counts[key] = (counts[key] ?? 0) + Math.floor(count);
  }
  return counts;
}

/** For a hero that places infantry (Yin) `?units=` is `planet:count`: where they land instead. */
function landingOverride(
  entry: FxEntry,
  raw: string | null | undefined,
): Pick<FxEntry["run"], "heroUnits" | "planets" | "areas"> {
  if (!entry.run.heroUnits || raw == null) return {};
  const heroUnits = parseCounts(raw);
  const systems = fxDocument(entry.faction, entry.scene).tileUnitData ?? {};
  const holds = (position: string) =>
    Object.keys(systems[position]?.planets ?? {}).some((planet) => planet in heroUnits);
  return {
    heroUnits,
    planets: Object.keys(heroUnits),
    areas: entry.run.areas?.filter((area) => holds(area.position)),
  };
}

/** Starts the entry in the production store of its surface. */
function play(entry: FxEntry, playback: Playback): void {
  if ("weapon" in entry.recipe) return;
  const recipe = playedRecipe(entry.recipe, playback);
  if ("card" in recipe) return;
  const owner = { faction: entry.faction || "sol", color: OWNER_COLOR };
  if (isBattleRecipe(recipe)) {
    // `?units=` still wins for a still (Ambush with two cruisers or two destroyers).
    const source = playback.units != null ? unitsOverride(entry, playback.units) : entry.run.units;
    const units = source?.reduce<Record<string, number>>((all, item) => {
      for (const [base, count] of Object.entries(item.units)) all[base] = (all[base] ?? 0) + count;
      return all;
    }, {});
    useBattleSignatureFx.getState().play({
      component: entry.run.heroId,
      recipe,
      ...owner,
      units: units && Object.keys(units).length > 0 ? units : null,
      lost: entry.run.lost ?? null,
      hitShip: entry.run.hitShip,
      victim: entry.run.victim ?? null,
    });
    return;
  }
  const { play: playFx, setCovers, setVeiledPlanets } = useHeroFx.getState();
  // A swapped tile / destroyed planet waits under its old picture until the recipe reveals it.
  setCovers(Object.fromEntries((entry.run.replaced ?? []).map((r) => [r.position, r.from])));
  setVeiledPlanets(
    recipe.target === "destroyed"
      ? Object.fromEntries((entry.run.planets ?? []).map((p) => [p, true as const]))
      : {},
  );
  const units = unitsOverride(entry, playback.units);
  const landing = landingOverride(entry, playback.units);
  playFx({ ...entry.run, ...(units ? { units } : {}), ...landing, recipe, ...owner });
}

function stopAll(): void {
  useHeroFx.getState().stop();
  useHeroFx.getState().setCovers({});
  useHeroFx.getState().setVeiledPlanets({});
  useBattleSignatureFx.getState().stop();
}

/** Scale and offset that frame the given systems (none = the whole excerpt). */
function cameraFor(board: GameData, focus: string[], stage = STAGE) {
  const tiles = Object.values(board.tiles).filter(
    (t) => focus.length === 0 || focus.includes(t.position),
  );
  const x0 = Math.min(...tiles.map((t) => t.properties.x)) - MARGIN;
  const y0 = Math.min(...tiles.map((t) => t.properties.y)) - MARGIN;
  const x1 = Math.max(...tiles.map((t) => t.properties.x)) + TILE_WIDTH + MARGIN;
  const y1 = Math.max(...tiles.map((t) => t.properties.y)) + TILE_HEIGHT + MARGIN;
  const scale = Math.min(stage.width / (x1 - x0), stage.height / (y1 - y0));
  const dx = stage.width / 2 - ((x0 + x1) / 2) * scale;
  const dy = stage.height / 2 - ((y0 + y1) / 2) * scale;
  return `translate(${dx}px, ${dy}px) scale(${scale})`;
}

const CONTENT_SIZE = { width: 2000, height: 2000 };

function MapStage({
  entry,
  wholeBoard,
  stage,
}: {
  entry: FxEntry;
  wholeBoard: boolean;
  stage: { width: number; height: number };
}) {
  const { board, client } = useMemo(() => {
    const document = fxDocument(entry.faction || "sol", entry.scene);
    // The map layers ask for the game document; this client already has the excerpt and never
    // fetches one, so the page shows the same with any game (or none) on the backend.
    const queries = new QueryClient({
      defaultOptions: { queries: { enabled: false, staleTime: Infinity, gcTime: Infinity } },
    });
    queries.setQueryData(["playerData", DEFAULT_GAME_ID], document);
    return { board: fxBoard(document), client: queries };
  }, [entry]);
  const tiles = Object.values(board.tiles);
  return (
    <QueryClientProvider client={client}>
      <GameDataContext.Provider value={board}>
        <div
          className={styles.camera}
          style={{ ...CONTENT_SIZE, transform: cameraFor(board, wholeBoard ? [] : entry.focus, stage) }}
        >
          <div className={styles.board}>
            {tiles.map((tile) => (
              <MapTile key={`${tile.position}-${tile.systemId}`} mapTile={tile} />
            ))}
            <HeroBoardFxLayer tiles={tiles} contentSize={CONTENT_SIZE} />
          </div>
        </div>
      </GameDataContext.Provider>
    </QueryClientProvider>
  );
}

/** Ranks of the mock fleets, front line first. */
const FLEET = [["ff", "ff", "ff"], ["dd", "dd"], ["ca", "ca"], ["dn", "fs"]];

function MockFleet({ faction, color, align }: { faction: string; color: string; align: "left" | "right" }) {
  return (
    <div className={styles.fleet} data-align={align}>
      {FLEET.map((rank, i) => (
        <div key={i} className={styles.rank}>
          {rank.map((unitType, k) => (
            <span key={k} className={styles.ship}>
              <Unit unitType={unitType} colorAlias={getColorAlias(color)} faction={faction} scaleSprite />
            </span>
          ))}
        </div>
      ))}
    </div>
  );
}

/** A firing-range fixture: a miss above the target followed by a direct hit.
 * The projectile, flight and impact are the same component as the live volley. */
function FiringRange({ weapon, defending }: { weapon: Weapon; defending: boolean }) {
  const unit = getUnitData(weapon)!;
  const ground = weapon === "naaz_mech";
  return (
    <div className={styles.range} style={{
      backgroundImage: `url("${BATTLE_BACKGROUND[ground ? "ground" : "space"]}")`,
      scale: defending ? "-1 1" : undefined,
    }}>
      <div className={styles.gun} style={{ rotate: unit.isShip && unit.asyncId === "fs" ? "135deg" : undefined }}>
        <Unit unitType={unit.asyncId} colorAlias={getColorAlias(OWNER_COLOR)} faction={unit.faction} scaleSprite />
      </div>
      <div className={styles.target} style={{ rotate: ground ? undefined : "-45deg" }}>
        <Unit unitType={ground ? "mf" : "dn"} colorAlias={getColorAlias(RIVAL_COLOR)} faction="sol" scaleSprite />
      </div>
      {[false, true].map((hit, i) => (
        <SignatureShot key={i} weapon={weapon} x1={336} y1={487} len={hit ? 970 : 1000}
          angle={hit ? 0 : -14} delayMs={240 + i * 390} travelMs={ground ? 1900 : 900} hit={hit} />
      ))}
    </div>
  );
}

/** The battle field: same proportions and background as `BattleOverlay`, ships standing still. */
function BattleStage({
  entry,
  defending,
  stage,
}: {
  entry: FxEntry;
  defending: boolean;
  stage: { width: number; height: number };
}) {
  const owner = { faction: entry.faction, color: OWNER_COLOR };
  const rival = { faction: rivalOf(entry.faction), color: RIVAL_COLOR };
  const [left, right] = defending ? [rival, owner] : [owner, rival];
  // Fits the field in the stage; at 960x600 that is exactly the old scale and offset.
  const scale = Math.min(stage.width / BATTLE.width, stage.height / BATTLE.height);
  return (
    <div
      className={styles.battle}
      style={{
        ...BATTLE,
        left: (stage.width - BATTLE.width * scale) / 2,
        top: (stage.height - BATTLE.height * scale) / 2,
        transform: `scale(${scale})`,
        backgroundImage: `url("${BATTLE_BACKGROUND.space}")`,
      }}
    >
      {"weapon" in entry.recipe ? (
        <FiringRange weapon={entry.recipe.weapon} defending={defending} />
      ) : (
        <>
          <MockFleet {...left} align="left" />
          <div className={styles.battleCenter} />
          <MockFleet {...right} align="right" />
          <BattleSignatureFx attackerFaction={left.faction} defenderFaction={right.faction} />
        </>
      )}
    </div>
  );
}

const SPEEDS = [1, 0.5, 0.25];
const FRAMES = 6;

/** Six times over the length, each in the middle of its sixth (so neither end is empty). */
const frameTimes = (ms: number) =>
  Array.from({ length: FRAMES }, (_, i) => Math.round((ms * (i + 0.5)) / FRAMES));

export function DevFxPage() {
  const themeClass = usePageThemeClass();
  const [params, setParams] = useSearchParams();
  const { data: factions } = useFactions();
  const [speed, setSpeed] = useState(1);
  const [loop, setLoop] = useState(false);
  const [sound, setSound] = useState(false);
  const [take, setTake] = useState(0);
  const stageRef = useRef<HTMLDivElement>(null);

  const entry = fxEntry(params.get("fx")) ?? FX_CATALOG[0];
  const frozen = Number.parseFloat(params.get("at") ?? "");
  const at = Number.isFinite(frozen) ? Math.max(0, frozen) : null;
  const short = params.get("short") === "1";
  const wholeBoard = params.get("camera") === "board";
  const defending = params.get("side") === "right";
  const clean = params.get("clean") === "1";
  const stage = clean ? CLEAN_STAGE : STAGE;
  const units = params.get("units");
  const scene = entry.portrait !== undefined && params.get("scene") === "1";
  const still = params.get("still") === "1";
  const ms = scene
    ? ORCHESTRA_SCENE_MS
    : short && entry.kind !== "volley"
      ? Math.min(entry.recipe.ms, SHORT_MS)
      : entry.recipe.ms;

  const setParam = (changes: Record<string, string | null>) =>
    setParams(
      (current) => {
        const next = new URLSearchParams(current);
        for (const [key, value] of Object.entries(changes)) {
          if (value === null) next.delete(key);
          else next.set(key, value);
        }
        return next;
      },
      { replace: true },
    );

  useEffect(() => {
    // The portrait scene is plain CSS: nothing to start in the stores, only its length to keep.
    if (!scene) play(entry, { at, speed, short, sound, units });
    if (at !== null) return stopAll;
    // Like the stage: the effect is taken off when its time is up.
    const timer = window.setTimeout(() => {
      if (loop) setTake((n) => n + 1);
      else stopAll();
    }, ms / speed);
    return () => {
      window.clearTimeout(timer);
      stopAll();
    };
  }, [entry, at, speed, short, sound, units, loop, ms, take, scene]);

  // Slow motion and freeze: every CSS / Web animation of the stage, right after it was created
  // and before it is painted. The layers themselves know nothing about it.
  const runId = useHeroFx((s) => s.run?.id);
  const battleRunId = useBattleSignatureFx((s) => s.run?.id);
  const running = entry.kind === "volley" || entry.surface === "card"
    ? `${entry.id}-${take}-${defending}`
    : scene
    ? `scene-${take}-${still}`
    : entry.surface === "battle"
      ? battleRunId
      : runId;
  const [frozenAt, setFrozenAt] = useState<number | null>(null);
  useLayoutEffect(() => {
    const stage = stageRef.current;
    if (!stage || running === undefined || typeof stage.getAnimations !== "function") {
      setFrozenAt(null);
      return;
    }
    // The portrait scene is full screen in a portal of its own: the whole document's animations.
    const animations = () =>
      scene && typeof document.getAnimations === "function"
        ? document.getAnimations()
        : stage.getAnimations({ subtree: true });
    const apply = () => {
      for (const animation of animations()) {
        if (at === null) animation.playbackRate = speed;
        else {
          animation.pause();
          animation.currentTime = at;
        }
      }
    };
    apply();
    // The board's quake starts in an effect of the layer, one step later.
    const frame = window.requestAnimationFrame(() => {
      apply();
      setFrozenAt(at);
    });
    return () => window.cancelAnimationFrame(frame);
  }, [running, at, speed, scene]);

  const nameOf = (faction: string) =>
    faction ? (factions?.find((f) => f.id === faction)?.name ?? faction) : "Relics";
  const choose = (id: string) => {
    setParam({ fx: id, at: null });
    setTake((n) => n + 1);
  };

  return (
    <div className={cx(styles.root, themeClass, clean && styles.clean)}>
      {!clean && <DevBackLink />}
      {!clean && (
        <nav className={styles.list} aria-label="Animations">
          <h1 className={styles.title}>Faction animations</h1>
          {fxByFaction().map(([faction, entries]) => (
            <section key={faction} aria-label={nameOf(faction)} className={styles.group}>
              <h2 className={styles.faction}>
                {faction && <CircularFactionIcon faction={faction} size={20} />}
                {nameOf(faction)}
              </h2>
              {entries.map((e) => (
                <button
                  key={e.id}
                  type="button"
                  className={styles.item}
                  data-fx={e.id}
                  aria-pressed={e.id === entry.id}
                  onClick={() => choose(e.id)}
                >
                  <span>{e.name}</span>
                  <small>
                    {e.kind}
                    {e.tier ? ` ${e.tier}` : ""}
                    {e.surface === "battle" ? " · battle" : ""}
                  </small>
                </button>
              ))}
            </section>
          ))}
        </nav>
      )}

      <main className={styles.main}>
        {!clean && (
          <header className={styles.head}>
            <h2 className={styles.name}>{entry.name}</h2>
            <code className={styles.id}>
              {entry.id} · {entry.recipe.mark} · {ms} ms
            </code>
            {entry.text && <p className={styles.text}>{entry.text}</p>}
          </header>
        )}

        <div
          ref={stageRef}
          className={styles.stage}
          style={stage}
          role="region"
          aria-label="Stage"
          data-frozen={frozenAt ?? undefined}
          data-duration={ms}
        >
          {scene ? (
            // Full screen as in the game, above the page (its own stacking context would clip it).
            createPortal(
              <ObsidianScenePreview
                key={`${entry.id}-${take}-${still}`}
                puppets={(entry.run.areas ?? []).slice(1).map((a) => a.position)}
                plots={entry.run.plots ?? 0}
                still={still}
              />,
              document.body,
            )
          ) : "card" in entry.recipe ? (
            <CardSignature key={`${running}-${at}-${ms}`} recipe={{ ...entry.recipe, ms }} preview
              player={entry.faction === "empyrean" ? "Sol" : nameOf(entry.faction || "hacan")}
              other={entry.faction === "empyrean" ? "Empyrean" : entry.run.victim?.faction ?? undefined}
              detail={entry.run.detail} />
          ) : entry.surface === "battle" ? (
            <BattleStage key={entry.kind === "volley" ? `${running}-${at}` : undefined} entry={entry} defending={defending} stage={stage} />
          ) : (
            <MapStage entry={entry} wholeBoard={wholeBoard} stage={stage} />
          )}
        </div>

        {!clean && (
          <>
            <Group gap="sm" wrap="wrap">
              <Button
                onClick={() => {
                  setParam({ at: null });
                  setTake((n) => n + 1);
                }}
              >
                Play
              </Button>
              <Group gap="xs" role="group" aria-label="Speed">
                {SPEEDS.map((value) => (
                  <Button
                    key={value}
                    size="xs"
                    variant={value === speed ? "filled" : "default"}
                    aria-pressed={value === speed}
                    onClick={() => setSpeed(value)}
                  >
                    ×{value}
                  </Button>
                ))}
              </Group>
              <Switch label="Loop" checked={loop} onChange={(e) => setLoop(e.currentTarget.checked)} />
              <Switch label="Sound" checked={sound} onChange={(e) => setSound(e.currentTarget.checked)} />
              {entry.kind === "signature" && (
                <Switch
                  label="Short"
                  checked={short}
                  onChange={(e) => setParam({ short: e.currentTarget.checked ? "1" : null })}
                />
              )}
              {entry.portrait && (
                <Switch
                  label="Portrait scene"
                  checked={scene}
                  onChange={(e) => setParam({ scene: e.currentTarget.checked ? "1" : null, at: null })}
                />
              )}
              {scene && (
                <Switch
                  label="Reduced motion"
                  checked={still}
                  onChange={(e) => setParam({ still: e.currentTarget.checked ? "1" : null })}
                />
              )}
              {entry.surface === "battle" ? (
                <Switch
                  label="Owner defends"
                  checked={defending}
                  onChange={(e) => setParam({ side: e.currentTarget.checked ? "right" : null })}
                />
              ) : (
                <Switch
                  label="Whole board"
                  checked={wholeBoard}
                  onChange={(e) => setParam({ camera: e.currentTarget.checked ? "board" : null })}
                />
              )}
            </Group>

            <div className={styles.scrub}>
              <input
                type="range"
                aria-label="Time"
                min={0}
                max={ms}
                step={10}
                value={at ?? 0}
                style={{ "--at": at ?? 0 } as CSSProperties}
                onChange={(e) => setParam({ at: e.currentTarget.value })}
              />
              <output>{at === null ? "playing" : `${at} ms`}</output>
              <Group gap="xs" role="group" aria-label="Frames">
                {frameTimes(ms).map((time) => (
                  <Button
                    key={time}
                    size="xs"
                    variant="default"
                    aria-pressed={at === time}
                    onClick={() => setParam({ at: String(time) })}
                  >
                    {time}
                  </Button>
                ))}
              </Group>
            </div>
          </>
        )}
      </main>
    </div>
  );
}
