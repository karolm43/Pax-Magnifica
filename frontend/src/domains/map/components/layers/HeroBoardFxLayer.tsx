import { useEffect, useRef, type CSSProperties, type RefObject } from "react";
import { useParams } from "react-router-dom";
import { DEFAULT_GAME_ID } from "@/config";
import { useGameState } from "@/api/useGameState";
import { usePlayerData } from "@/api/usePlayerData";
import type { PlayerDataResponse } from "@/entities/data/types";
import type { Tile } from "@/entities/game/types";
import { HEX_PATH, TILE_HEIGHT, TILE_WIDTH } from "@/entities/geometry/tilePositioning";
import { getColorAlias, resolvePrimaryRgb } from "@/entities/lookup/colors";
import { Unit } from "@/shared/ui/Unit";
import { playBattleSound, preloadBattleSounds } from "@/domains/battle/battleSound";
import { prefersReducedMotion } from "@/shared/motion/motionPolicy";
import {
  fxTargets,
  neighborTiles,
  runSounds,
  useHeroFx,
  type HeroFxRecipe,
} from "@/domains/game-shell/components/KeyMoments/heroBoardFx";
import { MarkDefs, TileMarks, flashPoint, heroPods } from "./HeroFxMarks";
import { FactionFxMarks, isFactionMark } from "./FactionFxMarks";
import { StellarConverterDefs, StellarConverterMark } from "./StellarConverterMark";
import { CreussFxDefs, SingularityRiftMark, WormholePortalMark } from "./CreussFxMarks";
import { EmpyreanFxDefs, VoidWingMark, VoidTetherMark } from "./EmpyreanFxMarks";
import { MemoriaJump, NomadFxDefs, TimeWarpMark } from "./NomadFxMarks";
import { KeyholeMark, YssarilFxDefs } from "./YssarilFxMarks";
import { BenedictionMark } from "./MahactFxMarks";
import { DevourMark, NekroFxDefs } from "./NekroFxMarks";
import { ArchonMark, CovenantMark, KeleresFxDefs, OverwingMark } from "./KeleresFxMarks";
import { DeepwroughtFxDefs, DiveMark, TideMark, WaveCollapseMark } from "./DeepwroughtFxMarks";
import {
  BreachMark,
  CrimsonFxDefs,
  FragmentMark,
  SeverMark,
  type BreachStage,
} from "./CrimsonFxMarks";
import { DispatchMark, RalNelFxDefs, SignalMark, SurvivalMark } from "./RalNelFxMarks";
import { CoilMark, EternityMark, FirmamentFxDefs, OrchestraMark } from "./FirmamentFxMarks";
import classes from "./HeroBoardFxLayer.module.css";

/**
 * Wstrząsy planszy (przebudzenie tytana, wir Cabal, supernowa): kontener kafli drga przez
 * właściwość `translate` (składa się z jego `transform` zoomu, nie nadpisuje go).
 */
function useQuake(
  ref: RefObject<HTMLDivElement | null>,
  quake: HeroFxRecipe["quake"],
  runId: number | undefined,
) {
  useEffect(() => {
    const board = ref.current?.parentElement;
    if (!board || !quake?.length || typeof board.animate !== "function") return;
    if (prefersReducedMotion()) return;
    const shakes = quake.map(({ at, px, ms }) => {
      // Stała sekwencja drgań (bez losowania - ten sam obraz u wszystkich), wygasająca.
      const frames = Array.from({ length: 11 }, (_, k) => {
        const fade = 1 - k / 10;
        const x = (k % 2 ? 1 : -1) * px * fade * (0.6 + ((k * 7) % 5) / 10);
        const y = (k % 3 ? -1 : 1) * px * 0.7 * fade;
        return { translate: k === 10 ? "0 0" : `${x.toFixed(1)}px ${y.toFixed(1)}px` };
      });
      return board.animate(frames, { duration: ms, delay: at, easing: "linear" });
    });
    return () => shakes.forEach((a) => a.cancel());
  }, [ref, quake, runId]);
}

