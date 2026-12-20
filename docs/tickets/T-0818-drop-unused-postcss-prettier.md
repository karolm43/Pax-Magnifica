---
id: T-0818
title: Drop the unused postcss and prettier dev dependencies
status: done
owner: builder
scope: frontend
created: 2026-12-20
---

## Goal

No visible change. The frontend installs two fewer packages that nothing uses.

## Context

- Source: ponytail audit 2026-12-20, finding 6.
- `frontend/package.json:59` `postcss` and `:60` `prettier`: nothing imports either package. No Prettier config
  and no npm script runs Prettier. `frontend/postcss.config.cjs` is only `module.exports = { plugins: {} };`.
  Vite ships its own postcss.
- `frontend/package.json` currently carries T-0748's uncommitted script edits (status `review`, finishes LAST in
  the UI lane). **Start only after T-0748 is committed**, and stage only this ticket's hunks.

## Steps

1. `frontend/package.json` - remove the `postcss` and `prettier` devDependencies.
2. `frontend/package-lock.json` - regenerate with `npm install` inside `frontend/` (no other version bumps; if
   the lock diff touches unrelated packages, stop and report in `## Result`).
3. `frontend/postcss.config.cjs` - delete it (empty plugin list; Vite's default is the same).

## Done when

- Neither package is in `package.json` or as a top-level entry in the lock file.
- `npm run build`, type check and unit tests are green; `npm run dev` starts (check by hand, note in `## Result`).

## QA

```bash
cd frontend
npm install
npx tsc --noEmit -p tsconfig.app.json
npx vitest --run src/shared
npm run build
```

## Out of scope

- Any other dependency, any version bump, `babel-plugin-react-compiler`, `@testing-library/dom`, `dragscroll`.
- T-0748's script lines in `package.json`.

## Result

### Changed files

- `frontend/package.json` — removed `postcss` and `prettier` devDependencies (2 lines).
- `frontend/package-lock.json` — regenerated with `npm install`; diff is only the two root `devDependencies` entries and the `node_modules/prettier` entry (18 deletions, no unrelated version changes).
- `frontend/postcss.config.cjs` — deleted (3 lines).

Note: `postcss` is still present in the lock as a transitive dependency of `vite` (`node_modules/postcss`, required by `postcss: ^8.5.6`), which is expected — "Vite ships its own postcss". `prettier` is fully gone from `package.json` and the lock. `npm install` reported "removed 1 package".

### QA

Run in `frontend/`:

- `npm install` — OK ("removed 1 package, and audited 405 packages").
- `npx tsc --noEmit -p tsconfig.app.json` — pass ("TypeScript: No errors found").
- `npx vitest --run src/shared` — pass (30 files, 277 tests).
- `npm run build` — pass ("built in 2m 37s"; only the pre-existing >500 kB chunk size warning).
- `npx vite --port 5299 --strictPort` — started, `GET http://localhost:5299/` returned 200 with the index HTML; process stopped; port 5299 no longer listening.

### Repository grep for `prettier` / `postcss`

Only documentation/ticket mentions, no scripts or configs invoke either package:

- `docs/tickets/T-0818-drop-unused-postcss-prettier.md` — this ticket.
- `docs/tickets/QUEUE.md:152` — queue row for this ticket.
- `docs/tickets/T-0320-frontend-action-card-mirror-from-enabled-sources.md:52` — prose "Prettier-compatible TS object literals".
- `frontend/package-lock.json` — transitive `postcss` entry (vite dependency) and a peer reference `postcss: ^8.5.6`; no `prettier` left.
- No `.prettierrc*`, no prettier script, no reference to `postcss.config.cjs` in any config.

### Anti-vacuity

Pure dependency/config removal with no new behaviour or test; the existing type check, `src/shared` unit tests and production build all pass unchanged after removing the packages and config.

### Skipped checks

None (backend QA not applicable; frontend-only change). Do not commit — left for orchestrator.
