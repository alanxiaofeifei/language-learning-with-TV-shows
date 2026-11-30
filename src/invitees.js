export const normalizeEmail = (email) => typeof email === "string" ? email.trim().toLowerCase() : "";

export async function csrfTokenFor(jwt) {
  const bytes = new TextEncoder().encode("tv-admin-csrf:" + jwt);
  const digest = await crypto.subtle.digest("SHA-256", bytes);
  return btoa(String.fromCharCode(...new Uint8Array(digest))).replaceAll("+", "-").replaceAll("/", "_").replace(/=+$/, "");
}

export class InviteeError extends Error {
  constructor(status, code, message) {
    super(message);
    this.status = status;
    this.code = code;
  }
}

const ruleEmail = (rule) => normalizeEmail(rule.email?.email);

// Keep the local part unquoted and the domain in DNS label form.
const EMAIL = /^[a-z0-9_%+'-]+(?:\.[a-z0-9_%+'-]+)*@(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}$/;

function validatedEmail(value) {
  const email = normalizeEmail(value);
  if (email.length > 254 || !EMAIL.test(email)) throw new InviteeError(400, "invalid_email", "请输入有效邮箱。");
  return email;
}

// Validate the request now, then apply the change to the freshly fetched rules.
export function prepareAdd(value) {
  const email = validatedEmail(value);
  return (include) => {
    const emails = include.map(ruleEmail).filter(Boolean);
    if (emails.includes(email)) throw new InviteeError(409, "already_exists", "该邮箱已在名单中。");
    if (emails.length >= 50) throw new InviteeError(409, "invitee_limit", "最多可添加 50 个邮箱。");
    return [...include, { email: { email } }];
  };
}

export function prepareRemove(value, confirm, adminEmail) {
  const email = normalizeEmail(value);
  if (!email || email.length > 254) throw new InviteeError(400, "invalid_email", "请输入有效邮箱。");
  if (normalizeEmail(confirm) !== email) throw new InviteeError(400, "confirmation_mismatch", "确认邮箱与删除目标不一致。");
  if (email === normalizeEmail(adminEmail)) throw new InviteeError(409, "admin_protected", "管理员邮箱不可删除。");
  return (include) => {
    const remaining = include.filter((rule) => ruleEmail(rule) !== email);
    if (remaining.length === include.length) throw new InviteeError(404, "email_not_found", "名单中没有该邮箱。");
    if (!remaining.some(ruleEmail)) throw new InviteeError(409, "last_email", "必须至少保留一个邮箱。");
    return remaining;
  };
}

export function applyAdd(include, email) {
  return prepareAdd(email)(include);
}

export function applyRemove(include, email, confirm, adminEmail) {
  return prepareRemove(email, confirm, adminEmail)(include);
}

export function listInvitees(include, adminEmail) {
  const admin = normalizeEmail(adminEmail);
  const invitees = include.map(ruleEmail).filter(Boolean).map((email) => ({ email, isAdmin: email === admin }));
  return { invitees, count: invitees.length };
}

// PUT replaces the policy, including fields introduced after this Worker was deployed.
const READ_ONLY = new Set(["id", "uid", "created_at", "updated_at", "app_count", "reusable", "precedence"]);

export function buildPolicyUpdate(policy, include) {
  const fields = Object.entries(policy).filter(([key, value]) => !READ_ONLY.has(key) && value != null);
  return { ...Object.fromEntries(fields), include };
}

const isObject = (value) => value !== null && typeof value === "object" && !Array.isArray(value);
function validRule(rule) {
  if (!isObject(rule) || Object.keys(rule).length !== 1 || !isObject(Object.values(rule)[0])) return false;
  return !Object.hasOwn(rule, "email") || Boolean(ruleEmail(rule));
}

export async function requestPolicy(env, update) {
  const url = "https://api.cloudflare.com/client/v4/accounts/" + encodeURIComponent(env.CF_ACCOUNT_ID)
    + "/access/policies/" + encodeURIComponent(env.TV_POLICY_ID);
  const headers = { Authorization: "Bearer " + env.CF_ACCESS_API_TOKEN };
  const options = { headers, method: "GET", redirect: "manual", cache: "no-store" };
  if (update) {
    options.method = "PUT";
    headers["Content-Type"] = "application/json";
    options.body = JSON.stringify(update);
  }
  try {
    const res = await fetch(url, { ...options, signal: AbortSignal.timeout(10_000) });
    if (res.type === "opaqueredirect" || res.status === 0 || (res.status >= 300 && res.status < 400) || !res.ok) throw new Error();
    const { success, result } = await res.json();
    if (success !== true || typeof result?.name !== "string" || !result.name || result.decision !== "allow"
        || ![result.include, result.require, result.exclude].every((rules) => Array.isArray(rules) && rules.every(validRule))) {
      throw new Error();
    }
    return result;
  } catch {
    // Upstream error text and exception messages can contain private addresses.
    throw new InviteeError(502, "cloudflare_api_error");
  }
}
