import test from 'node:test';
import assert from 'node:assert/strict';
import {
  LANGUAGES, SHOWS, TRACKS, DEFAULT_SHOW,
  languageById, showsForLanguage, href, matchRoute, isComingLanguage, safeDecode, isMultiShow, showDataBase,
} from '../site/lib/catalog.js';

test('catalog: vi, zh, en, fr, ja, es, yue ready', () => {
  assert.deepEqual(LANGUAGES.map((l) => l.id), ['vi', 'zh', 'en', 'fr', 'ja', 'es', 'yue']);
  const ready = LANGUAGES.filter((l) => l.status === 'ready').map((l) => l.id);
  assert.deepEqual(ready, ['vi', 'zh', 'en', 'fr', 'ja', 'es', 'yue']);
  assert.deepEqual(languageById('vi').shows, ['ve-nha-di-con', 'gao-nep-gao-te']);
  assert.deepEqual(languageById('zh').shows, ['dou-ting-hao', 'huan-le-song']);
  assert.deepEqual(languageById('en').shows, ['friends', 'seinfeld', 'silicon-valley', 'desperate-housewives']);
  for (const lang of LANGUAGES.filter((l) => l.status === 'coming')) {
    assert.equal(lang.shows.length, 0);
    assert.equal(isComingLanguage(lang.id), true);
    assert.equal(showsForLanguage(lang.id).length, 0);
    assert.ok(lang.planned.length >= 1, lang.id + ' lists planned picks');
  }
  const titles = (id) => languageById(id).planned.map((p) => p.title).join('|');
  assert.match(titles('fr'), /魁北克/);
  assert.deepEqual(languageById('fr').shows, ['lupin']);
  assert.deepEqual(languageById('ja').shows, ['nigeru-wa-haji']);
  assert.deepEqual(languageById('es').shows, ['club-de-cuervos', 'la-casa-de-las-flores']);
  assert.match(titles('es'), /西班牙本土/);
  assert.doesNotMatch(titles('es'), /Club de Cuervos|La casa de las flores/);
  assert.match(languageById('es').variant, /墨西哥/);
  assert.deepEqual(languageById('yue').shows, ['kai-xin-su-di']);
  assert.doesNotMatch(titles('yue'), /愛·回家之開心速遞/);
  assert.deepEqual(languageById('en').planned, []);
  assert.doesNotMatch(titles('zh'), /欢乐颂/); assert.match(titles('zh'), /我们与恶的距离/);
  assert.deepEqual(languageById('vi').planned, [], 'Gạo nếp gạo tẻ is a real show now');
  assert.equal(SHOWS[DEFAULT_SHOW].language, 'vi');
  assert.equal(SHOWS[DEFAULT_SHOW].dataBase, '/private/data');
  assert.deepEqual(SHOWS[DEFAULT_SHOW].tracks, ['short', 'long']);
  assert.ok(TRACKS.short && TRACKS.long);
});

test('new shows have their own private data base and source types', () => {
  const dtt = SHOWS['dou-ting-hao'], fr = SHOWS.friends;
  assert.equal(dtt.language, 'zh'); assert.equal(dtt.episodes, 46); assert.equal(dtt.source, 'youtube-official');
  assert.equal(dtt.playlist, 'PL2Vcf2jYz5dfh5rHzOEok_gDLJf39MhuO');
  assert.equal(dtt.dataBase, '/private/shows/dou-ting-hao'); assert.equal(showDataBase('x'), '/private/shows/x');
  assert.equal(fr.language, 'en'); assert.equal(fr.source, 'text-only'); assert.equal(fr.episodes, 48);
  assert.equal(fr.dataBase, '/private/shows/friends'); assert.equal(fr.watch.url, 'https://www.hbomax.com/');
  assert.ok(isMultiShow('friends') && isMultiShow('dou-ting-hao') && !isMultiShow('ve-nha-di-con'));
});

