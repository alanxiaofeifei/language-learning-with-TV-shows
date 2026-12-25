import test from 'node:test';
import assert from 'node:assert/strict';
import worker, {
  applyAdd,
  applyRemove,
  buildPolicyUpdate,
  csrfTokenFor,
  resetJwksCache,
} from '../src/worker.js';
import { listInvitees } from '../src/invitees.js';

const ORIGIN = 'https://tv.example';
const TEAM = 'https://team.cloudflareaccess.com';
const PRIVATE_AUD = 'private-aud-test';
const ADMIN_AUD = 'admin-aud-test';
const ADMIN_EMAIL = 'admin@example.com';
const ACCOUNT_ID = 'acct-test-123';
const POLICY_ID = 'policy-test-456';
const API_TOKEN = 'test-token-not-real';
const POLICY_URL = `https://api.cloudflare.com/client/v4/accounts/${ACCOUNT_ID}/access/policies/${POLICY_ID}`;

const enc = (o) => Buffer.from(JSON.stringify(o)).toString('base64url');

async function makeKeypair(kid) {
  const { publicKey, privateKey } = await crypto.subtle.generateKey(
    { name: 'RSASSA-PKCS1-v1_5', modulusLength: 2048, publicExponent: new Uint8Array([1, 0, 1]), hash: 'SHA-256' },
    true,
    ['sign', 'verify'],
  );
  const jwk = { ...(await crypto.subtle.exportKey('jwk', publicKey)), kid };
  return { kid, privateKey, jwk };
}

async function signJwt(keypair, payload) {
  const head = enc({ alg: 'RS256', kid: keypair.kid });
  const body = enc(payload);
  const sig = Buffer.from(
    await crypto.subtle.sign('RSASSA-PKCS1-v1_5', keypair.privateKey, new TextEncoder().encode(`${head}.${body}`)),
  ).toString('base64url');
  return `${head}.${body}.${sig}`;
}

const mainKey = await makeKeypair('admin-kid-1');
const rogueKey = await makeKeypair('admin-kid-1');

async function buildTokens() {
  const now = Math.floor(Date.now() / 1000);
  return {
    admin: await signJwt(mainKey, { aud: [ADMIN_AUD], iss: TEAM, exp: now + 600, email: ADMIN_EMAIL, jti: 'tok-1' }),
    adminOtherSession: await signJwt(mainKey, { aud: [ADMIN_AUD], iss: TEAM, exp: now + 600, email: ADMIN_EMAIL, jti: 'tok-2' }),
    adminMixed: await signJwt(mainKey, { aud: [ADMIN_AUD], iss: TEAM, exp: now + 600, email: '  ADMIN@Example.COM  ' }),
    privateAud: await signJwt(mainKey, { aud: [PRIVATE_AUD], iss: TEAM, exp: now + 600, email: ADMIN_EMAIL }),
    invitee: await signJwt(mainKey, { aud: [ADMIN_AUD], iss: TEAM, exp: now + 600, email: 'guest@example.com' }),
    noEmail: await signJwt(mainKey, { aud: [ADMIN_AUD], iss: TEAM, exp: now + 600 }),
    expired: await signJwt(mainKey, { aud: [ADMIN_AUD], iss: TEAM, exp: now - 60, email: ADMIN_EMAIL }),
    wrongIss: await signJwt(mainKey, { aud: [ADMIN_AUD], iss: 'https://wrong.cloudflareaccess.com', exp: now + 600, email: ADMIN_EMAIL }),
    badSig: await signJwt(rogueKey, { aud: [ADMIN_AUD], iss: TEAM, exp: now + 600, email: ADMIN_EMAIL }),
  };
}

const tokens = await buildTokens();

function baseEnv(overrides = {}) {
  let assetCalls = 0;
  const env = {
    ACCESS_TEAM_DOMAIN: TEAM,
    ACCESS_AUD: PRIVATE_AUD,
    ADMIN_ACCESS_AUD: ADMIN_AUD,
    ADMIN_EMAIL,
    CF_ACCOUNT_ID: ACCOUNT_ID,
    TV_POLICY_ID: POLICY_ID,
    CF_ACCESS_API_TOKEN: API_TOKEN,
    ASSETS: {
      fetch: async () => {
        assetCalls++;
        return new Response('public-asset');
      },
    },
    ...overrides,
  };
  return { env, assetCalls: () => assetCalls };
}

function samplePolicy(overrides = {}) {
  return {
    id: POLICY_ID,
    uid: POLICY_ID,
    future_field: 'x',
    created_at: '2025-01-01T00:00:00Z',
    updated_at: '2025-02-01T00:00:00Z',
    app_count: 2,
    precedence: 1,
    reusable: true,
    name: 'TV study: shared private policy',
    decision: 'allow',
    include: [
      { email: { email: 'admin@example.com' } },
      { ip: { ip: '203.0.113.10/32' } },
      { email: { email: 'guest@example.com' } },
    ],
    require: [
      { login_method: { id: 'google-idp-id' } },
      { email: { email: 'required-only@example.com' } },
    ],
    exclude: [
      { email: { email: 'blocked@example.com' } },
    ],
    session_duration: '24h',
    approval_required: false,
    isolation_required: false,
    purpose_justification_required: false,
    purpose_justification_prompt: null,
    approval_groups: [],
    mfa_config: null,
    connection_rules: null,
    ...overrides,
  };
}

function cfOk(result) {
  return Response.json({ success: true, errors: [], messages: [], result });
}

