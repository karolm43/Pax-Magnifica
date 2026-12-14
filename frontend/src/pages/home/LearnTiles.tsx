/*
 * Three "Learn" tiles below the home hero (T-0472): Rules, Faction Codex and
 * How a round works. Tiles link to their routes (/rules exists; /codex and
 * /round arrive with T-0480). Art reuses existing faction portraits and
 * degrades to the gradient alone when an image is missing.
 */
import { Link } from "react-router-dom";
import { useState } from "react";
import styles from "./LearnTiles.module.css";

interface LearnTile {
  title: string;
  href: string;
  blurb: string;
  image: string;
}

const TILES: LearnTile[] = [
  {
    title: "Rules",
    href: "/rules",
    blurb: "The Living Rules Reference and the rulings that govern every game.",
    image: "/faction_portraits/sol.png",
  },
  {
    title: "Faction Codex",
    href: "/codex",
    blurb: "Every faction up close: abilities, leaders, technology and lore.",
    image: "/faction_portraits/hacan.png",
  },
  {
    title: "How a round works",
    href: "/round",
    blurb: "Strategy, action, movement and the road to ten points — step by step.",
    image: "/faction_portraits/letnev.png",
  },
];

function Tile({ tile }: { tile: LearnTile }) {
  const [imageOk, setImageOk] = useState(true);
  // No aria-describedby on the blurb: it is part of the link's own text, so
  // pointing the description at it announced the blurb twice.
  return (
    <Link to={tile.href} className={styles.tile}>
      {imageOk && (
        <img
          src={tile.image}
          alt=""
          className={styles.tileArt}
          loading="lazy"
          onError={() => setImageOk(false)}
        />
      )}
      <span className={styles.tileShade} aria-hidden />
      <span className={styles.tileBody}>
        <span className={styles.tileTitle}>{tile.title}</span>
        <span className={styles.tileBlurb}>
          {tile.blurb}
        </span>
        <span className={styles.tileCta}>Open →</span>
      </span>
    </Link>
  );
}

export default function LearnTiles() {
  return (
    <section aria-label="Learn the game" className={styles.section}>
      <h2 className={styles.heading}>Learn the game</h2>
      <ul className={styles.grid}>
        {TILES.map((tile) => (
          <li key={tile.href}>
            <Tile tile={tile} />
          </li>
        ))}
      </ul>
    </section>
  );
}
