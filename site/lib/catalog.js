// Public catalog: languages and shows. Adding a language later means one
// entry here, optional show records, and (when a show exists) private data
// under site/private/. Coming-soon languages have no shows and no content.

export const LANGUAGES = [
  {
    id: "vi",
    nameZh: "越南语",
    nameZhHant: "越南語",
    nameEn: "Vietnamese",
    nameVi: "Tiếng Việt",
    nameNative: "Tiếng Việt",
    variant: "北越河内口音为主，含南越模块",
    variantZhHant: "北越河內口音為主，含南越模組",
    variantEn: "Northern (Hà Nội) core, Southern add-on",
    variantVi: "Chủ yếu giọng Bắc (Hà Nội), có học phần giọng miền Nam",
    status: "ready",
    shows: ["ve-nha-di-con", "gao-nep-gao-te"],
    planned: [],
  },
  {
    id: "zh",
    nameZh: "中文",
    nameZhHant: "中文",
    nameEn: "Chinese",
    nameVi: "Tiếng Trung",
    nameNative: "简体中文",
    variant: "中国大陆为主，含台湾模块",
    variantZhHant: "中國大陸為主，含台灣模組",
    variantEn: "Mainland Mandarin core, Taiwan module planned",
    variantVi: "Chủ yếu Trung Quốc đại lục, có học phần Đài Loan",
    status: "ready",
    shows: ["dou-ting-hao", "huan-le-song"],
    planned: [
      { track: "long", title: "我们与恶的距离", titleZhHant: "我們與惡的距離", titleEn: "The World Between Us", noteZh: "长期台湾模块：台湾用语与繁体", noteZhHant: "長期台灣模組：台灣用語與繁體", noteEn: "Long-track Taiwan module: Taiwanese usage & Traditional Chinese", noteVi: "Học phần Đài Loan: từ ngữ Đài Loan, chữ phồn thể" },
    ],
  },
  {
    id: "en",
    nameZh: "英语",
    nameZhHant: "英語",
    nameEn: "English",
    nameVi: "Tiếng Anh",
    nameNative: "English",
    variant: "美式英语",
    variantZhHant: "美式英語",
    variantEn: "American English",
    variantVi: "Tiếng Anh Mỹ",
    status: "ready",
    shows: ["friends", "seinfeld", "silicon-valley", "desperate-housewives"],
    planned: [],
  },
  {
    id: "fr",
    nameZh: "法语",
    nameZhHant: "法語",
    nameEn: "French",
    nameVi: "Tiếng Pháp",
    nameNative: "Français",
    variant: "法国法语入门",
    variantZhHant: "法國法語入門",
    variantEn: "France French starter",
    variantVi: "Nền tảng tiếng Pháp ở Pháp",
    status: "ready",
    shows: ["lupin"],
    planned: [
      { track: "long", title: "魁北克剧待定", titleZhHant: "魁北克劇待定", titleEn: "Québec show TBD", titleVi: "Phim Québec (chưa chọn)", noteZh: "加拿大法语", noteZhHant: "加拿大法語", noteEn: "Canadian / Québec French", noteVi: "Tiếng Pháp Canada" },
    ],
  },
  {
    id: "ja",
    nameZh: "日语",
    nameZhHant: "日語",
    nameEn: "Japanese",
    nameVi: "Tiếng Nhật",
    nameNative: "日本語",
    variant: "东京标准音",
    variantZhHant: "東京標準音",
    variantEn: "Standard Tokyo Japanese",
    variantVi: "Giọng chuẩn Tokyo",
    status: "ready",
    shows: ["nigeru-wa-haji"],
    planned: [],
  },
  {
    id: "es",
    nameZh: "西班牙语",
    nameZhHant: "西班牙語",
    nameEn: "Spanish",
    nameVi: "Tiếng Tây Ban Nha",
    nameNative: "Español",
    variant: "墨西哥 / 拉美西班牙语",
    variantZhHant: "墨西哥 / 拉美西班牙語",
    variantEn: "Mexican / Latin-American Spanish",
    variantVi: "Tây Ban Nha Mexico / Mỹ Latinh",
    status: "ready",
    shows: ["club-de-cuervos", "la-casa-de-las-flores"],
    planned: [
      { track: "long", title: "西班牙本土西语剧待定", titleZhHant: "西班牙本土西語劇待定", titleEn: "Spain Spanish show TBD", titleVi: "Phim Tây Ban Nha (chưa chọn)", noteZh: "西班牙本土西语", noteZhHant: "西班牙本土西語", noteEn: "Peninsular (Spain) Spanish", noteVi: "Tiếng Tây Ban Nha ở Tây Ban Nha" },
    ],
  },
  {
    id: "yue",
    nameZh: "粤语",
    nameZhHant: "粵語",
    nameEn: "Cantonese",
    nameVi: "Tiếng Quảng Đông",
    nameNative: "粵語",
    variant: "香港广东话",
    variantZhHant: "香港廣東話",
    variantEn: "Hong Kong Cantonese",
    variantVi: "Tiếng Quảng Đông Hồng Kông",
    status: "ready",
    shows: ["kai-xin-su-di"],
    planned: [],
  },
];

