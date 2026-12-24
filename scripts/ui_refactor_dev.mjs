// Dev launcher for the ui-refactor worktree: `node scripts/ui_refactor_dev.mjs [action|others|strategy] [--reset] [--port=5283]`.
// Own ports (backend = web + 2827) and own save copies in saves/t0867/. Never :8000, :5173 or the main checkout.
import { spawn } from 'node:child_process';
import { copyFileSync, existsSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { createRequire } from 'node:module';
import { pathToFileURL } from 'node:url';

const root = fileURLToPath(new URL('../', import.meta.url));
const args = process.argv.slice(2);
const scene = args.find((a) => !a.startsWith('--')) ?? 'action';
const web = Number(args.find((a) => a.startsWith('--port='))?.slice(7) ?? 5283);
const back = web + 2827;
const seed = `${root}saves/t0867/${scene}.seed.db`;
const save = `${root}saves/t0867/${scene}-${web}.db`;
if (args.includes('--reset') || !existsSync(save)) copyFileSync(seed, save);

const flags = ['--no-playtest', '--save', save];
if (args.includes('--no-bots')) flags.push('--no-bots');
const api = spawn('uv', ['run', '--no-sync', 'python', '-c',
  `import src.api.__main__ as api; app=api.build_server_app(api.build_parser().parse_args(), public_port=${web}); api.uvicorn.run(app,host="127.0.0.1",port=${back},log_level="warning")`,
  ...flags], { cwd: root, stdio: 'inherit' });
api.on('exit', (code) => process.exit(code ?? 0));
process.on('exit', () => api.kill());

process.env.CUSTODIAN_BACKEND = `http://127.0.0.1:${back}`;
process.chdir(`${root}frontend`);
const vite = createRequire(`${root}frontend/package.json`).resolve('vite');
const { createServer } = await import(pathToFileURL(vite.replace(/index\.cjs$/, 'dist/node/index.js')).href);
const server = await createServer({ server: { host: '127.0.0.1', port: web, strictPort: true } });
await server.listen();
console.log(`Game (${scene}): http://127.0.0.1:${web}/game`);
