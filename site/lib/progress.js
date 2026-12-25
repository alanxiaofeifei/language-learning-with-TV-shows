// Pure helpers for exporting, validating, merging, and importing browser localStorage progress.
// All functions accept a Storage-like object (or plain mock) so they run cleanly in Node unit tests.

export const PROGRESS_FORMAT = "tv-study-progress";
export const PROGRESS_VERSION = 1;
export const MAX_BACKUP_BYTES = 5 * 1024 * 1024;

const SHOW_KEY_RE = /^tv:show:[a-z0-9-]+:v1$/;
const FIXED_KEYS = new Set(["vndc:v1", "vndc:long:v1", "tv:prefs:v1"]);
const POISON_KEYS = new Set(["__proto__", "constructor", "prototype"]);
const UI_LANGS = new Set(["zh", "zh-Hant", "en", "vi"]);
const EXPLAIN_LANGS = new Set(["zh", "en", "vi"]);
const LANG_CODE_RE = /^[a-z]{2,3}$/;
const DIGITS_RE = /^\d+$/;

function isPlainObject(v) {
  if (!v || typeof v !== "object" || Array.isArray(v)) return false;
  const proto = Object.getPrototypeOf(v);
  return proto === Object.prototype || proto === null;
}

export function isAllowedProgressKey(key) {
  if (typeof key !== "string" || !key) return false;
  return FIXED_KEYS.has(key) || SHOW_KEY_RE.test(key);
}

function storageKeys(storage) {
  if (!storage) return [];
  if (typeof storage.length === "number" && typeof storage.key === "function") {
    const keys = [];
    for (let i = 0; i < storage.length; i++) {
      const k = storage.key(i);
      if (typeof k === "string") keys.push(k);
    }
    return keys;
  }
  if (storage instanceof Map) return [...storage.keys()].filter((k) => typeof k === "string");
  return Object.keys(storage);
}

function storageGet(storage, key) {
  if (!storage) return null;
  if (typeof storage.getItem === "function") return storage.getItem(key);
  if (storage instanceof Map) return storage.get(key) ?? null;
  return Object.hasOwn(storage, key) ? storage[key] : null;
}

function storageSet(storage, key, val) {
  if (!storage) return;
  if (typeof storage.setItem === "function") storage.setItem(key, val);
  else if (storage instanceof Map) storage.set(key, val);
  else storage[key] = val;
}

function storageRemove(storage, key) {
  if (!storage) return;
  if (typeof storage.removeItem === "function") storage.removeItem(key);
  else if (storage instanceof Map) storage.delete(key);
  else delete storage[key];
}

export function listProgressKeys(storage) {
  return [...new Set(storageKeys(storage).filter(isAllowedProgressKey))].sort();
}

function cleanIntList(arr, min = 1, max = 500) {
  if (!Array.isArray(arr)) return [];
  const out = new Set();
  for (const x of arr) {
    if (typeof x === "number" && Number.isInteger(x) && x >= min && x <= max) {
      out.add(x);
    }
  }
  return [...out].sort((a, b) => a - b);
}

function cleanWatched(obj) {
  const out = {};
  if (!isPlainObject(obj)) return out;
  for (const [k, v] of Object.entries(obj)) {
    if (POISON_KEYS.has(k) || !DIGITS_RE.test(k)) continue;
    if (v) out[k] = true;
  }
  return out;
}

function cleanSrs(obj) {
  const out = {};
  if (!isPlainObject(obj)) return out;
  for (const [k, v] of Object.entries(obj)) {
    if (!k || k.length > 120 || POISON_KEYS.has(k) || !isPlainObject(v)) continue;
    const { reps, interval, ease, due } = v;
    if (
      typeof reps !== "number" || !Number.isFinite(reps) || reps < 0 ||
      typeof interval !== "number" || !Number.isFinite(interval) || interval < 0 ||
      typeof ease !== "number" || !Number.isFinite(ease) || ease < 1 ||
      typeof due !== "number" || !Number.isFinite(due) || due < 0
    ) {
      continue;
    }
    out[k] = { reps, interval, ease, due };
  }
  return out;
}

function cleanNewToday(v) {
  if (!isPlainObject(v)) return { day: 0, n: 0 };
  const day = typeof v.day === "number" && Number.isInteger(v.day) && v.day >= 0 ? v.day : 0;
  const n = typeof v.n === "number" && Number.isInteger(v.n) && v.n >= 0 ? v.n : 0;
  return { day, n };
}

function cleanNewLimit(v) {
  if (typeof v !== "number" || !Number.isFinite(v)) return 15;
  return Math.max(1, Math.min(100, Math.round(v)));
}

