/**
 * Opening credit cards L1 and L2 (docs/trailer/SCENARIUSZ.md v3, user request 2026-12-09): the
 * user's logo on black with its credit line, 2560x1440 at 60 fps, built by ffmpeg alone (no
 * per-frame screenshots, RULES section 4).
 *
 *   cd frontend
 *   node trailer/openingCards.mjs
 *
 * Look: the logo fades in and pushes in 3 % over the card; the credit lands under it a beat later,
 * a small Ambroise Firmin line over a large Handel Gothic line in a gold gradient; everything fades
 * out together. Sources from the user: `trailer-out/adeptus.webp` (opaque art, feathered into the
 * black), `trailer-out/jugo.webp` (emblem with alpha, 250x270, so it stays small and gets a glow).
 */
import { spawn } from "node:child_process";
import { mkdirSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { fileURLToPath } from "node:url";

const OUT = fileURLToPath(new URL("../../trailer-out/", import.meta.url));
const FONTS = fileURLToPath(new URL("../public/font/", import.meta.url));
const W = 2560;
const H = 1440;
const FPS = 60;
const SECONDS = 2.5;

const CARDS = [
  {
    shot: "L1",
    slug: "studio",
    file: "adeptus.webp",
    logoHeight: 700,
    feather: true,
    small: "a project by",
    large: "STUDIO ADEPTUS RETARDES",
  },
  {
    shot: "L2",
    slug: "skn",
    file: "jugo.webp",
    logoHeight: 420,
    feather: false,
    small: "co-financed by",
    large: "SKN JUGOSŁAWIA",
  },
];

/** A path inside a filtergraph option: forward slashes, escaped drive colon, quoted. */
const filterPath = (path) => `'${path.replace(/\\/g, "/").replace(/:/g, "\\:")}'`;

function render(card) {
  const work = join(OUT, ".cards");
  mkdirSync(work, { recursive: true });
  // Text through files: UTF-8 (Ł) and no drawtext escaping.
  const smallFile = join(work, `${card.shot}-small.txt`);
  const largeFile = join(work, `${card.shot}-large.txt`);
  writeFileSync(smallFile, card.small, "utf8");
  writeFileSync(largeFile, card.large, "utf8");

  const logoCentre = Math.round(H * 0.4);
  const textTop = logoCentre + Math.round(card.logoHeight / 2) + 70;
  const largeY = textTop + 62;
  const out = SECONDS - 0.5;
  const feather = card.feather
    ? ",geq=r='r(X,Y)':g='g(X,Y)':b='b(X,Y)':" +
      "a='255*clip((1-hypot((X-W/2)/(W*0.5),(Y-H*0.47)/(H*0.5)))/0.4,0,1)'"
    : "";
  const glow = card.feather
    ? ""
    : ";[logo]split[lg][lb];[lb]boxblur=28:2,colorchannelmixer=rr=1:gg=0.75:bb=0.35:aa=0.55[halo];" +
      "[halo][lg]overlay=(W-w)/2:(H-h)/2[logo2]";
  const logoOut = card.feather ? "[logo]" : "[logo2]";

  const graph = [
    `color=black:s=${W}x${H}:r=${FPS}:d=${SECONDS},format=rgba[bg]`,
    // Logo: feathered or glowing, slow push-in, fade in and out.
    `[0:v]format=rgba,scale=-1:${card.logoHeight}:flags=lanczos${feather},` +
      `pad=iw+160:ih+160:80:80:color=black@0[logo]` +
      glow,
    `${logoOut}scale=w='iw*(1+0.03*t/${SECONDS})':h=-2:eval=frame:flags=lanczos,` +
      `fade=t=in:st=0:d=0.7:alpha=1,fade=t=out:st=${out}:d=0.5:alpha=1[logoF]`,
    // Credit text as a mask over a still gold gradient.
    `color=black:s=${W}x${H}:r=${FPS}:d=${SECONDS},` +
      `drawtext=fontfile=${filterPath(join(FONTS, "Ambroise Firmin Bold.otf"))}:` +
      `textfile=${filterPath(smallFile)}:fontsize=44:fontcolor=white:x=(w-tw)/2:y=${textTop},` +
      `drawtext=fontfile=${filterPath(join(FONTS, "Handel Gothic D Bold.otf"))}:` +
      `textfile=${filterPath(largeFile)}:fontsize=96:fontcolor=white:x=(w-tw)/2:y=${largeY},` +
      `format=gray[mask]`,
    `gradients=s=${W}x${H}:r=${FPS}:d=${SECONDS}:c0=0xFFF0C2:c1=0xB98330:` +
      `x0=0:y0=${textTop}:x1=0:y1=${largeY + 110}:speed=0,format=rgba[gold]`,
    `[gold][mask]alphamerge,fade=t=in:st=0.45:d=0.6:alpha=1,fade=t=out:st=${out}:d=0.5:alpha=1[text]`,
    `[bg][logoF]overlay=x='(W-w)/2':y='${logoCentre}-h/2':eval=frame[withLogo]`,
    `[withLogo][text]overlay=0:0,format=yuv420p,` +
      `setparams=range=tv:colorspace=bt709:color_primaries=bt709:color_trc=bt709[out]`,
  ].join(";");

  const output = join(OUT, `${card.shot}-${card.slug}-${H}p${FPS}.mp4`);
  const args = [
    "-hide_banner", "-loglevel", "error", "-y",
    "-loop", "1", "-framerate", String(FPS), "-t", String(SECONDS), "-i", join(OUT, card.file),
    "-filter_complex", graph, "-map", "[out]",
    "-c:v", "libx264", "-preset", "slow", "-crf", "12", "-r", String(FPS), "-movflags", "+faststart",
    output,
  ];
  return new Promise((resolve, reject) => {
    const ff = spawn("ffmpeg", args, { stdio: ["ignore", "inherit", "inherit"] });
    ff.on("close", (code) => (code === 0 ? resolve(output) : reject(new Error(`ffmpeg ${code}`))));
  });
}

for (const card of CARDS) {
  console.log(`${card.shot} -> ${await render(card)}`);
}
