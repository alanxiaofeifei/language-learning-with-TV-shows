import { readerLanguages, defaultToggles, explainOf } from "../site/multi.js";
import { SHOWS } from "../site/lib/catalog.js";
import test from 'node:test';
import assert from 'node:assert/strict';
import { DICT, UI_LANGS, t, setUiLang, pick } from '../site/lib/i18n.js';
import { readFileSync, existsSync } from 'node:fs';
import {
  normalizeMe, effectivePrefs, homeLanguages, fetchMe, DEFAULT_ME,
  parseInviteParams, detectBrowserPrefs, isDefaultServerProfile,
} from '../site/lib/prefs.js';
import { LANGUAGES } from '../site/lib/catalog.js';

test('i18n: zh, zh-Hant, en, and vi have the same non-empty keys and the same placeholders', () => {
  assert.deepEqual(UI_LANGS, ['zh', 'zh-Hant', 'en', 'vi']);
  const zk = Object.keys(DICT.zh).sort();
  for (const lang of UI_LANGS) {
    assert.deepEqual(Object.keys(DICT[lang]).sort(), zk, `keys differ for ${lang}`);
  }
  for (const k of zk) {
    const ph = (s) => (s.match(/\{\w+\}/g) || []).sort();
    const want = ph(DICT.zh[k]);
    for (const l of UI_LANGS) {
      assert.ok(DICT[l][k].trim(), `${l}.${k} empty`);
      assert.deepEqual(ph(DICT[l][k]), want, `placeholders differ for ${l}.${k}`);
    }
  }
  assert.equal(DICT.vi['home.showAll'], 'Hiện tất cả ngôn ngữ');
  assert.equal(DICT.zh['home.showAll'], '显示全部语言');
  assert.equal(DICT.zh['show.watchOwn'], '用你自己的正版来源观看');
  assert.equal(DICT.vi['show.watchOwn'], 'Xem bằng nguồn chính thức của bạn');
});

test('localized VLC and download tutorial pages exist and are non-empty for all 4 UI languages', () => {
  for (const base of ['vlc', 'download']) {
    for (const lang of UI_LANGS) {
      const name = lang === 'zh' ? `${base}.html` : `${base}.${lang}.html`;
      const url = new URL(`../site/${name}`, import.meta.url);
      assert.ok(existsSync(url), `${name} missing`);
      const text = readFileSync(url, 'utf8');
      assert.ok(text.includes('<h1>') && text.length > 300, `${name} looks incomplete`);
    }
  }
});

test('i18n: t() switches language, fills vars, falls back to zh', () => {
  setUiLang('vi'); assert.equal(t('ep.title', { n: 3 }), 'Tập 3'); assert.equal(pick({ zh: '中', vi: 'Việt' }), 'Việt');
  setUiLang('xx'); assert.equal(t('ep.title', { n: 3 }), '第 3 集');
  assert.equal(t('nav.today'), '今天'); assert.equal(pick({ zh: '中' }, 'vi'), '中');
});

test('licensed-distributor and ASR notes exist in both UI languages', () => {
  assert.match(DICT.zh['show.licensedNote'], /正版授权/); assert.match(DICT.zh['show.licensedNote'], /不是出品方/);
  assert.match(DICT.vi['show.licensedNote'], /bản quyền/); assert.match(DICT.vi['show.licensedNote'], /không phải kênh chính thức/);
  assert.match(DICT.zh['ep.noteYoutubeAsr'], /语音识别/); assert.match(DICT.vi['ep.noteYoutubeAsr'], /nhận dạng giọng nói/);
  assert.match(DICT.zh['show.longBlurbZh'], /欢乐颂/);
});

test('text-only transcript note describes original subtitles in both UI languages', () => {
  assert.match(DICT.zh['ep.noteText'], /^原文字幕/);
  assert.match(DICT.vi['ep.noteText'], /^Phụ đề gốc/);
});

test('prefs: defaults, local overrides, visible languages are display-only filtering', () => {
  assert.deepEqual(normalizeMe(null), DEFAULT_ME);
  const linh = normalizeMe({ visibleLangs: ['zh', 'en', 'NOPE'], uiLang: 'vi', explainLang: 'vi', name: 'Linh' });
  assert.deepEqual(linh.visibleLangs, ['zh', 'en']);
  assert.equal(effectivePrefs(linh, {}).uiLang, 'vi');
  assert.equal(effectivePrefs(linh, { uiLang: 'zh' }).uiLang, 'zh');
  assert.deepEqual(homeLanguages(LANGUAGES, effectivePrefs(linh, {})).map((l) => l.id), ['zh', 'en']);
  assert.equal(homeLanguages(LANGUAGES, effectivePrefs(linh, { showAllLangs: true })).length, LANGUAGES.length);
  // Alan / unknown / anonymous: everything, Chinese UI.
  const alan = effectivePrefs(DEFAULT_ME, {});
  assert.equal(alan.uiLang, 'zh'); assert.equal(alan.explainLang, 'zh');
  assert.equal(homeLanguages(LANGUAGES, alan).length, LANGUAGES.length);
});