test('huan-le-song: youtube-official zh show from a licensed distributor channel, ASR zh', () => {
  const s = SHOWS['huan-le-song'];
  assert.ok(isMultiShow('huan-le-song'));
  assert.equal(s.language, 'zh'); assert.equal(s.source, 'youtube-official'); assert.equal(s.episodes, 42);
  assert.equal(s.year, '2016'); assert.equal(s.titleNative, '欢乐颂'); assert.equal(s.titleEn, 'Ode to Joy');
  assert.equal(s.channel, '大劇獨播MZTV'); assert.ok(s.channelVi);
  assert.equal(s.playlist, 'PLkvG4EWPDB0lfkMGmz15BSt3I6O_8Dmki');
  assert.equal(s.distributor, true, 'licensed-distributor note, not an official production-company upload');
  assert.equal(s.zhAsr, true);
  assert.equal(SHOWS['dou-ting-hao'].distributor, undefined); assert.equal(SHOWS['dou-ting-hao'].zhAsr, undefined);
  assert.deepEqual(s.langs, ['zh', 'py', 'vi', 'en']);
  assert.equal(s.dataBase, '/private/shows/huan-le-song'); assert.equal(s.publicBase, '/shows/huan-le-song');
  assert.deepEqual(s.tracks, ['short', 'long']);
  for (const [hash, page] of [['#/zh/huan-le-song', 'show'], ['#/zh/huan-le-song/long', 'track'], ['#/zh/huan-le-song/ep/42', 'ep'],
    ['#/zh/huan-le-song/short/day/84', 'day'], ['#/zh/huan-le-song/vlc', 'vlc']]) {
    const r = matchRoute(hash); assert.equal(r.page, page, hash); assert.equal(r.show, 'huan-le-song');
  }
  assert.equal(matchRoute('#/en/huan-le-song').page, 'notfound');
});

for (const [id, count, year] of [
  ['seinfeld', 17, '1990–1993 · S01–S02'],
  ['silicon-valley', 8, '2014 · S01'],
  ['desperate-housewives', 23, '2004–2005 · S01'],
]) {
  test(`${id} has text-only English routes for both tracks`, () => {
    const show = SHOWS[id];
    assert.ok(isMultiShow(id));
    assert.equal(show.language, 'en');
    assert.equal(show.source, 'text-only');
    assert.equal(show.watch, null);
    assert.equal(show.year, year);
    assert.equal(show.episodes, count);
    assert.equal(show.dataBase, `/private/shows/${id}`);
    assert.equal(show.publicBase, `/shows/${id}`);
    assert.deepEqual(show.tracks, ['short', 'long']);
    for (const track of show.tracks) {
      const route = matchRoute(href({ page: 'track', lang: 'en', show: id, track }));
      assert.equal(route.page, 'track');
      assert.equal(route.show, id);
      assert.equal(route.track, track);
    }
    const route = matchRoute(href({ page: 'ep', lang: 'en', show: id, ep: count }));
    assert.equal(route.page, 'ep');
    assert.equal(route.ep, count);
  });
}

for (const [id, count, year, zh] of [
  ['club-de-cuervos', 12, '2019 · S04', '乌鸦俱乐部'],
  ['la-casa-de-las-flores', 22, '2018–2019 · S01–S02', '花之家'],
]) {
  test(`${id} is a text-only Spanish show with zh as the only translation`, () => {
    const show = SHOWS[id];
    assert.ok(isMultiShow(id));
    assert.equal(show.language, 'es');
    assert.equal(show.source, 'text-only');
    assert.equal(show.watch, null);
    assert.equal(show.year, year);
    assert.equal(show.titleZh, zh);
    assert.equal(show.episodes, count);
    assert.deepEqual(show.langs, ['es', 'zh']);
    assert.equal(show.levels, 'CEFR');
    assert.equal(show.dataBase, `/private/shows/${id}`);
    assert.equal(show.publicBase, `/shows/${id}`);
    assert.deepEqual(show.tracks, ['short', 'long']);
    assert.deepEqual(showsForLanguage('es').map((s) => s.id), ['club-de-cuervos', 'la-casa-de-las-flores']);
    assert.equal(isComingLanguage('es'), false);
  });
}