async function withMockFetch(cfHandler, fn) {
  const realFetch = globalThis.fetch;
  const cfCalls = [];
  resetJwksCache();
  globalThis.fetch = async (input, init = {}) => {
    const url = typeof input === 'string' ? input : input.url;
    if (url === `${TEAM}/cdn-cgi/access/certs`) {
      return Response.json({ keys: [mainKey.jwk] });
    }
    if (url.startsWith('https://api.cloudflare.com/')) {
      const call = {
        url,
        method: init.method || 'GET',
        headers: new Headers(init.headers),
        body: init.body,
        signal: init.signal,
        redirect: init.redirect,
        cache: init.cache,
      };
      cfCalls.push(call);
      if (!cfHandler) throw new Error(`Unexpected Cloudflare API call: ${call.method} ${call.url}`);
      return cfHandler(call, cfCalls.length);
    }
    throw new Error(`Unexpected external fetch: ${url}`);
  };
  try {
    return await fn(cfCalls);
  } finally {
    globalThis.fetch = realFetch;
    resetJwksCache();
  }
}

function assertAdminHeaders(res) {
  assert.equal(res.headers.get('Cache-Control'), 'no-store');
  assert.equal(res.headers.get('X-Robots-Tag'), 'noindex');
  assert.equal(res.headers.get('X-Frame-Options'), 'DENY');
  assert.equal(res.headers.get('X-Content-Type-Options'), 'nosniff');
  assert.equal(res.headers.get('Referrer-Policy'), 'no-referrer');
}

function assertNoTokenLeak(text) {
  assert.ok(!text.includes(API_TOKEN), 'response body must not contain API token');
}

function assertNoSecretOrEmailLeak(text) {
  assertNoTokenLeak(text);
  assert.ok(!text.includes('@'), 'response body must not contain any email address');
  assert.ok(!text.toLowerCase().includes('example.com'), 'response body must not contain email domain');
}

async function adminPost(path, body, { jwt = tokens.admin, csrf, origin = ORIGIN, contentType = 'application/json' } = {}) {
  const headers = {};
  if (jwt !== null) headers['Cf-Access-Jwt-Assertion'] = jwt;
  if (origin !== null) headers['Origin'] = origin;
  if (contentType !== null) headers['Content-Type'] = contentType;
  if (csrf !== null) headers['X-CSRF-Token'] = csrf ?? await csrfTokenFor(jwt);
  const req = new Request(`${ORIGIN}${path}`, {
    method: 'POST',
    headers,
    body: typeof body === 'string' ? body : JSON.stringify(body),
  });
  if (contentType === null) req.headers.delete('Content-Type');
  return req;
}

test('admin auth: rejects missing JWT, private AUD, non-admin email, missing email, bad signature, wrong issuer, and expired JWT with 403 and no CF calls', async () => {
  const { env, assetCalls } = baseEnv();
  await withMockFetch(null, async (cfCalls) => {
    const cases = [
      ['no JWT (list)', new Request(`${ORIGIN}/admin/invitees/list`)],
      ['no JWT (page)', new Request(`${ORIGIN}/admin/invitees`)],
      ['no JWT (root /admin)', new Request(`${ORIGIN}/admin`)],
      ['no JWT (root /admin/)', new Request(`${ORIGIN}/admin/`)],
      ['no JWT (POST add)', await adminPost('/admin/invitees/add', { email: 'new@example.com' }, { jwt: null })],
      ['no JWT (POST remove)', await adminPost('/admin/invitees/remove', { email: 'guest@example.com', confirm: 'guest@example.com' }, { jwt: null })],
      ['private AUD JWT (list)', new Request(`${ORIGIN}/admin/invitees/list`, { headers: { 'Cf-Access-Jwt-Assertion': tokens.privateAud } })],
      ['private AUD JWT (POST add)', await adminPost('/admin/invitees/add', { email: 'new@example.com' }, { jwt: tokens.privateAud })],
      ['private AUD JWT (POST remove)', await adminPost('/admin/invitees/remove', { email: 'guest@example.com', confirm: 'guest@example.com' }, { jwt: tokens.privateAud })],
      ['non-admin invitee email (list)', new Request(`${ORIGIN}/admin/invitees/list`, { headers: { 'Cf-Access-Jwt-Assertion': tokens.invitee } })],
      ['non-admin invitee email (POST add)', await adminPost('/admin/invitees/add', { email: 'new@example.com' }, { jwt: tokens.invitee })],
      ['non-admin invitee email (POST remove)', await adminPost('/admin/invitees/remove', { email: 'guest@example.com', confirm: 'guest@example.com' }, { jwt: tokens.invitee })],
      ['missing email claim', new Request(`${ORIGIN}/admin/invitees/list`, { headers: { 'Cf-Access-Jwt-Assertion': tokens.noEmail } })],
      ['bad signature', new Request(`${ORIGIN}/admin/invitees/list`, { headers: { 'Cf-Access-Jwt-Assertion': tokens.badSig } })],
      ['wrong issuer', new Request(`${ORIGIN}/admin/invitees/list`, { headers: { 'Cf-Access-Jwt-Assertion': tokens.wrongIss } })],
      ['expired JWT', new Request(`${ORIGIN}/admin/invitees/list`, { headers: { 'Cf-Access-Jwt-Assertion': tokens.expired } })],
    ];
    for (const [label, req] of cases) {
      if (req.method === 'POST') {
        assert.equal(req.headers.get('Origin'), ORIGIN, `${label}: test setup must include valid Origin`);
        assert.equal(req.headers.get('Content-Type'), 'application/json', `${label}: test setup must include JSON Content-Type`);
        assert.equal(
          req.headers.get('X-CSRF-Token'),
          await csrfTokenFor(req.headers.get('Cf-Access-Jwt-Assertion')),
          `${label}: test setup must include matching CSRF token`,
        );
      }
      const res = await worker.fetch(req, env);
      assert.equal(res.status, 403, `${label}: expected 403`);
      assertAdminHeaders(res);
      assertNoTokenLeak(await res.text());
    }
    assert.equal(cfCalls.length, 0, 'rejected auth requests must never call Cloudflare API');
    assert.equal(assetCalls(), 0, 'admin requests must never fall through to ASSETS');
  });
});

