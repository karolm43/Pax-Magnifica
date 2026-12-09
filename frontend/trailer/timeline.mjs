/**
 * The trailer v2 cut (`docs/trailer/SCENARIUSZ.md`): one table for the final render (`edit.mjs`),
 * the DaVinci export (`davinci.mjs`) and the captions.
 *
 * A shot: `{ id, from, to, note, src?, in?, zoom?, at?, fadeIn?, fadeOut?, look? }`
 * - `src`  - the cinema clip to cut from (default: the shot's own `id`), e.g. "16" for the battle;
 * - `in`   - where the slot starts inside that clip, in seconds;
 * - `zoom` - `[start, end]` scale of a slow push (1 = the full frame);
 * - `at`   - `[x, y]` centre of the push, 0..1 of the frame (default the middle);
 * - `fadeIn` / `fadeOut` - dip from / to black, seconds (a hard cut otherwise);
 * - `look` - "blur": the clip blurred and darkened, a backdrop for title cards; "black": no clip.
 */
export const TRAILER_SECONDS = 162;

export const SHOTS = [
  // Act I - silence
  { id: "L1", from: 0, to: 3.5, note: "Studio logo" },
  { id: "L2", from: 3.5, to: 7, note: "SKN Jugosławia logo" },
  { id: "04", from: 7, to: 15, note: "Galaxy, push in to Mecatol Rex", in: 1, zoom: [1, 1.35], at: [0.49, 0.47], fadeIn: 1 },
  // Act II - the claimants (first hit at 15 s)
  { id: "05", from: 15, to: 20, note: "Muaat portrait", in: 1, zoom: [1.45, 1.55], at: [0.24, 0.62] },
  { id: "07", from: 20, to: 22, note: "Mahact portrait", in: 2.6, zoom: [1.45, 1.5], at: [0.24, 0.62] },
  { id: "08", from: 22, to: 24, note: "Creuss portrait", in: 2.6, zoom: [1.45, 1.5], at: [0.24, 0.62] },
  { id: "09", from: 24, to: 26, note: "Letnev portrait", in: 2.6, zoom: [1.45, 1.5], at: [0.24, 0.62] },
  { id: "10", from: 26, to: 28, note: "L1Z1X portrait", in: 2.6, zoom: [1.45, 1.5], at: [0.24, 0.62] },
  { id: "06", from: 28, to: 32.8, note: "Firmament portrait", in: 2.6, zoom: [1.45, 1.52], at: [0.24, 0.62] },
  { id: "06b", from: 32.8, to: 33, note: "Obsidian flash", src: "06", in: 13.5, zoom: [1.55, 1.55], at: [0.24, 0.62] },
  { id: "14", from: 33, to: 35.6, note: "Muaat fleet flies in", src: "16", in: 0.9, zoom: [1.35, 1.5], at: [0.5, 0.62] },
  { id: "17", from: 35.6, to: 38.2, note: "Dice on the table", src: "16", in: 9.4, zoom: [1.25, 1.35], at: [0.3, 0.45] },
  { id: "16a", from: 38.2, to: 40.6, note: "Volley", src: "16", in: 12.6, zoom: [1.1, 1.15] },
  { id: "16b", from: 40.6, to: 43, note: "Hits", src: "16", in: 15.6, zoom: [1.15, 1.25], at: [0.45, 0.45], fadeOut: 0.3 },
  // Act III - betrayal (the breath in the music)
  { id: "27", from: 43, to: 53, note: "Galactic Council vote", in: 0.4, zoom: [1, 1.08], fadeIn: 0.4, fadeOut: 0.3 },
  { id: "25", from: 53, to: 63, note: "The Blade's Orchestra", in: 1, fadeIn: 0.3, fadeOut: 0.8 },
  { id: "19", from: 63, to: 66, note: "Black", look: "black" },
  // Act IV - heroes and war (the climax, hit at 66 s)
  { id: "20", from: 66, to: 78, note: "Nova Seed", in: 1, zoom: [1, 1.12] },
  { id: "21", from: 78, to: 83, note: "Benediction (Mahact)", in: 6.1, zoom: [1.2, 1.3] },
  { id: "22", from: 83, to: 88, note: "Singularity Reactor (Creuss)", in: 6.1, zoom: [1.2, 1.3] },
  { id: "23", from: 88, to: 93, note: "Void Transference (Letnev)", in: 6.1, zoom: [1.2, 1.3] },
  { id: "24", from: 93, to: 98, note: "Dark Space Navigation (L1Z1X)", in: 6.1, zoom: [1.2, 1.3] },
  { id: "16", from: 98, to: 118, note: "Big space battle", in: 21, zoom: [1, 1.06] },
  { id: "26", from: 118, to: 124, note: "Stellar Converter", in: 1.8, zoom: [1.15, 1.3] },
  { id: "29", from: 124, to: 130, note: "Victory screen", in: 2, zoom: [1, 1.05], fadeOut: 1 },
  // Finale - the quiet outro
  { id: "30", from: 130, to: 150, note: "Title + PAX over the galaxy", src: "04", in: 0, look: "blur", zoom: [1.1, 1.25], fadeIn: 1.2, fadeOut: 1.5 },
  { id: "31", from: 150, to: 162, note: "Release date", look: "black" },
];

// [from s, to s, text, style] - styles in `captions.mjs` (lore = lower third by default).
export const CAPTIONS = [
  [0.3, 3.3, "An ADEPTUS RETARDES production", "credit"],
  [3.8, 6.8, "Co-funded by SKN Jugosławia", "credit"],
  [8.0, 14.6, "Three thousand years after the Lazax fell, the throne on Mecatol Rex is still empty."],
  [15.4, 19.8, "Every great house wants it."],
  [28.6, 32.8, "Some will tell you they don't."],
  [38.2, 42.8, "You move the fleets. The dice decide what's left of them."],
  [44.4, 51.6, "Between wars, the Galactic Council writes the laws you'll have to break."],
  [54.4, 62.4, "Under the Firmament's mask, the Obsidian had been counting votes."],
  [66.6, 71.4, "Every faction has one hero, and one chance to use it."],
  [72.0, 77.6, "The Embers of Muaat use theirs to set off a star."],
  [101.0, 107.0, "Every combat roll is a real d10, thrown on the table."],
  [118.4, 123.8, "Some relics can erase a planet from the map."],
  [124.4, 129.8, "Ten victory points, and the throne is yours."],
  [131.0, 139.0, "PAX MAGNIFICA · BELLUM GLORIOSUM", "title"],
  [140.0, 148.6, "PAX 1.0  ·  60 agendas  ·  47 technologies  ·  25 relics  ·  22 leaders", "stat"],
  [150.8, 160.5, "BETA | DECEMBER 25", "date"],
];
