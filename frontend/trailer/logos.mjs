/**
 * Opening logo cards of the trailer (L1, L2; T-0251), rendered frame by frame in Chromium into
 * `trailer-out/<L1|L2>-<slug>-cinema-1080p60.mp4`, where `davinci.mjs` picks them up like any shot.
 *
 *   cd frontend
 *   node trailer/logos.mjs
 *
 * Look: black, the logo in the upper-middle (the credit caption sits under it, `captions.mjs`),
 * edges feathered into the black, fade in 0.9 s, a slow 4 % push-in, fade out 0.7 s.
 * Sources (from the user): `trailer-out/adeptus.webp` (opaque art), `trailer-out/jugo.webp` (emblem
 * with alpha).
 */
import { chromium } from "playwright";
import { spawn } from "node:child_process";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
import { SHOTS } from "./timeline.mjs";

const OUT = fileURLToPath(new URL("../../trailer-out/", import.meta.url));
const FPS = 60;

const LOGOS = [
  { shot: "L1", slug: "studio", file: "adeptus.webp", height: 700, feather: true, glow: false },
  { shot: "L2", slug: "skn", file: "jugo.webp", height: 520, feather: false, glow: true },
];

const page = (logo) => {
  const data = readFileSync(join(OUT, logo.file)).toString("base64");
  const mask = logo.feather
    ? "-webkit-mask-image: radial-gradient(ellipse 72% 64% at 50% 46%, #000 58%, transparent 100%);"
    : "";
  const glow = logo.glow ? "filter: drop-shadow(0 0 40px rgb(255 190 90 / 0.25));" : "";
  return `<!doctype html><html><head><style>
    html, body { margin: 0; width: 1920px; height: 1080px; background: #000; overflow: hidden; }
    img { position: absolute; left: 50%; top: 44%; height: ${logo.height}px;
      transform: translate(-50%, -50%) scale(var(--s, 1)); opacity: var(--o, 0); ${mask} ${glow} }
  </style></head><body><img src="data:image/webp;base64,${data}"></body></html>`;
};

const browser = await chromium.launch();
try {
  const tab = await browser.newPage({ viewport: { width: 1920, height: 1080 } });
  for (const logo of LOGOS) {
    const row = SHOTS.find(([shot]) => shot === logo.shot);
    if (!row) throw new Error(`no ${logo.shot} in timeline.mjs`);
    const duration = row[2] - row[1];
    const output = join(OUT, `${logo.shot}-${logo.slug}-cinema-1080p60.mp4`);
    await tab.setContent(page(logo), { waitUntil: "load" });
    const ff = spawn("ffmpeg", [
      "-v", "error", "-y", "-f", "image2pipe", "-framerate", String(FPS), "-c:v", "png", "-i", "-",
      "-c:v", "libx264", "-preset", "slow", "-crf", "14", "-pix_fmt", "yuv420p", output,
    ]);
    const done = new Promise((resolve, reject) =>
      ff.on("close", (code) => (code === 0 ? resolve() : reject(new Error(`ffmpeg ${code}`)))),
    );
    const frames = Math.round(duration * FPS);
    for (let n = 0; n < frames; n += 1) {
      const t = (n + 0.5) / FPS;
      const ease = (x) => 1 - Math.pow(1 - Math.min(1, Math.max(0, x)), 3);
      const opacity = ease(t / 0.9) * ease((duration - t) / 0.7);
      const scale = 1 + 0.04 * (t / duration);
      await tab.evaluate(
        `document.documentElement.style.setProperty("--o", "${opacity}");` +
          `document.documentElement.style.setProperty("--s", "${scale}");`,
      );
      const png = await tab.screenshot({ type: "png" });
      if (!ff.stdin.write(png)) await new Promise((resolve) => ff.stdin.once("drain", resolve));
    }
    ff.stdin.end();
    await done;
    console.log(`${logo.shot} -> ${output}`);
  }
} finally {
  await browser.close();
}
