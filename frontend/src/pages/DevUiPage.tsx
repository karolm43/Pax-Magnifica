/**
 * /dev/ui — Galeria komponentów i okien do inspekcji wizualnej.
 *
 * Otwórz: http://localhost:5173/dev/ui (w trybie dev bez backendu).
 * Cel: wyłapać brzydkie okna, niespójności UI i interakcje komponentów
 * BEZ ręcznego grania w całą partię.
 *
 * Wszystkie propsy z lokalnych makiet — zero importu stanu gry / API.
 */

import { useState } from "react";
import {
  Button,
  ActionIcon,
  Stack,
  Group,
  Text,
  Title,
  Paper,
  Alert,
  Divider,
  Modal,
  Drawer,
  Popover,
  Tooltip,
  Select,
  TextInput,
  NumberInput,
  Switch,
  Tabs,
  Loader,
  PaxIcon,
  type PaxIconVariant,
} from "@/ds";
import { AppModal } from "@/shared/ui/AppModal";
import { PaxBadge } from "@/shared/ui/PaxBadge";
import { PaxDlcTile } from "@/shared/ui/PaxDlcTile";
import { DECISION_WIDTH } from "@/shared/ui/DecisionFrame";
import { LeadershipPrimary } from "@/domains/strategy/cards/Leadership";
import { PromptDock } from "@/domains/strategy/PromptDock";
import { Hint, PromptShell } from "@/domains/strategy/PromptParts";
import { DecisionColumn } from "@/domains/offers/DecisionColumn";
import { DecisionFields } from "@/domains/offers/DecisionFields";
import { HandCard } from "@/domains/game-shell/components/BottomHandDock/HandCard";
import {
  buildActionCardParams,
  type ActionCardInput,
  type FormValue,
} from "@/api/useActionCard";
import { DecisionFrame } from "@/shared/ui/DecisionFrame";
import { Surface } from "@/shared/ui/Surface";
import { StatusInfo } from "@/shared/ui/StatusInfo/StatusInfo";
import { usePageThemeClass } from "@/hooks/usePageThemeClass";
import cx from "clsx";
import {
  IconAlertTriangle,
  IconInfoCircle,
  IconX,
  IconSword,
  IconCards,
  IconBolt,
  IconCrown,
  IconFlask,
  IconTarget,
  IconArrowsExchange,
  IconUserStar,
  IconHourglass,
  IconHourglassHigh,
  IconSettings,
  IconBug,
  IconEye,
  IconChevronsRight,
  IconHandStop,
  IconStar,
  IconCircleCheck,
  IconAlertOctagon,
  IconRefresh,
  IconLayoutSidebarRight,
  IconMessageCircle,
} from "@tabler/icons-react";
import styles from "./DevUiPage.module.css";

// ─── Mock helper badge (ds doesn't export Badge, so a simple span) ─────────
function Chip({
  children,
  color = "default",
}: {
  children: React.ReactNode;
  color?: "default" | "blue" | "green" | "red" | "yellow" | "violet";
}) {
  const colors: Record<string, string> = {
    default: "var(--ds-h22)",
    blue: "rgba(34,139,230,.25)",
    green: "rgba(64,192,87,.25)",
    red: "rgba(250,82,82,.25)",
    yellow: "rgba(252,196,25,.2)",
    violet: "rgba(121,80,242,.25)",
  };
  return (
    <span
      style={{
        display: "inline-flex",
        alignItems: "center",
        gap: 5,
        fontSize: 11 /* font-floor-exempt: dev page, not player UI */,
        fontWeight: 600,
        letterSpacing: "0.06em",
        textTransform: "uppercase",
        color: "var(--ds-ink)",
        background: colors[color],
        border: "1px solid var(--ds-h22)",
        borderRadius: 4,
        padding: "2px 8px",
      }}
    >
      {children}
    </span>
  );
}

// ─── Section wrapper ──────────────────────────────────────────────────────
function Section({
  id,
  title,
  note,
  children,
}: {
  id: string;
  title: string;
  note?: string;
  children: React.ReactNode;
}) {
  return (
    <section id={id} className={styles.section}>
      <div className={styles.sectionHead}>
        <h2 className={styles.sectionTitle}>{title}</h2>
        {note && <span className={styles.sectionNote}>{note}</span>}
      </div>
      {children}
    </section>
  );
}

function Tile({
  label,
  children,
}: {
  label: string;
  children: React.ReactNode;
}) {
  return (
    <div className={styles.tile}>
      <div className={styles.tileLabel}>{label}</div>
      {children}
    </div>
  );
}

// ─── PAX DLC demo (T-0081) ────────────────────────────────────────────────
const PAX_TAKES: { variant: PaxIconVariant; label: string }[] = [
  { variant: "open", label: "Open wreath" },
  { variant: "wreath", label: "Full wreath" },
  { variant: "star", label: "Wreath + star (ships)" },
];
const PAX_SIZES = [12, 14, 16, 24, 48, 96];

function PaxDlcDemo() {
  const [on, setOn] = useState(false);
  const [guestOn, setGuestOn] = useState(false);
  return (
    <div className={styles.grid}>
      {PAX_TAKES.map((take) => (
        <Tile key={take.variant} label={take.label}>
          <Group gap="md" align="center" style={{ color: "rgb(var(--ds-sig-relic))" }}>
            {PAX_SIZES.map((size) => (
              <PaxIcon key={size} variant={take.variant} size={size} title={`${take.label} ${size}px`} />
            ))}
          </Group>
          <Group gap="md" align="center" style={{ color: "var(--ds-ink-hi)", marginTop: 8 }}>
            {PAX_SIZES.slice(0, 4).map((size) => (
              <PaxIcon key={size} variant={take.variant} size={size} />
            ))}
          </Group>
        </Tile>
      ))}
      <Tile label="DLC tile (host) — switch it on to see the activation">
        <PaxDlcTile enabled={on} onChange={setOn} />
      </Tile>
      <Tile label="DLC tile (guest, read-only) — the host's choice arrives">
        <Stack gap="xs">
          <PaxDlcTile enabled={guestOn} disabled />
          <Button size="xs" variant="default" onClick={() => setGuestOn((v) => !v)}>
            Host toggles PAX
          </Button>
        </Stack>
      </Tile>
      <Tile label="Badge (lobby top bar, game header)">
        <PaxBadge pax />
      </Tile>
    </div>
  );
}

// ─── Modal launcher (opens AppModal on click) ────────────────────────────
function ModalLauncher({
  label,
  icon,
  children,
}: {
  label: string;
  icon?: React.ReactNode;
  children: (opened: boolean, onClose: () => void) => React.ReactNode;
}) {
  const [opened, setOpened] = useState(false);
  return (
    <>
      <Button
        variant="default"
        size="sm"
        leftSection={icon}
        onClick={() => setOpened(true)}
        style={{ minWidth: 160 }}
      >
        {label}
      </Button>
      {children(opened, () => setOpened(false))}
    </>
  );
}

