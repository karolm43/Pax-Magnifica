/*
 * Kreator nowej gry na żywo — synchronizacja z lobby na serwerze (RULES.md 44.5a).
 *
 * Kreator (`useSetupStore`) zostaje tym samym, graficznym kreatorem; ten moduł spina go ze
 * wspólnym szkicem na serwerze (`/lobby/draft`, backend `lobby_draft.py`):
 *
 * - lokalna zmiana → po 250 ms łatka z RÓŻNICĄ względem ostatnio zsynchronizowanego stanu
 *   (host: mapa, krok, dowolne sloty; zmiana liczby graczy = pełny szkic; gość: tylko swój slot);
 * - co sekundę odczyt lobby → nowsza wersja szkicu trafia do kreatora (cudze wybory na żywo),
 *   chyba że właśnie wysyłamy własną zmianę (żeby nie „cofać" pisanego tekstu);
 * - odmowa serwera (zajęta frakcja, cudzy slot) → komunikat i powrót do stanu z serwera.
 *
 * `useLobbyRole` mówi krokom kreatora, kto patrzy: host prowadzi, gość edytuje tylko swój slot.
 */
import { useEffect, useRef } from "react";
import { useNavigate } from "react-router-dom";
import { useQueryClient, type QueryClient } from "@tanstack/react-query";
import { create } from "zustand";
import { FORBIDDEN_EVENT } from "@/api/actorIdentity";
import {
  RANDOM_FACTION,
  isFactionMode,
  isLobbyType,
  useSetupStore,
  type FactionMode,
  type LobbyType,
  type SetupSlot,
} from "@/domains/setup/useSetupStore";
import {
  DEFAULT_LOBBY_SETTINGS,
  isTimePresetId,
  isUndoPolicy,
  isVpOption,
  normalizeClock,
  normalizeFactionPool,
  presetForClock,
  resolveClock,
  type ChessClockRequest,
  type ClockSettings,
  type LobbySettings,
  type UndoPolicy,
} from "@/domains/setup/room/lobbySettings";
import {
  normalizeMiltySettings,
  type MiltySettings,
} from "@/domains/setup/creator/miltySettings";
import { useSettingsStore } from "@/state/appStore";
import { LOBBY_KEY, useLobby, type LobbyView } from "./useLobby";
import { NETWORK_ME_KEY } from "./useNetworkMe";

export type LobbyDraft = {
  slots: SetupSlot[];
  owners: (string | null)[];
  ownerNames: (string | null)[];
  mapString: string;
  step: number;
  /** Host's PAX 1.0 choice — guests see the badge before the game exists (T-0084). */
  pax?: boolean;
  /** Shard of the Throne copies (1-3) for the PAX relic deck. */
  paxShardCopies?: number;
  /** Host-only lobby settings (T-0473); camelCase as in the store / web-data. */
  vpsToWin?: number;
  /** Index into `players` (request order) of the first speaker; `null` = random. */
  speakerIndex?: number | null;
  undoPolicy?: UndoPolicy;
  /** Clock preset id (`off`/`blitz`/`standard`/`relaxed`/`custom`); see `chessClock`. */
  clockPreset?: string;
  /** Resolved clock for the preset (`null` = Off). */
  chessClock?: ChessClockRequest | null;
  /** Host's random faction pool (`null`/absent = all playable, T-0469). */
  factionPool?: string[] | null;
  drawTwo?: boolean;
  /** Creator's lobby type (R44.5c, T-0533); absent in older drafts = `"random"`. */
  lobbyType?: LobbyType;
  /** Random lobby's faction mode (R44.5c); absent in older drafts = `"choose"`. */
  factionMode?: FactionMode;
  /** Stored Milty creator settings (R44.5d, T-0535); absent in older drafts = defaults. */
  miltySettings?: MiltySettings;
  /** Server-dealt draw-two offers by seat index (T-0469); written only by the deal. */
  factionOffers?: Record<string, string[]>;
  /** Per dealt seat: has it picked one of its offers? (T-0511; booleans only, no ids). */
  factionPicked?: Record<string, boolean>;
  version: number;
};