test('new show routes round-trip and cross-language shows 404', () => {
  const cases = [
    { page: 'lang', lang: 'zh' },
    { page: 'show', lang: 'zh', show: 'dou-ting-hao' },
    { page: 'ep', lang: 'zh', show: 'dou-ting-hao', ep: 46 },
    { page: 'track', lang: 'zh', show: 'dou-ting-hao', track: 'long' },
    { page: 'day', lang: 'en', show: 'friends', track: 'short', day: 84 },
    { page: 'plan', lang: 'en', show: 'friends', track: 'short' },
    { page: 'parts', lang: 'en', show: 'friends' },
    { page: 'review', lang: 'en', show: 'friends' },
    { page: 'ep', lang: 'en', show: 'friends', ep: 1 },
    { page: 'ep', lang: 'ja', show: 'nigeru-wa-haji', ep: 11 },
    { page: 'track', lang: 'ja', show: 'nigeru-wa-haji', track: 'long' },
    { page: 'ep', lang: 'fr', show: 'lupin', ep: 5 },
    { page: 'track', lang: 'fr', show: 'lupin', track: 'long' },
    { page: 'ep', lang: 'es', show: 'club-de-cuervos', ep: 12 },
    { page: 'track', lang: 'es', show: 'la-casa-de-las-flores', track: 'long' },
    { page: 'day', lang: 'es', show: 'la-casa-de-las-flores', track: 'short', day: 84 },
  ];
  for (const rec of cases) {
    const got = matchRoute(href(rec));
    for (const [k, v] of Object.entries(rec)) assert.equal(got[k], v, `${href(rec)} ${k}`);
  }
  assert.equal(matchRoute('#/en/dou-ting-hao').page, 'notfound');
  assert.equal(matchRoute('#/zh/friends/ep/1').page, 'notfound');
  assert.equal(matchRoute('#/fr/club-de-cuervos').page, 'notfound');
  assert.equal(matchRoute('#/vi/ve-nha-di-con/part/3').part, 3);
});

test('href and matchRoute round-trip for language, show and track pages', () => {
  const cases = [
    { page: 'home' },
    { page: 'lang', lang: 'fr' },
    { page: 'lang', lang: 'yue' },
    { page: 'show', lang: 'vi', show: 've-nha-di-con' },
    { page: 'track', lang: 'vi', show: 've-nha-di-con', track: 'short' },
    { page: 'track', lang: 'vi', show: 've-nha-di-con', track: 'long' },
    { page: 'day', lang: 'vi', show: 've-nha-di-con', track: 'short', day: 6 },
    { page: 'plan', lang: 'vi', show: 've-nha-di-con', track: 'short' },
    { page: 'plan', lang: 'vi', show: 've-nha-di-con', track: 'long' },
    { page: 'stage', lang: 'vi', show: 've-nha-di-con', track: 'long', stage: 'work' },
    { page: 'week', lang: 'vi', show: 've-nha-di-con', track: 'long', week: 120 },
    { page: 'part', lang: 'vi', show: 've-nha-di-con', part: 12 },
    { page: 'parts', lang: 'vi', show: 've-nha-di-con' },
    { page: 'review', lang: 'vi', show: 've-nha-di-con' },
    { page: 'scenes', lang: 'vi', show: 've-nha-di-con', cat: 'food' },
    { page: 'search', lang: 'vi', show: 've-nha-di-con', q: 'bao nhiêu' },
    { page: 'vlc', lang: 'vi', show: 've-nha-di-con' },
    { page: 'download', lang: 'vi', show: 've-nha-di-con' },
    { page: 'lesson', lang: 'vi', show: 've-nha-di-con', lesson: 'tones' },
  ];
  for (const rec of cases) {
    const got = matchRoute(href(rec));
    for (const [k, v] of Object.entries(rec)) {
      if (v == null) continue;
      assert.equal(got[k], v, `${href(rec)} ${k}`);
    }
  }
});

test('legacy hashes alias to the Vietnamese show and unknown routes 404', () => {
  const plan = matchRoute('#/plan');
  assert.equal(plan.page, 'plan');
  assert.equal(plan.lang, 'vi');
  assert.equal(plan.show, 've-nha-di-con');
  assert.equal(plan.track, 'short');
  assert.equal(plan.alias, true);
  assert.equal(matchRoute('#/day/12').day, 12);
  assert.equal(matchRoute('#/part/3').part, 3);
  assert.equal(matchRoute('#/scenes/work').cat, 'work');
  assert.equal(href({ page: 'download', lang: 'vi', show: 've-nha-di-con' }), '#/vi/ve-nha-di-con/download');
  for (const page of ['vlc', 'download']) {
    const r = matchRoute(`#/${page}`);
    assert.deepEqual([r.page, r.lang, r.show, r.alias], [page, 'vi', 've-nha-di-con', true]);
  }
  const bad = matchRoute('#/en/ve-nha-di-con');
  assert.equal(bad.page, 'notfound');
  assert.equal(bad.show, undefined);
  assert.equal(bad.lang, undefined);
  assert.equal(matchRoute('#/lang/xx').page, 'notfound');
  assert.equal(matchRoute('#/vi/unknown-show').page, 'notfound');
  assert.equal(safeDecode('bao%20nhi%C3%AAu'), 'bao nhiêu');
  assert.equal(safeDecode('100%'), '100%');
  assert.equal(matchRoute('#/search/100%').q, '100%');
  assert.equal(languageById('ja').variant, '东京标准音');
});

