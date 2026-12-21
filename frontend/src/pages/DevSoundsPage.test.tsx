import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { sharedAudioContext, unlockAudio } from "@/shared/audio/audioEngine";
import { playMenuTheme, stopMenuTheme } from "@/shared/audio/music";
import { playRecipe } from "@/shared/audio/uiSynth";
import { UI_SOUNDS, type UiSynthRecipe } from "@/shared/audio/uiSynthRecipes";
import { sayTransmission, sayVoice } from "@/shared/audio/voices";
import {
  BATTLE_SOUNDS,
  isBattleMuted,
  playBattleSound,
  preloadBattleSounds,
  setBattleMuted,
} from "@/domains/battle/battleSound";
import { DevSoundsPage } from "./DevSoundsPage";

vi.mock("@/shared/audio/uiSynth", () => ({
  playRecipe: vi.fn(),
}));

vi.mock("@/shared/audio/audioEngine", async (original) => ({
  ...(await original<typeof import("@/shared/audio/audioEngine")>()),
  sharedAudioContext: vi.fn(() => null),
  unlockAudio: vi.fn(),
}));

vi.mock("@/domains/battle/battleSound", async (original) => ({
  ...(await original<typeof import("@/domains/battle/battleSound")>()),
  playBattleSound: vi.fn(),
  preloadBattleSounds: vi.fn(),
}));