/** Pola slotu, które gość może zmieniać (jak `GUEST_FIELDS` w backendzie). */
export const GUEST_FIELDS = new Set(["factionId", "color", "seat", "name"]);
const DEBOUNCE_MS = 250;

type LobbyRole = {
  /** Kreator działa jako lobby sieciowe. */
  active: boolean;
  isGuest: boolean;
  /** Mój slot w szkicu (host lub gość). */
  mySlot: number | null;
  owners: (string | null)[];
  ownerNames: (string | null)[];
  /** Adresy do podania znajomym (tylko host). */
  links: string[];
  lobbyName: string;
  hostName: string;
  /** Friends see this lobby in their list (`false` = only by link, e.g. solo vs bots). */
  listed: boolean;
  /** Host's PAX choice as carried by the lobby draft (guests render the badge from it). */
  pax: boolean;
  paxShardCopies: number;
  /** Server-dealt draw-two offers by seat index (read-only; `{}` = no deal live). */
  factionOffers?: Record<string, string[]>;
  /** Per dealt seat: has it picked one of its offers? (T-0511; public booleans). */
  factionPicked?: Record<string, boolean>;
};

export const useLobbyRole = create<LobbyRole>(() => ({
  active: false,
  isGuest: false,
  mySlot: null,
  owners: [],
  ownerNames: [],
  links: [],
  lobbyName: "",
  hostName: "",
  listed: true,
  pax: false,
  paxShardCopies: 3,
  factionOffers: {},
  factionPicked: {},
}));

/** Przyjęcie szkicu z serwera do kreatora — ustawiane przez aktywny `useSetupSync`. */
let applyServerDraft: ((d: LobbyDraft) => void) | null = null;

/**
 * Zamienia numery dwóch graczy. Lokalnie — w kreatorze; w lobby (host) — na serwerze,
 * bo razem ze slotem przesiada się jego właściciel (kto steruje graczem).
 */
export async function swapPlayers(a: number, b: number): Promise<void> {
  const role = useLobbyRole.getState();
  if (!role.active || !applyServerDraft) {
    useSetupStore.getState().swapPlayers(a, b);
    return;
  }
  if (role.isGuest) return;
  const view = await send("PATCH", { swap: [a, b] });
  if (view.draft) applyServerDraft(view.draft as LobbyDraft);
}

/** Czy ta osoba może edytować slot `index` (lokalnie / host: zawsze; gość: tylko swój). */
export function canEditSlot(role: LobbyRole, index: number): boolean {
  return !role.active || !role.isGuest || role.mySlot === index;
}

type Snapshot = {
  slots: SetupSlot[];
  mapString: string;
  step: number;
  pax: boolean;
  paxShardCopies: number;
  /** Creator fields (R44.5c, T-0533); fixed after open, so they ride only PUTs.
   *  Optional only so pre-T-0533 snapshots/tests without them still typecheck. */
  lobbyType?: LobbyType;
  factionMode?: FactionMode;
  /** Milty creator settings (T-0535); fixed after open, rides PUTs only. */
  miltySettings?: MiltySettings;
  /** Absent in older snapshots (defaults then apply in `rebase`). */
  settings?: LobbySettings;
};

function settingsOfStore(): LobbySettings {
  const s = useSetupStore.getState();
  return {
    vpsToWin: s.vpsToWin,
    speakerIndex: s.speakerIndex,
    undoPolicy: s.undoPolicy,
    clock: s.clock,
    factionPool: s.factionPool,
    drawTwo: s.drawTwo,
  };
}

function snapshot(): Snapshot {
  const s = useSetupStore.getState();
  return {
    slots: s.slots,
    mapString: s.mapString,
    step: s.currentStepIndex,
    pax: s.pax,
    paxShardCopies: s.paxShardCopies,
    lobbyType: s.lobbyType,
    factionMode: s.factionMode,
    miltySettings: s.miltySettings,
    settings: settingsOfStore(),
  };
}

