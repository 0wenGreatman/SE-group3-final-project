import assert from 'node:assert/strict';
import test from 'node:test';

const target = process.env.JOINPAL_SMOKE_URL;
assert.ok(target, 'Set JOINPAL_SMOKE_URL to the deployment origin.');
const base = URL.canParse(target) ? new URL(target) : null;
const loopback = ['localhost', '127.0.0.1', '[::1]'].includes(base?.hostname);
assert.ok(
  base && (base.protocol === 'https:' || (loopback && base.protocol === 'http:')) &&
    base.pathname === '/' && !base.search && !base.hash && !base.username && !base.password,
  'JOINPAL_SMOKE_URL must be an HTTPS origin (loopback HTTP is allowed for local testing).',
);

const token = process.env.JOINPAL_SMOKE_ID_TOKEN;
const headers = token ? { Authorization: `Bearer ${token}` } : {};

async function get(path, expectedContentType) {
  const url = new URL(path, base);
  assert.ok(url.origin === base.origin, 'Smoke requests must stay on the deployment origin.');
  const response = await fetch(url, {
    headers,
    redirect: 'manual',
    signal: AbortSignal.timeout(20_000),
  });
  assert.equal(response.status, 200, `${url.pathname} must return HTTP 200.`);
  const contentType = response.headers.get('content-type')?.split(';')[0].trim().toLowerCase();
  assert.match(contentType ?? '', expectedContentType, `${url.pathname} has an unexpected content type.`);
  return response;
}

test('SMK-01: API and MySQL are healthy', async () => {
  const response = await get('/api/health', /^application\/json$/);
  const health = await response.json();
  assert.ok(health?.status === 'ok' && health.database === 'mysql', 'Expected a healthy MySQL response.');
});

test('SMK-02: homepage and built frontend module are served', async () => {
  const response = await get('/', /^text\/html$/);
  const html = await response.text();
  assert.ok(/<title>JoinPal\b/i.test(html), 'Expected the JoinPal homepage.');
  const moduleTag = html.match(/<script\b(?=[^>]*\s+type=["']module["'])[^>]*\s+src=["']([^"']+)["'][^>]*>/i);
  assert.ok(moduleTag, 'Expected a frontend module in the homepage.');
  const moduleUrl = new URL(moduleTag[1], base);
  assert.ok(moduleUrl.pathname.startsWith('/assets/'), 'Expected a built frontend module under /assets/.');
  const asset = await get(moduleUrl, /^(application|text)\/(java|ecma)script$/);
  assert.ok((await asset.text()).trim(), 'Expected non-empty frontend JavaScript.');
});

test('SMK-03: guests can fetch the event snapshot', async () => {
  const response = await get('/api/state', /^application\/json$/);
  const snapshot = await response.json();
  assert.ok(snapshot?.source === 'api', 'Expected an API snapshot.');
  assert.ok(snapshot.user === null, 'Expected an unauthenticated snapshot.');
  assert.ok(Array.isArray(snapshot.events), 'Expected an event list.');
});
