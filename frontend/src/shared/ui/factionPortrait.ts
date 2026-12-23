import type { CSSProperties } from "react";

/** Middle of the face on each portrait in `public/faction_portraits`, in % of the picture's width and height. */
const FACES: Record<string, [number, number]> = {
  arborec: [40, 50], argent: [46, 20], augers: [51, 26], axis: [54, 23], bastion: [63, 25], bentor: [62, 25],
  bentor2: [70, 42], cabal: [25, 37], celdauri: [50, 22], cheiran: [50, 38], crimson: [59, 24], cymiae: [57, 15],
  deepwrought: [54, 40], dihmohn: [46, 25], edyn: [51, 20], empyrean: [50, 22], firmament: [50, 30], florzen: [56, 32],
  freesystems: [56, 30], ghemina: [32, 28], ghost: [54, 22], ghoti: [42, 30], gledge: [54, 25], hacan: [60, 24],
  jolnar: [50, 22], keleres: [45, 13], khrask: [58, 35], kjalengard: [67, 14], kollecc: [56, 20], kolume: [50, 23],
  kortali: [57, 20], kyro: [57, 23], l1z1x: [50, 21], lanefir: [60, 42], letnev: [35, 22], lizho: [62, 22],
  mahact: [44, 22], mentak: [50, 13], mirveda: [51, 36], mortheus: [46, 50], muaat: [52, 23], mykomentori: [46, 26],
  naalu: [56, 15], naaz: [33, 22], nekro: [51, 55], nivyn: [62, 18], nokar: [48, 24], nomad: [53, 19],
  obsidian: [50, 32], olradin: [46, 21], ralnel: [68, 29], rohdhna: [42, 16], saar: [57, 20], sardakk: [65, 28],
  sol: [47, 23], titans: [54, 12], tnelis: [51, 46], vaden: [45, 29], vaylerian: [57, 25], veldyr: [62, 20],
  winnu: [54, 17], xxcha: [76, 47], yin: [59, 19], yssaril: [48, 27], zealots: [64, 26], zelian: [50, 50],
};

/** Picture height / width; a few files differ slightly, which moves the face by a pixel or two at seat size. */
const RATIO = 1.34;

/**
 * Background styles for a square crop round the face. `zoom` = picture width / box width.
 * The caller draws the emblem instead when the picture at `src` is missing.
 */
export function faceCrop(src: string, faction: string, zoom = 1.9): CSSProperties {
  const [x, y] = FACES[faction] ?? [50, 18];
  const at = (face: number, size: number, goal: number) =>
    `${Math.max(0, Math.min(100, (((face / 100) * size - goal) / (size - 1)) * 100))}%`;
  return {
    backgroundImage: `url("${src}")`,
    backgroundSize: `${zoom * 100}% auto`,
    backgroundPosition: `${at(x, zoom, 0.5)} ${at(y, zoom * RATIO, 0.45)}`,
    backgroundRepeat: "no-repeat",
  };
}
