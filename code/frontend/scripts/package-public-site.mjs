// Build a fresh, allowlisted upload directory: no app code, env files or database.
import { copyFile, mkdir, mkdtemp } from 'node:fs/promises';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = resolve(dirname(fileURLToPath(import.meta.url)), '../../..');
await mkdir(join(root, 'output'), { recursive: true });
const destination = await mkdtemp(join(root, 'output/joinpal-public-'));
const pages = ['about/index.html', 'privacy/index.html', 'terms/index.html', 'info.css', 'favicon.svg'];
for (const file of pages) {
  const target = join(destination, 'site', file);
  await mkdir(dirname(target), { recursive: true });
  await copyFile(join(root, 'code/frontend/public', file), target);
}
for (const file of ['Dockerfile', 'default.conf.template']) {
  await copyFile(join(root, 'deploy/public-site', file), join(destination, file));
}
console.log(destination);
