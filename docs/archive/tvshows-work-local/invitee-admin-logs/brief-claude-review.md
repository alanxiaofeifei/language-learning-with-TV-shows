# 委派：独立代码审查（只读）

## 任务目标
独立审查 GitHub PR #12（https://github.com/alanxiaofeifei/language-learning-with-TV-shows/pull/12）：站长专用受邀人管理入口 `/admin/invitees`。工作目录即为该仓库的 `feat/invitee-admin` 工作树，相对 `main`（`fdeb82a`）的完整 diff（`git diff fdeb82a..HEAD`），当前 HEAD 为 `7eccd7a9d269ca2a4c2ed3355e28612b1ac0234e`。这是一次独立审查：不要假设此前任何审查结论正确或已覆盖，请自己读完整改动（实现、测试、文档、配置）。

## 需求（审查依据）
- 名单唯一来源 = Cloudflare Access 可复用策略「TV study: Alan + Linh via Google」的 include email 规则；Worker/代码/KV 不得再存一份。策略还有 require（Google 登录方式）、exclude、session_duration 等字段，更新时必须原样保留；include 中非 email 规则原样保留。PUT 是整体替换：先 GET，只改 include 里的 email 规则。
- 入口只有 Alan：独立 Access 应用（AUD 来自 `ADMIN_ACCESS_AUD`），Worker 再验 JWT（签名/aud/iss/exp）且 email == `ADMIN_EMAIL`（secret）。受邀人（持 /private 应用的 JWT）必须被拒；无 JWT 被拒；配置缺失 fail closed。`ADMIN_ACCESS_AUD` 与 `ACCESS_AUD` 相同视为配置错误 → 503。预览环境无管理配置 → 503。本 PR 未部署、未创建 Access 应用或 API token。
- 增删需二次确认；删除需 body `confirm == email`；不能删 `ADMIN_EMAIL`；不能清空；校验邮箱格式；重复 409；不存在处理；上限 50；非法邮箱在调 API 前就拒。API 失败 → 安全的错误响应（统一 502），不泄露 token/邮箱或上游错误内容。
- CSRF 防护（同源 Origin + application/json + 绑定 JWT 的 X-CSRF-Token），点击劫持/XSS/CSP、缓存头（no-store、noindex、X-Frame-Options: DENY、nosniff、no-referrer、nonce CSP）；页面用 textContent 渲染。
- 日志不打印完整邮箱或 token；仓库中不得有真实邮箱或密钥（公开仓）。
- `/private/*` 与公开路径的原有行为不得回归。
- 文档（docs/INVITEE-ADMIN.md、AGENTS.md）中的部署步骤、token 最小权限（Account › Access: Apps and Policies › Edit）是否正确、可执行；是否提醒关键安全配置。
- 测试（tests/admin-invitees.test.js 等）是否真的在断言上述需求（而非恒真/断言过弱/mock 掩盖问题）；fetch mock 是否在每个测试后恢复、有无测试间串扰；测试数据是否只有假邮箱（如 @example.com）、无真实密钥。

## 允许 / 禁止
只读：可读文件、`git diff/log/show`、运行 `npm test` 与 `bash scripts/check-no-private.sh`。禁止修改任何文件、提交、推送、联网调用 Cloudflare 或 GitHub、创建/提交 PR review。不要输出任何真实邮箱。

## 返回
按严重度（blocker / major / minor / nit）列出问题：文件:行号、问题、为何有害、具体修改建议；列出核对通过的关键项；最后给结论 approve / request-changes。实事求是，没发现问题就说没有，不要凑数。把完整审查报告写在标准输出（不要写仓库内文件）。
