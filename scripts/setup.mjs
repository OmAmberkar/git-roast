// Runs after `npm install` at the project root.
// 1. Creates server/.venv if it is missing and installs the Python backend.
// 2. Installs the client packages.
// Missing Python is reported, not fatal, so the frontend can still be set up.
import { spawnSync } from 'node:child_process';
import { existsSync } from 'node:fs';
import { join, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = join(dirname(fileURLToPath(import.meta.url)), '..');
const serverDir = join(root, 'server');
const venvDir = join(serverDir, '.venv');
const isWin = process.platform === 'win32';
const venvPython = isWin ? join(venvDir, 'Scripts', 'python.exe') : join(venvDir, 'bin', 'python');
const run = (cmd, args, opts = {}) => spawnSync(cmd, args, { stdio: 'inherit', shell: isWin, ...opts });

function findPython() {
  const candidates = isWin ? [['py', ['-3']], ['python', []]] : [['python3', []], ['python', []]];
  for (const [cmd, pre] of candidates) {
    const check = spawnSync(cmd, [...pre, '--version'], { shell: isWin });
    if (check.status === 0) return [cmd, pre];
  }
  return null;
}

if (!existsSync(venvPython)) {
  const py = findPython();
  if (!py) {
    console.warn('\n[setup] Python 3 was not found. Install it, then run: npm run setup');
  } else {
    console.log('[setup] Creating server/.venv');
    run(py[0], [...py[1], '-m', 'venv', venvDir]);
  }
}

if (existsSync(venvPython)) {
  console.log('[setup] Installing Python packages');
  run(venvPython, ['-m', 'pip', 'install', '-q', '-r', join(serverDir, 'requirements.txt')]);
}

console.log('[setup] Installing client packages');
run('npm', ['--prefix', 'client', 'install'], { cwd: root });