// kind "vn" = the original Vietnamese app (data under /private/data); kind "multi" = generic show
// built by pipeline/multi (private data under /private/shows/<id>/, public episode list under /shows/<id>/).
export const SHOWS = {
  "ve-nha-di-con": {
    id: "ve-nha-di-con",
    kind: "vn",
    language: "vi",
    titleNative: "Về nhà đi con",
    titleZh: "回家吧，孩子",
    mark: "Về",
    dataBase: "/private/data",
    parts: 82,
    tracks: ["short", "long"],
  },
  // Vietnamese long-track add-on (Southern / Nam bộ accent); Về nhà đi con stays the short-track pick and the
  // Northern core. Uploads come from "Búp Phê Phim", VieON's promotion channel: only Phần 1 episodes 1-30 of 109 are
  // free there (the two "Tập Đặc Biệt" specials of the playlist are excluded); 31-109 are VieON-only (paid) and not
  // used (sourceNote). No human vi track exists, so vi = our ASR + AI proofread (viAsr), zh machine-translated.
  "gao-nep-gao-te": {
    id: "gao-nep-gao-te",
    kind: "multi",
    language: "vi",
    source: "youtube-official",
    viAsr: true,
    sourceNote: "show.noteVieon",
    titleNative: "Gạo nếp gạo tẻ",
    titleZh: "糯米饭与籼米饭",
    titleEn: "Sticky Rice, Plain Rice",
    mark: "Gạo",
    channel: "Búp Phê Phim",
    channelVi: "Búp Phê Phim (VieON)",
    playlist: "PLZPkkmIqC4oicCyGb9hdYcCXeRa-QJN-g",
    dataBase: showDataBase("gao-nep-gao-te"),
    publicBase: "/shows/gao-nep-gao-te",
    episodes: 30,
    totalEpisodes: 109,
    langs: ["vi", "zh"],
    levels: "CEFR",
    tracks: ["short", "long"],
  },
  "dou-ting-hao": {
    id: "dou-ting-hao",
    kind: "multi",
    language: "zh",
    source: "youtube-official",
    titleNative: "都挺好",
    titleZh: "都挺好",
    titleVi: "Tất cả đều ổn",
    titleEn: "All is Well",
    mark: "都",
    year: "2019",
    channel: "正午阳光官方频道",
    channelVi: "Daylight Entertainment (正午阳光)",
    playlist: "PL2Vcf2jYz5dfh5rHzOEok_gDLJf39MhuO",
    dataBase: showDataBase("dou-ting-hao"),
    publicBase: "/shows/dou-ting-hao",
    episodes: 46,
    langs: ["zh", "py", "vi", "en"],
    levels: "HSK",
    tracks: ["short", "long"],
  },
  // Long-track pick for zh (都挺好 stays the short-track pick). The uploads come from a licensed distributor
  // channel, not the production company's own channel (distributor: true shows that note). Their zh caption
  // track is blank, so zh is our own ASR + LLM proofread (zhAsr: true), en is the official track, vi is
  // machine-translated.
  "huan-le-song": {
    id: "huan-le-song",
    kind: "multi",
    language: "zh",
    source: "youtube-official",
    distributor: true,
    zhAsr: true,
    titleNative: "欢乐颂",
    titleZh: "欢乐颂",
    titleVi: "Hoan lạc tụng",
    titleEn: "Ode to Joy",
    mark: "欢",
    year: "2016",
    channel: "大劇獨播MZTV",
    channelVi: "MZTV (大劇獨播MZTV)",
    playlist: "PLkvG4EWPDB0lfkMGmz15BSt3I6O_8Dmki",
    dataBase: showDataBase("huan-le-song"),
    publicBase: "/shows/huan-le-song",
    episodes: 42,
    langs: ["zh", "py", "vi", "en"],
    levels: "HSK",
    tracks: ["short", "long"],
  },
  // Cantonese short-track pick: TVB sitcom from TVB's own YouTube channel "TVB Sitcom" (TVB Anywhere Ltd, playlist
  // "愛·回家之開心速遞 1-100 (粵語中字)"). Batch 1 = playlist items 1-40; 41-100 are a later batch. The audio is spoken
  // Cantonese but the official subtitle is written Chinese, so yue = our ASR + AI proofread (yueAsr), jp = jyutping by
  // rule, zh = the official written subtitle in simplified characters, vi machine-translated. TVB's channel says its
  // videos are for viewing on YouTube: we only link there (sourceNote), lines/clips stay private behind Access.
  "kai-xin-su-di": {
    id: "kai-xin-su-di",
    kind: "multi",
    language: "yue",
    source: "youtube-official",
    yueAsr: true,
    sourceNote: "show.noteTvb",
    titleNative: "愛·回家之開心速遞",
    titleZh: "爱·回家之开心速递",
    titleEn: "Come Home Love: Lo and Behold",
    mark: "開",
    channel: "TVB Sitcom",
    channelVi: "TVB Sitcom",
    playlist: "PLQfkll4IskLODYWs51o0W8tJqx6PR3581",
    dataBase: showDataBase("kai-xin-su-di"),
    publicBase: "/shows/kai-xin-su-di",
    episodes: 40,
    batch: { from: 1, to: 40, total: 100 },
    langs: ["yue", "jp", "zh", "vi"],
    levels: "CEFR",
    tracks: ["short", "long"],
  },
  friends: {
    id: "friends",
    kind: "multi",
    language: "en",
    source: "text-only",
    titleNative: "Friends",
    titleZh: "老友记",
    titleVi: "Những người bạn",
    titleEn: "Friends",
    mark: "F",
    year: "1994–1996 · S01–S02",
    dataBase: showDataBase("friends"),
    publicBase: "/shows/friends",
    episodes: 48,
    langs: ["en", "zh", "vi"],
    levels: "CEFR",
    tracks: ["short", "long"],
    watch: { name: "HBO Max", url: "https://www.hbomax.com/" },
  },
  "seinfeld": {
    id: "seinfeld",
    kind: "multi",
    language: "en",
    source: "text-only",
    titleNative: "Seinfeld",
    titleZh: "宋飞正传",
    titleVi: "Seinfeld",
    titleEn: "Seinfeld",
    mark: "S",
    year: "1990–1993 · S01–S02",
    dataBase: showDataBase("seinfeld"),
    publicBase: "/shows/seinfeld",
    episodes: 17,
    langs: ["en", "zh", "vi"],
    levels: "CEFR",
    tracks: ["short", "long"],
    watch: null,
  },
  "silicon-valley": {
    id: "silicon-valley",
    kind: "multi",
    language: "en",
    source: "text-only",
    titleNative: "Silicon Valley",
    titleZh: "硅谷",
    titleVi: "Thung lũng Silicon",
    titleEn: "Silicon Valley",
    mark: "SV",
    year: "2014 · S01",
    dataBase: showDataBase("silicon-valley"),
    publicBase: "/shows/silicon-valley",
    episodes: 8,
    langs: ["en", "zh", "vi"],
    levels: "CEFR",
    tracks: ["short", "long"],
    watch: null,
  },
  "desperate-housewives": {
    id: "desperate-housewives",
    kind: "multi",
    language: "en",
    source: "text-only",
    titleNative: "Desperate Housewives",
    titleZh: "绝望主妇",
    titleVi: "Desperate Housewives",
    titleEn: "Desperate Housewives",
    mark: "DH",
    year: "2004–2005 · S01",
    dataBase: showDataBase("desperate-housewives"),
    publicBase: "/shows/desperate-housewives",
    episodes: 23,
    langs: ["en", "zh", "vi"],
    levels: "CEFR",
    tracks: ["short", "long"],
    watch: null,
  },
  "nigeru-wa-haji": {
    id: "nigeru-wa-haji",
    kind: "multi",
    language: "ja",
    source: "text-only",
    titleNative: "逃げるは恥だが役に立つ",
    titleZh: "逃避虽可耻但有用",
    titleVi: "Chạy trốn tuy xấu hổ nhưng hữu ích",
    mark: "逃",
    year: "2016 · S01",
    dataBase: showDataBase("nigeru-wa-haji"),
    publicBase: "/shows/nigeru-wa-haji",
    episodes: 11,
    langs: ["ja", "reading", "zh"],
    levels: "JLPT",
    tracks: ["short", "long"],
    watch: null,
  },
  "lupin": {
    id: "lupin",
    kind: "multi",
    language: "fr",
    source: "text-only",
    titleNative: "Lupin",
    titleZh: "亚森·罗宾",
    titleVi: "Lupin",
    mark: "L",
    year: "2021 · Part 1",
    dataBase: showDataBase("lupin"),
    publicBase: "/shows/lupin",
    episodes: 5,
    langs: ["fr", "zh"],
    levels: "CEFR",
    tracks: ["short", "long"],
    watch: null,
  },
  "club-de-cuervos": {
    id: "club-de-cuervos",
    kind: "multi",
    language: "es",
    source: "text-only",
    titleNative: "Club de Cuervos",
    titleZh: "乌鸦俱乐部",
    titleVi: "Club de Cuervos",
    mark: "CC",
    year: "2019 · S04",
    dataBase: showDataBase("club-de-cuervos"),
    publicBase: "/shows/club-de-cuervos",
    episodes: 12,
    langs: ["es", "zh"],
    levels: "CEFR",
    tracks: ["short", "long"],
    watch: null,
  },
  "la-casa-de-las-flores": {
    id: "la-casa-de-las-flores",
    kind: "multi",
    language: "es",
    source: "text-only",
    titleNative: "La casa de las flores",
    titleZh: "花之家",
    titleVi: "La casa de las flores",
    mark: "CF",
    year: "2018–2019 · S01–S02",
    dataBase: showDataBase("la-casa-de-las-flores"),
    publicBase: "/shows/la-casa-de-las-flores",
    episodes: 22,
    langs: ["es", "zh"],
    levels: "CEFR",
    tracks: ["short", "long"],
    watch: null,
  },
};