function cleanToggles(v) {
  if (v === null || v === undefined) return null;
  if (!isPlainObject(v)) return null;
  const out = {};
  for (const [k, val] of Object.entries(v)) {
    if (POISON_KEYS.has(k) || !/^[a-z]{2,8}$/.test(k)) continue;
    out[k] = Boolean(val);
  }
  return Object.keys(out).length ? out : null;
}

export function sanitizeRecord(key, value) {
  if (!isAllowedProgressKey(key) || !isPlainObject(value)) return null;
  if (key === "vndc:long:v1") {
    return { doneWeeks: cleanIntList(value.doneWeeks, 1, 500) };
  }
  if (key === "tv:prefs:v1") {
    const out = {};
    if (UI_LANGS.has(value.uiLang)) out.uiLang = value.uiLang;
    if (EXPLAIN_LANGS.has(value.explainLang)) out.explainLang = value.explainLang;
    if (typeof value.showAllLangs === "boolean") out.showAllLangs = value.showAllLangs;
    if (typeof value.showViTranslations === "boolean") out.showViTranslations = value.showViTranslations;
    if (value.visibleLangs === null) out.visibleLangs = null;
    else if (Array.isArray(value.visibleLangs)) {
      const list = value.visibleLangs.filter((x) => typeof x === "string" && LANG_CODE_RE.test(x));
      if (list.length) out.visibleLangs = [...new Set(list)];
    }
    return out;
  }
  const base = {
    doneDays: cleanIntList(value.doneDays, 1, 500),
    watched: cleanWatched(value.watched),
    srs: cleanSrs(value.srs),
    newToday: cleanNewToday(value.newToday),
    newLimit: cleanNewLimit(value.newLimit),
    track: value.track === "long" ? "long" : "short",
  };
  if (SHOW_KEY_RE.test(key)) {
    base.toggles = cleanToggles(value.toggles);
  }
  return base;
}

function recordHasStudyProgress(rec) {
  if (!rec) return false;
  return Boolean(
    (rec.doneDays && rec.doneDays.length > 0) ||
    (rec.doneWeeks && rec.doneWeeks.length > 0) ||
    (rec.watched && Object.keys(rec.watched).length > 0) ||
    (rec.srs && Object.keys(rec.srs).length > 0)
  );
}

export function summarizeProgress(dataMap) {
  let doneDays = 0;
  let doneWeeks = 0;
  let watchedCount = 0;
  let srsCards = 0;
  let hasPrefs = false;
  let vndcActive = false;
  let multiShowsActive = 0;

  if (isPlainObject(dataMap)) {
    for (const [key, rec] of Object.entries(dataMap)) {
      if (!isAllowedProgressKey(key) || !isPlainObject(rec)) continue;
      if (key === "tv:prefs:v1") {
        if (Object.keys(rec).length > 0) hasPrefs = true;
        continue;
      }
      if (key === "vndc:long:v1") {
        const n = Array.isArray(rec.doneWeeks) ? rec.doneWeeks.length : 0;
        doneWeeks += n;
        if (n > 0) vndcActive = true;
        continue;
      }
      const d = Array.isArray(rec.doneDays) ? rec.doneDays.length : 0;
      const w = isPlainObject(rec.watched) ? Object.values(rec.watched).filter(Boolean).length : 0;
      const s = isPlainObject(rec.srs) ? Object.keys(rec.srs).length : 0;
      doneDays += d;
      watchedCount += w;
      srsCards += s;
      if (key === "vndc:v1") {
        if (recordHasStudyProgress(rec)) vndcActive = true;
      } else if (SHOW_KEY_RE.test(key) && recordHasStudyProgress(rec)) {
        multiShowsActive += 1;
      }
    }
  }

  return {
    showCount: (vndcActive ? 1 : 0) + multiShowsActive,
    doneDays,
    doneWeeks,
    watchedCount,
    srsCards,
    hasPrefs,
  };
}

function readDataMap(storage) {
  const data = {};
  for (const key of listProgressKeys(storage)) {
    const raw = storageGet(storage, key);
    if (typeof raw !== "string" || !raw) continue;
    try {
      const parsed = JSON.parse(raw);
      const clean = sanitizeRecord(key, parsed);
      if (clean) data[key] = clean;
    } catch {
      // Skip malformed local entry instead of breaking export/summary.
    }
  }
  return data;
}

export function currentProgressSummary(storage) {
  return summarizeProgress(readDataMap(storage));
}

