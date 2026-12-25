# 受邀人管理

Alan 登录生产站的 `/admin/invitees` 后，可以查看、添加和删除有权访问 `/private` 的邮箱。生产私有应用和遗留的孤立 preview Access 应用（删除须经 Alan 明确批准）共用 Cloudflare Access 可复用策略 **TV study: Alan + Linh via Google**。这条策略的 `include` 邮箱规则是唯一名单，一次修改会同时影响两个应用。Worker 每次从 Cloudflare 读取名单。`USER_PREFS` 只用于显示偏好。

## 身份与写入

管理页位于独立的 `/admin` 路径，由仅允许 Alan 使用 Google 登录的 Access 应用保护。Worker 在每个管理请求上校验 JWT 的签名、签发者、有效期和管理应用的 AUD，再将其中的邮箱与 `ADMIN_EMAIL` 比对。管理配置不全时（例如本地运行 `wrangler dev` 时未配置管理入口），Worker 返回 503。

页面通过 `GET /admin/invitees/list` 读取名单。添加和删除会先打开原生 `<dialog>` 确认弹窗显示目标邮箱（删除时默认聚焦「取消」），确认后向 `/admin/invitees/add` 或 `/admin/invitees/remove` 提交 JSON。Worker 校验同源 Origin、JSON 类型和绑定当前 JWT 的 CSRF 请求头。删除还须提交相同的确认邮箱。管理员和最后一个邮箱均受保护，新增后最多可有 50 条邮箱规则。

页面下方还提供纯前端的「快速上手邀请链接 & 欢迎文案」生成器：可按受邀人常用语言（越南语 / 简体中文 / 繁體中文 / English 及其他国家）与首页默认语种生成带 `?ui=&explain=&langs=&showVi=` 参数的链接和欢迎文案（内含 Google 登录提示与浏览器本地进度备份提醒）。新受邀人打开该链接后即会自动配置前端偏好，无需每次手动改写 `USER_PREFS`；未带参数时也会按浏览器语言自动选择默认界面语言（已配置 `USER_PREFS` 的账户仍以服务端配置为准）。

每次写入先 GET 最新策略，调整邮箱规则，再 PUT 整条策略。其余规则保持原有顺序，其他可写字段沿用 GET 的值。页面展示 Cloudflare 返回的结果。请一次完成一项改动，同时从多个标签页或 Cloudflare 控制台编辑可能造成相互覆盖。若出现 502，先刷新核对名单，再决定是否重试。

## 生产部署清单

1. 在 Cloudflare Zero Trust 的 Access 应用中创建自托管应用 **TV study invitee admin**，域名和路径为 `tv.alanzhu.dev/admin`，覆盖其子路径。会话时长建议设为 1 小时。在该应用的 Cookie 设置中开启 **Path attribute**，将管理会话的 `CF_Authorization` Cookie 限定在 `/admin`。若未开启，登录管理页或私有内容时可能覆盖另一边的会话，切换页面会被要求重新登录，已打开的管理页也可能因登录重定向而提交失败。
2. 为该应用创建独立的 Allow 策略。Include 只填 Alan 的邮箱，Require 指定 Google 登录方式。确认该应用只关联这条管理员策略。
3. 将新应用的 Application Audience (AUD) 填入 `wrangler.jsonc` 生产 vars 的 `ADMIN_ACCESS_AUD`，确认它与私有应用的 `ACCESS_AUD` 不同。AUD 是公开标识。必须通过 PR 提交这项 `wrangler.jsonc` 变更，合并到 `main` 后再部署。若只在本地填写，下次从 `main` 部署时会将它重置为空，管理入口会返回 503。核对 `CF_ACCOUNT_ID` 和 `TV_POLICY_ID` 指向共享的私有内容策略。
4. 创建 Cloudflare API token，权限选 **Account › Access: Apps and Policies › Edit**，账户资源只选本账户。可设置到期日并安排轮换。将 token 保存在 1Password。
5. 在生产 Worker 上分别运行以下命令，在交互提示中输入值。避免把值写进命令、日志或仓库。

   ```sh
   npx wrangler secret put CF_ACCESS_API_TOKEN
   npx wrangler secret put ADMIN_EMAIL
   ```

6. 确认已获生产部署授权。在带有完整私有数据的发布目录按仓库流程运行 `python3 pipeline/build_site_data.py WORKDIR`（替换为实际工作目录），确认 `site/private/` 中待上传的私有数据、样例 SRT 和音频已就绪，再运行 `npx wrangler deploy`。

## 验证清单

- 匿名访问生产首页应为 200。匿名访问 `/private/data/index.json` 应以 302 跳转到 `alaninsights.cloudflareaccess.com`。匿名打开管理页或其列表接口应进入管理应用的 Access 登录流程。
- 用普通受邀人的 Google 账户确认可访问私有内容，但无法打开管理页或读取列表。用 Alan 的账户登录管理应用，核对名单和「你（管理员）」标识。
- 经 Alan 授权，用他控制的测试邮箱添加一条记录。刷新页面，再对照 Cloudflare 策略确认邮箱出现、Google 登录要求和其他规则保留。确认重复添加返回 409。删除同一测试邮箱并刷新核对。
- 管理响应均应带 `Cache-Control: no-store`、`X-Robots-Tag: noindex`、`X-Frame-Options: DENY`、`X-Content-Type-Options: nosniff` 和 `Referrer-Policy: no-referrer`。管理页还应带使用 nonce 的 CSP。在有效管理会话中，缺少 CSRF 请求头的写请求应返回 403。本地运行 `wrangler dev` 且缺少管理配置时，管理路径应返回 503。

## Token 权限与回滚

Cloudflare 的这项写权限可以修改所选账户内的所有 Access 应用和策略，无法限定到单条策略。运行时凭据只存放在生产 Worker secret 中。代码只向配置中固定的账户和策略 ID 发送 GET 或 PUT。按到期日轮换 token，更新 Worker secret 后再撤销旧 token。若怀疑泄露，应在 Cloudflare 立即撤销 token。

要停用入口，可删除生产 secret（例如 `npx wrangler secret delete CF_ACCESS_API_TOKEN`），使管理路由返回 503，或回滚到添加管理入口前的 Worker 版本。保留 Access 应用。名单始终保存在 Cloudflare，回滚 Worker 不会撤销已完成的名单变更，如需恢复名单，由 Alan 核对并单独处理。
