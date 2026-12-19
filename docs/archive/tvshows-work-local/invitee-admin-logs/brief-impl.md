# 委派：实现「受邀人管理」入口（tv.alanzhu.dev）

## 任务目标
在 Worker `src/worker.js`（仓库 language-learning-with-TV-shows，工作目录即当前 worktree，分支 feat/invitee-admin）中加一个只有站长（Alan）能用的入口，让他查看、增加、删除能访问 `/private` 的受邀人邮箱。

## 已确认事实（只读调查结果）
- 真实名单只有一处：Cloudflare Access **可复用策略**（reusable policy）"TV study: Alan + Linh via Google"，decision=allow，`include` 是若干 `{ "email": { "email": "..." } }` 规则，`require` 是一条 `{ "login_method": { "id": "..." } }`（Google 登录），exclude 为空。该策略同时挂在 Access 应用「TV study private」(tv.alanzhu.dev/private) 和孤立的「TV study private (preview)」上。没有 Access Group。
- Worker 现在**不维护**允许列表：`/private/*` 只验 Access JWT（aud/iss/exp/签名）；`USER_PREFS` 只是按邮箱给显示偏好，不是授权。不要把名单复制到 Worker/KV/代码里。
- 官方 API：`GET /accounts/{account_id}/access/policies/{policy_id}` 和 `PUT /accounts/{account_id}/access/policies/{policy_id}`（"Update an Access reusable policy"，需要 token 权限 "Access: Apps and Policies Write"）。没有 PATCH，**PUT 会整体替换**：必须先 GET，然后只改 include 里的 email 规则，原样保留 name、decision、exclude、require、session_duration 以及 GET 返回中存在的其它可写字段（approval_groups、approval_required、isolation_required、purpose_justification_required、purpose_justification_prompt、mfa_config、connection_rules）；include 里非 email 类规则原样保留、保持顺序。基址 `https://api.cloudflare.com/client/v4`，`Authorization: Bearer <token>`，响应 envelope `{success, errors, result}`。
- 现有 JWT 校验函数 `verifyAccess(token, {team, aud, ...})` 可复用；`tokenFrom(request)` 读 `Cf-Access-Jwt-Assertion` 或 `CF_Authorization` cookie。

