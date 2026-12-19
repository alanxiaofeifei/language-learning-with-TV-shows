Diff 已审完，测试也跑过了，下面是完整审查报告。

# PR #11 独立审查报告

**审查范围**：`git diff fdeb82a..HEAD`，只有一个提交 `06a2921`（HEAD 为 `06a2921c98e973373a9b3c56752a08146765f703`）。改动 4 个文件，+9 / −22：`AGENTS.md`、`README.md`、`docs/STATUS.md`、`wrangler.jsonc`。

## 问题（按严重度）

**Blocker：无。**

**Major：无。**

**Minor**

1. **`AGENTS.md:8`：Access 应用的删除规则被放宽，且没有写明需要批准**
   - **问题**：原文是 "never delete Access apps"，现在改成 "never delete the production Access app"。同时 `docs/STATUS.md:96` 写了 "The orphaned preview Access app awaits separate removal"。两处合起来读，等于默许 agent 自行删除预览 Access 应用（`tv-preview.alanzhu.dev/private`）。
   - **为何有害**：删除 Cloudflare Access 应用是不可逆的对外操作。原规则对所有 Access 应用一律禁止删除，新规则把这个保护去掉了，却没有写明要谁批准。按 AGENTS 的硬规则惯例，这类操作应当由 Alan 明确同意。这一点不算扩大 Access，但削弱了护栏。
   - **建议**：改为 "never delete the production Access app; remove the orphaned preview Access app only with Alan's explicit approval"。STATUS 第 96 行也可以同步加一句 "(needs Alan's approval)"。

**Nit**

2. **`docs/STATUS.md:97-98`：已退役段落里仍用现在时**
   - "Worker `language-learning-with-tv-shows-preview`. Version ID: …" 和 "Anonymous checks: … → 302" 放在 "retired" 标题下，信息本身是历史记录，可以保留。
   - 建议前缀写成 "Last deployed version before deletion: …" 或 "Checks at the time (2026-11-28): …"，避免被读成当前状态。不改也可以。

3. **`AGENTS.md:10`：可以补一句本地测试的局限**
   - "Test locally with `wrangler dev`" 写法没错，`package.json` 里也有 `"preview": "wrangler dev"`。
   - 可选补充：本地没有 Access JWT，`/private/*` 会被 Worker 拒绝，所以本地只能验证公开页面和路由。这样可以避免有人误以为本地能完整替代原来的预览站。

## 核对通过的关键项

- **`wrangler.jsonc` 生产配置相对 main 不变。** 我把两边去掉 `//` 注释后解析成 JSON 比较：main 版本删掉 `env` 之后，与 HEAD 完全一致（`equal-minus-env: true`）。具体如下：
  - `name` 仍为 `language-learning-with-tv-shows`。
  - `main`、`compatibility_date`、assets（`./site`、`ASSETS`、`run_worker_first: ["/private/*"]`）都没变。
  - `workers_dev: false`、`preview_urls: false`。
  - `vars.ACCESS_TEAM_DOMAIN` 和生产 `ACCESS_AUD`（`7ced6fd4…`）没变。
  - `routes` 仍为 `tv.alanzhu.dev`（custom_domain）。
  - 唯一的变化是删除 `env.preview`，以及 `routes` 末尾的逗号。JSONC 语法有效。
- **没有扩大 Access。** 没有打开 `workers_dev` / `preview_urls`，没有改生产路由或 AUD。被删掉的只有预览 AUD `ea7514ed…`，AUD 不是密钥。
- **文档已改到位。** AGENTS.md 的项目简介、硬规则、`USER_PREFS` 段（去掉了 `--env preview`）、Checks 段（"After a production deploy"），以及 README 的命令示例，都已改成"没有预览环境、本地用 `wrangler dev`、生产按需 `npx wrangler deploy`"。
- **没有遗留部署指令。** 全仓 `git grep` 找不到 `--env preview`、`tv-preview` 部署指令或 `language-learning-with-tv-shows-preview` 配置。剩下的 "preview" 都属于以下三类之一：
  - STATUS 中的历史部署记录（第 69、111–112、121、124 行），属于可以保留的历史，没有把预览站写成仍在线。
  - `finalize_preview.sh`，与 Cloudflare 无关。
  - `site/archive` 和 i18n 里的"预习"功能文案。
- **没有泄露。** diff 里没有密钥、token 或真实邮箱。
- **没有改运行时代码。** `src/`、`site/`、`pipeline/`、`tests/` 都没有改动。
- **检查都通过。** `npm test` 66/66 通过；`bash scripts/check-no-private.sh` 输出 `ok (146 files)`；工作树保持干净。

## 是否必须部署

**不必须。** 生产段（top-level 配置）相对 main 在语义上完全一致，Worker 代码和静态资源也没有改，部署不会改变生产的任何行为。这次清理是纯仓库层面的：去掉 `env.preview` 是为了防止今后有人重新部署预览环境，不需要在 Cloudflare 侧生效。Worker 和域名早已在 Cloudflare 上删除；遗留的预览 Access 应用要另行处理，与部署无关。下次因为其他改动而按需部署时，照常用 `npx wrangler deploy` 即可。

## 结论

**Approve。** 唯一值得改的是 minor #1：给删除预览 Access 应用加上"需 Alan 明确批准"。可以在合并前顺手改，也可以作为后续跟进，不阻塞合并。