export function exportProgress(storage, now = new Date()) {
  const data = readDataMap(storage);
  const stamp = now instanceof Date && !Number.isNaN(now.getTime()) ? now : new Date();
  const payload = {
    format: PROGRESS_FORMAT,
    version: PROGRESS_VERSION,
    exportedAt: stamp.toISOString(),
    data,
  };
  return {
    payload,
    filename: `tv-study-progress-${stamp.toISOString().slice(0, 10)}.json`,
    summary: summarizeProgress(data),
  };
}

function utf8ByteLength(text) {
  return new TextEncoder().encode(text).byteLength;
}

export function parseProgressBackup(rawText) {
  if (typeof rawText !== "string") return { ok: false, error: "invalid_json" };
  if (utf8ByteLength(rawText) > MAX_BACKUP_BYTES) return { ok: false, error: "too_large" };
  let parsed;
  try {
    parsed = JSON.parse(rawText);
  } catch {
    return { ok: false, error: "invalid_json" };
  }
  if (!isPlainObject(parsed) || parsed.format !== PROGRESS_FORMAT || !isPlainObject(parsed.data)) {
    return { ok: false, error: "invalid_format" };
  }
  if (parsed.version !== PROGRESS_VERSION) {
    return { ok: false, error: "unsupported_version" };
  }
  const data = {};
  for (const [key, value] of Object.entries(parsed.data)) {
    if (POISON_KEYS.has(key) || !isAllowedProgressKey(key)) continue;
    const clean = sanitizeRecord(key, value);
    if (clean) data[key] = clean;
  }
  if (!Object.keys(data).length) return { ok: false, error: "empty" };
  return {
    ok: true,
    data,
    exportedAt: typeof parsed.exportedAt === "string" ? parsed.exportedAt : null,
    summary: summarizeProgress(data),
  };
}

function pickBetterSrs(a, b) {
  if (!a) return b;
  if (!b) return a;
  if (b.reps !== a.reps) return b.reps > a.reps ? b : a;
  if (b.due !== a.due) return b.due > a.due ? b : a;
  if (b.interval !== a.interval) return b.interval > a.interval ? b : a;
  return a;
}

export function mergeProgressRecord(key, current, incoming) {
  const cur = sanitizeRecord(key, current);
  const inc = sanitizeRecord(key, incoming);
  if (!cur) return inc;
  if (!inc) return cur;
  if (key === "vndc:long:v1") {
    return { doneWeeks: cleanIntList([...cur.doneWeeks, ...inc.doneWeeks], 1, 500) };
  }
  if (key === "tv:prefs:v1") {
    return { ...cur, ...inc };
  }
  const srs = {};
  for (const id of new Set([...Object.keys(cur.srs), ...Object.keys(inc.srs)])) {
    srs[id] = pickBetterSrs(cur.srs[id], inc.srs[id]);
  }
  const newToday =
    inc.newToday.day > cur.newToday.day
      ? inc.newToday
      : inc.newToday.day < cur.newToday.day
        ? cur.newToday
        : { day: cur.newToday.day, n: Math.max(cur.newToday.n, inc.newToday.n) };
  const merged = {
    doneDays: cleanIntList([...cur.doneDays, ...inc.doneDays], 1, 500),
    watched: { ...cur.watched, ...inc.watched },
    srs,
    newToday,
    newLimit: inc.newLimit ?? cur.newLimit,
    track: inc.track || cur.track,
  };
  if (SHOW_KEY_RE.test(key)) {
    merged.toggles = inc.toggles ?? cur.toggles ?? null;
  }
  return merged;
}

export function importProgress(parsed, storage, { mode = "merge" } = {}) {
  if (!parsed || parsed.ok !== true || !isPlainObject(parsed.data)) {
    throw new Error("invalid backup payload");
  }
  if (mode !== "merge" && mode !== "replace") {
    throw new Error("invalid import mode");
  }
  const existing = mode === "merge" ? readDataMap(storage) : {};
  if (mode === "replace") {
    for (const key of listProgressKeys(storage)) {
      storageRemove(storage, key);
    }
  }
  const writtenKeys = [];
  for (const [key, value] of Object.entries(parsed.data)) {
    if (!isAllowedProgressKey(key)) continue;
    const clean = sanitizeRecord(key, value);
    if (!clean) continue;
    const next = mode === "merge" ? mergeProgressRecord(key, existing[key], clean) : clean;
    storageSet(storage, key, JSON.stringify(next));
    writtenKeys.push(key);
  }
  return {
    mode,
    writtenKeys: writtenKeys.sort(),
    summary: currentProgressSummary(storage),
  };
}
