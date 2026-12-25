/*
 * Panel gry sieciowej (RULES.md 44.2): kim jestem + zaproszenia dla hosta.
 *
 * - Tryb lokalny: nic nie renderuje.
 * - Brak/nieważny token: zasłona „otwórz grę ze swojego linku" (backend i tak odpowie 401).
 * - Gracz: plakietka „You: <miejsce>". Host: przycisk „Invites" — linki miejsc (kopiuj,
 *   unieważnij) i wybór, czy host sam siedzi przy stole (wtedy widzi tylko swoje).
 * - Status tury (RULES.md 44.5) pokazuje osobno `TurnStatusChip` w nagłówku.
 * - Odmowa serwera (403 — nie twój ruch / nie host) pokazuje się jako krótki komunikat
 *   zamiast surowego błędu (zdarzenie `FORBIDDEN_EVENT` z `actorIdentity`).
 * Push stanu (WebSocket) włącza się tu, bo tylko gra sieciowa go potrzebuje.
 */
import { useEffect, useState } from "react";
import { IconUserPlus } from "@tabler/icons-react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Button, Group, Modal, Paper, Select, Stack, Text } from "@/ds";
import {
  FORBIDDEN_EVENT,
  getCurrentTableId,
  tableDestination,
  UNAUTHORIZED_EVENT,
} from "@/api/actorIdentity";
import { useAppStore } from "@/state/appStore";
import { useBackendPush } from "./useBackendPush";
import { NETWORK_ME_KEY, useNetworkMe } from "./useNetworkMe";
import { useLobby } from "./useLobby";
import { inviteOrigins } from "./inviteOrigin";

type SeatInvite = {
  player_id: string;
  name: string;
  faction: string | null;
  color: string | null;
  token: string;
  is_host_seat: boolean;
  /** Replaced when the host changed, not used yet (T-0932). */
  link_renewed?: boolean;
};

type SeatsResponse = { network: boolean; host_seat: string | null; seats: SeatInvite[] };

const SEATS_KEY = ["network", "seats"] as const;

/**
 * Odmowa serwera (403, „nie twój ruch") trafia do wspólnej strefy komunikatów — ten sam panel
 * co odrzucone akcje (422), zamiast osobnego dymka.
 */
function ForbiddenNotices() {
  useEffect(() => {
    const onForbidden = (event: Event) => {
      useAppStore
        .getState()
        .setNotice(`Not your move: ${String((event as CustomEvent<string>).detail)}`, "error");
    };
    window.addEventListener(FORBIDDEN_EVENT, onForbidden);
    return () => window.removeEventListener(FORBIDDEN_EVENT, onForbidden);
  }, []);
  return null;
}
const OPERATOR = "__operator__";

async function call<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`/bot${path}`, init);
  if (!res.ok) throw new Error((await res.text().catch(() => "")) || `Error ${res.status}`);
  return (await res.json()) as T;
}

/** Names the table as well (T-0932): a link without one opens the default table. */
export function inviteLink(token: string, origin: string = window.location.origin): string {
  const link = new URL(tableDestination(getCurrentTableId(), true), origin);
  link.searchParams.set("token", token);
  return link.toString();
}