test('admin auth: matches ADMIN_EMAIL case-insensitively with whitespace trimmed, via header or CF_Authorization cookie', async () => {
  const { env } = baseEnv({ ADMIN_EMAIL: '  Admin@Example.com  ' });
  await withMockFetch(() => cfOk(samplePolicy()), async (cfCalls) => {
    const rHeader = await worker.fetch(
      new Request(`${ORIGIN}/admin/invitees/list`, { headers: { 'Cf-Access-Jwt-Assertion': tokens.adminMixed } }),
      env,
    );
    assert.equal(rHeader.status, 200);
    assertAdminHeaders(rHeader);

    const rCookie = await worker.fetch(
      new Request(`${ORIGIN}/admin/invitees/list`, { headers: { Cookie: `other=1; CF_Authorization=${tokens.admin}` } }),
      env,
    );
    assert.equal(rCookie.status, 200);
    assertAdminHeaders(rCookie);
    assert.equal(cfCalls.length, 2);
  });
});

test('admin config: missing/blank required vars or ADMIN_ACCESS_AUD === ACCESS_AUD returns 503 without calling Cloudflare', async () => {
  const required = ['ADMIN_ACCESS_AUD', 'ADMIN_EMAIL', 'CF_ACCOUNT_ID', 'TV_POLICY_ID', 'CF_ACCESS_API_TOKEN', 'ACCESS_TEAM_DOMAIN'];
  await withMockFetch(null, async (cfCalls) => {
    for (const key of required) {
      for (const badVal of [undefined, '', '   ']) {
        const { env } = baseEnv({ [key]: badVal });
        const res = await worker.fetch(
          new Request(`${ORIGIN}/admin/invitees/list`, { headers: { 'Cf-Access-Jwt-Assertion': tokens.admin } }),
          env,
        );
        assert.equal(res.status, 503, `${key}=${JSON.stringify(badVal)} must return 503`);
        assertAdminHeaders(res);
        assertNoTokenLeak(await res.text());
      }
    }

    const unconfigured = { ACCESS_TEAM_DOMAIN: TEAM, ACCESS_AUD: PRIVATE_AUD, ASSETS: baseEnv().env.ASSETS };
    for (const path of ['/admin', '/admin/', '/admin/invitees']) {
      const res = await worker.fetch(new Request(ORIGIN + path), unconfigured);
      assert.equal(res.status, 503);
      assertAdminHeaders(res);
      assertNoSecretOrEmailLeak(await res.text());
    }

    for (const sameAud of [PRIVATE_AUD, `  ${PRIVATE_AUD}  `]) {
      const { env } = baseEnv({ ADMIN_ACCESS_AUD: sameAud, ACCESS_AUD: ` ${PRIVATE_AUD} ` });
      for (const req of [
        new Request(`${ORIGIN}/admin/invitees`, { headers: { 'Cf-Access-Jwt-Assertion': tokens.privateAud } }),
        new Request(`${ORIGIN}/admin/invitees/list`, { headers: { 'Cf-Access-Jwt-Assertion': tokens.privateAud } }),
        await adminPost('/admin/invitees/add', { email: 'new@example.com' }, { jwt: tokens.privateAud }),
      ]) {
        const res = await worker.fetch(req, env);
        assert.equal(res.status, 503, 'ADMIN_ACCESS_AUD === ACCESS_AUD must return 503');
        assertAdminHeaders(res);
        assertNoTokenLeak(await res.text());
      }
    }
    assert.equal(cfCalls.length, 0, '503 config errors must never call Cloudflare API');
  });
});

test('GET /admin/invitees/list returns only include email rules with isAdmin flag and count', async () => {
  const { env } = baseEnv();
  const policy = samplePolicy({
    include: [
      { email: { email: '  ADMIN@Example.com  ' } },
      { email_domain: { domain: 'example.com' } },
      { ip: { ip: '203.0.113.10/32' } },
      { email: { email: 'Friend@Example.COM' } },
    ],
  });
  await withMockFetch(() => cfOk(policy), async (cfCalls) => {
    const res = await worker.fetch(
      new Request(`${ORIGIN}/admin/invitees/list`, { headers: { 'Cf-Access-Jwt-Assertion': tokens.admin } }),
      env,
    );
    assert.equal(res.status, 200);
    assertAdminHeaders(res);
    const text = await res.text();
    assertNoTokenLeak(text);
    assert.deepEqual(JSON.parse(text), {
      invitees: [
        { email: 'admin@example.com', isAdmin: true },
        { email: 'friend@example.com', isAdmin: false },
      ],
      count: 2,
    });
    assert.equal(cfCalls.length, 1);
    assert.equal(cfCalls[0].method, 'GET');
    assert.equal(cfCalls[0].url, POLICY_URL);
    assert.equal(cfCalls[0].headers.get('Authorization'), `Bearer ${API_TOKEN}`);

    const headRes = await worker.fetch(
      new Request(`${ORIGIN}/admin/invitees/list`, { method: 'HEAD', headers: { 'Cf-Access-Jwt-Assertion': tokens.admin } }),
      env,
    );
    assert.equal(headRes.status, 200);
    assertAdminHeaders(headRes);
    assert.equal(await headRes.text(), '');
    assert.deepEqual([...headRes.headers], [...res.headers]);
    assert.equal(cfCalls.length, 1, 'HEAD must not fetch the policy');
  });
});