export function showDataBase(showId) {
  return `/private/shows/${showId}`;
}

export const TRACKS = {
  short: {
    id: "short",
    nameZh: "短期版",
    lengthZh: "12 周 · 84 天",
    blurb: "把 82 段过一遍：先学生存用语和发音，再用双语字幕看完，适合先尽快开口。",
  },
  long: {
    id: "long",
    nameZh: "长期版",
    lengthZh: "约 5 年 · 260 周",
    blurb: "同一部剧当长期教材：分段精读、语法递进、间隔回看，从站稳脚跟走到工厂职场和接近母语的听力。",
  },
};

export const LANG_IDS = LANGUAGES.map((l) => l.id);
export const DEFAULT_SHOW = "ve-nha-di-con";

export function languageById(id) {
  return LANGUAGES.find((l) => l.id === id) || null;
}

export function showsForLanguage(langId) {
  return (languageById(langId)?.shows || []).map((id) => SHOWS[id]).filter(Boolean);
}

export function href(parts) {
  const { page } = parts;
  if (page === "home" || !page) return "#/";
  if (page === "lang") return `#/lang/${parts.lang}`;
  const base = `#/${parts.lang}/${parts.show}`;
  const track = parts.track;
  switch (page) {
    case "show": return base;
    case "track": return `${base}/${track}`;
    case "day": return `${base}/short/day/${parts.day}`;
    case "plan": return `${base}/${track || "short"}/plan`;
    case "stage": return `${base}/long/stage/${parts.stage}`;
    case "week": return `${base}/long/week/${parts.week}`;
    case "part": return `${base}/part/${parts.part}`;
    case "ep": return `${base}/ep/${parts.ep}`;
    case "parts": return `${base}/parts`;
    case "review": return `${base}/review`;
    case "scenes": return parts.cat ? `${base}/scenes/${parts.cat}` : `${base}/scenes`;
    case "search": return parts.q != null && parts.q !== "" ? `${base}/search/${encodeURIComponent(parts.q)}` : `${base}/search`;
    case "vlc": return `${base}/vlc`;
    case "download": return `${base}/download`;
    case "lesson": return `${base}/lesson/${parts.lesson}`;
    default: return "#/";
  }
}