test('multi shows keep language/show context on tutorial routes', () => {
  for (const id of ['friends', 'dou-ting-hao', 'huan-le-song', 'desperate-housewives', 'club-de-cuervos']) {
    const lang = SHOWS[id].language;
    for (const page of ['vlc', 'download']) {
      const url = href({ page, lang, show: id });
      assert.equal(url, `#/${lang}/${id}/${page}`);
      const r = matchRoute(url);
      assert.deepEqual([r.page, r.lang, r.show, r.alias], [page, lang, id, undefined]);
    }
  }
});

test('kai-xin-su-di: Cantonese youtube-official show from the official TVB channel, batch 1 = eps 1-40', () => {
  const s = SHOWS['kai-xin-su-di'];
  assert.ok(isMultiShow('kai-xin-su-di'));
  assert.equal(s.language, 'yue'); assert.equal(s.source, 'youtube-official'); assert.equal(s.episodes, 40);
  assert.deepEqual(s.batch, { from: 1, to: 40, total: 100 });
  assert.equal(s.titleNative, '愛·回家之開心速遞'); assert.equal(s.channel, 'TVB Sitcom'); assert.ok(s.channelVi);
  assert.equal(s.playlist, 'PLQfkll4IskLODYWs51o0W8tJqx6PR3581');
  assert.equal(s.yueAsr, true); assert.equal(s.zhAsr, undefined);
  assert.equal(s.distributor, undefined, 'TVB uploads its own show: not a licensed-distributor note');
  assert.equal(s.sourceNote, 'show.noteTvb');
  assert.equal(s.year, undefined, 'first-run year not verified, so not shown');
  assert.deepEqual(s.langs, ['yue', 'jp', 'zh', 'vi']); assert.equal(s.levels, 'CEFR');
  assert.equal(s.dataBase, '/private/shows/kai-xin-su-di'); assert.equal(s.publicBase, '/shows/kai-xin-su-di');
  assert.deepEqual(s.tracks, ['short', 'long']);
  for (const [hash, page] of [['#/yue/kai-xin-su-di', 'show'], ['#/yue/kai-xin-su-di/long', 'track'], ['#/yue/kai-xin-su-di/ep/40', 'ep'],
    ['#/yue/kai-xin-su-di/short/day/84', 'day'], ['#/yue/kai-xin-su-di/review', 'review']]) {
    const r = matchRoute(hash); assert.equal(r.page, page, hash); assert.equal(r.show, 'kai-xin-su-di');
  }
  assert.equal(matchRoute('#/zh/kai-xin-su-di').page, 'notfound');
  assert.deepEqual(showsForLanguage('yue').map((x) => x.id ?? x), ['kai-xin-su-di']);
  assert.equal(isComingLanguage('yue'), false);
});

test('kai-xin-su-di public episode list: 40 episodes with YouTube IDs and durations only', async () => {
  const { readFileSync } = await import('node:fs');
  const d = JSON.parse(readFileSync(new URL('../site/shows/kai-xin-su-di/episodes.json', import.meta.url)));
  assert.equal(d.show, 'kai-xin-su-di'); assert.equal(d.source, 'youtube-official');
  assert.equal(d.episodes.length, SHOWS['kai-xin-su-di'].episodes);
  d.episodes.forEach((e, k) => {
    assert.deepEqual(Object.keys(e).sort(), ['code', 'duration', 'n', 'youtubeId']);
    assert.equal(e.n, k + 1); assert.equal(e.code, `EP${String(k + 1).padStart(2, '0')}`);
    assert.match(e.youtubeId, /^[\w-]{11}$/); assert.ok(e.duration > 600);
  });
  assert.equal(new Set(d.episodes.map((e) => e.youtubeId)).size, 40);
});

