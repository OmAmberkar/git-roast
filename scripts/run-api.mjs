// Starts the FastAPI backend on port 8001 using server/.venv.
import { spawn } from 'node:child_process';
import { existsSync } from 'node:fs';
import { join, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = join(dirname(fileURLToPath(import.meta.url)), '..');
const serverDir = join(root, 'server');
const isWin = process.platform === 'win32';
const venvPython = isWin
  ? join(serverDir, '.venv', 'Scripts', 'python.exe')
  : join(serverDir, '.venv', 'bin', 'python');

if (!existsSync(venvPython)) {
  console.error('[api] server/.venv not found. Run: npm run setup');
  process.exit(1);
}

const child = spawn(venvPython, ['-m', 'uvicorn', 'main:app', '--port', '8001'], {
  cwd: serverDir,
  stdio: 'inherit',
});
child.on('exit', (code) => process.exit(code ?? 0));
