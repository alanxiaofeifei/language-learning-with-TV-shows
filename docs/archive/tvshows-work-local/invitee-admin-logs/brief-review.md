# 委派：独立代码审查（只读）

## 任务目标
审查当前目录仓库分支 feat/invitee-admin 相对 `fdeb82a` 的改动（`git diff fdeb82a..HEAD`，commit 17be0a7）：给 tv.alanzhu.dev 加了一个站长专用的「受邀人管理」入口 `/admin/invitees`，通过 Cloudflare 官方 API（GET/PUT `/accounts/{account_id}/access/policies/{policy_id}`，可复用 Access 策略，PUT 为整体替换）查看、增加、删除能访问 `/private` 的邮箱。

## 需求（审查依据）
- 名单唯一来源 = 该 Access 可复用策略的 include email 规则；Worker/代码/KV 不得再存一份。策略还有 require（Google 登录方式）、exclude、session_duration 等字段，更新时必须原样保留；include 中非 email 规则原样保留。
- 入口只有 Alan：独立 Access 应用（AUD 来自 `ADMIN_ACCESS_AUD`），Worker 再验 JWT（签名/aud/iss/exp）且 email == `ADMIN_EMAIL`（secret）。受邀人（持 /private 应用的 JWT）必须被拒；无 JWT 被拒；配置缺失 fail closed。
- 增删需二次确认；不能删 Alan 自己；不能清空；校验邮箱格式；重复/不存在处理；API 失败 → 安全的错误响应，不泄露 token/邮箱。
- CSRF 防护（Origin + JSON + 绑定 JWT 的 token），点击劫持/XSS/CSP、缓存头。
- 日志不打印完整邮箱或 token；仓库中不得有真实邮箱或密钥（公开仓）。
- `/private/*` 与公开路径的原有行为不得回归。
- 文档（docs/INVITEE-ADMIN.md、AGENTS.md）中的部署步骤、token 最小权限（Account › Access: Apps and Policies › Edit）是否正确、可执行。

## 允许 / 禁止
只读：可读文件、`git diff/log/show`、运行 `npm test` 与 `bash scripts/check-no-private.sh`。禁止修改任何文件、提交、推送、联网调用 Cloudflare。

## 返回
按严重度（blocker / major / minor / nit）列出问题：文件:行号、问题、为何有害、具体修改建议；最后给结论 approve / request-changes。实事求是，没发现问题就说没有，不要凑数。不要输出任何真实邮箱。
