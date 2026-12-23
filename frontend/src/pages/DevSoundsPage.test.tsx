import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { act, fireEvent, render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { playFile, sharedAudioContext, unlockAudio } from "@/shared/audio/audioEngine";
import { playMenuTheme, stopMenuTheme } from "@/shared/audio/music";
import { sayTransmission, sayVoice } from "@/shared/audio/voices";
import { UI_SOUND_ROLES } from "@/shared/audio/uiSounds";
import {
  BATTLE_SOUNDS,
  isBattleMuted,
  playBattleSound,
  preloadBattleSounds,
  setBattleMuted,
} from "@/domains/battle/battleSound";
import { DevSoundsPage } from "./DevSoundsPage";

vi.mock("@/shared/audio/audioEngine", async (original) => ({
  ...(await original<typeof import("@/shared/audio/audioEngine")>()),
  sharedAudioContext: vi.fn(() => null),
  unlockAudio: vi.fn(),
  playFile: vi.fn(() => Promise.resolve(true)),
}));

vi.mock("@/domains/battle/battleSound", async (original) => ({
  ...(await original<typeof import("@/domains/battle/battleSound")>()),
  playBattleSound: vi.fn(),
  preloadBattleSounds: vi.fn(),
}));

const manifestState = vi.hoisted(() => {
  const makeManifest = () => ({
    voices: { sol: ["battle-1.mp3", "battle-2.mp3"], hacan: ["joke-1.mp3"] },
    transmissions: ["tx-1.mp3"],
    music: { "": ["drift.ogg", "main theme.ogg"], battle: ["clash.ogg"], agenda: [] as string[] },
  });
  return { value: makeManifest(), makeManifest };
});

vi.mock("@/shared/audio/audioManifest", () => ({
  audioManifest: vi.fn(() => Promise.resolve(manifestState.value)),
  voiceUrl: (faction: string, file: string) => `/static/voices/${faction}/${file}`,
  transmissionUrl: (file: string) => `/static/voices/transmissions/${file}`,
  musicUrl: (mood: string, file: string) =>
    mood ? `/static/music/${mood}/${file}` : `/static/music/${file}`,
}));

vi.mock("@/shared/audio/voices", async (original) => ({
  ...(await original<typeof import("@/shared/audio/voices")>()),
  loadVoices: vi.fn(() => Promise.resolve()),
  sayVoice: vi.fn(() => true),
  sayTransmission: vi.fn(() => true),
}));

vi.mock("@/shared/audio/music", async (original) => ({
  ...(await original<typeof import("@/shared/audio/music")>()),
  playMenuTheme: vi.fn(),
  stopMenuTheme: vi.fn(),
}));

async function renderPage() {
  const view = render(
    <MemoryRouter initialEntries={["/dev/sounds"]}>
      <DevSoundsPage />
    </MemoryRouter>,
  );
  // Let the manifest and the battle sample index effects settle inside act().
  await screen.findByRole("button", { name: "sol" });
  await screen.findByText("2 sample variants");
  return view;
}

beforeEach(() => {
  vi.mocked(playBattleSound).mockClear();
  vi.mocked(preloadBattleSounds).mockClear();
  vi.mocked(sayVoice).mockClear();
  vi.mocked(sayTransmission).mockClear();
  vi.mocked(playMenuTheme).mockClear();
  vi.mocked(stopMenuTheme).mockClear();
  vi.mocked(unlockAudio).mockClear();
  vi.mocked(playFile).mockClear();
  vi.mocked(playFile).mockResolvedValue(true);
  localStorage.clear();
  manifestState.value = manifestState.makeManifest();
  vi.mocked(sharedAudioContext).mockReturnValue(null);
  setBattleMuted(false);
  vi.stubGlobal(
    "fetch",
    vi.fn(() =>
      Promise.resolve({
        ok: true,
        json: () => Promise.resolve({ files: ["laser-1.ogg", "laser-2.ogg"] }),
      }),
    ),
  );
});

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("/dev/sounds", () => {
  it("lists the 14 interface sounds, one Play button each, with when they play", async () => {
    await renderPage();

    const iface = screen.getByRole("region", { name: "Interface" });
    expect(UI_SOUND_ROLES).toHaveLength(14);
    expect(within(iface).getAllByRole("button", { name: /^Play / })).toHaveLength(14);
    for (const role of UI_SOUND_ROLES) {
      expect(within(iface).getByRole("button", { name: `Play ${role}` })).toBeInTheDocument();
      expect(within(iface).getByText(role)).toBeInTheDocument();
    }
    expect(within(iface).getByText(/Mouse over a gold \(main\) button/)).toBeInTheDocument();
    expect(within(iface).getByText(/A switch or checkbox turned on/)).toBeInTheDocument();
    // No sets, candidates or recipe sliders any more.
    expect(screen.queryByRole("region", { name: "Sound sets" })).toBeNull();
    expect(screen.queryByRole("region", { name: "Candidates" })).toBeNull();
    expect(within(iface).queryByRole("slider")).toBeNull();
  });

  it("Play on an interface sound plays its shipped file", async () => {
    await renderPage();

    fireEvent.click(screen.getByRole("button", { name: "Play toggleOn" }));
    const call = vi.mocked(playFile).mock.calls.at(-1);
    expect(call?.[0]).toBe("/static/extra/sfx/ui/toggleOn.wav");
    expect(call?.[1]).toBe("ui");
    expect(typeof call?.[2]?.rate).toBe("number");
  });

  it("renders one Play button per BATTLE_SOUNDS entry", async () => {
    await renderPage();

    const battle = screen.getByRole("region", { name: "Battle and map" });
    expect(within(battle).getAllByRole("button", { name: /^Play / })).toHaveLength(
      BATTLE_SOUNDS.length,
    );
    for (const sound of BATTLE_SOUNDS) {
      expect(
        within(battle).getByRole("button", { name: `Play ${sound.name}` }),
      ).toBeInTheDocument();
      expect(within(battle).getAllByText(sound.label)).toHaveLength(1);
    }
    // Several sample files for one event are noted as variants (laser has 2 in the fetch mock).
    expect(within(battle).getAllByText(/sample/)).toHaveLength(1);
  });

  it("has one BATTLE_SOUNDS entry per name, each with a label", () => {
    const names = BATTLE_SOUNDS.map((sound) => sound.name);
    expect(new Set(names).size).toBe(names.length);
    expect(names).toContain("laser");
    expect(names).toContain("podLand");
    expect(BATTLE_SOUNDS.filter((sound) => !sound.label.trim())).toEqual([]);
  });

  it("plays the clicked battle sound", async () => {
    await renderPage();

    fireEvent.click(screen.getByRole("button", { name: "Play laser" }));
    expect(preloadBattleSounds).toHaveBeenCalled();
    expect(playBattleSound).toHaveBeenCalledWith("laser");
  });

  it("waits for the suspended context to resume before playing a battle sound", async () => {
    let resolveResume!: () => void;
    const resumePromise = new Promise<void>((resolve) => {
      resolveResume = resolve;
    });
    const ctx = {
      state: "suspended" as AudioContextState,
      addEventListener: vi.fn(),
      removeEventListener: vi.fn(),
      resume: vi.fn(() => resumePromise),
    };
    vi.mocked(sharedAudioContext).mockReturnValue(ctx as unknown as AudioContext);

    await renderPage();
    vi.mocked(playBattleSound).mockClear();

    fireEvent.click(screen.getByRole("button", { name: "Play laser" }));
    expect(unlockAudio).toHaveBeenCalled();
    expect(ctx.resume).toHaveBeenCalled();
    // The first click races resume: nothing is scheduled into the still-suspended context.
    expect(playBattleSound).not.toHaveBeenCalled();

    await act(async () => {
      resolveResume();
      await resumePromise;
    });
    expect(playBattleSound).toHaveBeenCalledWith("laser");
  });

  it("shows an unmute control when battle sounds are muted and clears the flag on click", async () => {
    setBattleMuted(true);

    await renderPage();
    const battle = screen.getByRole("region", { name: "Battle and map" });
    expect(within(battle).getByText(/Battle sounds are muted/)).toBeInTheDocument();

    fireEvent.click(within(battle).getByRole("button", { name: "Unmute battle sounds" }));
    expect(isBattleMuted()).toBe(false);
    expect(within(battle).queryByRole("button", { name: "Unmute battle sounds" })).toBeNull();

    fireEvent.click(within(battle).getByRole("button", { name: "Play laser" }));
    expect(playBattleSound).toHaveBeenCalledWith("laser");
  });

  it("lists faction voices, transmissions and music tracks from the manifest", async () => {
    const { unmount } = await renderPage();

    const voices = screen.getByRole("region", { name: "Faction voices" });
    expect(within(voices).getByRole("button", { name: "sol" })).toHaveAttribute(
      "aria-pressed",
      "true",
    );
    expect(within(voices).getByRole("button", { name: "hacan" })).toHaveAttribute(
      "aria-pressed",
      "false",
    );
    expect(within(voices).getByRole("article", { name: "sol battle" })).toBeInTheDocument();

    fireEvent.click(within(voices).getByRole("button", { name: "Play random sol battle line" }));
    expect(sayVoice).toHaveBeenCalledWith("sol", "battle");
    fireEvent.click(within(voices).getByRole("button", { name: "Play battle-2.mp3" }));
    expect(sayVoice).toHaveBeenCalledWith("sol", "battle", Math.random, "battle-2");

    const transmissions = within(voices).getByRole("article", { name: "Transmissions" });
    fireEvent.click(
      within(transmissions).getByRole("button", { name: "Play random transmission" }),
    );
    expect(sayTransmission).toHaveBeenCalledTimes(1);

    const music = screen.getByRole("region", { name: "Music" });
    expect(within(music).getByText("drift.ogg")).toBeInTheDocument();
    fireEvent.click(within(music).getByRole("radio", { name: "battle" }));
    expect(within(music).getByText("clash.ogg")).toBeInTheDocument();
    expect(within(music).getByText("main theme.ogg")).toBeInTheDocument();

    fireEvent.click(within(music).getByRole("button", { name: "Play menu theme" }));
    expect(playMenuTheme).toHaveBeenCalledTimes(1);

    vi.mocked(stopMenuTheme).mockClear();
    fireEvent.click(within(music).getByRole("button", { name: "Stop music" }));
    expect(stopMenuTheme).toHaveBeenCalledTimes(1);

    vi.mocked(stopMenuTheme).mockClear();
    unmount();
    expect(stopMenuTheme).toHaveBeenCalledTimes(1);
  });

  it("shows the Unlock audio hint while the shared context is suspended", async () => {
    const listeners = new Set<() => void>();
    const ctx = {
      state: "suspended" as AudioContextState,
      addEventListener: (_type: string, listener: () => void) => listeners.add(listener),
      removeEventListener: (_type: string, listener: () => void) => listeners.delete(listener),
      resume: vi.fn(() => Promise.resolve()),
    };
    vi.mocked(sharedAudioContext).mockReturnValue(ctx as unknown as AudioContext);

    await renderPage();
    expect(screen.getByRole("status")).toHaveTextContent(/Audio is still locked/);
    const unlock = screen.getByRole("button", { name: "Unlock audio" });
    fireEvent.click(unlock);
    expect(unlockAudio).toHaveBeenCalled();

    // When the context resumes, the hint disappears.
    ctx.state = "running";
    act(() => listeners.forEach((listener) => listener()));
    expect(screen.queryByRole("status")).toBeNull();
    expect(screen.queryByRole("button", { name: "Unlock audio" })).toBeNull();
  });
});