/** Who plays in which colour (a signature may show a rival's unit). */
const playersOf = (document: PlayerDataResponse) => document.playerData;

/** Stałe pseudolosowe (bez `Math.random` w renderze — ten sam wygląd u wszystkich). */
const seq = (n: number, f: (i: number) => object) => Array.from({ length: n }, (_, i) => f(i));

/**
 * Radius of the board flash (px, the map layer's own coordinates). It lights the place where
 * the effect happens and has faded to nothing well inside its own edge - no veil over the board.
 */
const FLASH_RADIUS = 520;
/** Wyrzuty plazmy po wybuchu: kąt, zasięg (px), promień, opóźnienie. */
const EJECTA = seq(40, (i) => ({
  angle: i * 9 + ((i * 37) % 13) - 6,
  dist: 260 + ((i * 71) % 340),
  r: 3 + (i % 4) * 1.6,
  lag: (i * 29) % 260,
})) as { angle: number; dist: number; r: number; lag: number }[];
/** Materia wsysana w zapadającą się gwiazdę. */
const INFALL = seq(24, (i) => ({
  angle: i * 15 + ((i * 23) % 9),
  dist: 170 + ((i * 47) % 120),
  lag: (i * 53) % 700,
})) as { angle: number; dist: number; lag: number }[];
/** Protuberancje korony (długość, grubość). */
const FLARES = seq(14, (i) => ({ len: 46 + ((i * 31) % 40), w: 9 + (i % 3) * 4 })) as {
  len: number;
  w: number;
}[];

/**
 * Nova Seed — supernowa w systemie (9 s, chwile zgodne z przepisem `muaathero`):
 * 0–1,6 s gwiazda z koroną puchnie i drga; 1,6–2,85 s korona i gwiazda zapadają się w punkt
 * (pierścienie i materia wsysane do środka); 2,85 s błysk + promienie dyfrakcyjne, pod nim
 * nowy kafel; potem rozszerzająca się, poszarpana powłoka gazu, fale uderzeniowe i ejekta;
 * na koniec pulsująca mgławica z gwiazdą neutronową, która powoli gaśnie.
 */
function NovaMark({ tile }: { tile: Tile }) {
  const cx = tile.properties.x + TILE_WIDTH / 2;
  const cy = tile.properties.y + TILE_HEIGHT / 2;
  return (
    <g className={classes.nova}>
      <path
        className={classes.novaRim}
        d={HEX_PATH}
        transform={`translate(${tile.properties.x} ${tile.properties.y})`}
      />
      <g transform={`translate(${cx} ${cy})`}>
        {/* Mgławica-pozostałość (pod wszystkim, pojawia się po wybuchu). */}
        <g className={classes.novaRemnant} filter="url(#fxNovaWisp)">
          <circle r={210} fill="url(#fxNovaNebulaA)" />
          <circle r={170} cx={40} cy={-25} fill="url(#fxNovaNebulaB)" />
          <circle r={150} cx={-45} cy={30} fill="url(#fxNovaNebulaA)" />
        </g>
        <circle className={classes.novaPulsar} r={10} fill="url(#fxNovaCore)" />
        {/* Gwiazda i korona przed wybuchem. */}
        <g className={classes.novaStar}>
          <circle r={190} fill="url(#fxNovaGlow)" />
          <g className={classes.novaCorona}>
            {FLARES.map((f, i) => (
              // Obrót w <g> (początek = środek gwiazdy); ścieżka migocze wokół własnej podstawy.
              <g key={i} transform={`rotate(${(i * 360) / FLARES.length})`}>
                <path
                  className={classes.novaFlare}
                  d={`M ${-f.w / 2} -78 Q 0 ${-78 - f.len * 1.6} ${f.w / 2} -78 Z`}
                  style={{ "--i": i } as CSSProperties}
                />
              </g>
            ))}
          </g>
          <circle r={84} fill="url(#fxNovaStar)" />
        </g>
        {[0, 1, 2, 3].map((i) => (
          <circle key={i} className={classes.novaImplode} r={230} style={{ "--i": i } as CSSProperties} />
        ))}
        {INFALL.map((e, i) => (
          <g key={i} style={{ rotate: `${e.angle}deg` }}>
            <circle
              className={classes.novaInfall}
              r={3}
              style={{ "--dist": `${-e.dist}px`, "--lag": `${e.lag}ms` } as CSSProperties}
            />
          </g>
        ))}
        {/* Wybuch: błysk, promienie, powłoka, fale, ejekta. */}
        <circle className={classes.novaFlash} r={520} fill="url(#fxNovaFlash)" />
        <g className={classes.novaSpikes}>
          <rect x={-900} y={-3} width={1800} height={6} fill="url(#fxNovaSpikeH)" />
          <rect x={-3} y={-900} width={6} height={1800} fill="url(#fxNovaSpikeV)" />
          <rect x={-520} y={-2} width={1040} height={4} fill="url(#fxNovaSpikeH)" transform="rotate(45)" />
          <rect x={-520} y={-2} width={1040} height={4} fill="url(#fxNovaSpikeH)" transform="rotate(-45)" />
        </g>
        <circle className={classes.novaShell} r={150} fill="url(#fxNovaShell)" filter="url(#fxNovaWisp)" />
        <circle className={classes.novaShell} data-late r={150} fill="url(#fxNovaShellB)" filter="url(#fxNovaWisp)" />
        <circle className={classes.novaShock} r={110} />
        <circle className={classes.novaShock} data-late r={110} />
        {EJECTA.map((e, i) => (
          <g key={i} style={{ rotate: `${e.angle}deg` }}>
            <circle
              className={classes.novaEmber}
              r={e.r}
              style={{ "--dist": `${-e.dist}px`, "--lag": `${e.lag}ms` } as CSSProperties}
            />
          </g>
        ))}
      </g>
    </g>
  );
}

