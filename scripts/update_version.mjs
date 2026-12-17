import { execSync } from 'node:child_process';
import { readFileSync, writeFileSync } from 'node:fs';
import { join, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = join(dirname(fileURLToPath(import.meta.url)), '..');
const nextOffset = process.argv.includes('--next') ? 1 : 0;
const count = Number(execSync('git rev-list --count HEAD', { cwd: root }).toString().trim()) + nextOffset;
const version = `v1.${count}`;

writeFileSync(join(root, 'version.json'), JSON.stringify({ version, build: count }, null, 2) + '\n');

for (const rel of ['index.html', 'play/index.html', 'viewer/index.html']) {
  const p = join(root, rel);
  const src = readFileSync(p, 'utf8');
  const updated = src.replace(/(id="versionTag"[^>]*>)v1\.\d+(<\/div>)/g, `$1${version}$2`);
  if (updated !== src) writeFileSync(p, updated);
}

console.log(`Updated bmxs-modding version -> ${version}`);
