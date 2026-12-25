import test from 'node:test';
import assert from 'node:assert/strict';
import {
  PROGRESS_FORMAT,
  PROGRESS_VERSION,
  MAX_BACKUP_BYTES,
  isAllowedProgressKey,
  exportProgress,
  parseProgressBackup,
  importProgress,
  currentProgressSummary,
} from '../site/lib/progress.js';

function memoryStorage(initial = {}) {
  const map = new Map(Object.entries(initial));
  return {
    get length() { return map.size; },
    key(i) { return [...map.keys()][i] ?? null; },
    getItem(k) { return map.has(k) ? map.get(k) : null; },
    setItem(k, v) { map.set(String(k), String(v)); },
    removeItem(k) { map.delete(k); },
    dump() { return Object.fromEntries(map.entries()); },
  };
}

test('isAllowedProgressKey allows only known app keys and rejects arbitrary keys', () => {
  assert.equal(isAllowedProgressKey('vndc:v1'), true);
  assert.equal(isAllowedProgressKey('vndc:long:v1'), true);
  assert.equal(isAllowedProgressKey('tv:prefs:v1'), true);
  assert.equal(isAllowedProgressKey('tv:show:dou-ting-hao:v1'), true);
  assert.equal(isAllowedProgressKey('tv:show:kai-xin-su-di:v1'), true);
  assert.equal(isAllowedProgressKey('__proto__'), false);
  assert.equal(isAllowedProgressKey('tv:show:BAD/KEY:v1'), false);
  assert.equal(isAllowedProgressKey('other-app-key'), false);
  assert.equal(isAllowedProgressKey(''), false);
});

test('exportProgress sanitizes records, skips unrelated keys, and builds summary', () => {
  const st = memoryStorage({
    'unrelated': 'keep-me',
    'vndc:v1': JSON.stringify({
      doneDays: [3, 1, 3, 999, -2, 'bad'],
      watched: { 1: true, 2: false, x: true },
      srs: {
        'p01-1': { reps: 2, interval: 6, ease: 2.5, due: 10 },
        'bad-card': { reps: -1, interval: 1, ease: 2.5, due: 1 },
      },
      newToday: { day: 5, n: 4 },
      newLimit: 500,
      track: 'long',
    }),
    'vndc:long:v1': JSON.stringify({ doneWeeks: [2, 1, 2] }),
    'tv:show:friends:v1': JSON.stringify({
      doneDays: [1, 2],
      watched: { 1: 1 },
      srs: { 's01e01-01': { reps: 1, interval: 1, ease: 2.3, due: 6 } },
      toggles: { en: true, vi: false, bad_key: true },
    }),
    'tv:prefs:v1': JSON.stringify({ uiLang: 'vi', explainLang: 'vi', showViTranslations: true, bad: 'x' }),
  });

  const { payload, filename, summary } = exportProgress(st, new Date('2026-12-25T10:00:00Z'));
  assert.equal(payload.format, PROGRESS_FORMAT);
  assert.equal(payload.version, PROGRESS_VERSION);
  assert.equal(payload.exportedAt, '2026-12-25T10:00:00.000Z');
  assert.equal(filename, 'tv-study-progress-2026-12-25.json');
  assert.equal(Object.hasOwn(payload.data, 'unrelated'), false);
  assert.deepEqual(payload.data['vndc:v1'].doneDays, [1, 3]);
  assert.deepEqual(payload.data['vndc:v1'].watched, { 1: true });
  assert.deepEqual(Object.keys(payload.data['vndc:v1'].srs), ['p01-1']);
  assert.equal(payload.data['vndc:v1'].newLimit, 100);
  assert.deepEqual(payload.data['vndc:long:v1'].doneWeeks, [1, 2]);
  assert.deepEqual(payload.data['tv:show:friends:v1'].toggles, { en: true, vi: false });
  assert.deepEqual(payload.data['tv:prefs:v1'], { uiLang: 'vi', explainLang: 'vi', showViTranslations: true });
  assert.deepEqual(summary, {
    showCount: 2,
    doneDays: 4,
    doneWeeks: 2,
    watchedCount: 2,
    srsCards: 2,
    hasPrefs: true,
  });
});

