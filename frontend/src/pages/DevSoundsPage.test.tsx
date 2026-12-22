import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { playFile, sharedAudioContext, unlockAudio } from "@/shared/audio/audioEngine";
import {
  UI_AUDITION_STORAGE_KEY,
  clearUiAudition,
  getUiAudition,
  levelGain,
} from "@/shared/audio/uiSoundFiles";
import { playMenuTheme, stopMenuTheme } from "@/shared/audio/music";
import { playRecipe } from "@/shared/audio/uiSynth";
import { UI_SOUNDS, type UiSynthRecipe } from "@/shared/audio/uiSynthRecipes";
import { sayTransmission, sayVoice } from "@/shared/audio/voices";
import {
  BATTLE_SOUNDS,
  isBattleMuted,
  playBattleSetSound,
  playBattleSound,
  preloadBattleSounds,
  setBattleMuted,
} from "@/domains/battle/battleSound";
import {
  getSoundSet,
  getSoundSetKeeps,
  setSoundSet,
  setSoundSetKeep,
} from "@/shared/audio/soundSets";
import { DevSoundsPage } from "./DevSoundsPage";

vi.mock("@/shared/audio/uiSynth", () => ({
  playRecipe: vi.fn(),
}));

vi.mock("@/shared/audio/audioEngine", async (original) => ({
  ...(await original<typeof import("@/shared/audio/audioEngine")>()),
  sharedAudioContext: vi.fn(() => null),
  unlockAudio: vi.fn(),
  playFile: vi.fn(() => Promise.resolve(true)),
}));

vi.mock("@/domains/battle/battleSound", async (original) => ({
  ...(await original<typeof import("@/domains/battle/battleSound")>()),
  playBattleSound: vi.fn(),
  playBattleSetSound: vi.fn(() => true),
  preloadBattleSounds: vi.fn(),
}));

const manifestState = vi.hoisted(() => {
  const makeManifest = () => ({
    voices: { sol: ["battle-1.mp3", "battle-2.mp3"], hacan: ["joke-1.mp3"] },
    transmissions: ["tx-1.mp3"],
    music: { "": ["drift.ogg", "main theme.ogg"], battle: ["clash.ogg"], agenda: [] as string[] },
    ui: [] as string[],
    ui_candidates: {
      "kenney-ui-audio": ["click1.ogg", "click2.ogg"],
      "foleykit-ui": ["glass1.ogg", "soft1.ogg"],
    } as Record<string, string[]>,
  });
  return { value: makeManifest(), makeManifest };
});

