import { useMemo, useState, type CSSProperties } from "react";
import { usePortrait, type PortraitArt } from "@/domains/setup/FactionBackdrop";
import { homePlanetArt } from "@/domains/setup/introDossier";
import { planets } from "@/entities/data/planets";
import type { PlanetArt } from "@/entities/lookup/planetTileArt";
import { PlanetCutout } from "@/shared/ui/PlanetGlobe";
import styles from "./BoardScene.module.css";

/*
 * What stands behind the boxes of the faction sheet, as on the printed one: the home planets, thin
 * orbit lines round them and the figure in the faction's light. Decoration only, all of it hidden
 * from the accessibility tree and from the pointer.
 */

/** Places of the home planets, largest first: centre and diameter in % of the scene's width. */
const PLACES: Record<number, { x: number; y: number; d: number }[]> = {
  1: [{ x: 13, y: 24, d: 37 }],
  2: [{ x: 9, y: 19, d: 31 }, { x: 34, y: 41, d: 25 }],
  3: [{ x: 9, y: 19, d: 31 }, { x: 34, y: 41, d: 23 }, { x: 96, y: 17, d: 15 }],
  4: [{ x: 9, y: 19, d: 31 }, { x: 34, y: 41, d: 23 }, { x: 96, y: 17, d: 15 }, { x: 40, y: 12, d: 8 }],
};

/** A round planet may hide behind a box; a rock or a station is told by its shape, so it hangs above them. */
const SHAPE_Y = 25;

const homePlanetIds = (faction: string) =>
  planets.filter((p) => p.factionHomeworld === faction && p.tileId).map((p) => p.id);

/** Radius the globes are drawn at (px); `.globe` scales them to their place in the scene. */
const GLOBE_R = 100;

/** One home planet, in its own shape, lit from the figure's side. */
function Globe({ art }: { art: PlanetArt }) {
  const [failed, setFailed] = useState(false);
  if (failed) return null;
  return (
    <div className={styles.globe} data-shaped={art.outline ? true : undefined}>
      <PlanetCutout art={art} globeR={GLOBE_R} shadeClassName={styles.shade} onError={() => setFailed(true)} />
    </div>
  );
}

function HomePlanets({ faction }: { faction: string }) {
  const homes = useMemo(() => homePlanetArt({ home_planets: homePlanetIds(faction) }).slice(0, 4), [faction]);
  if (homes.length === 0) return null;
  const places = PLACES[homes.length];
  return (
    <>
      <svg className={styles.orbits} viewBox="-100 -100 200 200" style={{ left: `${places[0].x}%`, top: `${places[0].y}%` }}>
        {[29, 48, 74, 98].map((r) => (
          <circle key={r} r={r} />
        ))}
        <path d="M22 -22 L69 -69 M22 22 L69 69 M-31 0 H-98 M0 31 V98" />
      </svg>
      {homes.map(({ id, art }, i) => (
        <div
          key={id}
          className={styles.planet}
          style={{ left: `${places[i].x}%`, top: `${art.outline ? Math.min(places[i].y, SHAPE_Y) : places[i].y}%`, "--d": places[i].d } as CSSProperties}
        >
          <Globe art={art} />
        </div>
      ))}
    </>
  );
}

/** Height of the figure as if the picture were cut to it; a wide figure is held by its width. */
function figureStyle(art: PortraitArt): CSSProperties {
  const tall = art.kind === "figure" && art.foot >= 0.05 ? 90 : 60;
  const seen = 1 - art.top - art.bottom;
  const halfWidth = `min(${((tall / seen) * art.ratio * art.width) / 2}cqh, 37cqw)`;
  return {
    // Clear of the unit boxes on its left (they end at the middle of the scene); a broad one leans into the open right side.
    left: `clamp(75.5cqw, calc(51cqw + ${halfWidth}), 79cqw)`,
    height: `min(${tall / seen}cqh, ${74 / (art.width * art.ratio)}cqw)`,
    aspectRatio: art.ratio,
    transform: `translate(${-(art.left + art.width / 2) * 100}%, ${art.bottom * 100}%)`,
  };
}

function Portrait({ faction, leaders }: { faction: string; leaders?: string[] }) {
  const art = usePortrait(faction, leaders);
  if (!art) return null;
  return (
    <img
      src={art.src}
      alt=""
      decoding="sync"
      className={styles.portrait}
      data-kind={art.kind}
      data-free={art.foot < 0.05 || art.kind !== "figure" || undefined}
      style={figureStyle(art)}
    />
  );
}

export function BoardScene({ faction, leaders }: { faction: string; leaders?: string[] }) {
  return (
    <div className={styles.scene} aria-hidden="true">
      <HomePlanets faction={faction} />
      <span className={styles.light} />
      <Portrait faction={faction} leaders={leaders} />
    </div>
  );
}
