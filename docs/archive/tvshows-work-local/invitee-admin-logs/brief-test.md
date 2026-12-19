# 委派：为受邀人管理入口编写并运行测试

## 任务目标
仓库 language-learning-with-TV-shows，当前 worktree，分支 feat/invitee-admin（HEAD fd3f91d）。代码：`src/worker.js`（`/admin` 路由 `handleAdmin`）、`src/invitees.js`（`applyAdd`、`applyRemove`、`listInvitees`、`buildPolicyUpdate`、`csrfTokenFor`、`requestPolicy` 等）、`src/invitees-page.js`。设计说明：`docs/INVITEE-ADMIN.md`。请先读代码，按**需求**（下文）而不是按实现来写断言；发现代码不符合需求，测试应失败并在报告里写明，不要改 src。

## 需求（被测行为）
- `/admin/*` 需要 Access JWT（签名/aud=ADMIN_ACCESS_AUD/iss/exp）且 JWT email（不区分大小写、去空格）== ADMIN_EMAIL。无 JWT → 403；持有 `/private` 应用 AUD（ACCESS_AUD）的 JWT → 403；aud 正确但邮箱不是管理员（受邀人）→ 403；配置缺失（任一 ADMIN_ACCESS_AUD/ADMIN_EMAIL/CF_ACCOUNT_ID/TV_POLICY_ID/CF_ACCESS_API_TOKEN 为空）或 ADMIN_ACCESS_AUD == ACCESS_AUD → 503，且不调用 Cloudflare。
- `GET /admin/invitees/list` → 200 `{invitees:[{email,isAdmin}],count}`，只含 include 中的 email 规则。
- `POST /admin/invitees/add` `{email}`：合法新邮箱 → 先 GET 再 PUT 到 `https://api.cloudflare.com/client/v4/accounts/{CF_ACCOUNT_ID}/access/policies/{TV_POLICY_ID}`，PUT body 的 include = 原规则（含非 email 规则，顺序不变）+ 新邮箱；name/decision/require/exclude/session_duration 等原样保留；不带 id/created_at/updated_at/app_count 等只读字段；null 字段不发送；Authorization 为 Bearer token。返回新列表。非法邮箱 → 400 且不调用 API；重复 → 409 且不 PUT；50 条上限 → 409。
- `POST /admin/invitees/remove` `{email, confirm}`：confirm 不等于 email → 400；删管理员 → 409；不存在 → 404；删后不剩 email 规则 → 409；正常删除 → PUT 不含该邮箱、其它规则保留。
- CSRF：POST 缺 Origin / Origin 跨站 / 非 application/json / 缺或错误的 X-CSRF-Token（含用另一个 JWT 算出的 token）→ 403 且不调用 API。正确值 = 页面 HTML 中嵌入的 token（或 `csrfTokenFor(jwt)`）。
- Cloudflare API 失败：GET 或 PUT 返回非 2xx、`success:false`、结构异常、网络抛错、超时 → 502，响应体不含 token、不含任何邮箱。
- 管理响应头：Cache-Control no-store、X-Robots-Tag noindex、X-Frame-Options DENY、X-Content-Type-Options nosniff；HTML 有 CSP；不支持的方法 → 405。
- 回归：`/private/*` 与公开路径行为不变（已有 tests/worker.test.js 覆盖，保持通过）。

## 做法
- 新建 `tests/admin-invitees.test.js`（node:test + node:assert/strict，与 `tests/worker.test.js` 同风格：用 WebCrypto 生成 RSA 密钥签 JWT，`resetJwksCache()`，替换 `globalThis.fetch` 来同时 mock JWKS `.../cdn-cgi/access/certs` 和 Cloudflare API，并记录调用；每个测试后恢复 fetch）。
- 只用 `@example.com` 假邮箱和假 token 字符串（如 `test-token-not-real`）；断言响应体不包含该 token。
- 运行 `npm test`（全部）和 `bash scripts/check-no-private.sh`，都必须通过。

## 允许 / 禁止
- 允许：新建/修改 `tests/` 下文件；运行测试；`git add` + `git commit` 你的测试文件（只提交 tests/）。
- 禁止：修改 `src/`、`wrangler.jsonc`、文档；push；部署；任何真实网络/Cloudflare 调用；删除或弱化现有测试；写入真实邮箱或密钥。
- 若某需求测试失败（代码缺陷），保留该失败测试（不要 skip），在报告中列出，并停下交回。

## 返回
新增测试清单（每条对应哪项需求）、`npm test` 汇总（tests/pass/fail）、check-no-private 输出、commit SHA、发现的代码缺陷（如有）。