vi.mock("@/shared/audio/audioManifest", () => ({
  audioManifest: vi.fn(() => Promise.resolve(manifestState.value)),
  refreshAudioManifest: vi.fn(() => Promise.resolve(manifestState.value)),
  voiceUrl: (faction: string, file: string) => `/static/voices/${faction}/${file}`,
  transmissionUrl: (file: string) => `/static/voices/transmissions/${file}`,
  musicUrl: (mood: string, file: string) =>
    mood ? `/static/music/${mood}/${file}` : `/static/music/${file}`,
  uiCandidateUrl: (path: string) =>
    `/static/extra/sfx/ui_candidates/${path.split("/").map(encodeURIComponent).join("/")}`,
  uiUrl: (file: string) => `/static/extra/sfx/ui/${encodeURIComponent(file)}`,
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
  vi.mocked(playFile).mockClear();
  vi.mocked(playFile).mockResolvedValue(true);
  vi.mocked(playBattleSetSound).mockClear();
  localStorage.clear();
  setSoundSet("current");
  setSoundSetKeep("ui", "click", "current");
  setSoundSetKeep("battle", "laser", "current");
  clearUiAudition();
  manifestState.value = manifestState.makeManifest();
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

  it("lists candidates by pack and plays one at the active role's gain", async () => {
    await renderPage();
    const candidates = screen.getByRole("region", { name: "Candidates" });

    expect(within(candidates).getByText("kenney-ui-audio (2 files)")).toBeInTheDocument();
    expect(within(candidates).getByText("foleykit-ui (2 files)")).toBeInTheDocument();
    expect(within(candidates).getAllByRole("button", { name: /^Play \S+\// })).toHaveLength(4);

    fireEvent.click(within(candidates).getByRole("button", { name: "hover" }));
    fireEvent.click(
      within(candidates).getByRole("button", { name: "Play kenney-ui-audio/click1.ogg" }),
    );
    expect(playFile).toHaveBeenCalledWith(
      "/static/extra/sfx/ui_candidates/kenney-ui-audio/click1.ogg",
      "ui",
      { gain: levelGain("hover") },
    );
  });

  it("plays an assigned file at its assigned role's gain, preferring the active role when assigned to it", async () => {
    await renderPage();
    const candidates = screen.getByRole("region", { name: "Candidates" });

    // click is the default active role: assign the file to click, then switch to hover.
    fireEvent.click(
      within(candidates).getByRole("button", {
        name: "Assign kenney-ui-audio/click1.ogg to click",
      }),
    );
    fireEvent.click(within(candidates).getByRole("button", { name: "hover" }));
    fireEvent.click(
      within(candidates).getByRole("button", { name: "Play kenney-ui-audio/click1.ogg" }),
    );
    expect(playFile).toHaveBeenLastCalledWith(
      "/static/extra/sfx/ui_candidates/kenney-ui-audio/click1.ogg",
      "ui",
      { gain: levelGain("click") },
    );

    // Assigned to hover too: with hover active it plays at hover's gain, and back at click's
    // when click is active again (the active role wins over the first assigned role).
    fireEvent.click(
      within(candidates).getByRole("button", {
        name: "Assign kenney-ui-audio/click1.ogg to hover",
      }),
    );
    fireEvent.click(
      within(candidates).getByRole("button", { name: "Play kenney-ui-audio/click1.ogg" }),
    );
    expect(playFile).toHaveBeenLastCalledWith(
      "/static/extra/sfx/ui_candidates/kenney-ui-audio/click1.ogg",
      "ui",
      { gain: levelGain("hover") },
    );
    fireEvent.click(within(candidates).getByRole("button", { name: "click" }));
    fireEvent.click(
      within(candidates).getByRole("button", { name: "Play kenney-ui-audio/click1.ogg" }),
    );
    expect(playFile).toHaveBeenLastCalledWith(
      "/static/extra/sfx/ui_candidates/kenney-ui-audio/click1.ogg",
      "ui",
      { gain: levelGain("click") },
    );
  });

  it("assigning files writes the audition store and Copy mapping copies exactly that JSON", async () => {
    await renderPage();
    const candidates = screen.getByRole("region", { name: "Candidates" });

    fireEvent.click(
      within(candidates).getByRole("button", {
        name: "Assign kenney-ui-audio/click1.ogg to click",
      }),
    );
    fireEvent.click(
      within(candidates).getByRole("button", {
        name: "Assign kenney-ui-audio/click2.ogg to click",
      }),
    );
    fireEvent.click(within(candidates).getByRole("button", { name: "hover" }));
    fireEvent.click(
      within(candidates).getByRole("button", { name: "Assign foleykit-ui/glass1.ogg to hover" }),
    );

    expect(getUiAudition()).toEqual({
      click: ["kenney-ui-audio/click1.ogg", "kenney-ui-audio/click2.ogg"],
      hover: ["foleykit-ui/glass1.ogg"],
    });
    expect(
      within(candidates).getByRole("button", {
        name: "Assign kenney-ui-audio/click1.ogg to hover",
      }),
    ).toHaveAttribute("aria-pressed", "false");
    // Empty roles show the synth fallback in the summary.
    expect(within(candidates).getAllByText("no file - synth").length).toBeGreaterThan(0);

    fireEvent.click(within(candidates).getByRole("button", { name: "Copy mapping" }));
    await waitFor(() => expect(writeText).toHaveBeenCalledTimes(1));
    expect(writeText.mock.calls[0]?.[0]).toBe(
      JSON.stringify(
        {
          click: ["kenney-ui-audio/click1.ogg", "kenney-ui-audio/click2.ogg"],
          hover: ["foleykit-ui/glass1.ogg"],
        },
        null,
        2,
      ),
    );
    expect(await within(candidates).findByRole("button", { name: "Copied" })).toBeInTheDocument();
  });

  it("removing a file from the summary and Clear all update the audition store", async () => {
    await renderPage();
    const candidates = screen.getByRole("region", { name: "Candidates" });

    fireEvent.click(
      within(candidates).getByRole("button", {
        name: "Assign kenney-ui-audio/click1.ogg to click",
      }),
    );
    fireEvent.click(within(candidates).getByRole("button", { name: "hover" }));
    fireEvent.click(
      within(candidates).getByRole("button", { name: "Assign foleykit-ui/glass1.ogg to hover" }),
    );
    expect(getUiAudition()).toEqual({
      click: ["kenney-ui-audio/click1.ogg"],
      hover: ["foleykit-ui/glass1.ogg"],
    });

    fireEvent.click(
      within(candidates).getByRole("button", {
        name: "Remove foleykit-ui/glass1.ogg from hover",
      }),
    );
    expect(getUiAudition()).toEqual({ click: ["kenney-ui-audio/click1.ogg"] });

    fireEvent.click(within(candidates).getByRole("button", { name: "Clear all" }));
    expect(getUiAudition()).toEqual({});
    expect(within(candidates).getAllByText("no file - synth")).toHaveLength(UI_SOUNDS.length);
  });

  it("clicking an Assign chip twice unassigns the file (store {} and aria-pressed false)", async () => {
    await renderPage();
    const candidates = screen.getByRole("region", { name: "Candidates" });
    const assign = () =>
      within(candidates).getByRole("button", {
        name: "Assign kenney-ui-audio/click1.ogg to click",
      });

    // Nothing assigned yet: Copy mapping is disabled.
    expect(within(candidates).getByRole("button", { name: "Copy mapping" })).toBeDisabled();
    expect(assign()).toHaveAttribute("aria-pressed", "false");

    fireEvent.click(assign());
    expect(getUiAudition()).toEqual({ click: ["kenney-ui-audio/click1.ogg"] });
    expect(assign()).toHaveAttribute("aria-pressed", "true");
    expect(within(candidates).getByRole("button", { name: "Copy mapping" })).toBeEnabled();

    fireEvent.click(assign());
    expect(getUiAudition()).toEqual({});
    expect(assign()).toHaveAttribute("aria-pressed", "false");
    expect(within(candidates).getByRole("button", { name: "Copy mapping" })).toBeDisabled();
  });

  it("re-syncs assignments when another tab writes the audition store (storage event)", async () => {
    await renderPage();
    const candidates = screen.getByRole("region", { name: "Candidates" });
    const removeGlass = () =>
      within(candidates).queryByRole("button", {
        name: "Remove foleykit-ui/glass1.ogg from hover",
      });
    expect(removeGlass()).toBeNull();

    // A storage event for an unrelated key must not sync.
    localStorage.setItem(
      UI_AUDITION_STORAGE_KEY,
      JSON.stringify({ hover: ["foleykit-ui/glass1.ogg"] }),
    );
    act(() => {
      window.dispatchEvent(new StorageEvent("storage", { key: "some-other-key" }));
    });
    expect(removeGlass()).toBeNull();

    // The audition key syncs the summary (and therefore the assignment state).
    act(() => {
      window.dispatchEvent(new StorageEvent("storage", { key: UI_AUDITION_STORAGE_KEY }));
    });
    expect(removeGlass()).toBeInTheDocument();
    expect(within(candidates).getByRole("button", { name: "Copy mapping" })).toBeEnabled();

    // Clearing the store in the other tab (key null = localStorage.clear()) syncs back to empty.
    localStorage.removeItem(UI_AUDITION_STORAGE_KEY);
    act(() => {
      window.dispatchEvent(new StorageEvent("storage", { key: null }));
    });
    expect(removeGlass()).toBeNull();
    expect(within(candidates).getByRole("button", { name: "Copy mapping" })).toBeDisabled();
  });

  it("lists only .ogg candidates from each pack", async () => {
    manifestState.value = {
      ...manifestState.makeManifest(),
      ui_candidates: {
        "mixed-pack": ["soft.ogg", "click.wav", "notes.txt", "click.mp3"],
        "text-only": ["LICENSE.txt"],
      },
    };
    await renderPage();
    const candidates = screen.getByRole("region", { name: "Candidates" });

    expect(within(candidates).getByText("mixed-pack (1 file)")).toBeInTheDocument();
    expect(
      within(candidates).getByRole("button", { name: "Play mixed-pack/soft.ogg" }),
    ).toBeInTheDocument();
    expect(within(candidates).queryByText(/click\.wav|notes\.txt|LICENSE/)).toBeNull();
    expect(within(candidates).queryByRole("button", { name: /^Play \S+\// })).not.toBeNull();
    expect(within(candidates).getAllByRole("button", { name: /^Play \S+\// })).toHaveLength(1);
  });

  it("shows the fetch/prepare hint when the manifest has no candidates", async () => {
    manifestState.value = { ...manifestState.value, ui_candidates: {} };
    await renderPage();
    const candidates = screen.getByRole("region", { name: "Candidates" });

    expect(within(candidates).getByText(/scripts\.ui_sounds fetch/)).toBeInTheDocument();
    expect(within(candidates).getByText(/scripts\.ui_sounds prepare/)).toBeInTheDocument();
    expect(within(candidates).queryByRole("button", { name: /^Play \S+\// })).toBeNull();
    expect(within(candidates).queryByRole("button", { name: "Copy mapping" })).toBeNull();
  });

  it("Reload sounds refetches the list (a newly built C3 becomes activatable)", async () => {
    manifestState.value = {
      ...manifestState.makeManifest(),
      ui_candidates: {
        ...manifestState.makeManifest().ui_candidates,
        "set-c1": ["click-1.ogg"],
      },
    };
    await renderPage();
    const sets = screen.getByRole("region", { name: "Sound sets" });
    expect(within(sets).getByRole("button", { name: "Use C3 set" })).toBeDisabled();
    expect(within(sets).getByText(/page refresh is enough/)).toBeInTheDocument();

    // Simulate a rebuild landing C3, then reload from the open page.
    manifestState.value = {
      ...manifestState.value,
      ui_candidates: { ...manifestState.value.ui_candidates, "set-c3": ["click-1.ogg"] },
    };
    fireEvent.click(within(sets).getByRole("button", { name: "Reload sounds" }));
    await waitFor(() =>
      expect(within(sets).getByRole("button", { name: "Use C3 set" })).toBeEnabled(),
    );
    fireEvent.click(within(sets).getByRole("button", { name: "Use C3 set" }));
    expect(getSoundSet()).toBe("c3");
  });

  it("hides the sound sets section on a clean checkout (no set packs in the manifest)", async () => {
    await renderPage();
    expect(screen.queryByRole("region", { name: "Sound sets" })).toBeNull();
    expect(screen.queryByRole("button", { name: "Use C1 set" })).toBeNull();
  });

  it("switches the active set live, plays per-role set buttons, marks keeps and copies the choice", async () => {
    manifestState.value = {
      ...manifestState.makeManifest(),
      ui: ["click.ogg"],
      ui_candidates: {
        ...manifestState.makeManifest().ui_candidates,
        "set-c1": ["click-1.ogg", "click-2.ogg", "laser-1.ogg"],
        "set-c2": ["click-1.ogg", "click-2.ogg", "laser-1.ogg"],
      },
    };
    await renderPage();
    const sets = screen.getByRole("region", { name: "Sound sets" });

    // Top switch: C1 becomes the active set for the running game.
    fireEvent.click(within(sets).getByRole("button", { name: "Use C1 set" }));
    expect(getSoundSet()).toBe("c1");
    expect(within(sets).getByRole("button", { name: "Use C1 set" })).toHaveAttribute(
      "aria-pressed",
      "true",
    );
    expect(within(sets).getByRole("button", { name: "Use Current set" })).toHaveAttribute(
      "aria-pressed",
      "false",
    );

    // A set that is not built (no C3 pack here) cannot be activated.
    const c3Chip = within(sets).getByRole("button", { name: "Use C3 set" });
    expect(c3Chip).toBeDisabled();
    fireEvent.click(c3Chip);
    expect(getSoundSet()).toBe("c1");

    // Roles with no file in any built set carry a short "plays current" marker.
    // (This manifest's sets only carry laser, so every other battle role shows it.)
    expect(within(sets).getAllByText("plays current")).toHaveLength(BATTLE_SOUNDS.length - 1);

    // Built set packs are hidden from the old Candidates section, with the precedence note.
    const candidates = screen.getByRole("region", { name: "Candidates" });
    expect(within(candidates).queryByText("set-c1 (3 files)")).toBeNull();
    expect(within(candidates).getByText(/do not apply while a sound set is active/)).toBeInTheDocument();

    // Per-role buttons sit side by side: C2 click plays that file at unity gain,
    // and previewing twice never repeats the identical variant (same picker as the game).
    fireEvent.click(within(sets).getByRole("button", { name: "Play click with C2 set" }));
    const firstPreview = vi.mocked(playFile).mock.calls.at(-1)?.[0];
    expect(firstPreview).toMatch(/ui_candidates\/set-c2\/click-\d\.ogg$/);
    expect(vi.mocked(playFile).mock.calls.at(-1)?.[1]).toBe("ui");
    expect(vi.mocked(playFile).mock.calls.at(-1)?.[2]).toEqual({ gain: 1 });
    fireEvent.click(within(sets).getByRole("button", { name: "Play click with C2 set" }));
    const secondPreview = vi.mocked(playFile).mock.calls.at(-1)?.[0];
    expect(secondPreview).toMatch(/ui_candidates\/set-c2\/click-\d\.ogg$/);
    expect(secondPreview).not.toBe(firstPreview);
    // Battle per-role button plays the set directly.
    fireEvent.click(within(sets).getByRole("button", { name: "Play laser with C1 set" }));
    expect(playBattleSetSound).toHaveBeenCalledWith("laser", "c1");
    // Current bypasses whichever set is active.
    fireEvent.click(within(sets).getByRole("button", { name: "Play laser with Current set" }));
    expect(playBattleSound).toHaveBeenCalledWith("laser", { forceCurrent: true });

    // A role with no file in a set disables that set's button (honest gap).
    expect(
      within(sets).getByRole("button", { name: "Play turn with C1 set" }),
    ).toBeDisabled();
    expect(
      within(sets).getByRole("button", { name: "Play turn with Current set" }),
    ).toBeEnabled();

    // Keep mark per role.
    const keepClick = within(sets).getByRole("button", {
      name: "Keep click sound from C2 set",
    });
    expect(keepClick).toHaveAttribute("aria-pressed", "false");
    fireEvent.click(keepClick);
    expect(getSoundSetKeeps().ui.click).toBe("c2");
    expect(
      within(sets).getByRole("button", { name: "Keep click sound from C2 set" }),
    ).toHaveAttribute("aria-pressed", "true");

    // Copy my choice resolves keeps over the active set.
    fireEvent.click(within(sets).getByRole("button", { name: "Copy my choice" }));
    await waitFor(() => expect(writeText).toHaveBeenCalledTimes(1));
    const choice = JSON.parse(writeText.mock.calls.at(-1)?.[0] ?? "{}") as {
      decision: string;
      preparedFor: string;
      soundSet: string;
      ui: Record<string, { set: string; files: string[]; origins: string[] }>;
      battle: Record<string, { set: string; files: string[]; origins: string[] }>;
    };
    // An explicit decision record for T-0854, not an import mapping.
    expect(choice.decision).toBe("sound-choice");
    expect(choice.preparedFor).toBe("T-0854");
    expect(choice.soundSet).toBe("c1");
    expect(choice.ui.click).toEqual({
      set: "c2",
      files: ["set-c2/click-1.ogg", "set-c2/click-2.ogg"],
      origins: ["set-c2"],
    });
    expect(choice.battle.laser).toEqual({
      set: "c1",
      files: ["set-c1/laser-1.ogg"],
      origins: ["set-c1"],
    });
    expect(choice.battle.rifle).toEqual({ set: "c1", files: [], origins: [] });
  });
});