/** The stored Milty settings for a full draft PUT (normalised; defaults when absent). */
export function miltySettingsWire(settings: MiltySettings | undefined): Record<string, unknown> {
  return { miltySettings: normalizeMiltySettings(settings) };
}

/**
 * The Milty settings carried by a server draft (T-0535): fixed when the lobby
 * opened, so they ride PUTs only and never a PATCH. Older drafts without the
 * key keep the current local choice (the Milty defaults on a fresh client).
 */
export function miltySettingsFromDraft(
  d: LobbyDraft,
  current: MiltySettings,
): { miltySettings: MiltySettings } {
  return {
    miltySettings: "miltySettings" in d ? normalizeMiltySettings(d.miltySettings) : current,
  };
}

/** Wire fields of the lobby settings for a full draft PUT (host-only on the server). */
export function lobbySettingsWire(
  settingsInput: LobbySettings | undefined,
): Record<string, unknown> {
  const settings = settingsInput ?? DEFAULT_LOBBY_SETTINGS;
  return {
    vpsToWin: settings.vpsToWin,
    speakerIndex: settings.speakerIndex,
    undoPolicy: settings.undoPolicy,
    clockPreset: settings.clock.preset,
    chessClock: resolveClock(settings.clock),
    factionPool: settings.factionPool,
    drawTwo: settings.drawTwo,
  };
}

/** The host-only PATCH fields that changed between two settings snapshots (T-0473). */
export function lobbySettingsPatch(
  beforeInput: LobbySettings | undefined,
  nowInput: LobbySettings | undefined,
): Record<string, unknown> {
  const before = beforeInput ?? DEFAULT_LOBBY_SETTINGS;
  const now = nowInput ?? DEFAULT_LOBBY_SETTINGS;
  const patch: Record<string, unknown> = {};
  if (now.vpsToWin !== before.vpsToWin) patch.vpsToWin = now.vpsToWin;
  if (now.speakerIndex !== before.speakerIndex) patch.speakerIndex = now.speakerIndex;
  if (now.undoPolicy !== before.undoPolicy) patch.undoPolicy = now.undoPolicy;
  if (JSON.stringify(now.clock) !== JSON.stringify(before.clock)) {
    patch.clockPreset = now.clock.preset;
    patch.chessClock = resolveClock(now.clock);
  }
  if (JSON.stringify(now.factionPool) !== JSON.stringify(before.factionPool)) {
    patch.factionPool = now.factionPool;
  }
  if (now.drawTwo !== before.drawTwo) patch.drawTwo = now.drawTwo;
  return patch;
}

const asChessClock = (value: unknown): ChessClockRequest | null | undefined => {
  if (value === null) return null;
  if (typeof value !== "object") return undefined;
  const raw = value as { total_minutes?: unknown; increment_seconds?: unknown };
  if (typeof raw.total_minutes !== "number" || !Number.isFinite(raw.total_minutes)) {
    return undefined;
  }
  return {
    total_minutes: raw.total_minutes,
    increment_seconds:
      typeof raw.increment_seconds === "number" && Number.isFinite(raw.increment_seconds)
        ? raw.increment_seconds
        : 0,
  };
};

/**
 * The lobby settings carried by a server draft, over the current store values: fields a
 * draft does not carry yet (older drafts) keep the local choice instead of resetting.
 * The log aliases (`vps`/`victoryPoints`, `speaker`) are accepted too (T-0470).
 */
