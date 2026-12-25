// Static site + defence-in-depth for /private/*: Cloudflare Access protects the path at the edge,
// and this Worker re-checks the Access JWT so private assets never leak through another hostname.
import { prepareAdd, prepareRemove, buildPolicyUpdate, csrfTokenFor, InviteeError, listInvitees, normalizeEmail, requestPolicy } from "./invitees.js";
import { inviteesPage } from "./invitees-page.js";
export { applyAdd, applyRemove, buildPolicyUpdate, csrfTokenFor, normalizeEmail } from "./invitees.js";

let jwksCache = { at: 0, team: "", keys: [] };
const JWKS_TTL_MS = 3600_000;
const JWKS_MIN_REFRESH_MS = 60_000; // an unknown kid forces a refetch, at most once a minute

const b64urlToBytes = (s) => Uint8Array.from(atob(s.replace(/-/g, "+").replace(/_/g, "/").padEnd(Math.ceil(s.length / 4) * 4, "=")), (c) => c.charCodeAt(0));
const decodeJson = (s) => JSON.parse(new TextDecoder().decode(b64urlToBytes(s)));

// refresh=true (unknown kid, e.g. after an Access key rotation) refetches unless the cache is < 1 min old.
export async function keys(team, { refresh = false, now = Date.now(), fetchImpl = fetch } = {}) {
  const age = now - jwksCache.at;
  const fresh = jwksCache.team === team && jwksCache.keys.length > 0;
  if (fresh && age < (refresh ? JWKS_MIN_REFRESH_MS : JWKS_TTL_MS)) return jwksCache.keys;
  const r = await fetchImpl(`${team}/cdn-cgi/access/certs`);
  if (!r.ok) throw new Error("certs " + r.status);
  const list = (await r.json()).keys;
  jwksCache = { at: now, team, keys: Array.isArray(list) ? list.filter((k) => k && typeof k.kid === "string" && k.kid) : [] };
  return jwksCache.keys;
}

export function resetJwksCache() { jwksCache = { at: 0, team: "", keys: [] }; }

function tokenFrom(request) {
  const h = request.headers.get("Cf-Access-Jwt-Assertion");
  if (h) return h;
  const m = (request.headers.get("Cookie") || "").match(/(?:^|;\s*)CF_Authorization=([^;]+)/);
  return m ? m[1] : null;
}

// Returns the verified JWT payload, or null. Every check must pass: RS256, aud, iss, exp/nbf, signature.
export async function verifyAccess(token, { team, aud, now = Date.now() / 1000, fetchKeys = keys }) {
  if (!token || !team || !aud) return null;
  const parts = token.split(".");
  if (parts.length !== 3) return null;
  let header, payload;
  try { header = decodeJson(parts[0]); payload = decodeJson(parts[1]); } catch { return null; }
  if (!header || typeof header !== "object" || !payload || typeof payload !== "object") return null;
  if (header.alg !== "RS256" || typeof header.kid !== "string" || !header.kid) return null;
  const auds = Array.isArray(payload.aud) ? payload.aud : [payload.aud];
  if (!auds.includes(aud) || payload.iss !== team) return null;
  if (typeof payload.exp !== "number" || !(payload.exp > now)) return null;
  if (payload.nbf != null && (typeof payload.nbf !== "number" || payload.nbf > now + 60)) return null;
  const find = (list) => (Array.isArray(list) ? list : []).find((k) => k && typeof k.kid === "string" && k.kid === header.kid);
  let jwk = find(await fetchKeys(team));
  if (!jwk) jwk = find(await fetchKeys(team, { refresh: true }));
  if (!jwk) return null;
  const key = await crypto.subtle.importKey("jwk", jwk, { name: "RSASSA-PKCS1-v1_5", hash: "SHA-256" }, false, ["verify"]);
  const ok = await crypto.subtle.verify("RSASSA-PKCS1-v1_5", key, b64urlToBytes(parts[2]), new TextEncoder().encode(parts[0] + "." + parts[1]));
  return ok === true ? payload : null;
}