test('fetchMe falls back to defaults on redirect, 403, non-JSON or network failure', async () => {
  const resp = (o) => async () => o;
  assert.equal((await fetchMe(resp({ type: 'opaqueredirect', ok: false, status: 0 }))).uiLang, 'zh');
  assert.equal((await fetchMe(resp({ type: 'basic', ok: false, status: 403 }))).signedIn, false);
  assert.equal((await fetchMe(resp(new Response('<html>', { headers: { 'content-type': 'text/html' } })))).signedIn, false);
  assert.equal((await fetchMe(async () => { throw new TypeError('offline'); })).uiLang, 'zh');
  const ok = await fetchMe(resp(new Response(JSON.stringify({ uiLang: 'vi', explainLang: 'vi', visibleLangs: ['zh'] }), { headers: { 'content-type': 'application/json' } })));
  assert.equal(ok.uiLang, 'vi'); assert.equal(ok.signedIn, true); assert.deepEqual(ok.visibleLangs, ['zh']);
});

test('reader preferences hide Vietnamese translations and preserve target languages', () => {
  const alan = effectivePrefs();
  const linh = effectivePrefs({ hideLangs: [], explainLang: 'vi' });
  assert.deepEqual(alan.hideLangs, ['vi']);
  assert.deepEqual(linh.hideLangs, []);
  assert.deepEqual(normalizeMe({ hideLangs: ['vi', 'BAD', 5, 'abcd'] }).hideLangs, ['vi']);

  const show = SHOWS.friends;
  assert.deepEqual(readerLanguages(show, alan), ['en', 'zh']);
  assert.deepEqual(readerLanguages(show, linh), ['en', 'zh', 'vi']);
  assert.deepEqual(defaultToggles(show, { ...alan, explainLang: 'vi' }), { en: true, zh: true });
  assert.deepEqual(defaultToggles(show, linh), { en: true, vi: true });
  assert.deepEqual(readerLanguages(SHOWS.lupin, linh, ['fr', 'zh', 'vi']), ['fr', 'zh']);
  for (const id of ['club-de-cuervos', 'la-casa-de-las-flores']) {
    assert.deepEqual(readerLanguages(SHOWS[id], alan, ['es', 'zh', 'vi']), ['es', 'zh']);
    assert.deepEqual(readerLanguages(SHOWS[id], linh, ['es', 'zh', 'vi']), ['es', 'zh']);
    assert.deepEqual(defaultToggles(SHOWS[id], alan), { es: true, zh: true });
    assert.deepEqual(defaultToggles(SHOWS[id], linh), { es: true, zh: true });
  }
  // Linh's profile lists only zh/en, so the Spanish card stays hidden for her (display only, not authorization).
  const linhHome = homeLanguages(LANGUAGES, effectivePrefs({ visibleLangs: ['zh', 'en'], hideLangs: [] }));
  assert.deepEqual(linhHome.map((l) => l.id), ['zh', 'en']);
  assert.ok(homeLanguages(LANGUAGES, alan).some((l) => l.id === 'es'));
  assert.equal(DICT.zh['langname.es'], '西班牙语'); assert.equal(DICT.vi['langname.es'], 'Tây Ban Nha');
  assert.match(DICT.zh['show.longBlurbEs'], /La casa de las flores/);
  assert.deepEqual(readerLanguages(SHOWS['ve-nha-di-con'], alan, ['vi', 'zh']), ['vi', 'zh']);
  // 欢乐颂: Linh sees zh+py+vi+en; Alan's default hides the machine-translated vi.
  const hls = SHOWS['huan-le-song'];
  assert.deepEqual(readerLanguages(hls, linh), ['zh', 'py', 'vi', 'en']);
  assert.deepEqual(readerLanguages(hls, alan), ['zh', 'py', 'en']);

  const card = { meaning_vi: 'vi meaning', explain_vi: 'vi explanation', usage_vi: 'vi usage', explain_zh: 'zh explanation' };
  assert.deepEqual(explainOf(show, card, { ...alan, explainLang: 'vi' }), { meaning: '', explain: 'zh explanation', usage: '' });
  assert.deepEqual(explainOf(show, card, linh), { meaning: 'vi meaning', explain: 'vi explanation', usage: 'vi usage' });
});