// ─── Inline notice banner (static) ───────────────────────────────────────
function NoticeBanner({
  kind,
  title,
  body,
  onDismiss,
}: {
  kind: "error" | "info";
  title: string;
  body: string;
  onDismiss: () => void;
}) {
  const isError = kind === "error";
  const accent = isError ? "239, 83, 80" : "100, 181, 246";
  return (
    <div
      style={{
        display: "flex",
        alignItems: "center",
        gap: 15,
        padding: "13px 18px 13px 20px",
        border: "1px solid rgba(255,255,255,0.1)",
        borderLeft: `4px solid rgb(${accent} / 0.9)`,
        borderRadius: "var(--ds-radius-overlay, 8px)",
        background: `linear-gradient(180deg, rgb(${accent} / 0.08), transparent 60%), rgb(12 12 14 / 0.94)`,
        backdropFilter: "blur(7px)",
        maxWidth: 580,
      }}
    >
      <span style={{ color: `rgb(${accent} / 0.9)`, display: "flex", flexShrink: 0 }}>
        {isError ? <IconAlertTriangle size={20} /> : <IconInfoCircle size={20} />}
      </span>
      <span style={{ display: "flex", flexDirection: "column", gap: 2, minWidth: 0 }}>
        <b
          style={{
            fontFamily: "var(--ds-font-display)",
            fontSize: "var(--ds-fz-md)",
            fontWeight: 600,
            color: "var(--ds-ink-hi)",
          }}
        >
          {title}
        </b>
        <span style={{ fontSize: "var(--ds-fz-sm)", color: "var(--ds-ink)" }}>{body}</span>
      </span>
      <button
        type="button"
        style={{
          marginLeft: "auto",
          flexShrink: 0,
          display: "flex",
          alignItems: "center",
          justifyContent: "center",
          width: 28,
          height: 28,
          border: "1px solid transparent",
          borderRadius: 6,
          background: "transparent",
          color: "var(--ds-ink-lo)",
          cursor: "pointer",
        }}
        aria-label="Dismiss"
        onClick={onDismiss}
      >
        <IconX size={18} />
      </button>
    </div>
  );
}

// ─── Notices with working dismiss + reset ───────────────────────────────
const NOTICES = [
  {
    id: "error",
    kind: "error",
    title: "Action not allowed",
    body: "You cannot pass before playing your strategy card this action phase.",
  },
  {
    id: "info",
    kind: "info",
    title: "Notice",
    body: "All players must resolve secondary before the active player can proceed.",
  },
] as const;

function NoticeDemo() {
  const [dismissed, setDismissed] = useState<string[]>([]);
  const visible = NOTICES.filter((n) => !dismissed.includes(n.id));
  return (
    <div className={styles.noticePreview}>
      {visible.map((n) => (
        <NoticeBanner
          key={n.id}
          kind={n.kind}
          title={n.title}
          body={n.body}
          onDismiss={() => setDismissed((d) => [...d, n.id])}
        />
      ))}
      {visible.length === 0 && (
        <Text size="sm" c="dimmed">
          All notices dismissed.
        </Text>
      )}
      <Group>
        <Button
          variant="default"
          size="xs"
          leftSection={<IconRefresh size={12} />}
          disabled={dismissed.length === 0}
          onClick={() => setDismissed([])}
        >
          Reset notices
        </Button>
      </Group>
    </div>
  );
}

// ─── Phase stepper with a moving active step ────────────────────────────
const PHASES = ["Strategy", "Action", "Status", "Agenda"] as const;

function PhaseStepperDemo() {
  const [active, setActive] = useState<(typeof PHASES)[number]>("Action");
  return (
    <div className={styles.stepper} role="group" aria-label="Phase">
      {PHASES.map((phase) => (
        <button
          key={phase}
          type="button"
          className={styles.step}
          data-active={phase === active || undefined}
          aria-pressed={phase === active}
          onClick={() => setActive(phase)}
        >
          {phase}
        </button>
      ))}
    </div>
  );
}

// ─── Popover demo (controlled, like every Popover in the app) ───────────
function PopoverDemo() {
  const [opened, setOpened] = useState(false);
  return (
    <Popover opened={opened} onChange={setOpened} position="bottom-start" width={260} withArrow>
      <Popover.Target>
        <Button
          variant="default"
          size="sm"
          leftSection={<IconMessageCircle size={14} />}
          aria-expanded={opened}
          onClick={() => setOpened((o) => !o)}
          style={{ minWidth: 160 }}
        >
          Popover
        </Button>
      </Popover.Target>
      <Popover.Dropdown p="sm">
        <Stack gap="xs">
          <Text size="sm" fw={600} c="bright">
            Popover
          </Text>
          <Text size="sm">
            Anchored panel for small settings. Click outside or press Escape to close.
          </Text>
        </Stack>
      </Popover.Dropdown>
    </Popover>
  );
}

// ─── Swatch for a colour token ──────────────────────────────────────────
function Swatch({ fill, label }: { fill: string; label: string }) {
  return (
    <div className={styles.swatchRow}>
      <span className={styles.swatch} style={{ background: fill }} />
      <Text size="xs" c="dimmed" ff="monospace">
        {label}
      </Text>
    </div>
  );
}

// ─── MAIN PAGE ────────────────────────────────────────────────────────────
// ─── Decision Center & hand demos (static mocks, no game state) ───────────
/** A row source with nothing to show (no invite, no open window) renders nothing. */
function NothingPending() {
  return null;
}

/** "A or B" (``exclusive``) + a dependent field (``when``): the shape engine offers use. */
const BRILLIANCE_INPUTS: ActionCardInput[] = [
  {
    key: "planet",
    kind: "choice",
    label: "Explore a planet",
    hint: "Click a highlighted planet on the map",
    merge: false,
    exclusive: "brilliance",
    options: [
      { id: "jord", value: "jord", label: "Jord", meta: { ref: { kind: "planet", id: "jord" } } },
      { id: "darien", value: "darien", label: "Darien", meta: { ref: { kind: "planet", id: "darien" } } },
    ],
  },
  {
    key: "player",
    kind: "choice",
    label: "Or give it to a player",
    hint: "",
    merge: false,
    exclusive: "brilliance",
    options: [
      { id: "p2", value: "p2", label: "The Emirates of Hacan" },
      { id: "p3", value: "p3", label: "The Barony of Letnev" },
    ],
  },
];

const MECH_INPUTS: ActionCardInput[] = [
  {
    key: "source",
    kind: "choice",
    label: "Place a mech",
    hint: "",
    merge: false,
    options: [
      { id: "none", value: null, label: "Do not place a mech" },
      { id: "reinf", value: "reinforcements", label: "From reinforcements" },
    ],
  },
  {
    key: "planet",
    kind: "choice",
    label: "On which planet",
    hint: "Click a highlighted planet on the map",
    merge: false,
    when: { key: "source", not_in: [null] },
    options: [
      { id: "jord", value: "jord", label: "Jord", meta: { ref: { kind: "planet", id: "jord" } } },
      { id: "darien", value: "darien", label: "Darien", meta: { ref: { kind: "planet", id: "darien" } } },
    ],
  },
];

function FieldsFormDemo({ title, text, inputs }: { title: string; text: string; inputs: ActionCardInput[] }) {
  const [values, setValues] = useState<Record<string, FormValue>>({});
  const { ready } = buildActionCardParams(inputs, values);
  return (
    <DecisionFrame
      ariaLabel={`Decision: ${title}`}
      kind="Faction ability"
      title={title}
      text={text}
      onUse={() => alert(JSON.stringify(values))}
      useLabel="Confirm"
      canUse={ready}
      onSkip={() => setValues({})}
      skipLabel="Reset"
      shortcuts={false}
    >
      <DecisionFields
        inputs={inputs}
        values={values}
        disabled={false}
        onChange={(key, next) => setValues((prev) => ({ ...prev, [key]: next }))}
      />
    </DecisionFrame>
  );
}

