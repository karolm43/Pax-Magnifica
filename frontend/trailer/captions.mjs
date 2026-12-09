/**
 * Trailer v2 captions as transparent overlay clips (T-0251): every caption of `timeline.mjs` is
 * drawn by Chromium with the game's own typefaces and rendered frame by frame into a ProRes 4444
 * `.mov` with alpha, laid on V2 of the DaVinci timeline (`davinci.mjs`).
 *
 * Styles (4th field of a caption, default `lore`):
 * - `lore`   - Ambroise Firmin, warm ivory, lower third: narration over gameplay;
 * - `center` - the same voice, centred: over black or a portrait;
 * - `credit` - small tracked capitals, centred: the opening credits;
 * - `title`  - Handel Gothic (the TI title face), gold, two lines split on " · ";
 * - `stat`   - Handel Gothic, tracked, centred: the PAX numbers;
 * - `date`   - Handel Gothic, "BETA" over the date, split on " | ".
 *
 * Motion: in 0.7 s (blur 8 px -> 0, rise 10 px, tracking opens), hold, out 0.6 s (soft blur).
 */
import { chromium } from "playwright";
import { spawn } from "node:child_process";
import { mkdirSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { fileURLToPath } from "node:url";

const FONT_DIR = fileURLToPath(new URL("../public/font/", import.meta.url));
// Embedded as data URLs: a page set with `setContent` may not fetch file:// fonts.
const fontData = (file) =>
  `data:font/otf;base64,${readFileSync(join(FONT_DIR, file)).toString("base64")}`;

const CSS = `
@font-face { font-family: "Ambroise"; src: url("${fontData("Ambroise Firmin Bold.otf")}"); }
@font-face { font-family: "Handel"; src: url("${fontData("Handel Gothic D Bold.otf")}"); }
html, body { margin: 0; width: 1920px; height: 1080px; background: transparent; overflow: hidden; }
.stage { position: absolute; inset: 0; display: flex; flex-direction: column; align-items: center;
  justify-content: center; text-align: center; }
.stage.lore { justify-content: flex-end; padding-bottom: 130px; box-sizing: border-box; }
/* A soft dark band under narration, so ivory text reads over a bright supernova. */
.stage.lore::before { content: ""; position: absolute; left: 0; right: 0; bottom: 0; height: 360px;
  background: radial-gradient(ellipse 60% 70% at 50% 75%, rgb(0 0 0 / 0.55), transparent 70%);
  opacity: var(--scrim, 0); }
/* Credits sit under the logo card's art (logos.mjs puts the logo in the upper-middle). */
.stage.credit { justify-content: flex-end; padding-bottom: 120px; box-sizing: border-box; }
.line { position: relative; will-change: filter, opacity, transform; }
.lore .line, .center .line {
  font-family: "Ambroise"; font-size: 52px; color: #f1e8d4; max-width: 1400px; line-height: 1.3;
  text-wrap: balance;
  text-shadow: 0 0 18px rgb(0 0 0 / 0.95), 0 0 42px rgb(0 0 0 / 0.75), 0 2px 3px rgb(0 0 0 / 0.9);
}
.credit .line {
  font-family: "Ambroise"; font-size: 34px; color: #d9d0bd; text-transform: uppercase;
  text-shadow: 0 0 20px rgb(0 0 0 / 0.9);
}
.title .line, .stat .line, .date .line { font-family: "Handel"; text-transform: uppercase; }
.title .a {
  font-size: 128px; background: linear-gradient(180deg, #fff3cf 0%, #f0cd7a 45%, #b07a2e 100%);
  -webkit-background-clip: text; background-clip: text; color: transparent;
  filter: drop-shadow(0 0 28px rgb(240 190 90 / 0.35)) drop-shadow(0 4px 6px rgb(0 0 0 / 0.9));
}
.title .b { font-size: 40px; color: #cdbf9f; margin-top: 18px; text-shadow: 0 0 20px rgb(0 0 0 / 0.9); }
.stat .a { font-size: 42px; color: #e9dcc0; text-shadow: 0 0 22px rgb(0 0 0 / 0.95); }
.date .a { font-size: 52px; color: #cdbf9f; text-shadow: 0 0 20px rgb(0 0 0 / 0.9); }
.date .b {
  font-size: 104px; margin-top: 12px; background: linear-gradient(180deg, #fff3cf, #e8c06a 55%, #a8742a);
  -webkit-background-clip: text; background-clip: text; color: transparent;
  filter: drop-shadow(0 0 26px rgb(240 190 90 / 0.3)) drop-shadow(0 4px 6px rgb(0 0 0 / 0.9));
}
`;

/** Tracking (em) at rest and at full open, per style. */
const TRACKING = {
  lore: [0.01, 0.035],
  center: [0.01, 0.035],
  credit: [0.18, 0.3],
  title: [0.1, 0.18],
  stat: [0.08, 0.14],
  date: [0.12, 0.22],
};

function lines(style, text) {
  if (style === "title") return text.split(" · ");
  if (style === "date") return text.split(" | ");
  return [text];
}

const esc = (text) => text.replace(/&/g, "&amp;").replace(/</g, "&lt;");

function html(style, text) {
  const parts = lines(style, text)
    .map((part, i) => `<div class="line ${i === 0 ? "a" : "b"}">${esc(part)}</div>`)
    .join("");
  return `<!doctype html><html><head><meta charset="utf-8"><style>${CSS}</style></head>` +
    `<body><div class="stage ${style}">${parts}</div></body></html>`;
}

/** Page-side: the look of every line at `t` seconds of a `d`-second caption. */
const APPLY = `(([t, d, track0, track1]) => {
  const clamp = (x) => Math.min(1, Math.max(0, x));
  const out = (x) => 1 - Math.pow(1 - x, 3);
  const lines = [...document.querySelectorAll(".line")];
  const stage = document.querySelector(".stage");
  stage.style.setProperty("--scrim", String(out(clamp(t / 0.7)) * out(clamp((d - t) / 0.6))));
  lines.forEach((el, i) => {
    const delay = i * 0.25;
    const a = out(clamp((t - delay) / 0.7));
    const b = out(clamp((d - t) / 0.6));
    el.style.opacity = String(a * b);
    el.style.transform = "translateY(" + ((1 - a) * 10).toFixed(2) + "px)";
    const blur = (1 - a) * 8 + (1 - b) * 5;
    // Keep the stylesheet's own filter (the gold glow) and add the motion blur after it.
    if (el.dataset.f === undefined) {
      const own = getComputedStyle(el).filter;
      el.dataset.f = own === "none" ? "" : own;
    }
    el.style.filter = el.dataset.f + (blur > 0.01 ? " blur(" + blur.toFixed(2) + "px)" : "");
    el.style.letterSpacing = (track0 + (track1 - track0) * (0.5 * a + 0.5 * (t / d))).toFixed(4) + "em";
  });
})`;

/**
 * Renders every caption to `<dir>/<index>.mov` (ProRes 4444 + alpha). Returns the file per index.
 * @param {Array<[number, number, string, string?]>} captions
 */
export async function renderCaptions(captions, dir, fps) {
  mkdirSync(dir, { recursive: true });
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1920, height: 1080 } });
  const files = [];
  try {
    for (const [index, [from, to, text, style = "lore"]] of captions.entries()) {
      const duration = to - from;
      const frames = Math.round(duration * fps);
      const file = join(dir, `${String(index).padStart(2, "0")}.mov`);
      await page.setContent(html(style, text), { waitUntil: "load" });
      await page.evaluate("document.fonts.ready");
      const [t0, t1] = TRACKING[style] ?? TRACKING.lore;
      const ff = spawn("ffmpeg", [
        "-v", "error", "-y", "-f", "image2pipe", "-framerate", String(fps), "-c:v", "png", "-i", "-",
        "-c:v", "prores_ks", "-profile:v", "4444", "-pix_fmt", "yuva444p10le", "-vendor", "apl0", file,
      ]);
      const done = new Promise((resolve, reject) =>
        ff.on("close", (code) => (code === 0 ? resolve() : reject(new Error(`ffmpeg ${code} on caption ${index}`)))),
      );
      for (let n = 0; n < frames; n += 1) {
        await page.evaluate(`${APPLY}([${(n + 0.5) / fps}, ${duration}, ${t0}, ${t1}])`);
        const png = await page.screenshot({ type: "png", omitBackground: true });
        if (!ff.stdin.write(png)) await new Promise((resolve) => ff.stdin.once("drain", resolve));
      }
      ff.stdin.end();
      await done;
      files.push(file);
      console.log(`caption ${String(index).padStart(2, "0")} ${style.padEnd(6)} ${text}`);
    }
  } finally {
    await browser.close();
  }
  return files;
}