## 设计（已定，按此实现）
- 路径：`/admin/invitees`（GET → 管理页 HTML，Worker 内联生成，不放 site/ 静态文件）；`GET /admin/invitees/list` → JSON 列表；`POST /admin/invitees/add`、`POST /admin/invitees/remove`（JSON body）。理由：`/private` 前缀已被受邀人可用的 Access 应用覆盖，管理入口必须在独立前缀，才能挂一个只放 Alan 的独立 Access 应用（部署时手动建，你不用建）。`wrangler.jsonc` 的 `run_worker_first` 加 `"/admin"` 和 `"/admin/*"`。`/admin` 下其他路径 404（验身份之后）。
- 配置（wrangler.jsonc 生产 vars，preview env 不加 admin 配置 → 自动 fail closed）：`ADMIN_ACCESS_AUD`（新 Access 应用的 AUD；仓库里先留空字符串，部署时填）、`CF_ACCOUNT_ID`（填 `ea884be522b147922e986feade4a2cfb`）、`TV_POLICY_ID`（填 `b5835044-0de9-44d8-8db1-fa27807e7af9`）。Secrets（只写名字，不写值）：`ADMIN_EMAIL`（Alan 邮箱）、`CF_ACCESS_API_TOKEN`。任一缺失 → 503「未配置」，不调用 API。
- 鉴权（每个 /admin 请求）：`verifyAccess(token, {team: env.ACCESS_TEAM_DOMAIN, aud: env.ADMIN_ACCESS_AUD})`；失败 403。然后 `payload.email` 小写去空格 === `env.ADMIN_EMAIL` 小写去空格，否则 403（受邀人即使有 /private 的 JWT 也因 aud 不同被拒；即使 aud 对了，邮箱不符也拒）。无 email 的 JWT（service token）拒。
- CSRF：所有 POST 必须 (a) `Content-Type: application/json`；(b) `Origin` 头存在且等于请求 URL 的 origin；(c) 头 `X-CSRF-Token` 等于 `base64url(SHA-256("tv-admin-csrf:" + 当前 JWT 字符串))`（页面渲染时由服务端算好嵌进页面；攻击者拿不到 JWT 就算不出）。任一不符 403。非 GET/HEAD/POST → 405。
- 增加：body `{ email }`。规范化：trim + 小写；校验格式（简单严格正则，长度 ≤ 254，不含空白/逗号/尖括号）；已存在 → 409；email 规则总数上限 50 → 超过 409。
- 删除：body `{ email, confirm }`，`confirm` 必须等于 `email`（规范化后）否则 400。不能删 `ADMIN_EMAIL` → 409；删除后剩余 email 规则不得为 0 → 409；不存在 → 404。
- 每次增删：GET 最新策略 → 计算新 include → PUT → 返回新列表。GET/PUT 失败（网络错误、非 2xx、success:false、返回结构异常）→ 502 `{error:"cloudflare_api_error"}`，不泄露 token、不回显 Cloudflare 原始错误里的邮箱。
- 列表响应：`{ invitees: [{ email, isAdmin }], count }`，仅 email 类 include；只在通过鉴权后返回（邮箱只在 Access 后展示，允许）。
- 日志：禁止打印完整邮箱和 token。若需日志，只用掩码（如 `l***@gmail.com`→ 写一个 `maskEmail` 导出函数，形如首字母 + `***@` + 域名）。
- 所有 /admin 响应：`Cache-Control: no-store`、`X-Robots-Tag: noindex`、`X-Frame-Options: DENY`、`Referrer-Policy: no-referrer`；HTML 加严格 CSP（`default-src 'none'; script-src 'nonce-…'; style-src 'nonce-…'` 或 'self' 等价方案；`connect-src 'self'; form-action 'none'; frame-ancestors 'none'; base-uri 'none'`）。
- 页面（简体中文，简洁）：列表（管理员那行标注「你（管理员）」且无删除按钮）、新增输入框+按钮、删除按钮；新增和删除前都 `confirm()` 二次确认并显示目标邮箱；结果/错误提示；用 textContent 渲染，防 XSS。
- 把 Cloudflare API 调用放在可注入的 `fetchImpl`（例如 `env.__fetch` 或函数参数），便于测试 mock；导出纯函数（如 `normalizeEmail`、`applyAdd`、`applyRemove`、`buildPolicyUpdate`、`maskEmail`、`csrfTokenFor`）。保持 `/private` 与公开路径现有行为不变。

## 文档（同一 PR）
- 新增 `docs/INVITEE-ADMIN.md`：设计、为什么是单一来源、部署步骤清单（建 Access 应用「TV study invitee admin」域名 `tv.alanzhu.dev/admin`，独立策略只 include Alan 邮箱 + require Google 登录方式，session 建议 1h；把其 AUD 填进 `ADMIN_ACCESS_AUD`；建 token：权限 Account › Access: Apps and Policies › Edit，资源仅本账户，可设到期日；存 1Password；`wrangler secret put CF_ACCESS_API_TOKEN` / `ADMIN_EMAIL`；部署；验证清单）、token 风险说明（该权限能改本账户所有 Access 应用/策略，Cloudflare 无法限到单条策略；缓解：只存 Worker secret、代码只访问固定 policy id、可设到期/轮换）、回滚（删 secret 或回滚 Worker 版本；名单本身仍在 Cloudflare）。
- 更新 `AGENTS.md`：现有硬规则 "never widen the Access policy" 改为：受邀人名单只由 Alan 通过 `/admin/invitees` 改（或他明确要求），Agent 不得自行改；加 /admin 说明。
- 不要改 docs/STATUS.md（编排者另行处理）。

## 允许 / 禁止
- 允许：修改本 worktree 内文件、`npm test`、`bash scripts/check-no-private.sh`、本地 git commit（可多次）。
- 禁止：git push、部署、wrangler 登录/secret 操作、任何真实 Cloudflare API 调用、网络请求（除 npm 本地）、改其它仓库或 worktree、删除测试/弱化断言。**任何文件里不得出现真实邮箱**（只用 `@example.com`）；不得写任何 token。字幕/台词不进 Git。
- 不要新写 `tests/admin-invitees.test.js`（测试由另一工具负责）；可在 /tmp 做临时自测，不提交。现有 66 个测试必须保持通过。

## 返回
- 提交的 commit SHA 与简短改动清单；`npm test` 与 `bash scripts/check-no-private.sh` 的输出摘要；已知限制/没把握的点。
- 停止交回的情形：需要真实凭据/网络/部署；设计上发现与上述事实冲突（例如 API 不能保留某字段）——写明证据后停下。
