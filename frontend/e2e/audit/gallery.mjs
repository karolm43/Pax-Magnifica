#!/usr/bin/env node
/*
 * T-0256 — the gallery over the decision-window sweep.
 *
 * Reads every sidecar `fuzz_reports/windows/shots/<content>/<save>__<width>.json` written by
 * `e2e/audit/windows.audit.ts` and writes `fuzz_reports/windows/shots/index.html`: one row per
 * decision-window key, each saved game with both screen sizes side by side, the failed checks in
 * red above the pictures, plus what the sweep never reached (`catalogue.json`).
 *
 * Pure Node, no dependencies: `node e2e/audit/gallery.mjs` (run by `npm run e2e:windows`).
 *
 * T-0523: `--dir <dir>` (repo-relative or absolute) points the gallery at another shots
 * directory. The shell audit's flat sidecars (`fuzz_reports/shell/shots/<screen>__<width>.json`,
 * carrying a `screen` field instead of `key`/`file`) get their own rendering, written as
 * `index.html` inside that directory: `node e2e/audit/gallery.mjs --dir fuzz_reports/shell/shots`.
 */
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const HERE = path.dirname(fileURLToPath(import.meta.url));
const REPO = path.resolve(HERE, "../..", "..");
const dirFlag = process.argv.indexOf("--dir");
const dirArg = dirFlag >= 0 ? process.argv[dirFlag + 1] : undefined;
const SHOTS = dirArg
  ? path.isAbsolute(dirArg)
    ? dirArg
    : path.join(REPO, dirArg)
  : path.join(REPO, "fuzz_reports", "windows", "shots");