test('gao-nep-gao-te: Vietnamese youtube-official show (VieON promo channel, 30 of 109 eps), Về nhà đi con untouched', () => {
  const s = SHOWS['gao-nep-gao-te'];
  assert.ok(isMultiShow('gao-nep-gao-te'));
  assert.equal(s.language, 'vi'); assert.equal(s.source, 'youtube-official');
  assert.equal(s.episodes, 30); assert.equal(s.totalEpisodes, 109);
  assert.equal(s.titleNative, 'Gạo nếp gạo tẻ'); assert.equal(s.titleZh, '糯米饭与籼米饭'); assert.equal(s.titleEn, 'Sticky Rice, Plain Rice');
  assert.equal(s.channel, 'Búp Phê Phim'); assert.match(s.channelVi, /VieON/);
  assert.equal(s.playlist, 'PLZPkkmIqC4oicCyGb9hdYcCXeRa-QJN-g');
  assert.equal(s.viAsr, true); assert.equal(s.zhAsr, undefined); assert.equal(s.yueAsr, undefined);
  assert.equal(s.distributor, undefined); assert.equal(s.sourceNote, 'show.noteVieon');
  assert.equal(s.year, undefined, 'first-run year not verified, so not shown');
  assert.deepEqual(s.langs, ['vi', 'zh']); assert.equal(s.levels, 'CEFR');
  assert.equal(s.dataBase, '/private/shows/gao-nep-gao-te'); assert.equal(s.publicBase, '/shows/gao-nep-gao-te');
  assert.deepEqual(s.tracks, ['short', 'long']);
  for (const [hash, page] of [['#/vi/gao-nep-gao-te', 'show'], ['#/vi/gao-nep-gao-te/long', 'track'], ['#/vi/gao-nep-gao-te/ep/30', 'ep'],
    ['#/vi/gao-nep-gao-te/short/day/84', 'day'], ['#/vi/gao-nep-gao-te/review', 'review'], ['#/vi/gao-nep-gao-te/vlc', 'vlc']]) {
    const r = matchRoute(hash); assert.equal(r.page, page, hash); assert.equal(r.show, 'gao-nep-gao-te');
  }
  assert.equal(matchRoute('#/zh/gao-nep-gao-te').page, 'notfound');
  assert.deepEqual(showsForLanguage('vi').map((x) => x.id), ['ve-nha-di-con', 'gao-nep-gao-te']);
  assert.match(languageById('vi').variant, /北越/); assert.match(languageById('vi').variant, /南越/);
  // The original app keeps its kind, data base, default show and legacy aliases.
  const vn = SHOWS['ve-nha-di-con'];
  assert.equal(vn.kind, 'vn'); assert.equal(vn.dataBase, '/private/data'); assert.equal(vn.parts, 82); assert.equal(DEFAULT_SHOW, 've-nha-di-con');
  assert.equal(isMultiShow('ve-nha-di-con'), false);
  assert.deepEqual([matchRoute('#/day/3').show, matchRoute('#/vi/ve-nha-di-con/long/week/5').page], ['ve-nha-di-con', 'week']);
});

test('gao-nep-gao-te public episode list: 30 regular episodes with YouTube IDs and durations only', async () => {
  const { readFileSync } = await import('node:fs');
  const d = JSON.parse(readFileSync(new URL('../site/shows/gao-nep-gao-te/episodes.json', import.meta.url)));
  assert.equal(d.show, 'gao-nep-gao-te'); assert.equal(d.source, 'youtube-official');
  assert.equal(d.episodes.length, SHOWS['gao-nep-gao-te'].episodes);
  d.episodes.forEach((e, k) => {
    assert.deepEqual(Object.keys(e).sort(), ['code', 'duration', 'n', 'youtubeId']);
    assert.equal(e.n, k + 1); assert.equal(e.code, `EP${String(k + 1).padStart(2, '0')}`);
    assert.match(e.youtubeId, /^[\w-]{11}$/); assert.ok(e.duration > 600 && e.duration < 5400, 'regular episode, not a long special');
  });
  assert.equal(new Set(d.episodes.map((e) => e.youtubeId)).size, 30);
});