export function settingsFromDraft(d: LobbyDraft, current: LobbySettings): LobbySettings {
  const raw = d as unknown as Record<string, unknown>;
  const vps = [d.vpsToWin, raw.victoryPoints, raw.vps].find(isVpOption) ?? current.vpsToWin;
  // Explicit `speakerIndex: null` (random) must override a stale fixed speaker, so
  // presence of the key wins over the `speaker` alias (nullish coalescing would not).
  const speakerRaw = "speakerIndex" in d ? d.speakerIndex : raw.speaker;
  const speakerIndex =
    speakerRaw === null
      ? null
      : typeof speakerRaw === "number" && Number.isFinite(speakerRaw) && speakerRaw >= 0
        ? Math.trunc(speakerRaw)
        : current.speakerIndex;
  const chess = asChessClock(d.chessClock);
  const preset = isTimePresetId(d.clockPreset)
    ? d.clockPreset
    : chess !== undefined
      ? presetForClock(chess)
      : current.clock.preset;
  const clock: ClockSettings = normalizeClock({
    preset,
    customMinutes: chess?.total_minutes ?? current.clock.customMinutes,
    customIncrementSeconds: chess?.increment_seconds ?? current.clock.customIncrementSeconds,
  });
  return {
    vpsToWin: vps,
    speakerIndex,
    undoPolicy: isUndoPolicy(d.undoPolicy) ? d.undoPolicy : current.undoPolicy,
    clock,
    factionPool: "factionPool" in d ? normalizeFactionPool(d.factionPool) : current.factionPool,
    drawTwo: typeof d.drawTwo === "boolean" ? d.drawTwo : current.drawTwo,
  };
}

/**
 * The creator fields carried by a server draft (R44.5c, T-0533). They live beside
 * `LobbySettings` (not in it): the type/mode are fixed when the lobby opened, so
 * they ride full PUTs only and never a PATCH. Older drafts without the keys keep
 * the current local choice; invalid values fall back to the defaults.
 */
export function creatorFieldsFromDraft(
  d: LobbyDraft,
  current: { lobbyType: LobbyType; factionMode: FactionMode },
): { lobbyType: LobbyType; factionMode: FactionMode } {
  return {
    lobbyType: "lobbyType" in d ? (isLobbyType(d.lobbyType) ? d.lobbyType : "random") : current.lobbyType,
    factionMode: "factionMode" in d ? (isFactionMode(d.factionMode) ? d.factionMode : "choose") : current.factionMode,
  };
}

/**
 * Server PAX fields over the local choice (T-0743): a draft without a `pax` key
 * (pre-T-0084 or an old server) keeps the local value instead of forcing the
 * official game, so a remembered "on" never flips back by itself.
 */
export function draftPax(d: LobbyDraft): { pax: boolean; paxShardCopies: number } {
  const local = useSetupStore.getState();
  return {
    pax: typeof d.pax === "boolean" ? d.pax : local.pax,
    paxShardCopies: d.paxShardCopies ?? local.paxShardCopies,
  };
}

const same = (a: unknown, b: unknown) => JSON.stringify(a) === JSON.stringify(b);

/**
 * The server's answer to `sent`, with the clicks made while the request was on its way put back
 * on top. Without this a quick "Choose factions" right after opening the lobby was undone.
 */