function InvitesModal({ opened, onClose }: { opened: boolean; onClose: () => void }) {
  const queryClient = useQueryClient();
  const [copied, setCopied] = useState<string | null>(null);
  const seats = useQuery({
    queryKey: SEATS_KEY,
    // POST (not GET): GET is read-only since H10, so only POST creates the missing invite tokens.
    queryFn: () => call<SeatsResponse>("/network/seats", { method: "POST" }),
    enabled: opened,
  });
  // Adres w linkach: zamiast „localhost” adres tego komputera w sieci (LAN / ZeroTier).
  const lobby = useLobby(opened);
  const origins = inviteOrigins(lobby.data?.addresses ?? [], window.location);
  const [picked, setPicked] = useState<string | null>(null);
  const origin = picked && origins.includes(picked) ? picked : origins[0];
  const update = (data: SeatsResponse) => {
    queryClient.setQueryData(SEATS_KEY, data);
    void queryClient.invalidateQueries({ queryKey: NETWORK_ME_KEY });
    void queryClient.invalidateQueries({ refetchType: "active" });
  };
  const rotate = useMutation({
    mutationFn: (playerId: string) =>
      call<SeatsResponse>(`/network/seats/${encodeURIComponent(playerId)}/rotate`, { method: "POST" }),
    onSuccess: update,
  });
  const hostSeat = useMutation({
    mutationFn: (playerId: string | null) =>
      call<SeatsResponse>("/network/host-seat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ player_id: playerId }),
      }),
    onSuccess: update,
  });

  const copy = async (seat: SeatInvite) => {
    try {
      await navigator.clipboard.writeText(inviteLink(seat.token, origin));
      setCopied(seat.player_id);
    } catch {
      window.prompt("Copy this invite link:", inviteLink(seat.token, origin));
    }
  };

  const data = seats.data;
  const renewed = data?.seats.filter((seat) => seat.link_renewed).map((seat) => seat.name) ?? [];
  return (
    <Modal opened={opened} onClose={onClose} title="Network game - invites" size="lg">
      <Stack gap="md">
        <Text size="sm">
          Send each player their own link. Whoever opens a link plays that seat, and the server
          shows them only their own cards. Do not share your host link.
        </Text>
        {renewed.length > 0 && (
          <Text size="sm" fw={600}>
            The host changed, so send these players their new link: {renewed.join(", ")}.
          </Text>
        )}
        {origins.length > 1 && (
          <Select
            label="Friends connect through"
            description="Same home network: the 192.168… address. Over the internet: your ZeroTier / VPN address."
            data={origins.map((o) => ({ value: o, label: o.replace(/^https?:\/\//, "") }))}
            value={origin}
            onChange={(v) => v && setPicked(v)}
          />
        )}
        {seats.isLoading && <Text size="sm">Loading seats…</Text>}
        {seats.error && <Text size="sm">Could not reach the server.</Text>}
        {data && data.seats.length === 0 && (
          <Text size="sm">No players yet - create the game first.</Text>
        )}
        {data && data.seats.length > 0 && (
          <>
            <Select
              label="You (the host) play as"
              data={[
                { value: OPERATOR, label: "Nobody - operator, sees everything" },
                ...data.seats.map((s) => ({ value: s.player_id, label: s.name })),
              ]}
              value={data.host_seat ?? OPERATOR}
              onChange={(v) => hostSeat.mutate(v && v !== OPERATOR ? v : null)}
            />
            {data.seats.map((seat) => (
              <Paper key={seat.player_id} p="sm" withBorder>
                <Group justify="space-between" wrap="nowrap">
                  <Stack gap={2}>
                    <Text fw={600}>
                      {seat.name}
                      {seat.is_host_seat ? " (you)" : ""}
                    </Text>
                    <Text size="xs" c="dimmed">
                      {seat.faction ?? "-"} · {seat.color ?? "-"} · {seat.player_id}
                    </Text>
                  </Stack>
                  <Group gap="xs" wrap="nowrap">
                    <Button variant="default" size="compact-sm" onClick={() => void copy(seat)}>
                      {copied === seat.player_id ? "Copied" : "Copy link"}
                    </Button>
                    <Button
                      size="compact-sm"
                      variant="subtle"
                      onClick={() => rotate.mutate(seat.player_id)}
                    >
                      New link
                    </Button>
                  </Group>
                </Group>
              </Paper>
            ))}
          </>
        )}
      </Stack>
    </Modal>
  );
}

/**
 * Przycisk „Invites" hosta gry sieciowej — w NAGŁÓWKU gry (HeaderGameControls), obok
 * Rules/Bug. Dawniej pływał w lewym dolnym rogu planszy, na czacie. Poza grą sieciową
 * i dla nie-hosta nic nie renderuje.
 */
export function InvitesButton({
  className,
  labelClassName,
}: {
  className?: string;
  labelClassName?: string;
}) {
  const { data: me } = useNetworkMe();
  const [open, setOpen] = useState(false);
  if (!me?.network || !me.authenticated || !me.host) return null;
  return (
    <>
      <Button
        variant="default"
        size="xs"
        className={className}
        leftSection={<IconUserPlus size={14} />}
        onClick={() => setOpen(true)}
        title="Seat invite links for the other players"
      >
        <span className={labelClassName}>Invites</span>
      </Button>
      <InvitesModal opened={open} onClose={() => setOpen(false)} />
    </>
  );
}

export function NetworkPanel() {
  const me = useNetworkMe();
  const network = me.data?.network === true;
  // Local play pushes too (the backend resolves local clients to LOCAL); a network game
  // needs an authenticated seat first.
  useBackendPush(me.data !== undefined && (!network || me.data.authenticated === true));
  const queryClient = useQueryClient();
  useEffect(() => {
    const askAgain = () => void queryClient.invalidateQueries({ queryKey: NETWORK_ME_KEY });
    window.addEventListener(UNAUTHORIZED_EVENT, askAgain);
    return () => window.removeEventListener(UNAUTHORIZED_EVENT, askAgain);
  }, [queryClient]);

  if (!network || !me.data) return null;

  if (!me.data.authenticated) {
    return (
      <div
        role="alert"
        style={{
          position: "fixed",
          inset: 0,
          zIndex: 10000,
          display: "grid",
          placeItems: "center",
          background: "rgba(0, 0, 0, 0.82)",
        }}
      >
        <Paper p="xl" maw={440}>
          <Stack gap="sm">
            <Text fw={700} size="lg">
              This is a network game
            </Text>
            <Text size="sm">
              Join from the start page (enter your name in the lobby), or open the personal
              invite link the host sent you.
            </Text>
            {me.data.public && (
              <Text size="sm">
                Playing with an account? Your login may have ended:{" "}
                <a href="/login">sign in again</a> and join the table to get your seat back.
              </Text>
            )}
            <Button component="a" href="/">
              Go to the lobby
            </Button>
          </Stack>
        </Paper>
      </div>
    );
  }

  return (
    <>
      <ForbiddenNotices />
      {/* „Kim gram" (WhoAmIBadge) i zaproszenia hosta (InvitesButton) są w nagłówku. */}
    </>
  );
}