test('POST /admin/invitees/add: GET then PUT to policy URL, preserves rules & writable fields, omits read-only & null fields, returns updated list', async () => {
  const { env } = baseEnv();
  const initial = samplePolicy();
  await withMockFetch((call) => {
    if (call.method === 'GET') return cfOk(initial);
    if (call.method === 'PUT') {
      const sent = JSON.parse(call.body);
      return cfOk({ ...initial, ...sent, include: [...sent.include].reverse(), updated_at: '2025-03-01T00:00:00Z' });
    }
    throw new Error(`unexpected method ${call.method}`);
  }, async (cfCalls) => {
    // Obtain CSRF token from the rendered admin HTML page and verify it matches csrfTokenFor(jwt).
    const pageRes = await worker.fetch(
      new Request(`${ORIGIN}/admin/invitees`, { headers: { 'Cf-Access-Jwt-Assertion': tokens.admin } }),
      env,
    );
    assert.equal(pageRes.status, 200);
    const html = await pageRes.text();
    const match = html.match(/const csrfToken = "([^"]+)";/);
    assert.ok(match, 'HTML page must embed csrfToken');
    const htmlCsrf = match[1];
    assert.equal(htmlCsrf, await csrfTokenFor(tokens.admin));
    assert.equal(cfCalls.length, 0, 'HTML page must not call Cloudflare API');

    const res = await worker.fetch(
      await adminPost('/admin/invitees/add', { email: '  New.User+1@Example.COM  ' }, {
        csrf: htmlCsrf,
        contentType: 'application/json; charset=utf-8',
      }),
      env,
    );
    assert.equal(res.status, 200);
    assertAdminHeaders(res);
    const text = await res.text();
    assertNoTokenLeak(text);
    // Response must reflect the upstream PUT response order, not the locally sent order.
    assert.deepEqual(JSON.parse(text), {
      invitees: [
        { email: 'new.user+1@example.com', isAdmin: false },
        { email: 'guest@example.com', isAdmin: false },
        { email: 'admin@example.com', isAdmin: true },
      ],
      count: 3,
    });

    assert.equal(cfCalls.length, 2);
    assert.equal(cfCalls[0].method, 'GET');
    assert.equal(cfCalls[0].url, POLICY_URL);
    assert.equal(cfCalls[0].headers.get('Authorization'), `Bearer ${API_TOKEN}`);

    assert.equal(cfCalls[1].method, 'PUT');
    assert.equal(cfCalls[1].url, POLICY_URL);
    assert.equal(cfCalls[1].headers.get('Authorization'), `Bearer ${API_TOKEN}`);
    assert.equal(cfCalls[1].headers.get('Content-Type'), 'application/json');
    for (const call of cfCalls) {
      assert.equal(call.redirect, 'manual', call.method);
      assert.equal(call.cache, 'no-store', call.method);
    }

    const putBody = JSON.parse(cfCalls[1].body);
    assert.deepEqual(putBody.include, [
      { email: { email: 'admin@example.com' } },
      { ip: { ip: '203.0.113.10/32' } },
      { email: { email: 'guest@example.com' } },
      { email: { email: 'new.user+1@example.com' } },
    ]);
    assert.equal(putBody.name, initial.name);
    assert.equal(putBody.decision, initial.decision);
    assert.deepEqual(putBody.require, initial.require);
    assert.deepEqual(putBody.exclude, initial.exclude);
    assert.equal(putBody.session_duration, initial.session_duration);
    assert.equal(putBody.approval_required, false);
    assert.equal(putBody.isolation_required, false);
    assert.equal(putBody.purpose_justification_required, false);
    assert.deepEqual(putBody.approval_groups, []);

    assert.equal(putBody.future_field, 'x');
    for (const readonlyField of ['id', 'uid', 'created_at', 'updated_at', 'app_count', 'precedence', 'reusable']) {
      assert.equal(Object.hasOwn(putBody, readonlyField), false, `PUT must omit read-only field ${readonlyField}`);
    }
    for (const nullField of ['purpose_justification_prompt', 'mfa_config', 'connection_rules']) {
      assert.equal(Object.hasOwn(putBody, nullField), false, `PUT must omit null field ${nullField}`);
    }
  });
});

test('POST /admin/invitees/add: invalid email -> 400 (no API), duplicate -> 409 (no PUT), 50-email cap -> 409 (49->50 allowed)', async () => {
  const { env } = baseEnv();

  // Invalid email inputs must fail with 400 before calling Cloudflare API.
  await withMockFetch(null, async (cfCalls) => {
    const invalidBodies = [
      {},
      { email: '' },
      { email: '   ' },
      { email: 123 },
      { email: null },
      { email: 'not-an-email' },
      { email: 'user!tag@example.com' },
      { email: 'user@nodot' },
      { email: '@example.com' },
      { email: 'a..b@example.com' },
      { email: 'a b@example.com' },
      { email: '"quoted"@example.com' },
      { email: `${'a'.repeat(245)}@example.com` },
      '{not valid json',
    ];
    for (const body of invalidBodies) {
      const res = await worker.fetch(await adminPost('/admin/invitees/add', body), env);
      assert.equal(res.status, 400, `expected 400 for body ${JSON.stringify(body)}`);
      assertAdminHeaders(res);
      assertNoTokenLeak(await res.text());
    }
    assert.equal(cfCalls.length, 0, 'invalid email must not call Cloudflare API');
  });

  // Duplicate email (case-insensitive) -> 409 and no PUT.
  await withMockFetch(() => cfOk(samplePolicy()), async (cfCalls) => {
    const res = await worker.fetch(await adminPost('/admin/invitees/add', { email: '  GUEST@EXAMPLE.COM  ' }), env);
    assert.equal(res.status, 409);
    assertAdminHeaders(res);
    assertNoTokenLeak(await res.text());
    assert.equal(cfCalls.length, 1);
    assert.equal(cfCalls[0].method, 'GET');
  });

  // 49 emails + non-email rule -> adding 50th succeeds; 50 emails -> adding 51st returns 409 without PUT.
  const makeEmails = (n) => Array.from({ length: n }, (_, i) => ({ email: { email: `user${i}@example.com` } }));
  const policy49 = samplePolicy({ include: [{ ip: { ip: '203.0.113.1/32' } }, ...makeEmails(49)] });
  await withMockFetch((call) => {
    if (call.method === 'GET') return cfOk(policy49);
    return cfOk({ ...policy49, include: JSON.parse(call.body).include });
  }, async (cfCalls) => {
    const res = await worker.fetch(await adminPost('/admin/invitees/add', { email: 'user49@example.com' }), env);
    assert.equal(res.status, 200);
    const data = await res.json();
    assert.equal(data.count, 50);
    assert.equal(cfCalls.length, 2);
    assert.equal(cfCalls[1].method, 'PUT');
  });

  const policy50 = samplePolicy({ include: makeEmails(50) });
  await withMockFetch(() => cfOk(policy50), async (cfCalls) => {
    const res = await worker.fetch(await adminPost('/admin/invitees/add', { email: 'user50@example.com' }), env);
    assert.equal(res.status, 409);
    assertAdminHeaders(res);
    assertNoTokenLeak(await res.text());
    assert.equal(cfCalls.length, 1);
    assert.equal(cfCalls[0].method, 'GET');
  });
});

