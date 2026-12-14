/**
 * `VoiceStrip` labels (SH-28): manifest category ids are joined lowercase
 * words (`homedefense`, `orbitaldrop`, …) — the buttons must read as spaced
 * words ("Home defense", "Orbital drop"), never the joined id, while the
 * playback call keeps the raw category id.
 *
 * Anti-vacuity (T-0526 attempt 2): verified 2026-12-14 by checking out the
 * pre-fix `VoiceStrip.tsx` from git — this test FAILED against the old
 * joined labels ("Homedefense", …) and passes against the spaced ones.
 */
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { sayVoice } from "@/shared/audio/voices";
import { VoiceStrip } from "./VoiceStrip";

vi.mock("@/shared/audio/voices", () => ({
  hasVoice: vi.fn(() => true),
  sayVoice: vi.fn(() => true),
  sayTransmission: vi.fn(() => true),
  loadVoices: vi.fn(() => Promise.resolve()),
  // The real `voiceCategory` (voices.ts): strip extension/digits/separators.
  voiceCategory: (file: string) => {
    const key = file.replace(/\.[^.]+$/, "").toLowerCase().replace(/[^a-z]/g, "");
    return /^special[a-z]?$/.test(key) ? "special" : key;
  },
  buildVoiceBank: vi.fn(() => ({})),
}));

vi.mock("@/shared/audio/audioManifest", () => ({
  audioManifest: vi.fn(() =>
    Promise.resolve({
      voices: {
        sol: [
          "special-1.mp3",
          "battle-1.mp3",
          "home-defense-1.mp3",
          "home-invasion-1.mp3",
          "defense-outnumbered-1.mp3",
          "offense-superior-1.mp3",
          "orbital-drop-1.mp3",
          "joke-1.mp3",
        ],
      },
      transmissions: [],
      music: {},
      ui: [],
    }),
  ),
  voiceUrl: (faction: string, file: string) => `/static/voices/${faction}/${file}`,
  transmissionUrl: (file: string) => `/static/voices/transmissions/${file}`,
  musicUrl: (mood: string, file: string) => `/static/music/${mood}/${file}`,
  uiUrl: (file: string) => `/static/extra/sfx/ui/${file}`,
}));

describe("VoiceStrip category labels", () => {
  it("shows spaced words, never joined ids, and plays by the raw category id", async () => {
    const user = userEvent.setup();
    render(<VoiceStrip factionId="sol" />);

    for (const label of [
      "Special",
      "Battle",
      "Home defense",
      "Home invasion",
      "Joke",
      "Defense outnumbered",
      "Offense superior",
      "Orbital drop",
    ]) {
      expect(
        await screen.findByRole("button", { name: `Play ${label} voice clip` }),
      ).toBeVisible();
    }
    for (const joined of ["Homedefense", "Defenseoutnumbered", "Orbitaldrop"]) {
      expect(screen.queryByText(new RegExp(joined))).toBeNull();
    }

    await user.click(screen.getByRole("button", { name: "Play Orbital drop voice clip" }));
    expect(vi.mocked(sayVoice)).toHaveBeenCalledWith("sol", "orbitaldrop");
  });
});