export function rebase(server: Snapshot, sent: Snapshot, now: Snapshot): Snapshot {
  const resized = now.slots.length !== sent.slots.length;
  const withDefaults = (s: LobbySettings | undefined): LobbySettings => ({
    ...DEFAULT_LOBBY_SETTINGS,
    ...(s ?? {}),
    clock: s?.clock ?? { ...DEFAULT_LOBBY_SETTINGS.clock },
  });
  const nowSettings = withDefaults(now.settings);
  const sentSettings = withDefaults(sent.settings);
  const serverSettings = withDefaults(server.settings);
  const pickSettings = <K extends keyof LobbySettings>(key: K): LobbySettings[K] =>
    same(nowSettings[key], sentSettings[key]) ? serverSettings[key] : nowSettings[key];
  return {
    step: now.step !== sent.step ? now.step : server.step,
    mapString: now.mapString !== sent.mapString ? now.mapString : server.mapString,
    pax: now.pax !== sent.pax ? now.pax : server.pax,
    paxShardCopies:
      now.paxShardCopies !== sent.paxShardCopies
        ? now.paxShardCopies
        : server.paxShardCopies,
    lobbyType: now.lobbyType !== sent.lobbyType ? now.lobbyType : server.lobbyType,
    factionMode: now.factionMode !== sent.factionMode ? now.factionMode : server.factionMode,
    miltySettings:
      same(now.miltySettings, sent.miltySettings) ? server.miltySettings : now.miltySettings,
    settings: {
      vpsToWin: pickSettings("vpsToWin"),
      speakerIndex: pickSettings("speakerIndex"),
      undoPolicy: pickSettings("undoPolicy"),
      clock: pickSettings("clock"),
      factionPool: pickSettings("factionPool"),
      drawTwo: pickSettings("drawTwo"),
    },
    slots: resized
      ? now.slots
      : server.slots.map((slot, i) => {
          const mine = now.slots[i];
          const before = sent.slots[i];
          if (!mine || !before) return slot;
          const changed = (Object.keys(mine) as (keyof SetupSlot)[]).filter(
            (key) => !same(mine[key], before[key]),
          );
          return { ...slot, ...Object.fromEntries(changed.map((key) => [key, mine[key]])) };
        }),
  };
}