test('POST /admin/invitees/remove: confirm mismatch -> 400, admin -> 409, not found -> 404, last email -> 409, valid remove -> PUT without target', async () => {
  const { env } = baseEnv();

  // Confirm mismatch, invalid email, and admin removal all reject before any Cloudflare API call.
  await withMockFetch(null, async (cfCalls) => {
    for (const [body, expected] of [
      [{ email: 'guest@example.com', confirm: 'other@example.com' }, 400],
      [{ email: 'guest@example.com' }, 400],
      [{ email: '   ', confirm: '   ' }, 400],
      [{ email: 123, confirm: 123 }, 400],
      [{ email: 'a'.repeat(255), confirm: 'a'.repeat(255) }, 400],
      [{ email: 'admin@example.com', confirm: 'admin@example.com' }, 409],
      [{ email: 'ADMIN@EXAMPLE.COM', confirm: '  admin@example.com ' }, 409],
    ]) {
      const res = await worker.fetch(await adminPost('/admin/invitees/remove', body), env);
      assert.equal(res.status, expected, `remove ${JSON.stringify(body)} -> ${expected}`);
      assertAdminHeaders(res);
      assertNoTokenLeak(await res.text());
    }
    assert.equal(cfCalls.length, 0, 'early remove validation must not call Cloudflare API');
  });

  // Not found in include (even if present in exclude) -> 404 and no PUT.
  await withMockFetch(() => cfOk(samplePolicy()), async (cfCalls) => {
    for (const target of ['missing@example.com', 'blocked@example.com', 'bad-email']) {
      const res = await worker.fetch(await adminPost('/admin/invitees/remove', { email: target, confirm: target }), env);
      assert.equal(res.status, 404);
      assertAdminHeaders(res);
      assertNoTokenLeak(await res.text());
    }
    assert.equal(cfCalls.length, 3);
    assert.ok(cfCalls.every((c) => c.method === 'GET'), 'not-found remove must never PUT');
  });

  // Deleting the last remaining email rule in include (even when non-email rules remain) -> 409 and no PUT.
  const onlyOneEmailPolicy = samplePolicy({
    include: [
      { ip: { ip: '203.0.113.10/32' } },
      { email: { email: 'only@example.com' } },
    ],
  });
  await withMockFetch(() => cfOk(onlyOneEmailPolicy), async (cfCalls) => {
    const res = await worker.fetch(
      await adminPost('/admin/invitees/remove', { email: 'only@example.com', confirm: 'only@example.com' }),
      env,
    );
    assert.equal(res.status, 409);
    assertAdminHeaders(res);
    assertNoTokenLeak(await res.text());
    assert.equal(cfCalls.length, 1);
    assert.equal(cfCalls[0].method, 'GET');
  });

  // Normal removal -> GET then PUT without target email, preserving all other rules and writable fields.
  const initial = samplePolicy({
    include: [
      { email: { email: 'admin@example.com' } },
      { ip: { ip: '203.0.113.10/32' } },
      { email: { email: 'guest@example.com' } },
      { email: { email: 'second@example.com' } },
    ],
  });
  await withMockFetch((call) => {
    if (call.method === 'GET') return cfOk(initial);
    const sent = JSON.parse(call.body);
    return cfOk({ ...initial, ...sent, include: [...sent.include].reverse() });
  }, async (cfCalls) => {
    const res = await worker.fetch(
      await adminPost('/admin/invitees/remove', { email: 'guest@example.com', confirm: '  GUEST@Example.COM  ' }),
      env,
    );
    assert.equal(res.status, 200);
    assertAdminHeaders(res);
    const data = await res.json();
    // Response must reflect the upstream PUT response order, not the locally sent order.
    assert.deepEqual(data, {
      invitees: [
        { email: 'second@example.com', isAdmin: false },
        { email: 'admin@example.com', isAdmin: true },
      ],
      count: 2,
    });
    assert.equal(cfCalls.length, 2);
    assert.equal(cfCalls[0].method, 'GET');
    assert.equal(cfCalls[1].method, 'PUT');
    assert.equal(cfCalls[1].url, POLICY_URL);
    assert.equal(cfCalls[1].headers.get('Authorization'), `Bearer ${API_TOKEN}`);
    const putBody = JSON.parse(cfCalls[1].body);
    assert.deepEqual(putBody.include, [
      { email: { email: 'admin@example.com' } },
      { ip: { ip: '203.0.113.10/32' } },
      { email: { email: 'second@example.com' } },
    ]);
    assert.deepEqual(putBody.require, initial.require);
    assert.deepEqual(putBody.exclude, initial.exclude);
    assert.equal(putBody.name, initial.name);
    assert.equal(putBody.decision, initial.decision);
    assert.equal(Object.hasOwn(putBody, 'id'), false);
    assert.equal(Object.hasOwn(putBody, 'mfa_config'), false);
  });
});

