/**
 * Shared media helpers of the trailer scripts (`edit.mjs`, `davinci.mjs`): paths, ffmpeg/ffprobe,
 * the clip picked for a shot, and the cut music.
 */
import { execFileSync } from "node:child_process";
import { readdirSync } from "node:fs";
import { join } from "node:path";
import { fileURLToPath } from "node:url";

export const OUT = fileURLToPath(new URL("../../trailer-out/", import.meta.url));
export const FPS = 60;

export function ffmpeg(args, cwd = OUT) {
  execFileSync("ffmpeg", ["-v", "error", "-y", ...args], { cwd, stdio: "inherit" });
}

export function probe(file) {
  try {
    const raw = execFileSync(
      "ffprobe",
      ["-v", "error", "-select_streams", "v:0", "-count_packets", "-show_entries",
        "stream=width,height,r_frame_rate,nb_read_packets", "-of", "json", file],
      { stdio: "pipe" },
    ).toString();
    const stream = JSON.parse(raw).streams[0];
    const [num, den] = stream.r_frame_rate.split("/").map(Number);
    return { width: stream.width, height: stream.height, fps: num / den, frames: Number(stream.nb_read_packets) };
  } catch {
    return null; // still being recorded
  }
}

/**
 * The cinema clip for a source id ("04", "16", "L1"): 1080p60 first (user decision 2026-12-08),
 * then the highest frame rate, then the highest resolution; only readable files.
 */
export function clipFor(src) {
  if (!/^[A-Z0-9]{2}$/.test(src)) return null;
  const rank = (m) => (Number(m[1]) === 1080 && Number(m[2]) === 60 ? 1 : 0);
  const found = readdirSync(OUT)
    .map((name) => name.match(new RegExp(`^${src}-.*-cinema-(\\d+)p(\\d+)\\.mp4$`)))
    .filter(Boolean)
    .sort((a, b) => rank(b) - rank(a) || Number(b[2]) - Number(a[2]) || Number(b[1]) - Number(a[1]));
  for (const match of found) {
    const file = join(OUT, match[0]);
    const info = probe(file);
    if (info) return { file, ...info };
  }
  return null;
}

/** "Victory" cut as the script says: 0:17-1:00, then 3:21 to the song's end, 1 s crossfade. */
export function cutMusic(output) {
  ffmpeg([
    "-i", join(OUT, "victory.wav"), "-i", join(OUT, "victory.wav"),
    "-filter_complex",
    "[0:a]atrim=17:61,asetpts=PTS-STARTPTS,afade=t=in:st=0:d=0.6[a];" +
      "[1:a]atrim=200:320,asetpts=PTS-STARTPTS,afade=t=out:st=116:d=4[b];" +
      "[a][b]acrossfade=d=1:c1=tri:c2=tri[m]",
    "-map", "[m]", "-ar", "48000", "-c:a", "pcm_s16le", output,
  ]);
}
