# 委派：按 Claude Code 审查修复 PR #12（feat/invitee-admin，HEAD 7eccd7a）

审查原文：/workspace/tvshows-work/invitee-admin-logs/claude-review.md（先读）。在当前 worktree 修复：

## 必修
1. **Blocker**：`src/invitees.js` 的 Cloudflare API fetch 用了 `redirect: "error"`，workerd 只接受 "follow"/"manual"，会抛 TypeError → 生产全部 502。改为 `redirect: "manual"`，并显式把任何 3xx（以及 `res.type === "opaqueredirect"` / status 0）当失败 → 502（现有 `!res.ok` 已覆盖 3xx，但请让意图明确）。`src/invitees-page.js` 浏览器端的 `redirect: "error"` 合法，不改。
   在 `tests/admin-invitees.test.js` 的 fetch mock 里记录 `init.redirect` 与 `init.cache`，对 GET 和 PUT 断言 `redirect === "manual"`；新增用例：上游返回 302（带 Location）→ 502 且无泄露。
2. **Minor**：删除时不要套用新增的严格邮箱正则。删除只要求：字符串、规范化（trim+小写）后非空、≤254、与 confirm 相同、不是管理员；之后按现有名单精确匹配（不存在 → 404）。新增保持严格正则。补测试：名单里有一个不符合严格正则但合法的邮箱（例如 `user!tag@example.com` 或顶级域为 punycode 的 `@example.xn--p1ai` 之类，务必是 example 域假地址）可以被删除。
3. **Minor**：`buildPolicyUpdate` 改为保留 GET 返回的所有字段（而不是白名单），只去掉已知只读字段（`id`、`uid`、`created_at`、`updated_at`、`app_count`、`reusable`、`precedence`）和值为 null/undefined 的字段；只替换 `include`（且只改其中的 email 规则，非 email 规则与顺序不变）。更新测试：GET 结果里出现一个未知可写字段（如 `future_field: "x"`）时 PUT 原样带上；只读字段不带。
4. **Minor**：`docs/INVITEE-ADMIN.md` 第 3 步写明：`ADMIN_ACCESS_AUD` 不是机密，必须通过 PR 提交进 `wrangler.jsonc` 并合并到 main 后再部署；只在本地改会在下次部署时被重置为空，入口变 503。
5. **Minor**：`AGENTS.md` 恢复硬约束：不得放宽 Access 策略——不得向共享策略加入非 email 的 include 规则（everyone、域名、组、IP 等），不得放松 require/exclude，不得删除 Access 应用；受邀人邮箱的增删只由 Alan 通过 `/admin/invitees` 或其明确要求进行。

## Nit（做）
6. AGENTS.md 的 Checks 段加上 admin 测试文件，以及部署后检查：预览 `/admin/invitees` 为 503；生产匿名访问跳转 Access 登录。
7. `HEAD /admin/invitees/list` 不调用 Cloudflare API，直接返回 200 空 body 与相同头（GET 照旧）。相应调整/补测试。
8. `/admin` 与 `/admin/`：鉴权通过后 302 到 `/admin/invitees`（鉴权失败照旧 403/503）。补测试。
9. 补断言：页面 HTML 不含 `innerHTML`；预览形状（env 无任何 ADMIN_* 且无 JWT）→ 503。

## 允许 / 禁止
- 允许：修改 src/、tests/admin-invitees.test.js、docs/INVITEE-ADMIN.md、AGENTS.md；运行 `npm test`、`bash scripts/check-no-private.sh`。
- 禁止：git commit/push（编排者提交）、部署、联网、真实 Cloudflare 调用、wrangler 登录/secret、改其它文件或目录；不得出现真实邮箱（仅 @example.com 等 example 域）或任何 token；不得删除/弱化现有断言。现有全部测试必须通过。

## 返回
逐条改动（文件:要点）、`npm test` 汇总（tests/pass/fail）、check-no-private 输出、未做项及理由。