test('parseProgressBackup rejects invalid, oversized, unsupported, empty, and disallowed payloads', () => {
  assert.equal(parseProgressBackup('{not json').error, 'invalid_json');
  assert.equal(parseProgressBackup('x'.repeat(MAX_BACKUP_BYTES + 1)).error, 'too_large');
  assert.equal(parseProgressBackup(JSON.stringify({ format: 'other', version: 1, data: {} })).error, 'invalid_format');
  assert.equal(parseProgressBackup(JSON.stringify({ format: PROGRESS_FORMAT, version: 99, data: {} })).error, 'unsupported_version');
  assert.equal(parseProgressBackup(JSON.stringify({ format: PROGRESS_FORMAT, version: 1, data: { evil: { a: 1 } } })).error, 'empty');

  const protoRaw = `{"format":"${PROGRESS_FORMAT}","version":1,"data":{"__proto__":{"polluted":true},"vndc:long:v1":{"doneWeeks":[1]}}}`;
  const res = parseProgressBackup(protoRaw);
  assert.equal(res.ok, true);
  assert.equal(({}).polluted, undefined);
  assert.deepEqual(Object.keys(res.data), ['vndc:long:v1']);
});

test('importProgress merge mode unions progress, picks newer SRS state, and keeps other shows', () => {
  const st = memoryStorage({
    'other': 'untouched',
    'vndc:v1': JSON.stringify({
      doneDays: [1, 2],
      watched: { 1: true },
      srs: {
        'a': { reps: 3, interval: 10, ease: 2.6, due: 20 },
        'b': { reps: 1, interval: 1, ease: 2.5, due: 5 },
      },
      newToday: { day: 10, n: 2 },
      newLimit: 15,
      track: 'short',
    }),
    'tv:show:lupin:v1': JSON.stringify({ doneDays: [1] }),
  });

  const backup = parseProgressBackup(JSON.stringify({
    format: PROGRESS_FORMAT,
    version: PROGRESS_VERSION,
    data: {
      'vndc:v1': {
        doneDays: [2, 4],
        watched: { 2: true },
        srs: {
          'a': { reps: 2, interval: 5, ease: 2.4, due: 12 }, // older -> lose
          'b': { reps: 1, interval: 3, ease: 2.5, due: 9 },  // same reps, later due -> win
          'c': { reps: 1, interval: 1, ease: 2.5, due: 6 },  // new -> add
        },
        newToday: { day: 10, n: 5 },
        newLimit: 20,
        track: 'long',
      },
      'tv:show:friends:v1': { doneDays: [1, 3], watched: { 1: true }, srs: {} },
    },
  }));

  const out = importProgress(backup, st, { mode: 'merge' });
  assert.equal(out.mode, 'merge');
  assert.equal(st.getItem('other'), 'untouched');
  assert.deepEqual(JSON.parse(st.getItem('tv:show:lupin:v1')).doneDays, [1]);
  const vndc = JSON.parse(st.getItem('vndc:v1'));
  assert.deepEqual(vndc.doneDays, [1, 2, 4]);
  assert.deepEqual(vndc.watched, { 1: true, 2: true });
  assert.equal(vndc.srs.a.reps, 3);
  assert.equal(vndc.srs.b.due, 9);
  assert.equal(vndc.srs.c.due, 6);
  assert.deepEqual(vndc.newToday, { day: 10, n: 5 });
  assert.equal(vndc.newLimit, 20);
  assert.deepEqual(currentProgressSummary(st), {
    showCount: 3,
    doneDays: 6,
    doneWeeks: 0,
    watchedCount: 3,
    srsCards: 3,
    hasPrefs: false,
  });
});

test('importProgress replace mode wipes old allowlisted keys while preserving non-app keys', () => {
  const st = memoryStorage({
    'other': 'untouched',
    'tv:show:lupin:v1': JSON.stringify({ doneDays: [1, 2, 3] }),
    'vndc:v1': JSON.stringify({ doneDays: [1, 2] }),
  });

  const backup = parseProgressBackup(JSON.stringify({
    format: PROGRESS_FORMAT,
    version: PROGRESS_VERSION,
    data: {
      'tv:show:friends:v1': { doneDays: [5], watched: { 1: true }, srs: {} },
    },
  }));

  const out = importProgress(backup, st, { mode: 'replace' });
  assert.equal(out.mode, 'replace');
  assert.equal(st.getItem('other'), 'untouched');
  assert.equal(st.getItem('tv:show:lupin:v1'), null);
  assert.equal(st.getItem('vndc:v1'), null);
  assert.deepEqual(JSON.parse(st.getItem('tv:show:friends:v1')).doneDays, [5]);
  assert.deepEqual(out.summary, {
    showCount: 1,
    doneDays: 1,
    doneWeeks: 0,
    watchedCount: 1,
    srsCards: 0,
    hasPrefs: false,
  });
});