test('remove accepts an existing address outside the add-email syntax', async () => {
  const { env } = baseEnv();
  const original = samplePolicy();
  const include = [...original.include, { email: { email: 'User!Tag@example.com' } }];
  await withMockFetch((call) => cfOk(call.method === 'GET' ? { ...original, include } : JSON.parse(call.body)), async (calls) => {
    const res = await worker.fetch(await adminPost('/admin/invitees/remove', {
      email: '  user!tag@example.com ', confirm: 'USER!TAG@example.com',
    }), env);
    assert.equal(res.status, 200);
    assert.deepEqual(calls.map((call) => call.method), ['GET', 'PUT']);
    assert.deepEqual(JSON.parse(calls[1].body).include, original.include);
  });
});

test('CSRF protection: missing/cross-origin Origin, non-JSON Content-Type, missing/wrong/other-JWT X-CSRF-Token -> 403 without calling API', async () => {
  const { env } = baseEnv();
  const otherJwtCsrf = await csrfTokenFor(tokens.adminOtherSession);
  await withMockFetch(null, async (cfCalls) => {
    for (const path of ['/admin/invitees/add', '/admin/invitees/remove']) {
      const payload = path.endsWith('/add')
        ? { email: 'new@example.com' }
        : { email: 'guest@example.com', confirm: 'guest@example.com' };
      const missingContentTypeReq = await adminPost(path, payload, { contentType: null });
      assert.equal(missingContentTypeReq.headers.has('Content-Type'), false, `${path}: Content-Type header must be absent`);
      assert.equal(missingContentTypeReq.headers.get('Content-Type'), null);
      const badRequests = [
        ['missing Origin', await adminPost(path, payload, { origin: null })],
        ['cross-site Origin', await adminPost(path, payload, { origin: 'https://evil.example' })],
        ['wrong scheme Origin', await adminPost(path, payload, { origin: 'http://tv.example' })],
        ['wrong port Origin', await adminPost(path, payload, { origin: 'https://tv.example:8443' })],
        ['missing Content-Type', missingContentTypeReq],
        ['text/plain Content-Type', await adminPost(path, payload, { contentType: 'text/plain' })],
        ['form Content-Type', await adminPost(path, payload, { contentType: 'application/x-www-form-urlencoded' })],
        ['missing X-CSRF-Token', await adminPost(path, payload, { csrf: null })],
        ['wrong X-CSRF-Token', await adminPost(path, payload, { csrf: 'not-valid-csrf' })],
        ['CSRF token from another JWT', await adminPost(path, payload, { csrf: otherJwtCsrf })],
      ];
      for (const [label, req] of badRequests) {
        const res = await worker.fetch(req, env);
        assert.equal(res.status, 403, `${path} ${label}: expected 403`);
        assertAdminHeaders(res);
        assertNoTokenLeak(await res.text());
      }
    }
    assert.equal(cfCalls.length, 0, 'CSRF-rejected POSTs must never call Cloudflare API');
  });
});