const esc = (value) =>
  String(value ?? "").replace(/[&<>"']/g, (ch) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[ch]);

/** The sidecar stores a repo-relative path; the gallery lives in `shots/`, so link relatively. */
const rel = (png) => String(png ?? "").replace(/^.*\/shots\//, "");

function readJson(file) {
  try {
    return JSON.parse(fs.readFileSync(file, "utf8").replace(/^\uFEFF/, ""));
  } catch {
    return null;
  }
}

/** Every sidecar under shots/<content>/, grouped by content + key. */
function collect() {
  const groups = new Map();
  if (!fs.existsSync(SHOTS)) return groups;
  for (const content of fs.readdirSync(SHOTS, { withFileTypes: true })) {
    if (!content.isDirectory()) continue;
    const dir = path.join(SHOTS, content.name);
    for (const entry of fs.readdirSync(dir)) {
      if (!entry.endsWith(".json")) continue;
      const sidecar = readJson(path.join(dir, entry));
      if (sidecar === null || typeof sidecar.key !== "string") continue;
      const id = `${sidecar.content}/${sidecar.key}`;
      let group = groups.get(id);
      if (group === undefined) {
        group = { content: sidecar.content, key: sidecar.key, saves: new Map() };
        groups.set(id, group);
      }
      let save = group.saves.get(sidecar.file);
      if (save === undefined) {
        save = {
          file: sidecar.file,
          gameContent: sidecar.game_content,
          seat: sidecar.seat,
          seats: sidecar.seats ?? [],
          scenario: sidecar.scenario,
          phase: sidecar.phase,
          round: sidecar.round,
          loadError: sidecar.load_error,
          sizes: [],
          consoleErrors: new Set(),
          failedRequests: new Map(),
        };
        group.saves.set(sidecar.file, save);
      }
      save.sizes.push(sidecar);
      for (const error of sidecar.console_errors ?? []) save.consoleErrors.add(error);
      for (const request of sidecar.failed_requests ?? []) {
        save.failedRequests.set(`${request.status} ${request.url}`, request);
      }
    }
  }
  for (const group of groups.values()) {
    for (const save of group.saves.values()) {
      save.sizes.sort((a, b) => b.width - a.width);
      save.failed = save.sizes.flatMap((size) =>
        (size.checks ?? []).filter((check) => !check.ok).map((check) => `${size.width}px · ${check.name}: ${check.detail}`),
      );
    }
  }
  return groups;
}

/** T-0523: the shell audit's flat sidecars in `SHOTS` itself, grouped by screen. */
function collectShell() {
  const byScreen = new Map();
  if (!fs.existsSync(SHOTS)) return byScreen;
  for (const entry of fs.readdirSync(SHOTS)) {
    if (!entry.endsWith(".json")) continue;
    const sidecar = readJson(path.join(SHOTS, entry));
    if (sidecar === null || typeof sidecar.screen !== "string") continue;
    let group = byScreen.get(sidecar.screen);
    if (group === undefined) {
      group = { screen: sidecar.screen, label: sidecar.label ?? sidecar.screen, sizes: [] };
      byScreen.set(sidecar.screen, group);
    }
    group.sizes.push(sidecar);
  }
  for (const group of byScreen.values()) {
    group.sizes.sort((a, b) => b.width - a.width);
    group.failed = group.sizes.flatMap((size) => [
      ...(size.harness_error ? [`${size.width}px · harness: ${size.harness_error}`] : []),
      ...(size.checks ?? [])
        .filter((check) => !check.ok)
        .map((check) => `${size.width}px · ${check.name}: ${check.detail}`),
      ...(size.console_errors ?? [])
        .filter((error) => !String(error).startsWith("console: Failed to load resource"))
        .map((error) => `${size.width}px · console: ${error}`),
      ...(size.failed_requests ?? []).map((request) => `${size.width}px · request ${request.status}: ${request.url}`),
    ]);
  }
  return byScreen;
}

const groups = collect();
const shellGroups = collectShell();
const catalogue = readJson(path.join(SHOTS, "catalogue.json")) ?? {};

const rows = [...groups.values()].sort(
  (a, b) => a.content.localeCompare(b.content) || a.key.localeCompare(b.key),
);

const failedSaves = rows.flatMap((group) => [...group.saves.values()]).filter((save) => save.failed.length > 0 || save.loadError);
const failedCount = failedSaves.length;
const totalSaves = rows.flatMap((group) => [...group.saves.values()]).length;
const okKeys = rows.filter((group) => [...group.saves.values()].every((save) => !save.loadError && save.failed.length === 0)).length;

function saveBlock(group, save) {
  const meta = [
    save.gameContent,
    save.seat ? `seat ${save.seat}${save.seats.length > 1 ? ` of ${save.seats.join("/")}` : ""}` : null,
    save.phase ? `${save.phase}` : null,
    save.round !== null && save.round !== undefined ? `round ${save.round}` : null,
    save.scenario ? `scenario ${save.scenario}` : null,
  ]
    .filter(Boolean)
    .join(" · ");

  const problems = [];
  if (save.loadError) problems.push(`<li class="red">could not load: ${esc(save.loadError)}</li>`);
  for (const failure of save.failed) problems.push(`<li class="red">${esc(failure)}</li>`);
  for (const error of save.consoleErrors) {
    // The browser's generic "Failed to load resource" line names no URL; the request list below does.
    if (error.startsWith("console: Failed to load resource")) continue;
    problems.push(`<li class="red">console: ${esc(error)}</li>`);
  }
  for (const request of save.failedRequests.values()) {
    problems.push(`<li class="red">request ${request.status}: ${esc(request.url)}</li>`);
  }

  const pictures = save.sizes
    .map(
      (size) => `
      <figure>
        <a href="${esc(rel(size.png))}"><img loading="lazy" src="${esc(rel(size.png))}" alt="${esc(group.key)} at ${size.width}x${size.height}"></a>
        <figcaption>
          ${size.width}×${size.height}${size.windows.length === 0 ? " · <b>no window</b>" : ""}
          ${size.expected_seen === false ? " · <b>expected surface missing</b>" : ""}
        </figcaption>
      </figure>`,
    )
    .join("");

  return `
    <div class="save ${problems.length > 0 ? "bad" : "good"}">
      <h3>${esc(save.file)} <small>${esc(meta)}</small></h3>
      ${problems.length > 0 ? `<ul class="problems">${problems.join("")}</ul>` : ""}
      <div class="pair">${pictures}</div>
    </div>`;
}

const body = rows
  .map((group) => {
    const saves = [...group.saves.values()];
    const bad = saves.some((save) => save.loadError || save.failed.length > 0);
    return `
  <section class="${bad ? "bad" : "good"}">
    <h2><a id="${esc(`${group.content}-${group.key}`)}"></a>${esc(group.key)} <span class="tag">${esc(group.content)}</span></h2>
    ${saves.map((save) => saveBlock(group, save)).join("")}
  </section>`;
  })
  .join("\n");

const coverage = (catalogue.coverage ?? [])
  .map(
    (group) => `
    <tr>
      <td>${esc(group.group)}</td>
      <td>${esc(group.seen.join(", ") || "—")}</td>
      <td class="red">${esc(group.never.join(", ") || "—")}</td>
      <td>${group.closed ? "" : "open set"}</td>
    </tr>`,
  )
  .join("\n");

const html = `<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>Decision windows — T-0256 sweep</title>
<style>
  :root { color-scheme: dark; }
  body { margin: 0; padding: 24px 32px 80px; background: #0d1117; color: #d7dde5;
         font: 14px/1.5 "Segoe UI", system-ui, sans-serif; }
  h1 { font-size: 22px; margin: 0 0 4px; }
  h2 { font-size: 16px; margin: 36px 0 8px; padding-bottom: 4px; border-bottom: 1px solid #263041; }
  h3 { font-size: 12px; font-weight: 500; margin: 0 0 6px; color: #9aa7b8; font-family: ui-monospace, monospace; }
  h3 small { color: #6f7d8f; margin-left: 8px; }
  .tag { font-size: 11px; padding: 1px 7px; border-radius: 9px; background: #1c2534; color: #8fa3bd; }
  .summary { display: flex; gap: 24px; flex-wrap: wrap; margin: 12px 0 8px; }
  .summary b { font-size: 20px; display: block; }
  .muted { color: #6f7d8f; }
  .red { color: #ff6b6b; }
  .good h2 { border-color: #1f3a2a; }
  .bad h2 { border-color: #6b2222; }
  .save { margin: 0 0 18px; padding: 10px 12px; border-radius: 8px; background: #11161f; }
  .save.bad { background: #1b1113; }
  .problems { margin: 0 0 10px; padding-left: 18px; }
  .problems li { font-family: ui-monospace, monospace; font-size: 12px; }
  .pair { display: flex; gap: 12px; overflow-x: auto; }
  figure { margin: 0; flex: 0 0 auto; }
  img { display: block; width: 640px; height: auto; border: 1px solid #263041; border-radius: 4px; background: #000; }
  figcaption { font-size: 11px; color: #8fa3bd; margin-top: 4px; }
  table { border-collapse: collapse; margin: 8px 0 0; font-size: 12.5px; }
  th, td { text-align: left; vertical-align: top; padding: 4px 10px; border-bottom: 1px solid #1b2330; }
  th { color: #8fa3bd; font-weight: 500; }
  details { margin: 10px 0 0; }
  summary { cursor: pointer; color: #8fa3bd; }
  a { color: inherit; }
</style>
</head>
<body>
<h1>Decision windows — T-0256 sweep</h1>
<p class="muted">Every saved game from the night runs, opened in the real UI and photographed at
1920×1080 and 1366×768. Failed checks are red above the pictures; the missed decision kinds are
listed at the bottom. Generated ${esc(catalogue.generated ?? new Date().toISOString())}.</p>

<div class="summary">
  <div><b>${totalSaves}</b><span class="muted">saved games photographed</span></div>
  <div><b>${rows.length}</b><span class="muted">decision-window keys</span></div>
  <div><b>${okKeys}</b><span class="muted">keys with no failed check</span></div>
  <div><b class="${failedCount > 0 ? "red" : ""}">${failedCount}</b><span class="muted">saves with a finding</span></div>
</div>

<details>
  <summary>Decision kinds no snapshot reached / coverage (${esc((catalogue.never ?? []).length)} missing)</summary>
  <p class="red">${esc((catalogue.never ?? []).join(", ") || "none — every closed kind was reached")}</p>
  <table>
    <thead><tr><th>Discriminator</th><th>Seen</th><th>Never seen</th><th>Note</th></tr></thead>
    <tbody>${coverage}</tbody>
  </table>
  <p class="muted">Missing indexes: ${esc((catalogue.missing_indexes ?? []).join(", ") || "none")}.</p>
</details>

${body}
</body>
</html>
`;

/* T-0523: when the directory holds shell sidecars, the gallery is the shell one. */
const shellRows = [...shellGroups.values()].sort((a, b) => a.screen.localeCompare(b.screen));
const shellShots = shellRows.flatMap((group) => group.sizes);
const shellFailedScreens = shellRows.filter((group) => group.failed.length > 0).length;
const shellBody = shellRows
  .map((group) => {
    const problems = group.failed.map((failure) => `<li class="red">${esc(failure)}</li>`).join("");
    const pictures = group.sizes
      .map(
        (size) => `
      <figure>
        <a href="${esc(rel(size.png))}"><img loading="lazy" src="${esc(rel(size.png))}" alt="${esc(group.label)} at ${size.width}x${size.height}"></a>
        <figcaption>${size.width}×${size.height}${size.harness_error ? " · <b>harness error</b>" : ""}</figcaption>
      </figure>`,
      )
      .join("");
    return `
  <section class="${group.failed.length > 0 ? "bad" : "good"}">
    <h2><a id="${esc(group.screen)}"></a>${esc(group.label)} <span class="tag">${esc(group.screen)}</span></h2>
    ${problems ? `<ul class="problems">${problems}</ul>` : ""}
    <div class="pair">${pictures}</div>
  </section>`;
  })
  .join("\n");

const shellHtml = `<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>Shell screens — T-0523 audit</title>
<style>
  :root { color-scheme: dark; }
  body { margin: 0; padding: 24px 32px 80px; background: #0d1117; color: #d7dde5;
         font: 14px/1.5 "Segoe UI", system-ui, sans-serif; }
  h1 { font-size: 22px; margin: 0 0 4px; }
  h2 { font-size: 16px; margin: 36px 0 8px; padding-bottom: 4px; border-bottom: 1px solid #263041; }
  .tag { font-size: 11px; padding: 1px 7px; border-radius: 9px; background: #1c2534; color: #8fa3bd; }
  .summary { display: flex; gap: 24px; flex-wrap: wrap; margin: 12px 0 8px; }
  .summary b { font-size: 20px; display: block; }
  .muted { color: #6f7d8f; }
  .red { color: #ff6b6b; }
  .good h2 { border-color: #1f3a2a; }
  .bad h2 { border-color: #6b2222; }
  .problems { margin: 0 0 10px; padding-left: 18px; }
  .problems li { font-family: ui-monospace, monospace; font-size: 12px; }
  .pair { display: flex; gap: 12px; overflow-x: auto; }
  figure { margin: 0; flex: 0 0 auto; }
  img { display: block; width: 640px; height: auto; border: 1px solid #263041; border-radius: 4px; background: #000; }
  figcaption { font-size: 11px; color: #8fa3bd; margin-top: 4px; }
  a { color: inherit; }
</style>
</head>
<body>
<h1>Shell screens — T-0523 audit</h1>
<p class="muted">The pre-game screens (main menu, lobby browser, lobby room, faction picker,
codex) photographed at 1920×1080 and 1366×768. Failed checks are red above the pictures.</p>

<div class="summary">
  <div><b>${shellRows.length}</b><span class="muted">screens</span></div>
  <div><b>${shellShots.length}</b><span class="muted">screenshots</span></div>
  <div><b class="${shellFailedScreens > 0 ? "red" : ""}">${shellFailedScreens}</b><span class="muted">screens with a finding</span></div>
</div>

${shellBody}
</body>
</html>
`;

fs.mkdirSync(SHOTS, { recursive: true });
if (shellGroups.size > 0) {
  fs.writeFileSync(path.join(SHOTS, "index.html"), shellHtml, "utf8");
  console.log(
    `[gallery] ${shellRows.length} shell screens / ${shellShots.length} shots / ${shellFailedScreens} with findings → ${path.join(SHOTS, "index.html")}`,
  );
} else {
  fs.writeFileSync(path.join(SHOTS, "index.html"), html, "utf8");
  console.log(
    `[gallery] ${rows.length} keys / ${totalSaves} saves / ${failedCount} with findings → ${path.join(SHOTS, "index.html")}`,
  );
}
