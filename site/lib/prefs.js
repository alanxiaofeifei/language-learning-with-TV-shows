// Per-user display defaults. The server (/private/me.json, behind Cloudflare Access + Worker JWT check)
// suggests defaults per signed-in user; invite URL params and localStorage overrides win.
// NOTE: visibleLangs is a DISPLAY preference only, not authorization. Anyone who can sign in can open
// every language's pages; access control lives in Cloudflare Access + src/worker.js.

export const DEFAULT_ME = Object.freeze({ visibleLangs: null, hideLangs: Object.freeze(["vi"]), uiLang: "zh", explainLang: "zh", name: null });
export const UI_LANGS = ["zh", "zh-Hant", "en", "vi"];
export const EXPLAIN_LANGS = ["zh", "en", "vi"];
const PREFS_KEY = "tv:prefs:v1";

function filterLangList(raw, allowed = null) {
  if (!Array.isArray(raw)) return null;
  const allowSet = Array.isArray(allowed) ? new Set(allowed) : null;
  const list = raw
    .filter((x) => typeof x === "string")
    .map((x) => x.trim().toLowerCase())
    .filter((x) => /^[a-z]{2,3}$/.test(x) && (!allowSet || allowSet.has(x)));
  return list.length ? [...new Set(list)] : null;
}

export function normalizeMe(raw) {
  const out = { ...DEFAULT_ME };
  if (!raw || typeof raw !== "object") return out;
  if (Array.isArray(raw.hideLangs)) {
    out.hideLangs = raw.hideLangs.filter((x) => typeof x === "string" && /^[a-z]{2,3}$/.test(x));
  }
  if (Array.isArray(raw.visibleLangs)) {
    out.visibleLangs = filterLangList(raw.visibleLangs);
  }
  if (UI_LANGS.includes(raw.uiLang)) out.uiLang = raw.uiLang;
  if (EXPLAIN_LANGS.includes(raw.explainLang)) out.explainLang = raw.explainLang;
  if (typeof raw.name === "string" && raw.name.trim()) out.name = raw.name.trim().slice(0, 40);
  return out;
}

// True when server /private/me.json returned the exact fallback defaults (no custom USER_PREFS entry).
export function isDefaultServerProfile(me) {
  const m = normalizeMe(me);
  return (
    !m.name &&
    m.visibleLangs === null &&
    m.uiLang === "zh" &&
    m.explainLang === "zh" &&
    Array.isArray(m.hideLangs) &&
    m.hideLangs.length === 1 &&
    m.hideLangs[0] === "vi"
  );
}

// me = normalized server defaults; local = { uiLang?, explainLang?, showAllLangs?, showViTranslations?, visibleLangs? }.
export function effectivePrefs(me, local = {}) {
  const m = normalizeMe(me);
  const localUi = UI_LANGS.includes(local.uiLang) ? local.uiLang : null;
  const localExplain = EXPLAIN_LANGS.includes(local.explainLang) ? local.explainLang : null;
  const hideLangs = [...m.hideLangs];
  const wantVi =
    local.showViTranslations === true ||
    localExplain === "vi";
  if (wantVi) {
    const idx = hideLangs.indexOf("vi");
    if (idx >= 0) hideLangs.splice(idx, 1);
  } else if (local.showViTranslations === false && !hideLangs.includes("vi")) {
    hideLangs.push("vi");
  }
  const localVisible = filterLangList(local.visibleLangs);
  return {
    uiLang: localUi || m.uiLang,
    explainLang: localExplain || m.explainLang,
    visibleLangs: m.visibleLangs || localVisible,
    hideLangs,
    showAllLangs: !!local.showAllLangs,
    name: m.name,
  };
}

// Parse optional invite URL query params: ?ui=vi&explain=vi&langs=zh,en&showVi=1
export function parseInviteParams(search, allowedLangs = null) {
  const params = new URLSearchParams(typeof search === "string" ? search : "");
  const patch = {};
  const ui = params.get("ui")?.trim();
  if (ui && UI_LANGS.includes(ui)) patch.uiLang = ui;
  const explain = params.get("explain")?.trim();
  if (explain && EXPLAIN_LANGS.includes(explain)) patch.explainLang = explain;
  const rawLangs = params.get("langs");
  if (rawLangs) {
    const parsed = filterLangList(rawLangs.split(","), allowedLangs);
    if (parsed) {
      patch.visibleLangs = parsed;
      patch.showAllLangs = false;
    }
  }
  const showVi = params.get("showVi")?.trim();
  if (showVi === "1" || showVi === "true") patch.showViTranslations = true;
  else if (showVi === "0" || showVi === "false") patch.showViTranslations = false;
  return { patch, hasParams: Object.keys(patch).length > 0 };
}

// Infer session display defaults from browser navigator.languages (non-persisted fallback).
export function detectBrowserPrefs(languages) {
  const list = Array.isArray(languages) ? languages : (typeof languages === "string" ? [languages] : []);
  const first = list.find((x) => typeof x === "string" && x.trim())?.trim().toLowerCase() || "";
  if (!first) return {};
  if (first === "vi" || first.startsWith("vi-")) {
    return { uiLang: "vi", explainLang: "vi", showViTranslations: true };
  }
  if (
    first.startsWith("zh-hant") ||
    first.startsWith("zh-tw") ||
    first.startsWith("zh-hk") ||
    first.startsWith("zh-mo")
  ) {
    return { uiLang: "zh-Hant", explainLang: "zh" };
  }
  if (first === "zh" || first.startsWith("zh-")) {
    return { uiLang: "zh", explainLang: "zh" };
  }
  return { uiLang: "en", explainLang: "en" };
}

// Which language cards the home page shows. Null visibleLangs (default) = all.
export function homeLanguages(languages, prefs) {
  if (!prefs.visibleLangs || prefs.showAllLangs) return languages;
  const set = new Set(prefs.visibleLangs);
  const mine = languages.filter((l) => set.has(l.id));
  return mine.length ? mine : languages;
}

export function loadLocalPrefs(storage = globalThis.localStorage) {
  try { return JSON.parse(storage?.getItem(PREFS_KEY) || "{}") || {}; } catch { return {}; }
}
export function saveLocalPrefs(p, storage = globalThis.localStorage) {
  try { storage?.setItem(PREFS_KEY, JSON.stringify(p)); } catch { /* private mode */ }
}

// Anonymous visitors get a redirect to the Access login (opaque with redirect: "manual") or 403;
// any failure falls back to defaults so the public home always renders.
export async function fetchMe(fetchImpl = globalThis.fetch) {
  try {
    const r = await fetchImpl("/private/me.json", { credentials: "same-origin", redirect: "manual", cache: "no-store" });
    if (!r || r.type === "opaqueredirect" || !r.ok) return { ...DEFAULT_ME, signedIn: false };
    const ct = r.headers?.get?.("content-type") || "";
    if (!ct.includes("json")) return { ...DEFAULT_ME, signedIn: false };
    return { ...normalizeMe(await r.json()), signedIn: true };
  } catch {
    return { ...DEFAULT_ME, signedIn: false };
  }
}
