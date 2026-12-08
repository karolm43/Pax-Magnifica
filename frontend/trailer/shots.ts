/**
 * The trailer shots the dev animation pages can play without a game (T-0247), one row per `#` of
 * `docs/trailer/SCENARIUSZ.md`. This is the single place to add a shot: the capture harness turns
 * every row into `<NN>-<slug>.mp4` in `trailer-out/` at the repo root.
 *
 * `path` is the dev page address without the frame parameters - the harness adds `clean=1` (no dev
 * UI, the stage at 1920x1080) and `at=<ms>` (the frozen frame) to it. `durationMs` is the effect's
 * own length (the recipe's `ms`, or the salvo window on `/dev/units`), so the video is exactly as
 * long as the animation.
 *
 * Shot numbers 01-14, 16 (the battle), 17-19 and 27-31 need a live game and are the next ticket.
 */
export type TrailerShot = {
  /** `#` column of `docs/trailer/SCENARIUSZ.md`; the file name gets two digits. */
  number: number;
  /** File name after the number: `20-nova-seed.mp4`. */
  slug: string;
  /** Dev page address that selects the effect (`at` and `clean` are appended). */
  path: string;
  /** How long the effect runs, in ms. Must match the page (the harness checks `/dev/fx`). */
  durationMs: number;
  /**
   * Which ready signal the page shows: `/dev/fx` freezes at `at` and puts the time in
   * `data-frozen`; `/dev/units` freezes at `at` and marks itself ready with a plain `data-frozen`.
   */
  stage: "fx" | "unit";
  /**
   * A known defect in the effect itself (not in the capture): the row is kept so the shot stays on
   * the list, but a full run leaves it out. `SHOT=<number>` still films it, for inspection.
   */
  skip?: string;
};

export const TRAILER_SHOTS: TrailerShot[] = [
  {
    number: 15,
    slug: "star-forge",
    path: "/dev/fx?fx=signature:abilities:star_forge",
    durationMs: 2800,
    stage: "fx",
  },
  {
    number: 16,
    slug: "war-sun",
    path: "/dev/units?view=heavy&unit=pws&version=1",
    durationMs: 3000,
    stage: "unit",
  },
  {
    number: 20,
    slug: "nova-seed",
    path: "/dev/fx?fx=hero:muaathero",
    durationMs: 9000,
    stage: "fx",
  },
  {
    number: 21,
    slug: "benediction",
    path: "/dev/fx?fx=hero:mahacthero",
    durationMs: 7200,
    stage: "fx",
  },
  {
    number: 22,
    slug: "singularity",
    path: "/dev/fx?fx=hero:ghosthero",
    durationMs: 7600,
    stage: "fx",
  },
  {
    number: 23,
    slug: "void-transference",
    path: "/dev/fx?fx=hero:letnevhero",
    durationMs: 5200,
    stage: "fx",
  },
  {
    number: 24,
    slug: "dark-space",
    path: "/dev/fx?fx=hero:l1z1xhero",
    durationMs: 4600,
    stage: "fx",
  },
  {
    // The board effect is the trailer's shot; the portrait scene (`&scene=1`) is the same beat,
    // full screen, and keeps its own file.
    number: 25,
    slug: "orchestra",
    path: "/dev/fx?fx=moment:orchestra",
    durationMs: 8000,
    stage: "fx",
  },
  {
    number: 25,
    slug: "orchestra-scene",
    path: "/dev/fx?fx=moment:orchestra&scene=1",
    durationMs: 6000,
    stage: "fx",
  },
  {
    number: 26,
    slug: "stellar-converter",
    path: "/dev/fx?fx=relic:stellarconverter",
    durationMs: 8200,
    stage: "fx",
  },
];

/** The video file of one shot: `<NN>-<slug>.mp4`. */
export function shotFileName(shot: TrailerShot): string {
  return `${String(shot.number).padStart(2, "0")}-${shot.slug}.mp4`;
}

/** The dev page address of one frozen frame: the shot's path plus `clean=1` and `at=<ms>`. */
export function shotUrl(shot: TrailerShot, at: number): string {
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