/** Gradienty i filtr Nova Seed (kolor z `--tone` warstwy). */
function NovaDefs() {
  const c = (color: string, opacity = 1) => ({ stopColor: color, stopOpacity: opacity });
  const tone = (a: number) => c("rgb(var(--tone))", a);
  return (
    <defs>
      <radialGradient id="fxNovaStar">
        <stop offset="0%" style={c("#fff")} />
        <stop offset="35%" style={c("rgb(255 244 200)")} />
        <stop offset="70%" style={c("rgb(255 170 60)")} />
        <stop offset="92%" style={c("rgb(220 60 20)")} />
        <stop offset="100%" style={c("rgb(160 20 10)", 0)} />
      </radialGradient>
      <radialGradient id="fxNovaCore">
        <stop offset="0%" style={c("#fff")} />
        <stop offset="50%" style={c("rgb(200 230 255)")} />
        <stop offset="100%" style={c("rgb(120 180 255)", 0)} />
      </radialGradient>
      <radialGradient id="fxNovaGlow">
        <stop offset="0%" style={tone(0.7)} />
        <stop offset="45%" style={tone(0.3)} />
        <stop offset="100%" style={tone(0)} />
      </radialGradient>
      <radialGradient id="fxNovaFlash">
        <stop offset="0%" style={c("#fff")} />
        <stop offset="25%" style={c("rgb(255 248 230)", 0.95)} />
        <stop offset="55%" style={tone(0.6)} />
        <stop offset="100%" style={tone(0)} />
      </radialGradient>
      <radialGradient id="fxNovaShell">
        <stop offset="0%" style={tone(0)} />
        <stop offset="55%" style={tone(0)} />
        <stop offset="72%" style={c("rgb(255 200 120)", 0.85)} />
        <stop offset="80%" style={c("rgb(255 250 235)", 0.9)} />
        <stop offset="88%" style={c("rgb(230 70 40)", 0.6)} />
        <stop offset="100%" style={c("rgb(120 20 60)", 0)} />
      </radialGradient>
      <radialGradient id="fxNovaShellB">
        <stop offset="0%" style={tone(0)} />
        <stop offset="62%" style={tone(0)} />
        <stop offset="78%" style={c("rgb(255 120 170)", 0.55)} />
        <stop offset="90%" style={c("rgb(140 90 255)", 0.4)} />
        <stop offset="100%" style={c("rgb(60 40 160)", 0)} />
      </radialGradient>
      <radialGradient id="fxNovaNebulaA">
        <stop offset="0%" style={c("rgb(255 210 140)", 0.7)} />
        <stop offset="40%" style={c("rgb(240 90 50)", 0.45)} />
        <stop offset="75%" style={c("rgb(150 40 110)", 0.25)} />
        <stop offset="100%" style={c("rgb(60 20 90)", 0)} />
      </radialGradient>
      <radialGradient id="fxNovaNebulaB">
        <stop offset="0%" style={c("rgb(140 200 255)", 0.45)} />
        <stop offset="50%" style={c("rgb(120 80 220)", 0.3)} />
        <stop offset="100%" style={c("rgb(40 20 120)", 0)} />
      </radialGradient>
      <linearGradient id="fxNovaSpikeH">
        <stop offset="0%" style={c("#fff", 0)} />
        <stop offset="50%" style={c("#fff")} />
        <stop offset="100%" style={c("#fff", 0)} />
      </linearGradient>
      <linearGradient id="fxNovaSpikeV" x2="0" y2="1">
        <stop offset="0%" style={c("#fff", 0)} />
        <stop offset="50%" style={c("#fff")} />
        <stop offset="100%" style={c("#fff", 0)} />
      </linearGradient>
      {/* Poszarpane brzegi gazu (powłoka, mgławica). */}
      <filter id="fxNovaWisp" x="-60%" y="-60%" width="220%" height="220%">
        <feTurbulence type="fractalNoise" baseFrequency="0.018" numOctaves="3" seed="7" />
        <feDisplacementMap in="SourceGraphic" scale="70" xChannelSelector="R" yChannelSelector="G" />
      </filter>
    </defs>
  );
}