async function send(method: "PUT" | "PATCH", body: unknown): Promise<LobbyView> {
  const res = await fetch("/bot/lobby/draft", {
    method,
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!res.ok) {
    let message = `Error ${res.status}`;
    try {
      const parsed = (await res.json()) as { detail?: unknown };
      if (typeof parsed.detail === "string") message = parsed.detail;
    } catch {
      // nie-JSON
    }
    // 403 ogłasza już opakowanie fetch; 422 (np. zajęta frakcja) — tutaj.
    if (res.status !== 403) {
      window.dispatchEvent(new CustomEvent(FORBIDDEN_EVENT, { detail: message }));
    }
    throw new Error(message);
  }
  return (await res.json()) as LobbyView;
}

/**
 * The host's first full draft PUT, straight from the creator's "Open lobby"
 * (T-0533): the store already holds the creator's settings. `useSetupSync` would
 * send the same PUT on mount; sending it here makes the opening explicit, and a
 * retry (a failed PUT, a remount) just re-sends identical fixed fields, which the
 * server accepts as no change.
 */
export async function putInitialDraft(queryClient?: QueryClient): Promise<void> {
  const s = snapshot();
  const view = await send("PUT", {
    draft: {
      slots: s.slots,
      owners: ["host"],
      mapString: s.mapString,
      step: s.step,
      pax: s.pax,
      paxShardCopies: s.paxShardCopies,
      lobbyType: s.lobbyType,
      factionMode: s.factionMode,
      ...lobbySettingsWire(s.settings),
      ...miltySettingsWire(s.miltySettings),
    },
  });
  // Seed the lobby cache with the answer (T-0533 attempt 2): the room mounts
  // right after and must see this draft at once — otherwise its first poll can
  // re-PUT an identical draft, bumping the version and resetting factionOffers.
  queryClient?.setQueryData(LOBBY_KEY, view);
}

/**
 * Spina kreator z lobby. `enabled` = lobby otwarte (gra sieciowa). Host przy wejściu wysyła
 * pełny szkic (świeże lobby po „Play"), gość od razu przyjmuje szkic hosta.
 * `onGuestStarted` — gość: host wystartował grę i posadził mnie przy stole (raz); domyślnie
 * od razu przejście do gry (kreator pokazuje wtedy najpierw intro).
 */
export function useSetupSync(enabled: boolean, onGuestStarted?: () => void): void {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const { data: lobby, refetch } = useLobby(enabled);
  const synced = useRef<Snapshot | null>(null);
  const version = useRef(0);
  const applying = useRef(false);
  const timer = useRef<ReturnType<typeof setTimeout> | undefined>(undefined);
  const inFlight = useRef(false);
  const putting = useRef(false);
  const hasDraft = useRef(false);
  const started = useRef(false);
  const onStarted = useRef(onGuestStarted);
  onStarted.current = onGuestStarted;

  const isHost = lobby?.you === "host";
  const draft = (lobby?.draft ?? null) as LobbyDraft | null;

  // Rola dla kroków kreatora.
  useEffect(() => {
    if (!enabled || !lobby) {
      useLobbyRole.setState({ active: false, isGuest: false, mySlot: null });
      return;
    }
    const port = window.location.port ? `:${window.location.port}` : "";
    const owners = draft?.owners ?? [];
    const mine = owners.indexOf(lobby.you ?? "");
    useLobbyRole.setState({
      active: true,
      isGuest: !isHost,
      mySlot: mine >= 0 ? mine : null,
      owners,
      ownerNames: draft?.ownerNames ?? [],
      // Protokół strony (nie stały adres) — strażnik lokalności zabrania literałów URL.
      links: lobby.addresses.map((ip) => `${window.location.protocol}//${ip}${port}`),
      lobbyName: lobby.name,
      hostName: lobby.host_name,
      listed: lobby.listed,
      // Guests render the PAX badge from the host's draft, before the game exists.
      // Before the host's first draft there is nothing on the server yet: the
      // host's role shows the remembered default, a guest stays off (T-0743).
      ...(draft
        ? draftPax(draft)
        : {
            pax: isHost ? useSettingsStore.getState().settings.paxDefault : false,
            paxShardCopies: useSetupStore.getState().paxShardCopies,
          }),
      // Server-dealt draw-two offers (read-only here; the deal writes them, T-0469).
      factionOffers: draft?.factionOffers ?? {},
      factionPicked: draft?.factionPicked ?? {},
    });
  }, [enabled, lobby, draft, isHost]);

  useEffect(
    () => () => {
      applyServerDraft = null;
      useLobbyRole.setState({ active: false, isGuest: false });
    },
    [],
  );

  const apply = (d: LobbyDraft) => {
    applying.current = true;
    useSetupStore.setState({
      slots: d.slots,
      playerCount: d.slots.length,
      mapString: d.mapString,
      currentStepIndex: d.step,
      // The draft carries the host's PAX choice, so guests show the same badge as the host.
      ...draftPax(d),
      // Host-only lobby settings ride the draft too (T-0473; absent = keep local values).
      ...settingsFromDraft(d, settingsOfStore()),
      // Creator fields (T-0533; absent in older drafts = keep local values).
      ...creatorFieldsFromDraft(d, useSetupStore.getState()),
      // Stored Milty settings (T-0535; absent in older drafts = defaults/keep).
      ...miltySettingsFromDraft(d, useSetupStore.getState().miltySettings),
    });
    applying.current = false;
    synced.current = snapshot();
    version.current = d.version;
    // Właściciele mogli się przesiąść (zamiana graczy) — rola od razu, nie po odczycie lobby.
    const me = useLobbyRole.getState();
    const mySlotKey = me.mySlot !== null ? me.owners[me.mySlot] : undefined;
    const mine = mySlotKey ? d.owners.indexOf(mySlotKey) : -1;
    useLobbyRole.setState({
      owners: d.owners,
      ownerNames: d.ownerNames ?? me.ownerNames,
      mySlot: mine >= 0 ? mine : me.mySlot,
      ...draftPax(d),
      factionOffers: d.factionOffers ?? {},
      factionPicked: d.factionPicked ?? {},
    });
  };
  applyServerDraft = apply;

  /** Answer to my own request: later local clicks stay and go out with the next patch. */
  const applyAnswer = (d: LobbyDraft, sent: Snapshot) => {
    const now = snapshot();
    apply(d);
    hasDraft.current = true;
    if (same(now, sent)) return;
    const next = rebase(
      {
        slots: d.slots,
        mapString: d.mapString,
        step: d.step,
        ...draftPax(d),
        // `apply(d)` just wrote the draft's settings to the store: that is the server side.
        lobbyType: useSetupStore.getState().lobbyType,
        factionMode: useSetupStore.getState().factionMode,
        miltySettings: miltySettingsFromDraft(d, useSetupStore.getState().miltySettings)
          .miltySettings,
        settings: settingsOfStore(),
      },
      sent,
      now,
    );
    useSetupStore.setState({
      slots: next.slots,
      playerCount: next.slots.length,
      mapString: next.mapString,
      currentStepIndex: next.step,
      pax: next.pax,
      paxShardCopies: next.paxShardCopies,
      lobbyType: next.lobbyType,
      factionMode: next.factionMode,
      ...(next.miltySettings ? { miltySettings: next.miltySettings } : {}),
      ...next.settings,
    });
  };
  const answer = useRef(applyAnswer);
  answer.current = applyAnswer;

  // Brak szkicu na serwerze (świeże lobby po „Play") → host wysyła pełny kreator; gość czeka.
  // Jest szkic → nowsza wersja trafia do kreatora (gdy nie wysyłamy własnej zmiany).
  useEffect(() => {
    hasDraft.current = draft != null;
    if (!enabled) {
      // Off screen: forget the last sync, the next lobby starts counting versions from 1 again.
      synced.current = null;
      version.current = 0;
    }
    if (!enabled || !lobby) return;
    if (!draft) {
      synced.current = null;
      version.current = 0;
      if (!isHost || putting.current) return;
      putting.current = true;
      const s = snapshot();
      void send("PUT", {
        draft: {
          slots: s.slots,
          owners: ["host"],
          mapString: s.mapString,
          step: s.step,
          pax: s.pax,
          paxShardCopies: s.paxShardCopies,
          lobbyType: s.lobbyType,
          factionMode: s.factionMode,
          ...lobbySettingsWire(s.settings),
      ...miltySettingsWire(s.miltySettings),
        },
      })
        .then((view) => {
          if (view.draft) answer.current(view.draft as LobbyDraft, s);
          queryClient.setQueryData(LOBBY_KEY, view);
        })
        .catch(() => undefined)
        .finally(() => {
          putting.current = false;
          void refetch();
        });
      return;
    }
    if (synced.current && draft.version <= version.current) return;
    if (timer.current || inFlight.current) return;
    apply(draft);
    // Reagujemy tylko na szkic z serwera (apply/refetch są stabilne w czasie życia hooka).
  }, [enabled, lobby, draft, isHost]);

  // Gość: host wystartował grę i posadził mnie przy stole → intro / do gry (jeden raz).
  // Miejsce bierzemy z listy lobby (odpytywanej co sekundę), NIE z `/network/me` (staleTime
  // 60 s — gość czekał minutę na ekranie kolorów). Miejsce gościa istnieje dopiero po
  // `/lobby/seat` hosta (świeże lobby je czyści), więc to pewny sygnał startu.
  const mySeat = isHost
    ? null
    : (lobby?.members.find((m) => m.member_id === lobby.you)?.player_id ?? null);
  useEffect(() => {
    if (!enabled || isHost || !mySeat || started.current) return;
    started.current = true;
    // Gra (biurko, plakietka „kim gram") czyta miejsce z `/network/me` — odśwież od razu.
    void queryClient.invalidateQueries({ queryKey: NETWORK_ME_KEY });
    if (onStarted.current) onStarted.current();
    else navigate("/game");
  }, [enabled, isHost, mySeat, navigate, queryClient]);

  // Lokalne zmiany → łatki do serwera.
  useEffect(() => {
    if (!enabled) return;
    const flush = async () => {
      timer.current = undefined;
      const before = synced.current;
      if (!before || !hasDraft.current) return; // szkic dopiero powstaje — wyśle go PUT
      const now = snapshot();
      const role = useLobbyRole.getState();
      let request: Promise<LobbyView> | null = null;
      if (!role.isGuest && now.slots.length !== before.slots.length) {
        request = send("PUT", {
          draft: {
            slots: now.slots,
            owners: role.owners,
            mapString: now.mapString,
            step: now.step,
            pax: now.pax,
            paxShardCopies: now.paxShardCopies,
            lobbyType: now.lobbyType,
            factionMode: now.factionMode,
            ...lobbySettingsWire(now.settings),
            ...miltySettingsWire(now.miltySettings),
          },
        });
      } else {
        const patch: Record<string, unknown> = {};
        const slots: Record<string, Partial<SetupSlot>> = {};
        now.slots.forEach((slot, i) => {
          if (role.isGuest && i !== role.mySlot) return;
          const prev = before.slots[i] ?? ({} as SetupSlot);
          const changed: Record<string, unknown> = {};
          for (const key of Object.keys(slot) as (keyof SetupSlot)[]) {
            if (role.isGuest && !GUEST_FIELDS.has(key)) continue;
            if (!same(slot[key], prev[key])) changed[key] = slot[key];
          }
          // Random faction mode (R44.5c, T-0533): no seat picks — a concrete
          // factionId never leaves the client (the server would 422 it).
          if (
            role.isGuest &&
            useSetupStore.getState().factionMode === "random" &&
            typeof changed.factionId === "string" &&
            changed.factionId !== "" &&
            changed.factionId !== RANDOM_FACTION
          ) {
            delete changed.factionId;
          }
          // Draw two (T-0469): a guest's pick is limited to the offers dealt to their
          // seat — anything else never leaves this client (the server would 422 it).
          if (role.isGuest && typeof changed.factionId === "string") {
            const offer = role.factionOffers?.[String(i)] ?? [];
            const picked = changed.factionId;
            if (
              offer.length > 0 &&
              picked !== "" &&
              picked !== RANDOM_FACTION &&
              !offer.includes(picked)
            ) {
              delete changed.factionId;
            }
          }
          if (Object.keys(changed).length > 0) slots[String(i)] = changed as Partial<SetupSlot>;
        });
        if (Object.keys(slots).length > 0) patch.slots = slots;
        if (!role.isGuest && now.mapString !== before.mapString) patch.mapString = now.mapString;
        if (!role.isGuest && now.step !== before.step) patch.step = now.step;
        // Host's PAX switch: the draft feeds every guest's lobby badge (T-0084).
        if (!role.isGuest && now.pax !== before.pax) patch.pax = now.pax;
        if (!role.isGuest && now.paxShardCopies !== before.paxShardCopies) {
          patch.paxShardCopies = now.paxShardCopies;
        }
        // Host-only lobby settings (VP, speaker, undo, clock, pool, draw two).
        if (!role.isGuest) Object.assign(patch, lobbySettingsPatch(before.settings, now.settings));
        if (Object.keys(patch).length > 0) request = send("PATCH", patch);
      }
      if (!request) return;
      inFlight.current = true;
      try {
        const view = await request;
        if (view.draft) answer.current(view.draft as LobbyDraft, now);
      } catch {
        // odmowa: wróć do szkicu z serwera
        const fresh = await refetch();
        const d = fresh.data?.draft as LobbyDraft | null | undefined;
        if (d) apply(d);
      } finally {
        inFlight.current = false;
      }
    };
    const unsubscribe = useSetupStore.subscribe(() => {
      if (applying.current || !synced.current) return;
      clearTimeout(timer.current);
      timer.current = setTimeout(() => void flush(), DEBOUNCE_MS);
    });
    return () => {
      unsubscribe();
      clearTimeout(timer.current);
      timer.current = undefined;
    };
  }, [enabled, refetch]);
}

/** Po utworzeniu gry z lobby: właściciele slotów siadają na swoich miejscach. */
export async function seatLobbyPlayers(): Promise<void> {
  const res = await fetch("/bot/lobby/seat", { method: "POST" });
  if (!res.ok) throw new Error(`Seating players failed (${res.status})`);
}
