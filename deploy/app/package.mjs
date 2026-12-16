// Upload only reviewed application sources. Credentials are service variables.
import { copyFile, mkdir, mkdtemp, readdir } from 'node:fs/promises';
import { dirname, extname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = resolve(dirname(fileURLToPath(import.meta.url)), '../..');
await mkdir(join(root, 'output'), { recursive: true });
const destination = await mkdtemp(join(root, 'output/joinpal-app-'));
let count = 0;
async function copy(source, target = source) {
  const output = join(destination, target);
  await mkdir(dirname(output), { recursive: true });
  await copyFile(join(root, source), output);
  count++;
}
async function tree(directory, extensions) {
  for (const entry of await readdir(join(root, directory), { withFileTypes: true })) {
    if (entry.name.startsWith('.') || entry.name === '__pycache__') continue;
    const path = `${directory}/${entry.name}`;
    if (entry.isDirectory()) await tree(path, extensions);
    else if (entry.isFile() && extensions.includes(extname(entry.name))) await copy(path);
  }
}
await tree('code/backend/app', ['.py']);
await tree('code/frontend/src', ['.js', '.jsx', '.css']);
await tree('code/frontend/public', ['.html', '.css', '.svg', '.jpg', '.png', '.webp']);
for (const file of ['package.json', 'package-lock.json', 'index.html', 'vite.config.js']) {
  await copy(`code/frontend/${file}`);
}
await copy('code/frontend/scripts/coverage-plugin.mjs');
await copy('code/backend/requirements.lock.txt');
await copy('code/database/schema.sql');
await copy('deploy/app/Dockerfile', 'Dockerfile');
await copy('deploy/app/start.py', 'start.py');
console.log(`Packaged ${count} allowlisted files: ${destination}`);