test('Cloudflare API failures (GET and PUT): non-2xx, success:false, malformed structure, network throw, and timeout -> 502 with no token or email leak', async () => {
  const { env } = baseEnv();
  const leakPayload = `token=${API_TOKEN} private=secret@example.com`;
  const failureHandlers = [
    ['HTTP 302 with Location', () => new Response(leakPayload, {
      status: 302, headers: { Location: 'https://example.com/secret@example.com' },
    })],
    ['opaque redirect', () => ({ type: 'opaqueredirect', status: 0, ok: false })],
    ['status zero', () => Response.error()],
    ['HTTP 500 with valid success:true policy', () => Response.json({ success: true, errors: [], messages: [leakPayload], result: samplePolicy() }, { status: 500 })],
    ['HTTP 500', () => new Response(leakPayload, { status: 500 })],
    ['HTTP 401', () => Response.json({ success: false, errors: [{ message: leakPayload }] }, { status: 401 })],
    ['success:false with 200', () => Response.json({ success: false, errors: [{ message: leakPayload }], result: samplePolicy() })],
    ['non-JSON body', () => new Response(`<html>${leakPayload}</html>`, { status: 200, headers: { 'Content-Type': 'text/html' } })],
    ['null result', () => Response.json({ success: true, result: null })],
    ['empty policy name', () => cfOk(samplePolicy({ name: '' }))],
    ['non-allow decision', () => cfOk(samplePolicy({ decision: 'deny' }))],
    ['non-array include', () => cfOk(samplePolicy({ include: 'bad' }))],
    ['invalid empty email rule', () => cfOk(samplePolicy({ include: [{ email: { email: '' } }] }))],
    ['invalid multi-key rule', () => cfOk(samplePolicy({ include: [{ email: { email: 'admin@example.com' }, ip: { ip: '203.0.113.1/32' } }] }))],
    ['network error', () => { throw new Error(`connect ECONNRESET ${leakPayload}`); }],
    ['timeout error', () => { throw new DOMException(`timeout ${leakPayload}`, 'TimeoutError'); }],
  ];

  // GET failures on /admin/invitees/list
  for (const [label, handler] of failureHandlers) {
    await withMockFetch(handler, async () => {
      const res = await worker.fetch(
        new Request(`${ORIGIN}/admin/invitees/list`, { headers: { 'Cf-Access-Jwt-Assertion': tokens.admin } }),
        env,
      );
      assert.equal(res.status, 502, `GET ${label}: expected 502`);
      assert.equal(res.headers.has('Location'), false);
      assertNoSecretOrEmailLeak(JSON.stringify([...res.headers]));
      assertAdminHeaders(res);
      assertNoSecretOrEmailLeak(await res.text());
    });
  }

  // PUT failures on /admin/invitees/add (GET succeeds, PUT fails)
  for (const [label, handler] of failureHandlers) {
    await withMockFetch((call) => {
      if (call.method === 'GET') return cfOk(samplePolicy());
      return handler(call);
    }, async (cfCalls) => {
      const res = await worker.fetch(await adminPost('/admin/invitees/add', { email: 'new@example.com' }), env);
      assert.equal(res.status, 502, `PUT ${label}: expected 502`);
      assert.equal(res.headers.has('Location'), false);
      assertNoSecretOrEmailLeak(JSON.stringify([...res.headers]));
      assertAdminHeaders(res);
      assertNoSecretOrEmailLeak(await res.text());
      assert.equal(cfCalls.length, 2);
      assert.equal(cfCalls[1].method, 'PUT');
    });
  }

  // Controlled AbortSignal timeout propagation on hanging fetch
  const realTimeout = AbortSignal.timeout;
  const controller = new AbortController();
  let requestedTimeoutMs = null;
  let seenSignal = null;
  let abortEventFired = false;
  AbortSignal.timeout = (ms) => {
    requestedTimeoutMs = ms;
    return controller.signal;
  };
  try {
    await withMockFetch((call) => new Promise((_resolve, reject) => {
      seenSignal = call.signal;
      if (call.signal === controller.signal) {
        call.signal.addEventListener('abort', () => {
          abortEventFired = true;
          reject(call.signal.reason);
        }, { once: true });
        queueMicrotask(() => controller.abort(new DOMException(`timeout ${leakPayload}`, 'TimeoutError')));
      } else {
        reject(new Error('unexpected or missing AbortSignal'));
      }
    }), async (cfCalls) => {
      const res = await worker.fetch(
        new Request(`${ORIGIN}/admin/invitees/list`, { headers: { 'Cf-Access-Jwt-Assertion': tokens.admin } }),
        env,
      );
      assert.equal(res.status, 502);
      assertAdminHeaders(res);
      assertNoSecretOrEmailLeak(await res.text());
      assert.equal(cfCalls.length, 1);
      assert.ok(typeof requestedTimeoutMs === 'number' && requestedTimeoutMs > 0, 'must configure a positive timeout');
      assert.strictEqual(seenSignal, controller.signal, 'requestPolicy must pass the signal from AbortSignal.timeout to fetch');
      assert.equal(abortEventFired, true, 'abort event must fire on the signal passed to fetch');
      assert.equal(controller.signal.aborted, true, 'AbortController signal must be aborted');
    });
  } finally {
    AbortSignal.timeout = realTimeout;
  }
});

