/**
 * The finished trailer (T-0251): renders `trailer-out/TRAILER.mp4`, 1920x1080 60 fps, from the
 * cut in `timeline.mjs`.
 *
 *   cd frontend
 *   node trailer/edit.mjs
 *
 * Per shot: the slot cut from its cinema clip, a slow push (`zoom`/`at`, rendered from a 2x
 * upscale so the motion does not stair-step), a soft vignette, dips to black where the table asks
 * for them, black slots and the blurred backdrop for the title cards. Then the caption overlays
 * (`captions.mjs`) and the cut "Victory". A shot whose clip is missing renders as black and is
 * listed at the end.
 */
import { mkdirSync, rmSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { CAPTIONS, SHOTS, TRAILER_SECONDS } from "./timeline.mjs";
import { renderCaptions } from "./captions.mjs";
import { clipFor, cutMusic, ffmpeg, FPS, OUT } from "./media.mjs";

const TMP = join(OUT, ".edit");
rmSync(TMP, { recursive: true, force: true });
mkdirSync(TMP, { recursive: true });

const music = join(TMP, "music.wav");
cutMusic(music);

const missing = [];
const parts = SHOTS.map((shot, index) => {
  const duration = shot.to - shot.from;
  const frames = Math.round(duration * FPS);
  const part = `p${String(index).padStart(2, "0")}.mp4`;
  const src = shot.src ?? shot.id;
  const clip = shot.look === "black" ? null : clipFor(src);
  const filters = [];
  let inputs;
  if (!clip) {
    if (shot.look !== "black") missing.push(`${shot.id} (${shot.note})`);
    inputs = ["-f", "lavfi", "-i", `color=c=black:s=1920x1080:r=${FPS}:d=${duration}`];
  } else {
    inputs = ["-ss", String(shot.in ?? 0), "-t", String(duration + 0.2), "-i", clip.file];
    filters.push(`fps=${FPS}`, "setpts=PTS-STARTPTS");
    const [z0, z1] = shot.zoom ?? [1, 1];
    const [cx, cy] = shot.at ?? [0.5, 0.5];
    if (z0 !== 1 || z1 !== 1) {
      const z = `(${z0}+(${z1 - z0})*on/${Math.max(1, frames - 1)})`;
      filters.push(
        "scale=3840:2160:flags=lanczos",
        `zoompan=z='${z}':x='max(0,min(iw-iw/zoom,${cx}*iw-iw/zoom/2))':` +
          `y='max(0,min(ih-ih/zoom,${cy}*ih-ih/zoom/2))':d=1:s=1920x1080:fps=${FPS}`,
      );
    } else {
      filters.push("scale=1920:1080:flags=lanczos");
    }
    if (shot.look === "blur") filters.push("gblur=sigma=14", "eq=brightness=-0.16:saturation=0.75");
    if (!shot.id.startsWith("L")) filters.push("vignette=angle=PI/5");
  }
  if (shot.fadeIn) filters.push(`fade=t=in:st=0:d=${shot.fadeIn}`);
  if (shot.fadeOut) filters.push(`fade=t=out:st=${duration - shot.fadeOut}:d=${shot.fadeOut}`);
  const vf = filters.length ? ["-vf", filters.join(",")] : [];
  ffmpeg(
    [...inputs, ...vf, "-frames:v", String(frames), "-an", "-r", String(FPS),
      "-c:v", "libx264", "-preset", "medium", "-crf", "14", "-pix_fmt", "yuv420p", part],
    TMP,
  );
  console.log(`${shot.id.padEnd(4)} ${shot.from}-${shot.to}s ${clip ? `${src}@${shot.in ?? 0}` : shot.look ?? "MISSING"}`);
  return `file '${part}'`;
});
writeFileSync(join(TMP, "list.txt"), parts.join("\n"), "utf8");
ffmpeg(["-f", "concat", "-safe", "0", "-i", "list.txt", "-c", "copy", "cut.mp4"], TMP);

const captionFiles = await renderCaptions(CAPTIONS, join(TMP, "captions"), FPS);
const graph = CAPTIONS.map(([from], i) => {
  const prev = i === 0 ? "[0:v]" : `[v${i}]`;
  return `[${i + 2}:v]setpts=PTS-STARTPTS+${from}/TB[c${i}];${prev}[c${i}]overlay=eof_action=pass:format=auto[v${i + 1}]`;
}).join(";");
const output = join(OUT, "TRAILER.mp4");
ffmpeg(
  [
    "-i", "cut.mp4", "-i", music, ...captionFiles.flatMap((file) => ["-i", file]),
    "-filter_complex", `${graph};[v${CAPTIONS.length}]fade=t=out:st=${TRAILER_SECONDS - 1.5}:d=1.5[vout]`,
    "-map", "[vout]", "-map", "1:a", "-t", String(TRAILER_SECONDS),
    "-c:v", "libx264", "-preset", "slow", "-crf", "16", "-pix_fmt", "yuv420p",
    "-c:a", "aac", "-b:a", "320k", "-movflags", "+faststart", output,
  ],
  TMP,
);
rmSync(TMP, { recursive: true, force: true });
console.log(`-> ${output}`);
if (missing.length) console.log(`missing clips (black): ${missing.join(", ")}`);