test('tutorial links: zh and vi labels, routed inside the multi show', async () => {
  const { tutorialLinks } = await import('../site/multi.js');
  assert.equal(DICT.zh['tutorial.vlc'], 'VLC 怎么用');
  assert.equal(DICT.zh['tutorial.download'], '怎么下载视频');
  assert.equal(DICT.vi['tutorial.vlc'], 'Cách dùng VLC');
  assert.equal(DICT.vi['tutorial.download'], 'Cách tải video');
  setUiLang('vi');
  assert.deepEqual(tutorialLinks(SHOWS.friends), [
    { page: 'vlc', href: '#/en/friends/vlc', label: 'Cách dùng VLC' },
    { page: 'download', href: '#/en/friends/download', label: 'Cách tải video' },
  ]);
  setUiLang('zh');
  assert.deepEqual(tutorialLinks(SHOWS['dou-ting-hao']).map((l) => [l.href, l.label]), [
    ['#/zh/dou-ting-hao/vlc', 'VLC 怎么用'], ['#/zh/dou-ting-hao/download', '怎么下载视频'],
  ]);
});

test('Cantonese show: notes, labels and reader toggles (jp jyutping behaves like py pinyin)', () => {
  for (const ui of UI_LANGS) {
    for (const k of ['show.noteTvb', 'ep.noteYoutubeYue', 'show.longBlurbYue', 'langname.yue', 'langname.jp']) assert.ok(DICT[ui][k], ui + ' ' + k);
  }
  assert.match(DICT.zh['show.noteTvb'], /TVB Anywhere/); assert.match(DICT.zh['show.noteTvb'], /YouTube/);
  assert.match(DICT.zh['ep.noteYoutubeYue'], /语音识别/); assert.match(DICT.zh['ep.noteYoutubeYue'], /官方书面中文/);
  assert.match(DICT.zh['ep.noteYoutubeYue'], /机器翻译/);
  const show = SHOWS['kai-xin-su-di'];
  const alan = effectivePrefs();
  const linh = effectivePrefs({ hideLangs: [], explainLang: 'vi' });
  assert.deepEqual(readerLanguages(show, alan), ['yue', 'jp', 'zh']);
  assert.deepEqual(readerLanguages(show, linh), ['yue', 'jp', 'zh', 'vi']);
  assert.deepEqual(defaultToggles(show, alan), { yue: true, jp: true, zh: true });
  assert.deepEqual(defaultToggles(show, linh), { yue: true, jp: true, vi: true });
  assert.deepEqual(readerLanguages(show, { ...alan, hideLangs: ['vi', 'jp'] }), ['yue', 'zh'], 'jyutping can be hidden like any line');
  assert.deepEqual(readerLanguages(SHOWS['huan-le-song'], alan), ['zh', 'py', 'en'], 'zh shows unchanged');
  const card = { meaning_zh: '好不好', meaning_vi: 'được không', explain_zh: '正反问', explain_vi: 'câu hỏi' };
  assert.equal(explainOf(show, card, alan).meaning, '好不好');
  assert.equal(explainOf(show, card, linh).explain, 'câu hỏi');
  assert.equal(explainOf(show, card, { ...linh, hideLangs: ['vi'] }).explain, '正反问');
});

test('Vietnamese multi show: source/episode notes, vi stays the target line under hideLangs ["vi"]', async () => {
  const { ytNoteKey } = await import('../site/multi.js');
  for (const ui of UI_LANGS) {
    for (const k of ['show.noteVieon', 'ep.noteYoutubeVi', 'show.longBlurbVi', 'langname.vi']) assert.ok(DICT[ui][k], ui + ' ' + k);
    assert.match(DICT[ui]['show.noteVieon'], /VieON/); assert.match(DICT[ui]['show.noteVieon'], /Búp Phê Phim/);
    assert.match(DICT[ui]['show.noteVieon'], /109/); assert.match(DICT[ui]['show.noteVieon'], /1–30/); assert.match(DICT[ui]['show.noteVieon'], /31–109/);
    assert.match(DICT[ui]['home.lede'], /Gạo nếp gạo tẻ/);
  }
  assert.match(DICT.zh['ep.noteYoutubeVi'], /语音识别/); assert.match(DICT.zh['ep.noteYoutubeVi'], /AI 校对/);
  assert.match(DICT.zh['ep.noteYoutubeVi'], /中文是机器翻译/); assert.match(DICT.zh['show.noteVieon'], /付费/);
  assert.match(DICT.vi['ep.noteYoutubeVi'], /bản dịch máy/);
  assert.equal(ytNoteKey(SHOWS['gao-nep-gao-te']), 'ep.noteYoutubeVi');
  assert.equal(ytNoteKey(SHOWS['kai-xin-su-di']), 'ep.noteYoutubeYue');
  assert.equal(ytNoteKey(SHOWS['huan-le-song']), 'ep.noteYoutubeAsr');
  assert.equal(ytNoteKey(SHOWS['dou-ting-hao']), 'ep.noteYoutube');
  const show = SHOWS['gao-nep-gao-te'];
  const alan = effectivePrefs();
  const linh = effectivePrefs({ hideLangs: [], explainLang: 'vi' });
  assert.deepEqual(readerLanguages(show, alan), ['vi', 'zh'], 'hideLangs vi hides translations only, never the target');
  assert.deepEqual(readerLanguages(show, linh), ['vi', 'zh']);
  assert.deepEqual(defaultToggles(show, alan), { vi: true, zh: true });
  assert.deepEqual(readerLanguages(show, { ...alan, hideLangs: ['vi', 'zh'] }), ['vi']);
  const card = { meaning_zh: '吃什么', explain_zh: '南部说法', usage_zh: '例句' };
  assert.deepEqual(explainOf(show, card, alan), { meaning: '吃什么', explain: '南部说法', usage: '例句' });
  assert.deepEqual(explainOf(show, card, linh), { meaning: '吃什么', explain: '南部说法', usage: '例句' }, 'zh-only cards still explain for a vi UI');
  // Linh's visible languages are zh/en, so the Vietnamese card stays hidden for her (display only).
  assert.ok(!homeLanguages(LANGUAGES, effectivePrefs({ visibleLangs: ['zh', 'en'] })).some((l) => l.id === 'vi'));
});

