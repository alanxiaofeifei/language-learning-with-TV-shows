import test from 'node:test';
import assert from 'node:assert/strict';
import { SHOWS } from '../site/lib/catalog.js';
import { buildShowDays, watchDays, nextShowDay, SHORT_WEEKS, LONG_OUTLINES, SHORT_DAYS } from '../site/lib/show-curriculum.js';

for (const n of [46, 48, 42, 40, 30, 82, 100, 1, 8, 17, 22, 23, 11, 5, 12]) {
  test(`short track for ${n} episodes: 84 days, each episode watched exactly once, in order`, () => {
    const days = buildShowDays(n);
    assert.equal(days.length, SHORT_DAYS);
    assert.deepEqual(days.map((d) => d.day), Array.from({ length: 84 }, (_, i) => i + 1));
    assert.equal(days[0].kind, 'intro');
    assert.ok(days.filter((d) => d.day % 7 === 0).every((d) => d.kind === 'review'));
    assert.deepEqual(watchDays(days).flatMap((d) => d.eps), Array.from({ length: n }, (_, i) => i + 1));
    assert.equal(days.at(-1).week, 12);
    assert.ok(days.every((d) => d.week === Math.ceil(d.day / 7)));
    for (const d of days.filter((x) => x.kind === 'deep')) assert.equal(d.eps.length, 1);
    assert.deepEqual(buildShowDays(n), days, 'deterministic');
  });
}

test('46 vs 48 episodes: deep days fill the gap; next day follows progress', () => {
  const a = buildShowDays(46), b = buildShowDays(48);
  assert.equal(a.filter((d) => d.kind === 'deep').length, 71 - 46);
  assert.equal(b.filter((d) => d.kind === 'deep').length, 71 - 48);
  assert.equal(nextShowDay(a, []).day, 1);
  assert.equal(nextShowDay(a, [1, 2, 3]).day, 4);
  assert.throws(() => buildShowDays(0));
});

test('weekly themes and long outlines exist in zh and vi for multi-show languages', () => {
  for (const lang of ['vi', 'zh', 'en', 'ja', 'fr', 'es', 'yue']) {
    assert.equal(SHORT_WEEKS[lang].length, 12);
    for (const w of SHORT_WEEKS[lang]) for (const ui of ['zh', 'vi']) { assert.equal(w[ui].length, 2); assert.ok(w[ui][0] && w[ui][1]); }
    assert.equal(LONG_OUTLINES[lang][0].status, 'now');
    for (const s of LONG_OUTLINES[lang]) assert.ok(s.goal.zh && s.goal.vi && s.span.zh && s.span.vi);
  }
  for (const lang of ['ja', 'fr']) {
    const [current, followUp] = LONG_OUTLINES[lang];
    assert.equal(SHOWS[current.showId].language, lang);
    assert.equal(followUp.status, 'planned');
    assert.ok(followUp.show && followUp.showVi);
  }
  const es = LONG_OUTLINES.es;
  assert.deepEqual(es.map((s) => s.showId || null), ['la-casa-de-las-flores', 'club-de-cuervos', null]);
  for (const s of es.filter((x) => x.status === 'now')) {
    assert.equal(SHOWS[s.showId].language, 'es');
    assert.equal(SHOWS[s.showId].titleNative, s.show);
  }
  assert.equal(es.at(-1).status, 'planned');
  assert.ok(es.at(-1).show && es.at(-1).showVi);
  assert.equal(new Set(SHORT_WEEKS.es.map((w) => w.zh[0])).size, 12, 'distinct Spanish week themes');
  const yue = LONG_OUTLINES.yue;
  assert.deepEqual(yue.map((s) => s.showId || null), ['kai-xin-su-di', null]);
  assert.deepEqual(yue.map((s) => s.status), ['now', 'planned']);
  assert.equal(SHOWS['kai-xin-su-di'].titleNative, yue[0].show);
  assert.match(yue[0].span.zh, /1–40/); assert.match(yue[1].show, /41–100/); assert.ok(yue[1].showVi);
  assert.equal(new Set(SHORT_WEEKS.yue.map((w) => w.zh[0])).size, 12, 'distinct Cantonese week themes');
  assert.ok(SHORT_WEEKS.yue.some((w) => /粤拼/.test(w.zh.join(''))), 'jyutping is taught');
  const vi = LONG_OUTLINES.vi;
  assert.deepEqual(vi.map((s) => s.showId), ['ve-nha-di-con', 'gao-nep-gao-te'], 'Về nhà đi con core, Gạo nếp gạo tẻ Southern add-on');
  assert.deepEqual(vi.map((s) => s.status), ['now', 'now']);
  for (const s of vi) { assert.equal(SHOWS[s.showId].language, 'vi'); assert.equal(SHOWS[s.showId].titleNative, s.show); }
  assert.match(vi[1].span.zh, /1–30/); assert.match(vi[1].span.zh, /南越/);
  assert.equal(new Set(SHORT_WEEKS.vi.map((w) => w.zh[0])).size, 12, 'distinct Vietnamese week themes');
  const viText = SHORT_WEEKS.vi.map((w) => w.zh.join('')).join('');
  for (const word of ['声调', 'ổng', 'nghen', 'vầy', '量词']) assert.ok(viText.includes(word), 'Southern week themes teach ' + word);
  const zh = LONG_OUTLINES.zh;
  assert.deepEqual(zh.map((s) => s.show), ['欢乐颂 1', '都挺好', '我们与恶的距离']);
  assert.deepEqual(zh.map((s) => s.showId || null), ['huan-le-song', 'dou-ting-hao', null], '欢乐颂 is the zh long-track core');
  assert.deepEqual(zh.map((s) => s.status), ['now', 'now', 'planned']);
  for (const s of zh.filter((x) => x.showId)) assert.equal(SHOWS[s.showId].language, 'zh');
  for (const { show, showId, status } of LONG_OUTLINES.en) {
    assert.equal(SHOWS[showId].titleNative, show);
    assert.equal(status, 'now');
  }
  assert.deepEqual(LONG_OUTLINES.en.map((s) => s.show), ['Friends', 'Seinfeld', 'Desperate Housewives', 'Silicon Valley']);
});

test('Spanish week 1 explains seseo correctly: z and c before e/i are /s/, c before a/o/u stays /k/', () => {
  for (const ui of ['zh', 'vi']) {
    const text = SHORT_WEEKS.es[0][ui][1];
    assert.match(text, /seseo/);
    assert.match(text, /\/s\//);
    assert.match(text, /\/k\/.*casa|casa.*\/k\//);
    assert.doesNotMatch(text, /c、z 都读成 s|c và z đều đọc như s/);
  }
});