// Boolean form kept for callers/tests that only need yes/no.
export async function verifyAccessJwt(token, opts) {
  return (await verifyAccess(token, opts)) !== null;
}

// Per-user display defaults from env USER_PREFS (JSON object or JSON string: lowercase email -> prefs).
// Display only, NOT authorization: Access + the JWT check above decide who may read /private/*.
// The response never contains the email.
export const DEFAULT_PREFS = Object.freeze({ visibleLangs: null, hideLangs: Object.freeze(["vi"]), uiLang: "zh", explainLang: "zh", name: null });
const UI_LANGS = ["zh", "zh-Hant", "en", "vi"];
const EXPLAIN_LANGS = ["zh", "en", "vi"];

function parsePrefsMap(raw) {
  if (!raw) return {};
  if (typeof raw === "object") return raw;
  try { const m = JSON.parse(raw); return m && typeof m === "object" && !Array.isArray(m) ? m : {}; } catch { return {}; }
}

export function prefsFor(email, rawMap) {
  const out = { ...DEFAULT_PREFS };
  if (typeof email !== "string" || !email) return out;
  const map = parsePrefsMap(rawMap);
  const want = email.trim().toLowerCase();
  const key = Object.keys(map).find((k) => k.trim().toLowerCase() === want);
  const p = key ? map[key] : null;
  if (!p || typeof p !== "object") return out;
  if (Array.isArray(p.hideLangs)) {
    out.hideLangs = p.hideLangs.filter((x) => typeof x === "string" && /^[a-z]{2,3}$/.test(x));
  }
  if (Array.isArray(p.visibleLangs)) {
    const list = p.visibleLangs.filter((x) => typeof x === "string" && /^[a-z]{2,3}$/.test(x));
    out.visibleLangs = list.length ? list : null;
  }
  if (UI_LANGS.includes(p.uiLang)) out.uiLang = p.uiLang;
  if (EXPLAIN_LANGS.includes(p.explainLang)) out.explainLang = p.explainLang;
  if (typeof p.name === "string" && p.name.trim() && !p.name.includes("@")) out.name = p.name.trim().slice(0, 40);
  return out;
}

const adminHeaders = {
  "X-Content-Type-Options": "nosniff",
  "Cache-Control": "no-store", "X-Robots-Tag": "noindex", "X-Frame-Options": "DENY", "Referrer-Policy": "no-referrer",
};

function adminJson(value, status = 200, headers = {}) {
  return Response.json(value, { status, headers: { ...adminHeaders, ...headers } });
}

const adminMethods = new Map([
  ["/admin", "GET, HEAD"], ["/admin/", "GET, HEAD"],
  ["/admin/invitees", "GET, HEAD"], ["/admin/invitees/list", "GET, HEAD"],
  ["/admin/invitees/add", "POST"], ["/admin/invitees/remove", "POST"],
]);