test('invite URL params, browser language auto-detection, self-service vi toggle, and en explainLang', () => {
  assert.deepEqual(
    parseInviteParams('?ui=vi&explain=vi&langs=zh,en,nope&showVi=1', ['zh', 'en', 'vi']),
    {
      patch: { uiLang: 'vi', explainLang: 'vi', visibleLangs: ['zh', 'en'], showAllLangs: false, showViTranslations: true },
      hasParams: true,
    },
  );
  assert.deepEqual(parseInviteParams('?ui=bad&explain=xx&showVi=maybe'), { patch: {}, hasParams: false });
  assert.deepEqual(detectBrowserPrefs(['vi-VN']), { uiLang: 'vi', explainLang: 'vi', showViTranslations: true });
  assert.deepEqual(detectBrowserPrefs(['zh-TW']), { uiLang: 'zh-Hant', explainLang: 'zh' });
  assert.deepEqual(detectBrowserPrefs(['zh-HK']), { uiLang: 'zh-Hant', explainLang: 'zh' });
  assert.deepEqual(detectBrowserPrefs(['zh-CN']), { uiLang: 'zh', explainLang: 'zh' });
  assert.deepEqual(detectBrowserPrefs(['en-US']), { uiLang: 'en', explainLang: 'en' });
  assert.deepEqual(detectBrowserPrefs(['fr-FR']), { uiLang: 'en', explainLang: 'en' });
  assert.deepEqual(detectBrowserPrefs([]), {});
  assert.equal(isDefaultServerProfile(DEFAULT_ME), true);
  assert.equal(isDefaultServerProfile({ ...DEFAULT_ME, name: 'Alan' }), false);
  assert.equal(isDefaultServerProfile({ ...DEFAULT_ME, hideLangs: [] }), false);

  // Self-service unlocking of Vietnamese translations on default profile (hideLangs: ['vi']).
  const unlockedByToggle = effectivePrefs(DEFAULT_ME, { showViTranslations: true });
  assert.deepEqual(unlockedByToggle.hideLangs, []);
  assert.deepEqual(readerLanguages(SHOWS.friends, unlockedByToggle), ['en', 'zh', 'vi']);
  const unlockedByExplain = effectivePrefs(DEFAULT_ME, { explainLang: 'vi' });
  assert.deepEqual(unlockedByExplain.hideLangs, []);
  const reHidden = effectivePrefs({ ...DEFAULT_ME, hideLangs: [] }, { showViTranslations: false });
  assert.deepEqual(reHidden.hideLangs, ['vi']);

  // explainLang: 'en' prefers English meaning/explanation/usage and enables en line toggle.
  const enPrefs = effectivePrefs(DEFAULT_ME, { uiLang: 'en', explainLang: 'en' });
  const zhShow = SHOWS['dou-ting-hao'];
  assert.deepEqual(defaultToggles(zhShow, enPrefs), { zh: true, py: true, en: true });
  assert.deepEqual(
    explainOf(zhShow, { meaning_en: 'All right', meaning_zh: '没问题', explain_zh: '表示同意' }, enPrefs),
    { meaning: 'All right', explain: '表示同意', usage: '' },
  );
  assert.deepEqual(
    explainOf(SHOWS.friends, { meaning_en: 'hang out', explain_en: 'spend time', usage_en: 'Let us hang out.' }, enPrefs),
    { meaning: 'hang out', explain: 'spend time', usage: 'Let us hang out.' },
  );
});