vi.mock("@/shared/audio/audioManifest", () => ({
  audioManifest: vi.fn(() =>
    Promise.resolve({
      voices: { sol: ["battle-1.mp3", "battle-2.mp3"], hacan: ["joke-1.mp3"] },
      transmissions: ["tx-1.mp3"],
      music: { "": ["drift.ogg", "main theme.ogg"], battle: ["clash.ogg"], agenda: [] },
      ui: [],
    }),
  ),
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

const writeText = vi.fn((_text: string) => Promise.resolve());
const clipboardDescriptor = Object.getOwnPropertyDescriptor(navigator, "clipboard");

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

const uiEntry = (name: string) => {
  const entry = UI_SOUNDS.find((e) => e.name === name);
  if (!entry) throw new Error(`no UI sound ${name}`);
  return entry;
};

beforeEach(() => {
  vi.mocked(playRecipe).mockClear();
  vi.mocked(playBattleSound).mockClear();
  vi.mocked(preloadBattleSounds).mockClear();
  vi.mocked(sayVoice).mockClear();
  vi.mocked(sayTransmission).mockClear();
  vi.mocked(playMenuTheme).mockClear();
  vi.mocked(stopMenuTheme).mockClear();
  vi.mocked(unlockAudio).mockClear();
  vi.mocked(sharedAudioContext).mockReturnValue(null);
  setBattleMuted(false);
  writeText.mockClear();
  writeText.mockImplementation(() => Promise.resolve());
  Object.defineProperty(navigator, "clipboard", {
    value: { writeText },
    configurable: true,
  });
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
  if (clipboardDescriptor) Object.defineProperty(navigator, "clipboard", clipboardDescriptor);
  else delete (navigator as { clipboard?: unknown }).clipboard;
});

describe("/dev/sounds", () => {
  it("renders one Play button per UI_SOUNDS and BATTLE_SOUNDS entry", async () => {
    await renderPage();

    const iface = screen.getByRole("region", { name: "Interface" });
    expect(within(iface).getAllByRole("button", { name: /^Play / })).toHaveLength(
      UI_SOUNDS.length,
    );
    for (const entry of UI_SOUNDS) {
      expect(within(iface).getByRole("button", { name: `Play ${entry.name}` })).toBeInTheDocument();
      expect(within(iface).getAllByText(entry.label)).toHaveLength(1);
    }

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

  it("plays the clicked UI recipe and battle sound", async () => {
    await renderPage();

    fireEvent.click(screen.getByRole("button", { name: "Play click" }));
    expect(playRecipe).toHaveBeenCalledWith(uiEntry("click").recipe);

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

  it("passes the slider-edited recipe to playRecipe", async () => {
    await renderPage();
    const entry = uiEntry("click");
    const original = structuredClone(entry.recipe);
    const card = screen.getByRole("article", { name: "click" });

    fireEvent.change(within(card).getByRole("slider", { name: "Layer 1 pitch (Hz)" }), {
      target: { value: "1234" },
    });
    fireEvent.change(within(card).getByRole("slider", { name: "Length (s)" }), {
      target: { value: "0.33" },
    });
    fireEvent.click(within(card).getByRole("button", { name: "Play click" }));

    const passed = vi.mocked(playRecipe).mock.calls.at(-1)?.[0] as UiSynthRecipe;
    expect(passed.duration).toBe(0.33);
    expect(passed.layers[0]?.freq).toBe(1234);
    expect(passed.layers[1]).toEqual(original.layers[1]);
    // The static catalog keeps the coded recipe.
    expect(entry.recipe).toEqual(original);
  });

  it("Copy recipe writes a literal with the sound name and the changed number", async () => {
    await renderPage();
    const card = screen.getByRole("article", { name: "click" });

    fireEvent.change(within(card).getByRole("slider", { name: "Layer 1 pitch (Hz)" }), {
      target: { value: "1234" },
    });
    fireEvent.click(within(card).getByRole("button", { name: "Copy recipe" }));
    await waitFor(() => expect(writeText).toHaveBeenCalledTimes(1));

    const text = writeText.mock.calls[0]?.[0] ?? "";
    expect(text).toContain("click: {");
    expect(text).toContain('label: "Click on a button, link or menu item"');
    expect(text).toContain("recipe: {");
    expect(text).toContain("freq: 1234");
    expect(text).toContain("layers: [");
    expect(await within(card).findByRole("button", { name: "Copied" })).toBeInTheDocument();
  });

  it("does not report Copied when clipboard and the fallback copy both fail", async () => {
    writeText.mockRejectedValue(new Error("clipboard denied"));
    const execDescriptor = Object.getOwnPropertyDescriptor(document, "execCommand");
    Object.defineProperty(document, "execCommand", {
      value: vi.fn(() => false),
      configurable: true,
    });
    const fallbackArea = () =>
      document.querySelector<HTMLTextAreaElement>(
        'textarea[aria-label="Recipe to copy (press Ctrl+C)"]',
      );
    const failCopy = async (card: HTMLElement) => {
      fireEvent.click(within(card).getByRole("button", { name: "Copy recipe" }));
      await waitFor(() =>
        expect(within(card).getByRole("button", { name: "Press Ctrl+C" })).toBeInTheDocument(),
      );
    };
    try {
      const { unmount } = await renderPage();
      const card = screen.getByRole("article", { name: "click" });

      await failCopy(card);
      expect(within(card).queryByRole("button", { name: "Copied" })).toBeNull();
      expect(within(card).getByRole("status")).toHaveTextContent(/press Ctrl\+C/i);
      const area = fallbackArea();
      expect(area).not.toBeNull();
      expect(area?.value).toContain("click: {");
      expect(area?.className).not.toBe("");
      expect(document.activeElement).toBe(area);

      // A slider edit hides the note and removes the previous textarea.
      fireEvent.change(within(card).getByRole("slider", { name: "Length (s)" }), {
        target: { value: "0.1" },
      });
      expect(fallbackArea()).toBeNull();
      expect(within(card).queryByRole("status")).toBeNull();

      // Reset removes the textarea left by a failed copy (and keeps only one on retry).
      await failCopy(card);
      expect(fallbackArea()).not.toBeNull();
      fireEvent.click(within(card).getByRole("button", { name: "Reset" }));
      expect(fallbackArea()).toBeNull();

      // Leaving the page removes the textarea as well.
      await failCopy(card);
      expect(fallbackArea()).not.toBeNull();
      unmount();
      expect(fallbackArea()).toBeNull();
    } finally {
      if (execDescriptor) Object.defineProperty(document, "execCommand", execDescriptor);
      else delete (document as { execCommand?: unknown }).execCommand;
    }
  });

  it("Reset restores the code recipe after edits", async () => {
    await renderPage();
    const entry = uiEntry("click");
    const original = structuredClone(entry.recipe);
    const card = screen.getByRole("article", { name: "click" });
    const pitch = within(card).getByRole("slider", { name: "Layer 1 pitch (Hz)" });

    fireEvent.change(pitch, { target: { value: "1234" } });
    expect(pitch).toHaveValue("1234");

    fireEvent.click(within(card).getByRole("button", { name: "Reset" }));
    expect(within(card).getByRole("slider", { name: "Layer 1 pitch (Hz)" })).toHaveValue(
      String(original.layers[0]?.freq),
    );
    fireEvent.click(within(card).getByRole("button", { name: "Play click" }));
    expect(playRecipe).toHaveBeenCalledWith(original);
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
