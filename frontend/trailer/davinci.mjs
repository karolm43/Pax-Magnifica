/**
 * Trailer v2 export for DaVinci Resolve (T-0251): the same cut as `edit.mjs`, as an editable
 * timeline.
 *
 *   cd frontend
 *   node trailer/davinci.mjs
 *
 * Writes `trailer-out/davinci/`:
 * - `PAX-trailer.fcpxml` - the timeline (1920x1080, 60 fps). Resolve: an empty project set to
 *   1920x1080 / 60 fps first, then File > Import > Timeline. V1 = every shot cut from its cinema
 *   clip at the same in-point as the finished trailer, with the push's start scale; black slots stay
 *   empty. V2 = the captions (`captions/`, ProRes 4444 + alpha). A1 = the cut music.
 * - `napisy.srt` - the captions as plain subtitles, a fallback.
 * - `muzyka-montaz.wav` - the cut "Victory".
 *
 * Dips to black, the pushes' motion and the blur behind the title are left to Resolve; the
 * finished render (`TRAILER.mp4`) has them.
 */
import { mkdirSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { pathToFileURL } from "node:url";
import { CAPTIONS, SHOTS, TRAILER_SECONDS } from "./timeline.mjs";
import { renderCaptions } from "./captions.mjs";
import { clipFor, cutMusic, FPS, OUT } from "./media.mjs";

const DV = join(OUT, "davinci");
mkdirSync(DV, { recursive: true });

const t = (seconds) => `${Math.round(seconds * FPS)}/${FPS}s`;
const xml = (text) =>
  String(text).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
const srtTime = (seconds) => {
  const ms = Math.round(seconds * 1000);
  const pad = (n, w = 2) => String(n).padStart(w, "0");
  return `${pad(Math.floor(ms / 3600000))}:${pad(Math.floor(ms / 60000) % 60)}:${pad(Math.floor(ms / 1000) % 60)},${pad(ms % 1000, 3)}`;
};

const music = join(DV, "muzyka-montaz.wav");
cutMusic(music);
writeFileSync(
  join(DV, "napisy.srt"),
  CAPTIONS.map(([from, to, text], i) => `${i + 1}\n${srtTime(from)} --> ${srtTime(to)}\n${text}\n`).join("\n"),
  "utf8",
);

const formats = new Map();
const formatId = (w, h, fps) => {
  const key = `${w}x${h}@${fps}`;
  if (!formats.has(key)) formats.set(key, { id: `f${formats.size + 1}`, w, h, fps });
  return formats.get(key).id;
};
formatId(1920, 1080, FPS);

const assets = new Map();
const spine = [];
for (const shot of SHOTS) {
  const src = shot.src ?? shot.id;
  const clip = shot.look === "black" ? null : clipFor(src);
  if (!clip) {
    spine.push({ gap: true, shot });
    continue;
  }
  if (!assets.has(clip.file)) {
    assets.set(clip.file, {
      id: `a${assets.size + 1}`,
      xml: (id) =>
        `<asset id="${id}" name="${xml(src)}" src="${pathToFileURL(clip.file).href}" start="0s" ` +
        `duration="${clip.frames}/${clip.fps}s" hasVideo="1" hasAudio="0" ` +
        `format="${formatId(clip.width, clip.height, clip.fps)}"/>`,
    });
  }
  spine.push({ gap: false, shot, asset: assets.get(clip.file).id, format: formatId(clip.width, clip.height, clip.fps) });
}

const captionFiles = await renderCaptions(CAPTIONS, join(DV, "captions"), FPS);
const captionAssets = CAPTIONS.map(
  ([from, to, text], i) =>
    `<asset id="c${i}" name="caption ${i}: ${xml(text)}" src="${pathToFileURL(captionFiles[i]).href}" ` +
    `start="0s" duration="${t(to - from)}" hasVideo="1" hasAudio="0" format="f1"/>`,
);

const spineXml = spine.map((item, i) => {
  const { shot } = item;
  const connected = [];
  if (i === 0) {
    connected.push(
      `<asset-clip ref="music" lane="-1" offset="0s" start="0s" duration="${t(TRAILER_SECONDS)}" name="Victory (cut)"/>`,
    );
  }
  const start = item.gap ? 0 : (shot.in ?? 0);
  CAPTIONS.forEach(([from, to, text], c) => {
    if (from >= shot.from && from < shot.to) {
      connected.push(
        `<asset-clip ref="c${c}" lane="1" offset="${t(start + (from - shot.from))}" start="0s" ` +
          `duration="${t(to - from)}" name="${xml(text)}"/>`,
      );
    }
  });
  const inner = connected.map((line) => `\n            ${line}`).join("") + (connected.length ? "\n          " : "");
  const name = `#${xml(shot.id)} ${xml(shot.note)}`;
  if (item.gap) {
    return `          <gap name="${name}" offset="${t(shot.from)}" start="0s" duration="${t(shot.to - shot.from)}">${inner}</gap>`;
  }
  const scale = (shot.zoom ?? [1, 1])[0];
  const transform = scale !== 1 ? `\n            <adjust-transform scale="${scale} ${scale}"/>` : "";
  return (
    `          <asset-clip ref="${item.asset}" name="${name}" offset="${t(shot.from)}" start="${t(start)}" ` +
    `duration="${t(shot.to - shot.from)}" format="${item.format}" tcFormat="NDF">${transform}${inner}` +
    `${transform && !inner ? "\n          " : ""}</asset-clip>`
  );
});

const fcpxml = `<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE fcpxml>
<fcpxml version="1.8">
  <resources>
    ${[...formats.values()].map((f) => `<format id="${f.id}" frameDuration="1/${f.fps}s" width="${f.w}" height="${f.h}"/>`).join("\n    ")}
    ${[...assets.values()].map((a) => a.xml(a.id)).join("\n    ")}
    ${captionAssets.join("\n    ")}
    <asset id="music" name="muzyka-montaz" src="${pathToFileURL(music).href}" start="0s" duration="${t(TRAILER_SECONDS)}" hasVideo="0" hasAudio="1" audioSources="1" audioChannels="2" audioRate="48000"/>
  </resources>
  <library>
    <event name="PAX trailer">
      <project name="PAX trailer v2">
        <sequence format="f1" duration="${t(TRAILER_SECONDS)}" tcStart="0s" tcFormat="NDF" audioLayout="stereo" audioRate="48k">
          <spine>
${spineXml.join("\n")}
          </spine>
        </sequence>
      </project>
    </event>
  </library>
</fcpxml>
`;
writeFileSync(join(DV, "PAX-trailer.fcpxml"), fcpxml, "utf8");
console.log(`-> ${DV} (PAX-trailer.fcpxml, captions/, napisy.srt, muzyka-montaz.wav)`);