/**
 * Huge black ship silhouettes drifting diagonally over the board (recipe `shadows`, e.g. Letnev
 * Void Transference). The player colour arrives as a name ("blue"); the sprite lookup needs its
 * alias, otherwise the unit falls back to the rectangular placeholder image, which
 * `brightness(0)` blackens and `scale: 6` blows up into black rectangles over the map.
 */
export function BoardShadows({ units, color, faction }: { units: string[]; color: string; faction?: string }) {
  return (
    <div className={classes.shadows}>
      {units.map((unit, i) => (
        <span key={i} className={classes.shadow} data-board-shadow style={{ "--i": i } as CSSProperties}>
          <Unit
            unitType={unit}
            colorAlias={getColorAlias(color)}
            faction={faction}
            scaleSprite
            showFactionTokens={false}
          />
        </span>
      ))}
    </div>
  );
}

/**
 * Efekt bohatera na planszy (RULES.md 64.4): przyciemnienie, fala przez mapę, cienie okrętów
 * i znaczniki w systemach — wg przepisu z `HERO_BOARD_FX`. Uruchamia go `KeyMomentStage` po
 * scenie bohatera (`useHeroFx`); warstwa leży w treści mapy (idzie za zoomem), nie łapie wskaźnika.
 */
export function HeroBoardFxLayer({
  tiles,
  contentSize,
}: {
  tiles: Tile[];
  contentSize: { width: number; height: number };
}) {
  const run = useHeroFx((s) => s.run);
  const layerRef = useRef<HTMLDivElement>(null);
  useQuake(layerRef, run?.recipe.quake, run?.id);
  const uncover = useHeroFx((s) => s.uncover);
  const unveilPlanet = useHeroFx((s) => s.unveilPlanet);
  const params = useParams<{ mapid: string }>();
  const { data: gameState } = useGameState(params.mapid ?? DEFAULT_GAME_ID);
  const { data: players } = usePlayerData(params.mapid ?? DEFAULT_GAME_ID, { select: playersOf });

  // Dźwięki przepisu i odsłonięcie wymienionego kafla (pod błyskiem) — raz na uruchomienie.
  useEffect(() => {
    if (!run) return;
    const timers: number[] = [];
    if (run.recipe.sounds?.length) preloadBattleSounds();
    for (const s of runSounds(run)) {
      const { at, name, ...opts } = s;
      timers.push(window.setTimeout(() => playBattleSound(name, opts), at));
    }
    for (const r of run.replaced ?? []) {
      timers.push(window.setTimeout(() => uncover(r.position), run.recipe.revealAt ?? 0));
    }
    // Stellar Converter: the destroyed planet token appears under the flash.
    if (run.recipe.target === "destroyed") {
      for (const planet of run.planets ?? []) {
        timers.push(window.setTimeout(() => unveilPlanet(planet), run.recipe.revealAt ?? 0));
      }
    }
    return () => {
      timers.forEach((t) => window.clearTimeout(t));
      // Skip / end: never leave the token hidden.
      if (run.recipe.target === "destroyed") (run.planets ?? []).forEach(unveilPlanet);
    };
  }, [run, uncover, unveilPlanet]);

  if (!run) return null;
  const { recipe } = run;
  const rgb = run.color ? resolvePrimaryRgb(run.color) : undefined;
  const tone = recipe.tone ?? (rgb ? `${rgb.red} ${rgb.green} ${rgb.blue}` : "255 211 74");
  const byPosition = new Map(tiles.map((t) => [t.position, t]));
  const targets = fxTargets(recipe, tiles, run, gameState?.activeSystem ?? null)
    .map((p) => byPosition.get(p))
    .filter((t): t is Tile => !!t);
  const pods = recipe.mark === "drop" ? heroPods(targets, run) : undefined;
  // The flash spreads from the effect's first target - its planet when the run names one, else
  // the system centre (RULES.md 64.5), never from the middle of the whole map.
  const flashTile = recipe.mark === "benediction"
    ? byPosition.get(run.areas?.find((a) => a.kind === "benediction")?.position ?? "")
    : targets[0];
  const flashAt = flashTile
    ? flashPoint(flashTile, run.planets)
    : { x: contentSize.width / 2, y: contentSize.height / 2 };
  // Multiverse Shift: systems whose frontier token the wings explore (area "explore").
  const explored = new Set(
    (run.areas ?? []).filter((a) => a.kind === "explore").map((a) => a.position),
  );
  // Benediction: the origin and the combat system (their own area kinds, RULES.md 62.23).
  const areaTile = (kind: string) => {
    const position = (run.areas ?? []).find((a) => a.kind === kind)?.position;
    return position ? byPosition.get(position) : undefined;
  };
  const benedictionFrom = areaTile("benediction_origin");
  const benedictionTo = areaTile("benediction");
  const benediction =
    benedictionFrom && benedictionTo ? { from: benedictionFrom, to: benedictionTo } : null;
  const areaTiles = (run.areas ?? [])
    .map((a) => byPosition.get(a.position))
    .filter((t): t is Tile => !!t);
  // Time Warp: systems with a Nomad command token (the rest = the flagship's chronometer).
  const tokenWarps = new Set(
    (run.areas ?? []).filter((a) => a.kind === "time_warp_token").map((a) => a.position),
  );
  // Void Tether moved: the border it left dissolves (the moment's two "loss" areas).
  const tetherLeft = (run.areas ?? [])
    .filter((a) => a.kind === "loss")
    .map((a) => byPosition.get(a.position))
    .filter((t): t is Tile => !!t);
  // Creuss wormhole token moved: the system it left collapses (area "loss" of the moment).
  const closing =
    recipe.mark === "portal"
      ? (run.areas ?? [])
          .filter((a) => a.kind === "loss")
          .map((a) => byPosition.get(a.position))
          .filter((t): t is Tile => !!t)
      : [];

  return (
    <div
      key={run.id}
      ref={layerRef}
      className={classes.layer}
      style={
        {
          width: contentSize.width,
          height: contentSize.height,
          "--tone": tone,
          "--fx-ms": `${recipe.ms}ms`,
          "--dim": recipe.dim ?? 0,
        } as CSSProperties
      }
      aria-hidden="true"
    >
      {recipe.dim ? <div className={classes.dim} /> : null}
      {recipe.flashAt !== undefined && (
        <div
          className={classes.flash}
          style={
            {
              left: flashAt.x - FLASH_RADIUS,
              top: flashAt.y - FLASH_RADIUS,
              width: FLASH_RADIUS * 2,
              height: FLASH_RADIUS * 2,
              "--flash-at": `${recipe.flashAt}ms`,
            } as CSSProperties
          }
        />
      )}
      {recipe.sweep && <div className={classes.sweep} data-sweep={recipe.sweep} />}
      {recipe.shadows && run.color && (
        <BoardShadows units={recipe.shadows} color={run.color} faction={run.faction ?? undefined} />
      )}
      <svg className={classes.svg} width={contentSize.width} height={contentSize.height}>
        {recipe.mark === "nova" ? (
          <NovaDefs />
        ) : recipe.mark === "converter" ? (
          <StellarConverterDefs />
        ) : recipe.mark === "rift" || recipe.mark === "portal" ? (
          <CreussFxDefs />
        ) : recipe.mark === "voidwing" || recipe.mark === "tether" ? (
          <EmpyreanFxDefs />
        ) : recipe.mark === "timewarp" ? (
          <NomadFxDefs />
        ) : recipe.mark === "keyhole" ? (
          <YssarilFxDefs />
        ) : recipe.mark === "devour" ? (
          <NekroFxDefs />
        ) : recipe.mark === "overwing" || recipe.mark === "covenant" || recipe.mark === "archon" ? (
          <KeleresFxDefs />
        ) : recipe.mark === "wavefunction" || recipe.mark === "tide" || recipe.mark === "dive" ? (
          <DeepwroughtFxDefs />
        ) : recipe.mark === "fragment" ||
          recipe.mark === "breach" ||
          recipe.mark === "sever" ? (
          <CrimsonFxDefs />
        ) : recipe.mark === "signal" ||
          recipe.mark === "survival" ||
          recipe.mark === "dispatch" ? (
          <RalNelFxDefs />
        ) : recipe.mark === "coil" ||
          recipe.mark === "orchestra" ||
          recipe.mark === "eternity" ? (
          <FirmamentFxDefs />
        ) : (
          recipe.mark !== "benediction" && <MarkDefs />
        )}
        {recipe.mark === "benediction" && benediction && (
          <BenedictionMark {...benediction} moved={run.victim} />
        )}
        {(recipe.mark === "memoria" || recipe.mark === "memoriaII") && areaTiles.length === 2 && (
          <MemoriaJump from={areaTiles[1]} to={areaTiles[0]} upgraded={recipe.mark === "memoriaII"}
            owner={run.color ? { color: run.color, faction: run.faction } : undefined} />
        )}
        {/* Eanautic: the two systems in the order of the areas (left, home). */}
        {recipe.mark === "dive" && areaTiles.length >= 2 && (
          <DiveMark from={areaTiles[0]} to={areaTiles[1]} />
        )}
        {/* Survival Instinct: the adjacent system, then the active one (order of the areas). */}
        {recipe.mark === "survival" && areaTiles.length >= 2 && (
          <SurvivalMark from={areaTiles[0]} to={areaTiles[1]} />
        )}
        {/* The Blade's Orchestra: the flipped home first, then the puppeted homes. */}
        {recipe.mark === "orchestra" && areaTiles.length >= 1 && (
          <OrchestraMark home={areaTiles[0]} puppets={areaTiles.slice(1)} plots={run.plots} />
        )}
        {recipe.mark === "rift" && <SingularityRiftMark targets={targets} replaced={run.replaced ?? []} />}
        {recipe.mark === "tether" && targets.length >= 2 && (
          <VoidTetherMark a={targets[0]} b={targets[1]} />
        )}
        {recipe.mark === "tether" && tetherLeft.length >= 2 && (
          <VoidTetherMark a={tetherLeft[0]} b={tetherLeft[1]} closing />
        )}
        {closing.map((tile) => (
          <WormholePortalMark key={`closing-${tile.position}`} tile={tile} token={run.heroId} closing />
        ))}
        {targets.map((tile, index) =>
          isFactionMark(recipe.mark) ? (
            index === 0 && <FactionFxMarks key={tile.position} mark={recipe.mark} run={run} targets={targets} />
          ) :
          recipe.mark === "rift" || recipe.mark === "tether" || recipe.mark === "benediction" || recipe.mark === "memoria" || recipe.mark === "memoriaII" || recipe.mark === "dive" || recipe.mark === "survival" || recipe.mark === "orchestra" ? null : recipe.mark === "signal" ? (
            <SignalMark key={tile.position} tile={tile} index={index} />
          ) : recipe.mark === "coil" ? (
            <CoilMark key={tile.position} tile={tile} index={index} />
          ) : recipe.mark === "eternity" ? (
            <EternityMark key={tile.position} tile={tile} index={index} owner={run} />
          ) : recipe.mark === "dispatch" ? (
            <DispatchMark key={tile.position} tile={tile} />
          ) : recipe.mark === "fragment" ? (
            <FragmentMark key={tile.position} tile={tile} />
          ) : recipe.mark === "breach" ? (
            <BreachMark
              key={tile.position}
              tile={tile}
              stage={run.heroId.split(":")[0] as BreachStage}
              active={run.heroId.endsWith(":active")}
            />
          ) : recipe.mark === "sever" ? (
            <SeverMark key={tile.position} tile={tile} />
          ) : recipe.mark === "wavefunction" ? (
            <WaveCollapseMark key={tile.position} tile={tile} index={index} />
          ) : recipe.mark === "tide" ? (
            <TideMark key={tile.position} tile={tile} />
          ) : recipe.mark === "voidwing" ? (
            <VoidWingMark key={tile.position} tile={tile} index={index} explore={explored.has(tile.position)} />
          ) : recipe.mark === "keyhole" ? (
            <KeyholeMark key={tile.position} tile={tile} index={index} />
          ) : recipe.mark === "devour" ? (
            <DevourMark
              key={tile.position}
              tile={tile}
              planet={run.planets?.find((p) => p in tile.planets)}
            />
          ) : recipe.mark === "overwing" ? (
            <OverwingMark key={tile.position} tile={tile} />
          ) : recipe.mark === "covenant" ? (
            <CovenantMark key={tile.position} tile={tile} />
          ) : recipe.mark === "archon" ? (
            <ArchonMark key={tile.position} tile={tile} />
          ) : recipe.mark === "timewarp" ? (
            <TimeWarpMark
              key={tile.position}
              tile={tile}
              index={index}
              kind={tokenWarps.has(tile.position) ? "token" : "flagship"}
            />
          ) : recipe.mark === "portal" ? (
            <WormholePortalMark key={tile.position} tile={tile} token={run.heroId} />
          ) : recipe.mark === "nova" ? (
            <NovaMark key={tile.position} tile={tile} />
          ) : recipe.mark === "converter" ? (
            <StellarConverterMark
              key={tile.position}
              tiles={tiles}
              tile={tile}
              planet={run.planets?.find((p) => tile.destroyedPlanets?.includes(p))}
              ownerKeys={[run.faction, run.color].filter((k): k is string => !!k)}
            />
          ) : (
            <TileMarks
              key={tile.position}
              mark={recipe.mark}
              tile={tile}
              index={index}
              planets={run.planets}
              units={run.units}
              victim={run.victim}
              pods={pods}
              heroShips={run.heroShips}
              heroUnits={run.heroUnits}
              heroTechs={run.heroTechs}
              neighbors={recipe.mark === "maw" || recipe.mark === "relay" ? neighborTiles(tiles, tile) : undefined}
              owner={run}
              players={players}
            />
          ),
        )}
      </svg>
    </div>
  );
}
