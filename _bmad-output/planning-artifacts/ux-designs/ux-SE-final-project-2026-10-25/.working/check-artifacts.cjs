// Static artifact checks; this does not substitute for browser interaction QA.
const fs = require('node:fs');
const path = require('node:path');
const cp = require('node:child_process');
const root = path.resolve(__dirname, '..');
const required = ['README.md', 'DESIGN.md', 'EXPERIENCE.md', 'reconcile-prd.md', 'reconcile-srs.md', 'mockups/index.html', 'mockups/styles.css', 'mockups/app.js','mockups/account-admin.js','mockups/poll-sharing.js','mockups/profile-recovery.js'];
let errors = [];
for (const file of required) {
  if (!fs.existsSync(path.join(root, file))) errors.push(`Missing ${file}`);
}
if (errors.length) { console.error(errors.join('\n')); process.exit(1); }
const exp = fs.readFileSync(path.join(root, 'EXPERIENCE.md'), 'utf8');
const sections = ['Foundation', 'Information Architecture', 'Voice and Tone', 'Component Patterns', 'State Patterns', 'Interaction Primitives', 'Accessibility Floor', 'Key Flows'];
for (const section of sections) if (!exp.includes(section)) errors.push(`Missing section ${section}`);
for (let uj = 1; uj <= 6; uj++) if (!exp.includes(`UJ-${uj}`)) errors.push(`Missing UJ-${uj}`);
const covered = new Set();
for (const m of exp.matchAll(/FR-(\d{3})(?:\s*[～~–—-]\s*(?:FR-)?(\d{3}))?/g)) {
  const start = Number(m[1]), end = m[2] ? Number(m[2]) : start;
  for (let n = start; n <= end; n++) covered.add(n);
}
for (let n = 1; n <= 78; n++) if (!covered.has(n)) errors.push(`No FR-${String(n).padStart(3, '0')} reference`);
for (const file of required.filter(x => x.endsWith('.md'))) {
  const md = fs.readFileSync(path.join(root, file), 'utf8');
  for (const m of md.matchAll(/\]\(([^)]+)\)/g)) {
    const href = m[1].replace(/^<|>$/g, '').split('#')[0];
    if (!href || /^(https?:|mailto:)/.test(href)) continue;
    if (!fs.existsSync(path.resolve(path.dirname(path.join(root, file)), href))) errors.push(`${file}: broken link ${href}`);
  }
}
const html = fs.readFileSync(path.join(root, 'mockups/index.html'), 'utf8');
if (!html.includes('lang="zh-Hant"')) errors.push('HTML language missing');
for (const m of html.matchAll(/(?:src|href)="([^"]+)"/g)) {
  const href = m[1];
  if (/^(#|https?:|data:)/.test(href)) continue;
  if (!fs.existsSync(path.resolve(root, 'mockups', href))) errors.push(`Missing HTML asset ${href}`);
}
const syntax = cp.spawnSync(process.execPath, ['--check', path.join(root, 'mockups/app.js')], { encoding: 'utf8' });
if (syntax.status !== 0) errors.push(syntax.stderr || 'JavaScript syntax check failed');
const accountSyntax=cp.spawnSync(process.execPath,['--check',path.join(root,'mockups/account-admin.js')],{encoding:'utf8'});
if(accountSyntax.status!==0)errors.push(accountSyntax.stderr||'Account/Admin syntax check failed');
const pollSyntax=cp.spawnSync(process.execPath,['--check',path.join(root,'mockups/poll-sharing.js')],{encoding:'utf8'});
if(pollSyntax.status!==0)errors.push(pollSyntax.stderr||'Poll/sharing syntax check failed');
const recoverySyntax=cp.spawnSync(process.execPath,['--check',path.join(root,'mockups/profile-recovery.js')],{encoding:'utf8'});
if(recoverySyntax.status!==0)errors.push(recoverySyntax.stderr||'Profile/recovery syntax check failed');
console.log(JSON.stringify({ staticChecks: errors.length ? 'failed' : 'passed', frReferences: covered.size, journeys: 6, browserValidation: 'not available', errors }, null, 2));
if (errors.length) process.exit(1);