test('admin HTML page CSP/headers, unknown admin paths (404), and unsupported HTTP methods (405)', async () => {
  const { env } = baseEnv();
  await withMockFetch(null, async (cfCalls) => {
    const r1 = await worker.fetch(
      new Request(`${ORIGIN}/admin/invitees`, { headers: { 'Cf-Access-Jwt-Assertion': tokens.admin } }),
      env,
    );
    assert.equal(r1.status, 200);
    assertAdminHeaders(r1);
    assert.ok((r1.headers.get('Content-Type') || '').startsWith('text/html'));
    const csp1 = r1.headers.get('Content-Security-Policy') || '';
    const nonceMatch1 = csp1.match(/script-src 'nonce-([a-f0-9]+)'/);
    assert.ok(nonceMatch1, 'CSP must include script-src nonce');
    assert.ok(csp1.includes(`style-src 'nonce-${nonceMatch1[1]}'`), 'CSP must include matching style-src nonce');
    assert.ok(csp1.includes("default-src 'none'"));
    assert.ok(csp1.includes("frame-ancestors 'none'"));
    assert.ok(csp1.includes("form-action 'none'"));
    assert.ok(csp1.includes("base-uri 'none'"));
    assert.ok(csp1.includes("connect-src 'self'"));

    const html1 = await r1.text();
    assert.ok(html1.includes(`<style nonce="${nonceMatch1[1]}">`));
    assert.ok(html1.includes(`<script nonce="${nonceMatch1[1]}">`));
    assert.ok(html1.includes('<dialog id="confirm-dialog"'));
    assert.ok(!html1.includes('role="dialog"') && !html1.includes('aria-modal'));
    assert.ok(html1.includes('name="preset"') && html1.includes('value="zh-Hant"') && html1.includes('value="vi"'));
    assertNoSecretOrEmailLeak(html1);
    assert.doesNotMatch(html1, /innerHTML/i);

    const r2 = await worker.fetch(
      new Request(`${ORIGIN}/admin/invitees`, { headers: { 'Cf-Access-Jwt-Assertion': tokens.admin } }),
      env,
    );
    const nonceMatch2 = (r2.headers.get('Content-Security-Policy') || '').match(/script-src 'nonce-([a-f0-9]+)'/);
    assert.ok(nonceMatch2 && nonceMatch2[1] !== nonceMatch1[1], 'CSP nonce should be fresh per request');

    const headPage = await worker.fetch(
      new Request(`${ORIGIN}/admin/invitees`, { method: 'HEAD', headers: { 'Cf-Access-Jwt-Assertion': tokens.admin } }),
      env,
    );
    assert.equal(headPage.status, 200);
    assertAdminHeaders(headPage);
    assert.ok(headPage.headers.get('Content-Security-Policy'));
    assert.equal(await headPage.text(), '');

    // Unsupported methods -> 405
    const methodCases = [
      [new Request(`${ORIGIN}/admin/invitees/list`, { method: 'PUT', headers: { 'Cf-Access-Jwt-Assertion': tokens.admin } }), 'GET, HEAD'],
      [new Request(`${ORIGIN}/admin/invitees/add`, { method: 'DELETE', headers: { 'Cf-Access-Jwt-Assertion': tokens.admin } }), 'POST'],
      [new Request(`${ORIGIN}/admin/invitees`, { method: 'PATCH', headers: { 'Cf-Access-Jwt-Assertion': tokens.admin } }), 'GET, HEAD'],
      [new Request(`${ORIGIN}/admin/invitees/add`, { method: 'GET', headers: { 'Cf-Access-Jwt-Assertion': tokens.admin } }), 'POST'],
      [new Request(`${ORIGIN}/admin/invitees/remove`, { method: 'GET', headers: { 'Cf-Access-Jwt-Assertion': tokens.admin } }), 'POST'],
      [await adminPost('/admin/invitees/list', {}), 'GET, HEAD'],
      [await adminPost('/admin/invitees', {}), 'GET, HEAD'],
    ];
    for (const [req, expectedAllow] of methodCases) {
      const res = await worker.fetch(req, env);
      assert.equal(res.status, 405, `${req.method} ${new URL(req.url).pathname}: expected 405`);
      assert.equal(res.headers.get('Allow'), expectedAllow);
      assertAdminHeaders(res);
    }

    for (const path of ['/admin', '/admin/']) {
      for (const method of ['GET', 'HEAD']) {
        const res = await worker.fetch(new Request(ORIGIN + path, {
          method, headers: { 'Cf-Access-Jwt-Assertion': tokens.admin },
        }), env);
        assert.equal(res.status, 302);
        assert.equal(res.headers.get('Location'), '/admin/invitees');
        assertAdminHeaders(res);
      }
    }

    // Unknown /admin paths -> 404
    for (const path of ['/admin/unknown', '/admin/nonexistent']) {
      const res = await worker.fetch(
        new Request(`${ORIGIN}${path}`, { headers: { 'Cf-Access-Jwt-Assertion': tokens.admin } }),
        env,
      );
      assert.equal(res.status, 404, `GET ${path}: expected 404`);
      assertAdminHeaders(res);
    }

    assert.equal(cfCalls.length, 0);
  });
});

test('regression: /private/* rejects admin-AUD JWT and accepts private-AUD JWT; public paths remain accessible', async () => {
  const { env, assetCalls } = baseEnv();
  await withMockFetch(null, async (cfCalls) => {
    const adminOnPrivate = await worker.fetch(
      new Request(`${ORIGIN}/private/data/index.json`, { headers: { 'Cf-Access-Jwt-Assertion': tokens.admin } }),
      env,
    );
    assert.equal(adminOnPrivate.status, 403, 'admin-AUD JWT must not access /private/*');
    assert.equal(assetCalls(), 0);

    const privOk = await worker.fetch(
      new Request(`${ORIGIN}/private/data/index.json`, { headers: { 'Cf-Access-Jwt-Assertion': tokens.privateAud } }),
      env,
    );
    assert.equal(privOk.status, 200);
    assert.equal(await privOk.text(), 'public-asset');
    assert.equal(privOk.headers.get('Cache-Control'), 'private, max-age=3600');
    assert.equal(privOk.headers.get('X-Robots-Tag'), 'noindex');
    assert.equal(assetCalls(), 1);

    const pub = await worker.fetch(new Request(`${ORIGIN}/`), env);
    assert.equal(pub.status, 200);
    assert.equal(await pub.text(), 'public-asset');
    assert.equal(assetCalls(), 2);

    assert.equal(cfCalls.length, 0);
  });
});

test('invitees helpers: listInvitees, applyAdd, applyRemove, buildPolicyUpdate, csrfTokenFor', async () => {
  const include = [{ email: { email: 'admin@example.com' } }, { ip: { ip: '203.0.113.10/32' } }];
  const added = applyAdd(include, '  User@Example.COM ');
  assert.equal(include.length, 2, 'applyAdd must not mutate input');
  assert.deepEqual(added, [...include, { email: { email: 'user@example.com' } }]);

  const removed = applyRemove(added, 'user@example.com', 'USER@example.com', 'admin@example.com');
  assert.deepEqual(removed, include);
  assert.deepEqual(listInvitees(added, 'ADMIN@example.com'), {
    invitees: [
      { email: 'admin@example.com', isAdmin: true },
      { email: 'user@example.com', isAdmin: false },
    ],
    count: 2,
  });

  const policy = samplePolicy({
    approval_required: false,
    purpose_justification_prompt: '',
    mfa_config: null,
    connection_rules: undefined,
  });
  const update = buildPolicyUpdate(policy, added);
  assert.equal(update.approval_required, false);
  assert.equal(update.purpose_justification_prompt, '');
  assert.equal(Object.hasOwn(update, 'mfa_config'), false);
  assert.equal(Object.hasOwn(update, 'connection_rules'), false);
  assert.equal(Object.hasOwn(update, 'id'), false);
  assert.equal(Object.hasOwn(update, 'app_count'), false);

  const t1 = await csrfTokenFor('jwt-one');
  const t2 = await csrfTokenFor('jwt-two');
  assert.match(t1, /^[A-Za-z0-9_-]+$/);
  assert.equal(t1, await csrfTokenFor('jwt-one'));
  assert.notEqual(t1, t2);
});