const LANG = LANG_IDS.join("|");
const SHOW = "[a-z0-9-]+";

const NAMED = [
  [new RegExp(`^#?/?$`), () => ({ page: "home" })],
  [new RegExp(`^#/lang/(${LANG})$`), (m) => ({ page: "lang", lang: m[1] })],
  [new RegExp(`^#/(${LANG})/(${SHOW})/short/day/(\\d+)$`), (m) => ({ page: "day", lang: m[1], show: m[2], track: "short", day: +m[3] })],
  [new RegExp(`^#/(${LANG})/(${SHOW})/short/plan$`), (m) => ({ page: "plan", lang: m[1], show: m[2], track: "short" })],
  [new RegExp(`^#/(${LANG})/(${SHOW})/long/plan$`), (m) => ({ page: "plan", lang: m[1], show: m[2], track: "long" })],
  [new RegExp(`^#/(${LANG})/(${SHOW})/long/stage/([a-z0-9-]+)$`), (m) => ({ page: "stage", lang: m[1], show: m[2], track: "long", stage: m[3] })],
  [new RegExp(`^#/(${LANG})/(${SHOW})/long/week/(\\d+)$`), (m) => ({ page: "week", lang: m[1], show: m[2], track: "long", week: +m[3] })],
  [new RegExp(`^#/(${LANG})/(${SHOW})/(short|long)$`), (m) => ({ page: "track", lang: m[1], show: m[2], track: m[3] })],
  [new RegExp(`^#/(${LANG})/(${SHOW})/part/(\\d+)$`), (m) => ({ page: "part", lang: m[1], show: m[2], part: +m[3] })],
  [new RegExp(`^#/(${LANG})/(${SHOW})/ep/(\\d+)$`), (m) => ({ page: "ep", lang: m[1], show: m[2], ep: +m[3] })],
  [new RegExp(`^#/(${LANG})/(${SHOW})/parts$`), (m) => ({ page: "parts", lang: m[1], show: m[2] })],
  [new RegExp(`^#/(${LANG})/(${SHOW})/review$`), (m) => ({ page: "review", lang: m[1], show: m[2] })],
  [new RegExp(`^#/(${LANG})/(${SHOW})/scenes(?:/(\\w+))?$`), (m) => ({ page: "scenes", lang: m[1], show: m[2], cat: m[3] || null })],
  [new RegExp(`^#/(${LANG})/(${SHOW})/search(?:/(.*))?$`), (m) => ({ page: "search", lang: m[1], show: m[2], q: m[3] ? safeDecode(m[3]) : "" })],
  [new RegExp(`^#/(${LANG})/(${SHOW})/vlc$`), (m) => ({ page: "vlc", lang: m[1], show: m[2] })],
  [new RegExp(`^#/(${LANG})/(${SHOW})/download$`), (m) => ({ page: "download", lang: m[1], show: m[2] })],
  [new RegExp(`^#/(${LANG})/(${SHOW})/lesson/(\\w+)$`), (m) => ({ page: "lesson", lang: m[1], show: m[2], lesson: m[3] })],
  [new RegExp(`^#/(${LANG})/(${SHOW})$`), (m) => ({ page: "show", lang: m[1], show: m[2] })],
];

