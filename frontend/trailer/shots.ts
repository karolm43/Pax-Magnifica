/**
 * The trailer shots of `docs/trailer/SCENARIUSZ.md`, one row per `#`. This is the single place to
 * add a shot.
 *
 * Two kinds of shot:
 *
 * - `fx` / `unit`: a dev page that can freeze an effect at `?at=<ms>`; `capture.trailer.ts`
 *   screenshots every frame and encodes it (T-0247). `path` is the dev page address without the
 *   frame parameters - the harness adds `clean=1` (no dev UI, the stage at 1920x1080) and `at=<ms>`.
 * - `live`: the real game; `live.trailer.ts` records it in real time (headed kiosk + ffmpeg
 *   gdigrab, T-0250). `scene` selects the per-shot fixture and action; `durationMs` is the length
 *   of the trimmed clip, not a recipe's own time.
 */
export type DevShot = {
  /** `#` column of `docs/trailer/SCENARIUSZ.md`; the file name gets two digits. */
  number: number;
  /** File name after the number: `20-nova-seed.mp4`. */
  slug: string;
  /** Which dev page plays the effect: `/dev/fx` or `/dev/units`. */
  kind: "fx" | "unit";
  /** Dev page address (the harness appends `clean` and `at`). */
  path: string;
  /** How long the effect runs, in ms. Must match the page (`/dev/fx` is checked). */
  durationMs: number;
  /**
   * A known defect in the effect itself (not in the capture): the row is kept so the shot stays on
   * the list, but a full run leaves it out. `SHOT=<number>` still films it, for inspection.
   */
  skip?: string;
};

/** A live shot: a real game scene recorded by `live.trailer.ts`. */
export type LiveShot = {
  number: number;
  slug: string;
  kind: "live";
  /** Which scene `live.trailer.ts` records (one builder per value). */
  scene: LiveScene;
  /** Length of the trimmed clip in ms (the scene + board effect + a short lead/tail). */
  durationMs: number;
  /** The same defect escape hatch as {@link DevShot.skip}. */
  skip?: string;
};

/** Live scenes the harness knows how to stage. Grows as the live shots land. */
export type LiveScene = "nova-seed";

export type TrailerShot = DevShot | LiveShot;

export function isDevShot(shot: TrailerShot): shot is DevShot {
  return shot.kind !== "live";
}

export function isLiveShot(shot: TrailerShot): shot is LiveShot {
  return shot.kind === "live";
}

export const TRAILER_SHOTS: TrailerShot[] = [
  {
    number: 15,
    slug: "star-forge",
    kind: "fx",
    path: "/dev/fx?fx=signature:abilities:star_forge",
    durationMs: 2800,
  },
  {
    number: 16,
    slug: "war-sun",
    kind: "unit",
    path: "/dev/units?view=heavy&unit=pws&version=1",
    durationMs: 3000,
  },
  {
    // The T-0247 close-up of the same beat: the dev page plays the hero recipe without a game.
    number: 20,
    slug: "nova-seed",
    kind: "fx",
    path: "/dev/fx?fx=hero:muaathero",
    durationMs: 9000,
  },
  {
    // T-0250: the hero played in a real game. The clip opens on the settled map one second before
    // the hero is used, then keeps the portrait scene and the board effect (Nova Seed, with the
    // camera push-in). The file gets the `-live` suffix so it never overwrites the close-up.
    number: 20,
    slug: "nova-seed",
    kind: "live",
    scene: "nova-seed",
    // Nominal: 1 s board lead + the app's decision-to-scene delay (~1.7 s) + 6 050 ms portrait
    // scene + 9 000 ms board effect + 400 ms tail. The spec trims on the measured instants, so
    // the real length varies with the delay.
    durationMs: 18_300,
  },
  {
    number: 21,
    slug: "benediction",
    kind: "fx",
    path: "/dev/fx?fx=hero:mahacthero",
    durationMs: 7200,
  },
  {
    number: 22,
    slug: "singularity",
    kind: "fx",
    path: "/dev/fx?fx=hero:ghosthero",
    durationMs: 7600,
  },
  {
    number: 23,
    slug: "void-transference",
    kind: "fx",
    path: "/dev/fx?fx=hero:letnevhero",
    durationMs: 5200,
  },
  {
    number: 24,
    slug: "dark-space",
    kind: "fx",
    path: "/dev/fx?fx=hero:l1z1xhero",
    durationMs: 4600,
  },
  {
    // The board effect is the trailer's shot; the portrait scene (`&scene=1`) is the same beat,
    // full screen, and keeps its own file.
    number: 25,
    slug: "orchestra",
    kind: "fx",
    path: "/dev/fx?fx=moment:orchestra",
    durationMs: 8000,
  },
  {
    number: 25,
    slug: "orchestra-scene",
    kind: "fx",
    path: "/dev/fx?fx=moment:orchestra&scene=1",
    durationMs: 6000,
  },
  {
    number: 26,
    slug: "stellar-converter",
    kind: "fx",
    path: "/dev/fx?fx=relic:stellarconverter",
    durationMs: 8200,
  },
];

/** The video file of one shot: `<NN>-<slug>.mp4`; live shots get `-live` so close-ups survive. */
export function shotFileName(shot: TrailerShot): string {
  const suffix = shot.kind === "live" ? "-live" : "";
  return `${String(shot.number).padStart(2, "0")}-${shot.slug}${suffix}.mp4`;
}

/** The dev page address of one frozen frame: the shot's path plus `clean=1` and `at=<ms>`. */
export function shotUrl(shot: DevShot, at: number): string {
  const [path, query = ""] = shot.path.split("?");
  const params = new URLSearchParams(query);
  params.set("clean", "1");
  params.set("at", String(at));
  return `${path}?${params.toString()}`;
}

/** Captured frames per second of every clip. */
export const FPS = 30;

/** How many frames the clip of one shot has (rounded, so a 2800 ms recipe gives 84 frames). */
export function frameCount(shot: TrailerShot): number {
  return Math.max(1, Math.round((shot.durationMs * FPS) / 1000));
}

/**
 * The animation time of frame `index`. Rounded to whole ms because the page's `?at=` is ms; two
 * neighbouring frames are never the same instant (30 fps is 33.3 ms).
 */
export function frameMs(index: number): number {
  return Math.round((index * 1000) / FPS);
}