const LONG_RULES_TEXT =
  "When you gain this card, gain 1 victory point. While you have 1 or more victory points from " +
  "this card, other players can steal this card during their tactical actions. If this card is " +
  "stolen, the new owner gains 1 victory point and you lose 1 victory point.";

const SECTIONS = [
  { id: "ds-tokens", label: "Design Tokens" },
  { id: "ds-buttons", label: "Buttons" },
  { id: "ds-forms", label: "Forms" },
  { id: "ds-surfaces", label: "Surfaces" },
  { id: "ds-overlays", label: "Overlays / Modals" },
  { id: "game-decision", label: "Decision Frames" },
  { id: "game-decision-center", label: "Decision Center & Hand" },
  { id: "game-notices", label: "Notices & Alerts" },
  { id: "game-status", label: "Status Chips" },
  { id: "game-modals", label: "Game Modals" },
  { id: "game-tabs", label: "Tabs & Nav" },
  { id: "edge-cases", label: "Edge Cases" },
  { id: "pax-dlc", label: "PAX DLC" },
];

export function DevUiPage() {
  // Same theme as in the game: theme tokens (--surface-*, player accent) must exist here.
  const themeClass = usePageThemeClass();
  return (
    <div className={cx(styles.root, themeClass)}>
      {/* ── Sticky header ── */}
      <header className={styles.header}>
        <span className={styles.logo}>Custodian Engine</span>
        <span className={styles.badge}>DEV / UI</span>
        <nav className={styles.nav} aria-label="Sections">
          {SECTIONS.map((s) => (
            <button
              key={s.id}
              type="button"
              className={styles.navLink}
              onClick={() =>
                document.getElementById(s.id)?.scrollIntoView({ behavior: "smooth" })
              }
            >
              {s.label}
            </button>
          ))}
        </nav>
      </header>

      <main className={styles.content}>
        {/* ══════════════════════════════════════════════════════════════
            1. DESIGN TOKENS
        ══════════════════════════════════════════════════════════════ */}
        <Section
          id="ds-tokens"
          title="Design Tokens"
          note="Palette, ink, surfaces, signals — tokens.css"
        >
          <div className={styles.grid}>
            <Tile label="Ink steps">
              <Group gap="sm">
                {(
                  [
                    ["var(--ds-ink-hi)", "ink-hi (titles)"],
                    ["var(--ds-ink)", "ink (default)"],
                    ["var(--ds-ink-lo)", "ink-lo (labels)"],
                  ] as const
                ).map(([c, l]) => (
                  <div key={l} style={{ display: "flex", alignItems: "center", gap: 8 }}>
                    <span
                      style={{
                        display: "inline-block",
                        width: 16,
                        height: 16,
                        borderRadius: 3,
                        background: c,
                      }}
                    />
                    <Text size="sm" style={{ color: c }}>
                      {l}
                    </Text>
                  </div>
                ))}
              </Group>
            </Tile>

            <Tile label="Surfaces">
              <div className={styles.swatchPanel}>
                {(
                  [
                    ["var(--ds-page)", "--ds-page"],
                    ["var(--ds-deck)", "--ds-deck"],
                    ["var(--ds-ground)", "--ds-ground"],
                    ["var(--ds-field)", "--ds-field"],
                    ["var(--ds-socket)", "--ds-socket"],
                  ] as const
                ).map(([c, l]) => (
                  <Swatch key={l} fill={c} label={l} />
                ))}
              </div>
            </Tile>

            <Tile label="Signal colours">
              <div className={styles.swatchPanel}>
                {(
                  [
                    ["rgb(var(--ds-sig-danger))", "danger"],
                    ["rgb(var(--ds-sig-warn))", "warn"],
                    ["rgb(var(--ds-sig-ok))", "ok"],
                    ["rgb(var(--ds-sig-prop))", "prop"],
                    ["rgb(var(--ds-sig-tech))", "tech"],
                  ] as const
                ).map(([c, l]) => (
                  <Swatch key={l} fill={c} label={l} />
                ))}
              </div>
            </Tile>

            <Tile label="Radius ladder">
              <div className={cx(styles.swatchPanel, styles.swatchPanelRow)}>
                {(["xs", "sm", "md", "lg", "xl"] as const).map((r) => (
                  <div key={r} className={styles.ladderItem}>
                    <div
                      className={styles.radiusBox}
                      style={{ borderRadius: `var(--ds-radius-${r})` }}
                    />
                    <Text size="xs" c="dimmed" ff="monospace">
                      {r}
                    </Text>
                  </div>
                ))}
              </div>
            </Tile>

            <Tile label="Hairline alpha ladder">
              <div className={cx(styles.swatchPanel, styles.swatchPanelRow)}>
                {(["h10", "h14", "h22", "h28", "h35"] as const).map((h) => (
                  <div key={h} className={styles.ladderItem}>
                    <span
                      className={styles.hairlineFill}
                      style={{ backgroundImage: `linear-gradient(var(--ds-${h}), var(--ds-${h}))` }}
                    />
                    <span className={styles.hairlineRule} style={{ background: `var(--ds-${h})` }} />
                    <Text size="xs" c="dimmed" ff="monospace">
                      {h}
                    </Text>
                  </div>
                ))}
              </div>
            </Tile>
          </div>
        </Section>

        {/* ══════════════════════════════════════════════════════════════
            2. BUTTONS
        ══════════════════════════════════════════════════════════════ */}
        <Section id="ds-buttons" title="Buttons" note="All variants, sizes, states">
          <div className={styles.grid}>
            <Tile label="Variants">
              <Group gap="sm" wrap="wrap">
                <Button variant="filled">Filled</Button>
                <Button variant="light">Light</Button>
                <Button variant="default">Default</Button>
                <Button variant="subtle">Subtle</Button>
              </Group>
            </Tile>

            <Tile label="Sizes">
              <Group gap="sm" align="center" wrap="wrap">
                <Button size="xs">xs</Button>
                <Button size="sm">sm</Button>
                <Button size="md">md</Button>
                <Button size="lg">lg</Button>
                <Button size="compact-xs">compact-xs</Button>
                <Button size="compact-sm">compact-sm</Button>
              </Group>
            </Tile>

            <Tile label="States">
              <Group gap="sm" wrap="wrap">
                <Button disabled>Disabled</Button>
                <Button loading>Loading</Button>
                <Button variant="filled" color="red">
                  Danger
                </Button>
                <Button variant="filled" color="green">
                  Success
                </Button>
                <Button variant="filled" color="yellow">
                  Warning
                </Button>
              </Group>
            </Tile>

            <Tile label="With icons">
              <Group gap="sm" wrap="wrap">
                <Button leftSection={<IconSword size={14} />}>Attack</Button>
                <Button leftSection={<IconFlask size={14} />} variant="light">
                  Research
                </Button>
                <Button
                  leftSection={<IconHandStop size={14} />}
                  rightSection={<IconChevronsRight size={14} />}
                  variant="default"
                >
                  Pass
                </Button>
              </Group>
            </Tile>

            <Tile label="Action icons">
              <Group gap="sm">
                <Tooltip label="Settings">
                  <ActionIcon variant="default" aria-label="Settings">
                    <IconSettings size={16} />
                  </ActionIcon>
                </Tooltip>
                <Tooltip label="Info">
                  <ActionIcon variant="light" aria-label="Info">
                    <IconInfoCircle size={16} />
                  </ActionIcon>
                </Tooltip>
                <Tooltip label="Delete">
                  <ActionIcon variant="light" color="red" aria-label="Delete">
                    <IconX size={16} />
                  </ActionIcon>
                </Tooltip>
              </Group>
            </Tile>

            <Tile label="Action icons — one filled primary">
              <Group gap="sm">
                <Tooltip label="Close">
                  <ActionIcon variant="default" aria-label="Close">
                    <IconX size={16} />
                  </ActionIcon>
                </Tooltip>
                <Tooltip label="Delete permanently">
                  <ActionIcon variant="filled" color="red" aria-label="Delete permanently">
                    <IconX size={16} />
                  </ActionIcon>
                </Tooltip>
              </Group>
            </Tile>
          </div>
        </Section>

        {/* ══════════════════════════════════════════════════════════════
            3. FORMS
        ══════════════════════════════════════════════════════════════ */}
        <Section id="ds-forms" title="Forms" note="Inputs, selects, switches">
          <div className={styles.grid}>
            <Tile label="TextInput">
              <Stack gap="xs" style={{ width: 240 }}>
                <TextInput label="Player name" placeholder="e.g. Sarween Tools" />
                <TextInput label="With error" error="This field is required" placeholder="Enter value" />
                <TextInput label="Disabled" disabled defaultValue="Locked value" />
              </Stack>
            </Tile>

            <Tile label="NumberInput">
              <Stack gap="xs" style={{ width: 160 }}>
                <NumberInput label="Trade goods" defaultValue={3} min={0} max={10} />
                <NumberInput label="Command tokens" defaultValue={0} min={0} max={16} />
              </Stack>
            </Tile>

            <Tile label="Select">
              <Stack gap="xs" style={{ width: 220 }}>
                <Select
                  label="Faction"
                  placeholder="Pick one"
                  data={[
                    "Arborec",
                    "Barony of Letnev",
                    "Clan of Saar",
                    "Embers of Muaat",
                    "Emirates of Hacan",
                    "Federation of Sol",
                    "Ghosts of Creuss",
                    "L1Z1X Mindnet",
                    "Mentak Coalition",
                    "Naalu Collective",
                  ]}
                />
                <Select
                  label="Phase"
                  defaultValue="action"
                  data={[
                    { value: "strategy", label: "Strategy Phase" },
                    { value: "action", label: "Action Phase" },
                    { value: "status", label: "Status Phase" },
                    { value: "agenda", label: "Agenda Phase" },
                  ]}
                />
              </Stack>
            </Tile>

            <Tile label="Switches">
              <Stack gap="sm">
                <Switch label="God Mode" defaultChecked />
                <Switch label="Reaction notifications" />
                <Switch label="Disabled option" disabled />
              </Stack>
            </Tile>
          </div>
        </Section>

        {/* ══════════════════════════════════════════════════════════════
            4. SURFACES
        ══════════════════════════════════════════════════════════════ */}
        <Section
          id="ds-surfaces"
          title="Surfaces"
          note="Paper, Surface (grid/circle patterns, corner accents)"
        >
          <div className={styles.grid}>
            <Tile label="Paper">
              <Paper p="md" withBorder style={{ width: 200 }}>
                <Text size="sm">Standard paper with border</Text>
              </Paper>
            </Tile>

            <Tile label="Paper — shadow">
              <Paper p="md" shadow="lg" style={{ width: 200 }}>
                <Text size="sm">Paper with lg shadow</Text>
              </Paper>
            </Tile>

            <Tile label="Surface — no pattern">
              <Surface p="md" style={{ width: 200 }}>
                <Text size="sm">Plain surface</Text>
              </Surface>
            </Tile>

            <Tile label="Surface — grid pattern">
              <Surface pattern="grid" p="md" style={{ width: 200, minHeight: 80 }}>
                <Text size="sm">Grid background</Text>
              </Surface>
            </Tile>

            <Tile label="Surface — circle pattern">
              <Surface pattern="circle" p="md" style={{ width: 200, minHeight: 80 }}>
                <Text size="sm">Circle background</Text>
              </Surface>
            </Tile>

            <Tile label="Surface — corner accents">
              <Surface
                cornerAccents
                p="md"
                style={{ width: 200, minHeight: 100, position: "relative" }}
              >
                <Text size="sm">Corner accents</Text>
              </Surface>
            </Tile>
          </div>
        </Section>

        {/* ══════════════════════════════════════════════════════════════
            5. OVERLAYS / MODALS (DS layer)
        ══════════════════════════════════════════════════════════════ */}
        <Section
          id="ds-overlays"
          title="Overlays & Modals (DS)"
          note="Modal, Drawer, Tooltip, Popover — base primitives"
        >
          <div className={styles.launchGrid}>
            <ModalLauncher label="Modal — small" icon={<IconEye size={14} />}>
              {(opened, onClose) => (
                <Modal opened={opened} onClose={onClose} title="Small modal" size="sm">
                  <Stack gap="sm">
                    <Text size="sm">Basic ds Modal at size="sm".</Text>
                    <Text size="sm" c="dimmed">
                      Body text with a secondary line.
                    </Text>
                    <Group justify="flex-end">
                      <Button variant="default" onClick={onClose}>
                        Close
                      </Button>
                      <Button>Confirm</Button>
                    </Group>
                  </Stack>
                </Modal>
              )}
            </ModalLauncher>

            <ModalLauncher label="Modal — large" icon={<IconEye size={14} />}>
              {(opened, onClose) => (
                <Modal opened={opened} onClose={onClose} title="Large modal (800 px)" size={800}>
                  <Stack gap="sm">
                    <Text size="sm">
                      This tests layout at wider widths, e.g. the transaction or battle overlay.
                    </Text>
                    <Divider />
                    <Text size="sm" c="dimmed">
                      Left column content / right column content can be placed side-by-side.
                    </Text>
                    <Group justify="flex-end">
                      <Button variant="default" onClick={onClose}>
                        Close
                      </Button>
                    </Group>
                  </Stack>
                </Modal>
              )}
            </ModalLauncher>

            <ModalLauncher label="AppModal — minimizable" icon={<IconStar size={14} />}>
              {(opened, onClose) => (
                <AppModal
                  opened={opened}
                  onClose={onClose}
                  title="Minimizable window"
                  minimizable
                  floating
                  size={480}
                >
                  <Stack gap="sm">
                    <Text size="sm">
                      Click the minus icon (top-right, next to ×) to minimise. A pill appears
                      at the bottom; click to restore.
                    </Text>
                    <Group justify="flex-end">
                      <Button variant="default" onClick={onClose}>
                        Close
                      </Button>
                    </Group>
                  </Stack>
                </AppModal>
              )}
            </ModalLauncher>

            {/* Untitled + minimizable: the card view's own header (PromptShell) hosts "−". */}
            <ModalLauncher label="Strategy primary — Leadership" icon={<IconCrown size={14} />}>
              {(opened, onClose) => (
                <AppModal
                  floating
                  opened={opened}
                  minimizable="Leadership - primary"
                  onClose={onClose}
                  withCloseButton={false}
                  closeOnClickOutside={false}
                  size={DECISION_WIDTH.wide}
                >
                  <LeadershipPrimary
                    prompt={{
                      kind: "primary",
                      initiative: 1,
                      step: "spend",
                      draft: {},
                      options: {
                        base_gain: 3,
                        per_token: 3,
                        reinforcements: 12,
                        trade_goods: 2,
                        planets: { jord: 4, moll: 2, hopesend: 0 },
                      },
                    }}
                    shell={{ hue: "#e03131", initiative: 1, title: "Leadership" }}
                    owner={undefined}
                    players={[]}
                    table={{ seating: [], speaker: null }}
                    busy={false}
                    submit={() => onClose()}
                  />
                </AppModal>
              )}
            </ModalLauncher>

            <ModalLauncher label="Strategy dock — PromptDock" icon={<IconTarget size={14} />}>
              {(opened, onClose) =>
                opened ? (
                  <PromptDock label="Diplomacy - primary">
                    <PromptShell
                      hue="#f59f00"
                      initiative={2}
                      title="Diplomacy"
                      badge="Primary"
                      subtitle="Choose a system"
                      footer={<Button onClick={onClose}>Close demo</Button>}
                    >
                      <Hint>
                        Click a <b>system</b> on the map that contains a planet you control.
                      </Hint>
                    </PromptShell>
                  </PromptDock>
                ) : null
              }
            </ModalLauncher>

            <ModalLauncher label="AppModal — long content" icon={<IconEye size={14} />}>
              {(opened, onClose) => (
                <AppModal
                  opened={opened}
                  onClose={onClose}
                  title="Scrollable body"
                  floating
                  size={440}
                  footer={
                    <Button variant="default" onClick={onClose}>
                      Close
                    </Button>
                  }
                >
                  <Stack gap="xs">
                    {Array.from({ length: 30 }, (_, i) => (
                      <Text key={i} size="sm">
                        Line {i + 1}: Lorem ipsum dolor sit amet, consectetur adipiscing elit.
                      </Text>
                    ))}
                  </Stack>
                </AppModal>
              )}
            </ModalLauncher>

            <ModalLauncher label="Drawer — right" icon={<IconLayoutSidebarRight size={14} />}>
              {(opened, onClose) => (
                <Drawer opened={opened} onClose={onClose} title="Drawer" size="sm">
                  <Stack gap="sm">
                    <Text size="sm">
                      Slides in from the right edge. Used for side panels and long lists.
                    </Text>
                    <Text size="sm" c="dimmed">
                      Click the backdrop, press Escape or × to close.
                    </Text>
                  </Stack>
                </Drawer>
              )}
            </ModalLauncher>

            <Tooltip label="Tooltip — a short hint on hover or focus" withArrow>
              <Button
                variant="default"
                size="sm"
                leftSection={<IconInfoCircle size={14} />}
                style={{ minWidth: 160 }}
              >
                Tooltip (hover)
              </Button>
            </Tooltip>

            <PopoverDemo />
          </div>
        </Section>

        {/* ══════════════════════════════════════════════════════════════
            6. DECISION FRAMES
        ══════════════════════════════════════════════════════════════ */}
        <Section
          id="game-decision"
          title="Decision Frames"
          note="DecisionFrame — the universal player-decision widget"
        >
          <div className={styles.grid}>
            <Tile label="Standalone — Skip/Use">
              <div className={styles.frame} style={{ width: 380 }}>
                <DecisionFrame
                  ariaLabel="Action card: Tactical Bombardment"
                  kind="Action card"
                  title="Tactical Bombardment"
                  text="After another player's ground forces are destroyed during an invasion combat on a planet that contains a space dock, you may destroy that space dock."
                  onUse={() => alert("Used!")}
                  useLabel="Play card"
                  onSkip={() => alert("Skipped!")}
                />
              </div>
            </Tile>

            <Tile label="Required — no skip">
              <div className={styles.frame} style={{ width: 340 }}>
                <DecisionFrame
                  ariaLabel="Choose target"
                  kind="Tactical"
                  title="Choose system to activate"
                  required
                  text="You must choose a system to activate. Click a highlighted system on the map."
                  onUse={() => alert("Confirmed!")}
                  useLabel="Confirm"
                  canUse={false}
                />
              </div>
            </Tile>

            <Tile label="With warnings & notes">
              <div className={styles.frame} style={{ width: 360 }}>
                <DecisionFrame
                  ariaLabel="Technology research"
                  kind="Technology"
                  title="Neural Motivator"
                  text="At the start of the strategy phase, draw 1 action card."
                  notes={["Costs 1 technology prerequisite (Biotic).", "Auto: skip if already researched."]}
                  warnings={["You are exhausted. This action is not available this round."]}
                  onUse={() => alert("Research!")}
                  useLabel="Research"
                  canUse={false}
                  onSkip={() => alert("Pass!")}
                />
              </div>
            </Tile>

            <Tile label="Queue counter (+3 more)">
              <div className={styles.frame} style={{ width: 340 }}>
                <DecisionFrame
                  ariaLabel="Reaction: Gravity Drive"
                  kind="Faction ability"
                  title="Gravity Drive"
                  queued={3}
                  text="During the movement step of your tactical action, apply +1 to the move value of 1 of your ships."
                  onUse={() => alert("Use!")}
                  onSkip={() => alert("Skip!")}
                />
              </div>
            </Tile>

            <Tile label="Long text (collapsed)">
              <div className={styles.frame} style={{ width: 360 }}>
                <DecisionFrame
                  ariaLabel="Long text test"
                  kind="Relic"
                  title="Shard of the Throne"
                  text={
                    "VICTORY POINT\n\n" +
                    "When you gain this card, gain 1 victory point. While you have 1 or more victory points from this card, " +
                    "other players can steal this card during their tactical actions. If this card is stolen, " +
                    "the new owner gains 1 victory point and you lose 1 victory point. " +
                    "At the end of the game, if you hold this card, gain 1 additional victory point for each " +
                    "time the card has changed hands (maximum of 3). " +
                    "This is a very long card text to test the Show full text toggle. " +
                    "Make sure the collapse works without clipping content and that the button is accessible. " +
                    "The threshold is LONG_TEXT = 160 characters (about 2 lines)."
                  }
                  onUse={() => alert("Claim!")}
                  useLabel="Claim relic"
                  onSkip={() => alert("Skip!")}
                />
              </div>
            </Tile>

            <Tile label="Embedded + minimizable">
              <ModalLauncher label="Open minimizable frame" icon={<IconBolt size={14} />}>
                {(opened, onClose) => (
                  <AppModal
                    opened={opened}
                    onClose={onClose}
                    floating
                    minimizable="Reflections"
                    size={460}
                  >
                    <DecisionFrame
                      embedded
                      ariaLabel="Action card: Reflections"
                      kind="Action card"
                      title="Reflections"
                      text="At the end of the status phase, you may redistribute your command tokens."
                      onUse={onClose}
                      useLabel="Play card"
                      onSkip={onClose}
                      skipLabel="Cancel"
                    />
                  </AppModal>
                )}
              </ModalLauncher>
            </Tile>

            <Tile label="Embedded (inside AppModal)">
              <ModalLauncher label="Open embedded frame" icon={<IconBolt size={14} />}>
                {(opened, onClose) => (
                  <AppModal
                    opened={opened}
                    onClose={onClose}
                    title={undefined}
                    floating
                    withCloseButton={false}
                    size={460}
                  >
                    <DecisionFrame
                      embedded
                      ariaLabel="Action card: Reflections"
                      kind="Action card"
                      title="Reflections"
                      text="At the end of the status phase, you may redistribute your command tokens."
                      onUse={() => { alert("Played!"); onClose(); }}
                      useLabel="Play card"
                      onSkip={onClose}
                      skipLabel="Cancel"
                    />
                  </AppModal>
                )}
              </ModalLauncher>
            </Tile>
          </div>
        </Section>

        {/* ══════════════════════════════════════════════════════════════
            6b. DECISION CENTER & HAND
        ══════════════════════════════════════════════════════════════ */}
        <Section
          id="game-decision-center"
          title="Decision Center & Hand"
          note="Required on top, optional rows collapsed; compact hand chips"
        >
          <div className={styles.grid}>
            <Tile label="Empty Decision Center (renders nothing)">
              <div className={styles.frame} style={{ width: 300, minHeight: 40 }}>
                <DecisionColumn inline required={<NothingPending />} optional={<NothingPending />} />
              </div>
            </Tile>

            <Tile label="Required + optional stack">
              <div style={{ width: 460 }}>
                <DecisionColumn
                  inline
                  onMinimize={() => alert("Minimize")}
                  required={
                    <DecisionFrame
                      ariaLabel="Decision: Assault Cannon"
                      kind="Technology"
                      title="Assault Cannon"
                      required
                      text="At the start of a space combat in a system that contains 3 or more of your non-fighter ships, your opponent must destroy 1 of their non-fighter ships."
                      onUse={() => alert("Confirm")}
                      useLabel="Confirm"
                      shortcuts={false}
                    />
                  }
                  optional={
                    <>
                      <DecisionFrame
                        ariaLabel="Window open now: Sabotage"
                        tone="window"
                        icon={<IconHourglassHigh size={16} aria-hidden="true" />}
                        kind="Window open now · Action card"
                        title="Sabotage"
                        subtitle="When another player plays an action card other than Sabotage"
                        text="Cancel that action card."
                        onSkip={() => {}}
                        skipLabel="Not now"
                        onUse={() => alert("Play")}
                        useLabel="Play Sabotage"
                        shortcuts={false}
                        collapsible
                      />
                      <DecisionFrame
                        ariaLabel="Available now: Sardakk N'orr hero"
                        icon={<IconBolt size={16} aria-hidden="true" />}
                        kind="Available now · Leader"
                        title="Sh'val, Harbinger"
                        text="After you move ships into the active system, you may choose 1 other player; that player rolls 1 die for each of their ships in that system."
                        onSkip={() => {}}
                        skipLabel="Not now"
                        onUse={() => alert("Use")}
                        useLabel="Use Sh'val, Harbinger"
                        shortcuts={false}
                        collapsible
                      />
                    </>
                  }
                />
              </div>
            </Tile>

            <Tile label="Long text (2 lines + Show full text) & compact notes">
              <div className={styles.frame} style={{ width: 380 }}>
                <DecisionFrame
                  ariaLabel="Relic: Shard of the Throne"
                  kind="Relic"
                  title="Shard of the Throne"
                  infoRef={{ kind: "relic", id: "shard" }}
                  text={LONG_RULES_TEXT}
                  notes={[
                    "Effect summary: gain 1 victory point.",
                    "This relic is not automated yet; resolve its effect manually.",
                  ]}
                  warnings={["Another player can steal this card."]}
                  onUse={() => alert("Claim!")}
                  useLabel="Claim relic"
                  onSkip={() => {}}
                  shortcuts={false}
                />
              </div>
            </Tile>

            <Tile label="Hand: playable / locked / reaction / no info">
              <div className={styles.handRow}>
                <HandCard
                  tab="actions"
                  id="sabo1"
                  reaction
                  play={{ playable: true, reason: null }}
                  onDragChange={() => {}}
                  onPlay={() => alert("Play")}
                />
                <HandCard
                  tab="actions"
                  id="ancient_trade_routes"
                  play={{ playable: true, reason: null }}
                  onDragChange={() => {}}
                  onPlay={() => alert("Play")}
                />
                <HandCard
                  tab="actions"
                  id="unexpected_strategy"
                  play={{ playable: false, reason: "It is not your turn" }}
                  onDragChange={() => {}}
                  onPlay={() => {}}
                />
                <HandCard
                  tab="actions"
                  id="insub"
                  play={{ playable: false, reason: "Only at the start of the agenda phase" }}
                  onDragChange={() => {}}
                />
                <HandCard tab="secrets" id="dhw" />
              </div>
            </Tile>

            <Tile label="A or B decision (exclusive)">
              <div className={styles.frame} style={{ width: 460 }}>
                <FieldsFormDemo title="Brilliance" text="Explore a planet you control, or have another player explore it - choose one." inputs={BRILLIANCE_INPUTS} />
              </div>
            </Tile>

            <Tile label="Dependent field (when)">
              <div className={styles.frame} style={{ width: 460 }}>
                <FieldsFormDemo title="Deploy a mech" text="You may place 1 mech; the planet field appears once a source is chosen." inputs={MECH_INPUTS} />
              </div>
            </Tile>
          </div>
        </Section>

        {/* ══════════════════════════════════════════════════════════════
            7. NOTICES & ALERTS
        ══════════════════════════════════════════════════════════════ */}
        <Section
          id="game-notices"
          title="Notices & Alerts"
          note="PhaseNoticePanel styles, ds Alert variants"
        >
          <Stack gap="md">
            <NoticeDemo />

            <Divider />
            <Text size="sm" fw={500} c="dimmed" mt={-6} mb={4}>ds Alert</Text>

            <div className={styles.grid}>
              {(
                [
                  ["info", "Info", <IconInfoCircle key="i" size={18} />, "Neutral notification"],
                  ["warning", "Warning", <IconAlertTriangle key="w" size={18} />, "Important caution"],
                  ["error", "Error", <IconAlertOctagon key="e" size={18} />, "Invalid state or failed action"],
                  ["success", "Success", <IconCircleCheck key="s" size={18} />, "Action resolved correctly"],
                ] as const
              ).map(([color, title, icon, msg]) => (
                <Alert key={color} color={color} title={title} icon={icon} style={{ width: 320 }}>
                  {msg}
                </Alert>
              ))}
            </div>
          </Stack>
        </Section>

        {/* ══════════════════════════════════════════════════════════════
            8. STATUS CHIPS
        ══════════════════════════════════════════════════════════════ */}
        <Section
          id="game-status"
          title="Status Chips"
          note="StatusInfo wrapper — click to open details card"
        >
          <div className={styles.grid}>
            <Tile label="Speaker (clickable)">
              <StatusInfo status="speaker">
                <Chip color="yellow">
                  <IconCrown size={12} />
                  Speaker
                </Chip>
              </StatusInfo>
            </Tile>

            <Tile label="Active (clickable)">
              <StatusInfo status="active">
                <Chip color="green">
                  <IconBolt size={12} />
                  Active
                </Chip>
              </StatusInfo>
            </Tile>

            <Tile label="Passed (clickable)">
              <StatusInfo status="passed">
                <Chip color="default">
                  <IconHandStop size={12} />
                  Passed
                </Chip>
              </StatusInfo>
            </Tile>

            <Tile label="Tyrant (clickable)">
              <StatusInfo status="tyrant">
                <Chip color="red">
                  <IconUserStar size={12} />
                  Tyrant
                </Chip>
              </StatusInfo>
            </Tile>

            <Tile label="Naalu 0-token (clickable)">
              <StatusInfo status="initiativeZero">
                <Chip color="violet">
                  <span className={styles.numeral}>0</span>
                </Chip>
              </StatusInfo>
            </Tile>
          </div>
        </Section>

        {/* ══════════════════════════════════════════════════════════════
            9. GAME MODALS (launcher gallery)
        ══════════════════════════════════════════════════════════════ */}
        <Section
          id="game-modals"
          title="Game Modals"
          note="Real game windows rendered with static mock data"
        >
          <div className={styles.launchGrid}>
            {/* ── ComponentUseModal mock ── */}
            <ModalLauncher label="Action card window" icon={<IconCards size={14} />}>
              {(opened, onClose) => (
                <AppModal
                  opened={opened}
                  onClose={onClose}
                  title={undefined}
                  floating
                  withCloseButton={false}
                  size={480}
                >
                  <DecisionFrame
                    embedded
                    ariaLabel="Action card: Cyber Refit"
                    kind="Action card"
                    title="Cyber Refit"
                    text="Choose 1 of your non-fighter ships. Place 1 mech unit from your reinforcements on a planet you control in that ship's system."
                    notes={["Auto: selects largest capacity ship."]}
                    onUse={() => { alert("Card played!"); onClose(); }}
                    useLabel="Play"
                    onSkip={onClose}
                    skipLabel="Cancel"
                  />
                </AppModal>
              )}
            </ModalLauncher>

            {/* ── Technology window ── */}
            <ModalLauncher label="Technology window" icon={<IconFlask size={14} />}>
              {(opened, onClose) => (
                <AppModal
                  opened={opened}
                  onClose={onClose}
                  title={undefined}
                  floating
                  withCloseButton={false}
                  size={480}
                >
                  <DecisionFrame
                    embedded
                    ariaLabel="Technology: Sling Relay"
                    kind="Technology"
                    title="Sling Relay"
                    text="At the start of your turn, you may produce 1 unit using your space dock in any system."
                    notes={["Passive — no activation required."]}
                    warnings={["Already researched. This technology is inactive."]}
                    canUse={false}
                    onUse={() => { alert("Tech used!"); onClose(); }}
                    useLabel="Activate"
                    onSkip={onClose}
                    skipLabel="Close"
                  />
                </AppModal>
              )}
            </ModalLauncher>

            {/* ── Leader / Agent window ── */}
            <ModalLauncher label="Leader window" icon={<IconUserStar size={14} />}>
              {(opened, onClose) => (
                <AppModal
                  opened={opened}
                  onClose={onClose}
                  title={undefined}
                  floating
                  withCloseButton={false}
                  size={480}
                >
                  <DecisionFrame
                    embedded
                    ariaLabel="Leader: Magmus (Agent)"
                    kind="Leader · Agent"
                    title="Magmus"
                    text="At the start of your turn: You may exhaust this card to allow a friendly space dock to produce units regardless of the fleet pool limit."
                    notes={["AGENT — usable once per round.", "Auto: exhausts immediately."]}
                    onUse={() => { alert("Agent used!"); onClose(); }}
                    useLabel="Use agent"
                    onSkip={onClose}
                    skipLabel="Cancel"
                    secondary={{ label: "Unlock", onClick: () => alert("Unlocked!") }}
                  />
                </AppModal>
              )}
            </ModalLauncher>

            {/* ── Strategic action window ── */}
            <ModalLauncher label="Strategy primary" icon={<IconTarget size={14} />}>
              {(opened, onClose) => (
                <AppModal
                  opened={opened}
                  onClose={onClose}
                  title="Imperial — Primary"
                  floating
                  minimizable="Imperial Primary"
                  size={520}
                >
                  <Stack gap="sm">
                    <Text size="sm">
                      Score 1 public objective if you meet its requirements. Reveal a public
                      objective from the deck and place it face-up in the common play area.
                    </Text>
                    <Divider />
                    <Text size="sm" c="dimmed">
                      If you have Imperial Rider, you gain 1 VP automatically.
                    </Text>
                    <Group justify="flex-end" mt="xs">
                      <Button variant="default" onClick={onClose}>
                        Skip secondary
                      </Button>
                      <Button onClick={() => { alert("Imperial resolved!"); onClose(); }}>
                        Resolve
                      </Button>
                    </Group>
                  </Stack>
                </AppModal>
              )}
            </ModalLauncher>

            {/* ── Transaction window ── */}
            <ModalLauncher label="Transaction window" icon={<IconArrowsExchange size={14} />}>
              {(opened, onClose) => (
                <AppModal
                  opened={opened}
                  onClose={onClose}
                  title="Transaction"
                  floating
                  minimizable
                  size={1080}
                  footer={
                    <Button variant="default" onClick={onClose}>
                      Close
                    </Button>
                  }
                >
                  <Stack gap="md">
                    <Text size="sm" c="dimmed">
                      Sit down at the table with another player. Each of you puts down only your
                      own things — you see theirs once they put them on the table. The deal happens
                      when both of you are Ready.
                    </Text>
                    <div
                      style={{
                        display: "flex",
                        gap: 10,
                        flexWrap: "wrap",
                      }}
                    >
                      {["Sol", "Hacan", "Letnev", "Saar"].map((name) => (
                        <Button key={name} variant="default">
                          {name}
                        </Button>
                      ))}
                    </div>
                    <Paper withBorder p="md">
                      <Text size="sm" c="dimmed">
                        [Trading table will appear here when a partner is selected]
                      </Text>
                    </Paper>
                  </Stack>
                </AppModal>
              )}
            </ModalLauncher>

            {/* ── KeyboardShortcuts ── */}
            <ModalLauncher label="Keyboard shortcuts" icon={<IconSettings size={14} />}>
              {(opened, onClose) => (
                <Modal opened={opened} onClose={onClose} title="Keyboard shortcuts" size={560}>
                  <Stack gap="xs">
                    {[
                      ["M", "Toggle map fullscreen"],
                      ["T", "Open Technology overlay"],
                      ["Escape", "Close current overlay / deselect"],
                      ["Enter", "Confirm decision"],
                      ["Space", "Pass turn (action phase)"],
                      ["/", "Open search"],
                      ["G", "Toggle God Mode panel"],
                    ].map(([key, desc]) => (
                      <Group key={key} justify="space-between">
                        <Text size="sm">{desc}</Text>
                        <kbd
                          style={{
                            fontFamily: "var(--ds-font-data)",
                            fontSize: 12,
                            background: "var(--ds-field)",
                            border: "1px solid var(--ds-h22)",
                            borderRadius: 4,
                            padding: "2px 7px",
                            color: "var(--ds-ink-hi)",
                          }}
                        >
                          {key}
                        </kbd>
                      </Group>
                    ))}
                    <Group justify="flex-end" mt="sm">
                      <Button variant="default" onClick={onClose}>
                        Close
                      </Button>
                    </Group>
                  </Stack>
                </Modal>
              )}
            </ModalLauncher>

            {/* ── Bug report ── */}
            <ModalLauncher label="Bug report modal" icon={<IconBug size={14} />}>
              {(opened, onClose) => (
                <Modal opened={opened} onClose={onClose} title="Report a bug" size={520}>
                  <Stack gap="sm">
                    <TextInput label="Short description" placeholder="What went wrong?" />
                    <Select
                      label="Category"
                      defaultValue="ui"
                      data={[
                        { value: "ui", label: "UI / visual" },
                        { value: "rules", label: "Rules engine" },
                        { value: "network", label: "Network / sync" },
                        { value: "other", label: "Other" },
                      ]}
                    />
                    <Alert color="info" title="Console log">
                      Last 10 console entries will be attached automatically.
                    </Alert>
                    <Group justify="flex-end">
                      <Button variant="default" onClick={onClose}>
                        Cancel
                      </Button>
                      <Button
                        leftSection={<IconBug size={14} />}
                        onClick={() => { alert("Report sent!"); onClose(); }}
                      >
                        Send report
                      </Button>
                    </Group>
                  </Stack>
                </Modal>
              )}
            </ModalLauncher>

            {/* ── Victory screen preview ── */}
            <ModalLauncher label="Victory screen" icon={<IconCrown size={14} />}>
              {(opened, onClose) => (
                <Modal
                  opened={opened}
                  onClose={onClose}
                  title="Game over"
                  size={700}
                  withCloseButton
                >
                  <Stack gap="md" align="center" py="xl">
                    <IconCrown size={64} color="var(--ds-yellow-5)" />
                    <Title order={2} style={{ color: "var(--ds-ink-hi)" }}>
                      Federation of Sol wins!
                    </Title>
                    <Text c="dimmed">10 Victory Points — Round 6</Text>
                    <Divider style={{ width: "100%" }} />
                    <Text size="sm" c="dimmed">
                      Final scoreboard and epilogue chronicle appear here.
                    </Text>
                    <Group>
                      <Button variant="default" onClick={onClose}>
                        Back to menu
                      </Button>
                      <Button leftSection={<IconStar size={14} />}>View Chronicle</Button>
                    </Group>
                  </Stack>
                </Modal>
              )}
            </ModalLauncher>
          </div>
        </Section>

        {/* ══════════════════════════════════════════════════════════════
            10. TABS & NAV
        ══════════════════════════════════════════════════════════════ */}
        <Section id="game-tabs" title="Tabs & Navigation" note="ds Tabs component, various configs">
          <div className={styles.grid}>
            <Tile label="Default tabs">
              <Tabs defaultValue="players" style={{ width: 500 }}>
                <Tabs.List>
                  <Tabs.Tab value="players">Players</Tabs.Tab>
                  <Tabs.Tab value="objectives">Objectives</Tabs.Tab>
                  <Tabs.Tab value="laws">Laws</Tabs.Tab>
                  <Tabs.Tab value="rules">Rules</Tabs.Tab>
                </Tabs.List>
                <Tabs.Panel value="players" pt="md">
                  <Text size="sm" c="dimmed">
                    Player list / initiative order goes here.
                  </Text>
                </Tabs.Panel>
                <Tabs.Panel value="objectives" pt="md">
                  <Text size="sm" c="dimmed">
                    Public objectives panel.
                  </Text>
                </Tabs.Panel>
                <Tabs.Panel value="laws" pt="md">
                  <Text size="sm" c="dimmed">
                    Active laws from agenda phase.
                  </Text>
                </Tabs.Panel>
                <Tabs.Panel value="rules" pt="md">
                  <Text size="sm" c="dimmed">
                    Rules browser embed.
                  </Text>
                </Tabs.Panel>
              </Tabs>
            </Tile>

            <Tile label="Phase stepper (click a phase)">
              <PhaseStepperDemo />
            </Tile>
          </div>
        </Section>

        {/* ══════════════════════════════════════════════════════════════
            11. EDGE CASES
        ══════════════════════════════════════════════════════════════ */}
        <Section
          id="edge-cases"
          title="Edge Cases"
          note="Long strings, 0 values, overflow, empty states"
        >
          <div className={styles.grid}>
            <Tile label="Very long faction name">
              <Paper p="sm" withBorder style={{ width: 220 }}>
                <Text size="sm" style={{ wordBreak: "break-word" }}>
                  Xxcha Kingdom of the Galactic Sovereignty Conclave of Eternal Council
                </Text>
              </Paper>
            </Tile>

            <Tile label="Zero-value resources">
              <Paper p="sm" withBorder>
                <Stack gap="xs">
                  {[
                    ["Trade Goods", 0],
                    ["Commodities", 0],
                    ["Command Tokens", 0],
                    ["Victory Points", 0],
                  ].map(([label, val]) => (
                    <Group key={String(label)} justify="space-between" style={{ width: 200 }}>
                      <Text size="sm" c="dimmed">
                        {label}
                      </Text>
                      <Text
                        size="sm"
                        style={{
                          color: val === 0 ? "var(--ds-ink-lo)" : "var(--ds-ink-hi)",
                          fontFamily: "var(--ds-font-data)",
                        }}
                      >
                        {val}
                      </Text>
                    </Group>
                  ))}
                </Stack>
              </Paper>
            </Tile>

            <Tile label="Max resources">
              <Paper p="sm" withBorder>
                <Stack gap="xs">
                  {[
                    ["Trade Goods", 10],
                    ["Commodities", 4],
                    ["Command Tokens", 16],
                    ["Victory Points", 14],
                  ].map(([label, val]) => (
                    <Group key={String(label)} justify="space-between" style={{ width: 200 }}>
                      <Text size="sm" c="dimmed">
                        {label}
                      </Text>
                      <Text
                        size="sm"
                        style={{
                          color: "var(--ds-ink-hi)",
                          fontFamily: "var(--ds-font-data)",
                        }}
                      >
                        {val}
                      </Text>
                    </Group>
                  ))}
                </Stack>
              </Paper>
            </Tile>

            <Tile label="Empty state">
              <Paper
                p="md"
                withBorder
                style={{
                  width: 280,
                  minHeight: 100,
                  display: "flex",
                  alignItems: "center",
                  justifyContent: "center",
                }}
              >
                <Stack align="center" gap="xs">
                  <IconHourglass size={28} color="var(--ds-ink-lo)" />
                  <Text size="sm" c="dimmed">
                    No items yet
                  </Text>
                </Stack>
              </Paper>
            </Tile>

            <Tile label="Loader states">
              <Group gap="lg" align="center">
                <Stack align="center" gap="xs">
                  <Loader size="xs" />
                  <Text size="xs" c="dimmed">xs</Text>
                </Stack>
                <Stack align="center" gap="xs">
                  <Loader size="sm" />
                  <Text size="xs" c="dimmed">sm</Text>
                </Stack>
                <Stack align="center" gap="xs">
                  <Loader size="md" />
                  <Text size="xs" c="dimmed">md</Text>
                </Stack>
                <Stack align="center" gap="xs">
                  <Loader size="lg" />
                  <Text size="xs" c="dimmed">lg</Text>
                </Stack>
              </Group>
            </Tile>

            <Tile label="Button overflow (narrow container)">
              <div style={{ width: 140, overflow: "hidden", border: "1px dashed var(--ds-h22)", padding: 8, borderRadius: 6 }}>
                <Button fullWidth>Very long button label text</Button>
              </div>
            </Tile>

            <Tile label="Modal with no title">
              <ModalLauncher label="No-title modal">
                {(opened, onClose) => (
                  <AppModal
                    opened={opened}
                    onClose={onClose}
                    title={undefined}
                    floating
                    withCloseButton
                    size={360}
                  >
                    <Stack gap="sm">
                      <Alert color="warning" title="No title bar">
                        This modal has no title — only a close button.
                      </Alert>
                      <Group justify="flex-end">
                        <Button variant="default" onClick={onClose}>OK</Button>
                      </Group>
                    </Stack>
                  </AppModal>
                )}
              </ModalLauncher>
            </Tile>
          </div>
        </Section>

        {/* ══════════════════════════════════════════════════════════════
            PAX DLC (T-0081): three takes of the PAX mark for the user's pick,
            the DLC tile with its activation, and the badge.
        ══════════════════════════════════════════════════════════════ */}
        <Section
          id="pax-dlc"
          title="PAX DLC"
          note="PaxIcon takes (star ships), PaxDlcTile, PaxBadge — T-0081"
        >
          <PaxDlcDemo />
        </Section>
      </main>
    </div>
  );
}