const ALIASES = [
  [/^#\/day\/(\d+)$/, (m) => ({ page: "day", lang: "vi", show: DEFAULT_SHOW, track: "short", day: +m[1], alias: true })],
  [/^#\/plan$/, () => ({ page: "plan", lang: "vi", show: DEFAULT_SHOW, track: "short", alias: true })],
  [/^#\/parts$/, () => ({ page: "parts", lang: "vi", show: DEFAULT_SHOW, alias: true })],
  [/^#\/part\/(\d+)$/, (m) => ({ page: "part", lang: "vi", show: DEFAULT_SHOW, part: +m[1], alias: true })],
  [/^#\/review$/, () => ({ page: "review", lang: "vi", show: DEFAULT_SHOW, alias: true })],
  [/^#\/scenes(?:\/(\w+))?$/, (m) => ({ page: "scenes", lang: "vi", show: DEFAULT_SHOW, cat: m[1] || null, alias: true })],
  [/^#\/search(?:\/(.*))?$/, (m) => ({ page: "search", lang: "vi", show: DEFAULT_SHOW, q: m[1] ? safeDecode(m[1]) : "", alias: true })],
  [/^#\/vlc$/, () => ({ page: "vlc", lang: "vi", show: DEFAULT_SHOW, alias: true })],
  [/^#\/download$/, () => ({ page: "download", lang: "vi", show: DEFAULT_SHOW, alias: true })],
  [/^#\/lesson\/(\w+)$/, (m) => ({ page: "lesson", lang: "vi", show: DEFAULT_SHOW, lesson: m[1], alias: true })],
];

export function matchRoute(hash) {
  const h = hash || "#/";
  for (const [re, fn] of NAMED) {
    const m = h.match(re);
    if (m) return validate(fn(m));
  }
  for (const [re, fn] of ALIASES) {
    const m = h.match(re);
    if (m) return validate(fn(m));
  }
  return { page: "notfound", hash: h };
}

export function safeDecode(s) {
  try { return decodeURIComponent(s); }
  catch { return s; }
}

function validate(route) {
  if (route.lang && !languageById(route.lang)) return { page: "notfound" };
  if (route.show) {
    const show = SHOWS[route.show];
    if (!show || show.language !== route.lang) return { page: "notfound" };
    if (route.track && !show.tracks.includes(route.track)) return { page: "notfound" };
  }
  return route;
}

export function isMultiShow(showId) {
  return SHOWS[showId]?.kind === "multi";
}

export function isComingLanguage(langId) {
  const lang = languageById(langId);
  return !lang || lang.status === "coming";
}
