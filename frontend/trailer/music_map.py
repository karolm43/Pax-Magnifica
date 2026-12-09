"""Music map for the trailer arc: duration, tempo, beat grid, loudness per 2 s, the biggest hits.

Usage: python music_map.py <out.json> <track> [<track> ...]
"""

import json
import sys

import librosa
import numpy as np


def analyse(path: str) -> dict:
    y, sr = librosa.load(path, sr=22050, mono=True)
    duration = len(y) / sr
    tempo, beats = librosa.beat.beat_track(y=y, sr=sr, units="time")
    rms = librosa.feature.rms(y=y, frame_length=2048, hop_length=512)[0]
    times = librosa.times_like(rms, sr=sr, hop_length=512)
    db = librosa.amplitude_to_db(rms, ref=np.max)
    # Loudness per 2 s window (dB below the track's peak).
    windows = []
    for start in np.arange(0, duration, 2.0):
        mask = (times >= start) & (times < start + 2.0)
        if mask.any():
            windows.append(round(float(db[mask].mean()), 1))
    # Hits: onsets with the largest jump in loudness (strong attack after quieter material).
    onset_env = librosa.onset.onset_strength(y=y, sr=sr)
    onsets = librosa.onset.onset_detect(onset_envelope=onset_env, sr=sr, units="frames", backtrack=False)
    onset_times = librosa.frames_to_time(onsets, sr=sr)
    scored = []
    for frame, t in zip(onsets, onset_times):
        before = (times >= t - 1.5) & (times < t - 0.1)
        after = (times >= t) & (times < t + 0.6)
        if before.any() and after.any():
            jump = float(db[after].mean() - db[before].mean())
            scored.append((jump * float(onset_env[frame]), float(t), jump))
    scored.sort(reverse=True)
    hits = []
    for _, t, jump in scored:
        if all(abs(t - h["t"]) > 4.0 for h in hits):
            hits.append({"t": round(t, 2), "jump_db": round(jump, 1)})
        if len(hits) == 12:
            break
    hits.sort(key=lambda h: h["t"])
    return {
        "track": path,
        "duration": round(duration, 2),
        "tempo": round(float(np.atleast_1d(tempo)[0]), 1),
        "beats": [round(float(b), 2) for b in beats],
        "loudness_2s": windows,
        "hits": hits,
    }


def main() -> None:
    out = sys.argv[1]
    result = [analyse(p) for p in sys.argv[2:]]
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(result, fh, indent=1)
    for r in result:
        print(f"\n== {r['track'].split('/')[-1].split(chr(92))[-1]}")
        print(f"   {r['duration']} s, ~{r['tempo']} BPM, {len(r['beats'])} beats")
        lw = r["loudness_2s"]
        print("   loudness/2s:", " ".join(f"{v:.0f}" for v in lw))
        print("   hits:", ", ".join(f"{h['t']}s(+{h['jump_db']}dB)" for h in r["hits"]))


main()
