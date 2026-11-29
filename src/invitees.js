export const normalizeEmail = (email) => typeof email === "string" ? email.trim().toLowerCase() : "";

export function maskEmail(email) {
  const value = normalizeEmail(email);
  const parts = value.split("@");
  return parts.length === 2 && parts.every(Boolean) ? parts[0][0] + "***@" + parts[1] : "***";
}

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

export function applyAdd(include, email) {
  email = normalizeEmail(email);
  if (email.length > 254 || !EMAIL.test(email)) throw new InviteeError(400, "invalid_email", "请输入有效邮箱。");
  const emails = include.map(ruleEmail).filter(Boolean);
  if (emails.includes(email)) throw new InviteeError(409, "already_exists", "该邮箱已在名单中。");
  if (emails.length >= 50) throw new InviteeError(409, "invitee_limit", "最多可添加 50 个邮箱。");
  return [...include, { email: { email } }];
}

export function applyRemove(include, email, confirm, adminEmail) {
  email = normalizeEmail(email);
  if (!email || normalizeEmail(confirm) !== email) throw new InviteeError(400, "confirmation_mismatch", "确认邮箱与删除目标不一致。");
  if (email === normalizeEmail(adminEmail)) throw new InviteeError(409, "admin_protected", "管理员邮箱不可删除。");
  const remaining = include.filter((rule) => ruleEmail(rule) !== email);
  if (remaining.length === include.length) throw new InviteeError(404, "email_not_found", "名单中没有该邮箱。");
  if (!remaining.some(ruleEmail)) throw new InviteeError(409, "last_email", "必须至少保留一个邮箱。");
  return remaining;
}

export function listInvitees(include, adminEmail) {
  const admin = normalizeEmail(adminEmail);
  const invitees = include.map(ruleEmail).filter(Boolean).map((email) => ({ email, isAdmin: email === admin }));
  return { invitees, count: invitees.length };
}

// PUT replaces the policy. Copy writable fields only, including explicit false/null values.
const WRITABLE = [
  "name", "decision", "exclude", "require", "session_duration", "approval_groups",
  "approval_required", "isolation_required", "purpose_justification_required",
  "purpose_justification_prompt", "mfa_config", "connection_rules",
];

export function buildPolicyUpdate(policy, include) {
  const update = { include };
  for (const field of WRITABLE) {
    if (Object.hasOwn(policy, field)) update[field] = policy[field];
  }
  return update;
}

const isObject = (value) => value !== null && typeof value === "object" && !Array.isArray(value);
function validRule(rule) {
  if (!isObject(rule) || Object.keys(rule).length !== 1 || !isObject(Object.values(rule)[0])) return false;
  return !Object.hasOwn(rule, "email") || Boolean(ruleEmail(rule));
}

export async function requestPolicy(env, update, fetchImpl = env.__fetch ?? fetch) {
  const url = "https://api.cloudflare.com/client/v4/accounts/" + encodeURIComponent(env.CF_ACCOUNT_ID)
    + "/access/policies/" + encodeURIComponent(env.TV_POLICY_ID);
  const headers = { Authorization: "Bearer " + env.CF_ACCESS_API_TOKEN };
  const options = { headers, method: "GET", redirect: "error", cache: "no-store" };
  if (update) {
    options.method = "PUT";
    headers["Content-Type"] = "application/json";
    options.body = JSON.stringify(update);
  }
  try {
    const res = await fetchImpl(url, options);
    if (!res.ok) throw new Error();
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