async function handleAdmin(request, env, url) {
  const config = {};
  for (const key of ["ADMIN_ACCESS_AUD", "ADMIN_EMAIL", "CF_ACCOUNT_ID", "TV_POLICY_ID", "CF_ACCESS_API_TOKEN", "ACCESS_TEAM_DOMAIN"]) {
    config[key] = typeof env[key] === "string" ? env[key].trim() : "";
  }
  if (!Object.values(config).every(Boolean) || config.ADMIN_ACCESS_AUD === env.ACCESS_AUD?.trim()) {
    return adminJson({ error: "not_configured", message: "未配置" }, 503);
  }

  const token = tokenFrom(request);
  const payload = await verifyAccess(token, { team: config.ACCESS_TEAM_DOMAIN, aud: config.ADMIN_ACCESS_AUD }).catch(() => null);
  if (normalizeEmail(payload?.email) !== normalizeEmail(config.ADMIN_EMAIL)) {
    return adminJson({ error: "forbidden", message: "仅管理员可以访问。" }, 403);
  }
  const { method } = request;
  if (method === "POST") {
    const type = request.headers.get("Content-Type")?.split(";")[0].trim().toLowerCase();
    if (type !== "application/json" || request.headers.get("Origin") !== url.origin
        || request.headers.get("X-CSRF-Token") !== await csrfTokenFor(token)) {
      return adminJson({ error: "forbidden", message: "请求验证失败，请刷新管理页。" }, 403);
    }
  }
  const allowed = adminMethods.get(url.pathname);
  if (!["GET", "HEAD", "POST"].includes(method) || (allowed && !allowed.split(", ").includes(method))) {
    return adminJson({ error: "method_not_allowed" }, 405, { Allow: allowed ?? "GET, HEAD, POST" });
  }
  if (!allowed) return adminJson({ error: "not_found" }, 404);
  if (url.pathname === "/admin" || url.pathname === "/admin/") {
    return new Response(null, { status: 302, headers: { ...adminHeaders, Location: "/admin/invitees" } });
  }
  if (url.pathname === "/admin/invitees/list" && method === "HEAD") {
    return new Response(null, { headers: { ...adminHeaders, "Content-Type": "application/json" } });
  }
  if (url.pathname === "/admin/invitees") {
    const nonce = crypto.randomUUID().replaceAll("-", "");
    const csp = `default-src 'none'; script-src 'nonce-${nonce}'; style-src 'nonce-${nonce}'; connect-src 'self'; form-action 'none'; frame-ancestors 'none'; base-uri 'none'`;
    return new Response(inviteesPage(nonce, await csrfTokenFor(token)), {
      headers: { ...adminHeaders, "Content-Type": "text/html; charset=utf-8", "Content-Security-Policy": csp },
    });
  }
  try {
    let changeInclude;
    if (method === "POST") {
      const body = await request.json().catch(() => null);
      changeInclude = url.pathname === "/admin/invitees/add" ? prepareAdd(body?.email)
        : prepareRemove(body?.email, body?.confirm, config.ADMIN_EMAIL);
    }
    let policy = await requestPolicy(config);
    if (changeInclude) {
      const include = changeInclude(policy.include);
      policy = await requestPolicy(config, buildPolicyUpdate(policy, include));
    }
    return adminJson(listInvitees(policy.include, config.ADMIN_EMAIL));
  } catch (err) {
    if (err instanceof InviteeError) return adminJson({ error: err.code, message: err.message || undefined }, err.status);
    return adminJson({ error: "internal_error" }, 500);
  }
}

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    if (url.pathname === "/admin" || url.pathname.startsWith("/admin/")) {
      const res = await handleAdmin(request, env, url);
      return request.method === "HEAD" ? new Response(null, res) : res;
    }
    if (url.pathname.startsWith("/private/") || url.pathname === "/private") {
      let payload = null;
      try { payload = await verifyAccess(tokenFrom(request), { team: env.ACCESS_TEAM_DOMAIN, aud: env.ACCESS_AUD }); } catch { payload = null; }
      if (!payload) return new Response("Forbidden", { status: 403, headers: { "Cache-Control": "no-store" } });
      if (url.pathname === "/private/me.json") {
        if (request.method !== "GET" && request.method !== "HEAD") return new Response("Method Not Allowed", { status: 405, headers: { "Cache-Control": "no-store" } });
        return new Response(JSON.stringify(prefsFor(payload.email, env.USER_PREFS)), {
          headers: { "Content-Type": "application/json; charset=utf-8", "Cache-Control": "no-store", "X-Robots-Tag": "noindex" },
        });
      }
      const res = await env.ASSETS.fetch(request);
      const out = new Response(res.body, res);
      out.headers.set("Cache-Control", "private, max-age=3600");
      out.headers.set("X-Robots-Tag", "noindex");
      return out;
    }
    return env.ASSETS.fetch(request);
  },
};
