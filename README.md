# 看剧学语言

用电视剧的原声学口语。首页按语言分类：

- **越南语（北越）**已开放《Về nhà đi con》（回家吧，孩子）：同一 82 段有 **12 周短期版** 和约 **5 年长期精读版**（生存句 → 工厂职场沟通 → 接近母语听力）。南越加选《Gạo nếp gạo tẻ》（糯米饭与籼米饭）第 1–30 集：官方 YouTube 频道 Búp Phê Phim（VieON 宣传频道）免费的 30 集（全剧第一部 109 集，其余只在 VieON 付费，不使用）；越南语台词是我们的语音识别 + AI 校对，中文机器翻译。
- 中文《都挺好》《欢乐颂》、英语（美式）Friends 等、法语 Lupin、日语《逃げるは恥だが役に立つ》、西班牙语（墨西哥）Club de Cuervos / La casa de las flores、粤语（香港）《愛·回家之開心速遞》第 1–40 集也已开放，详见 [docs/STATUS.md](docs/STATUS.md)。

在线：[tv.alanzhu.dev](https://tv.alanzhu.dev)。台词、字幕和原声片段受版权保护，只在登录后（Cloudflare Access）可见，不进 Git。

- 计划与数据管线：[docs/PLAN-ve-nha-di-con.md](docs/PLAN-ve-nha-di-con.md)
- VLC 双语字幕步骤：[docs/VLC-bilingual-subtitles.md](docs/VLC-bilingual-subtitles.md)
- 开发约定：[AGENTS.md](AGENTS.md) · 进度：[docs/STATUS.md](docs/STATUS.md)
- 旧内容（5S Online、IT 场景）：`site/archive/5s-online/`

```sh
npm ci && npm test
npx wrangler deploy --env preview   # 预览站 tv-preview.alanzhu.dev
```
