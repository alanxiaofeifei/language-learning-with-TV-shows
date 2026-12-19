## 做了什么
站长专用的「受邀人管理」入口 `/admin/invitees`：Alan 可以查看、增加、删除能访问 `/private` 的邮箱。**未部署**；入口在部署步骤完成前返回 503（fail closed）。

## 名单在哪（只读调查结论）
- 唯一来源：Cloudflare Access **可复用策略**「TV study: Alan + Linh via Google」（id 见 `TV_POLICY_ID`），`include` = 邮箱规则，`require` = Google 登录方式，`exclude` 为空。同一策略挂在「TV study private」(tv.alanzhu.dev/private) 和孤立的「TV study private (preview)」上（后者由 #11 退役）。
- 账户内**没有** Access Group。
- Worker 侧**没有**允许列表：`/private/*` 只验 Access JWT；`USER_PREFS` 只是显示偏好（不是授权）。所以无需收敛，入口直接读写这条策略，不在 Worker/KV/代码里另存名单。删掉某人后其 `USER_PREFS` 条目无害（无法登录就用不到）。

## 设计
| 项 | 方案 |
| --- | --- |
| 路径 | `/admin/invitees`（页面）、`GET /admin/invitees/list`、`POST /admin/invitees/add`、`POST /admin/invitees/remove`。`/private` 前缀已被受邀人可通过的 Access 应用覆盖，所以管理入口用独立前缀 `/admin`，才能挂只放 Alan 的独立 Access 应用。页面由 Worker 生成，不放进 `site/` 静态资源。 |
| 边缘 | 新 Access 应用「TV study invitee admin」`tv.alanzhu.dev/admin`，独立策略只 include Alan 邮箱 + require Google；开 Cookie Path attribute；session 1h（部署时手动建，本 PR 不改 Access）。 |
| Worker 二次校验 | JWT 签名/iss/exp + aud == `ADMIN_ACCESS_AUD`，且 email == secret `ADMIN_EMAIL`。受邀人的 `/private` JWT 因 aud 不同被拒；`ADMIN_ACCESS_AUD` 与 `ACCESS_AUD` 相同视为配置错误 → 503。配置缺失 → 503。 |
| 写名单 | 只调官方 API `GET`/`PUT /accounts/{id}/access/policies/{policy_id}`。PUT 是整体替换：先 GET，只改 include 里的 email 规则，其余规则与可写字段原样保留（null 字段不发送），10s 超时。 |
| 防误操作 | 增删前浏览器二次确认；删除需 body `confirm == email`；不能删 `ADMIN_EMAIL`；不能删光；重复 409；上限 50；非法邮箱 400（在调 API 前就拒）。 |
| CSRF / 其它 | POST 需同源 `Origin` + `application/json` + `X-CSRF-Token = SHA-256(JWT)` 派生值；`no-store`、`noindex`、`X-Frame-Options: DENY`、`nosniff`、`no-referrer`、nonce CSP；页面用 textContent 渲染。 |
| 隐私 | 仓库无真实邮箱（`check-no-private.sh` 通过）；Worker 不打印邮箱或 token；API 错误统一 502，不回显上游错误内容。 |

## 部署步骤清单（需 Alan 确认后执行，本 PR 未做）
详见 `docs/INVITEE-ADMIN.md`：
1. 建 Access 应用「TV study invitee admin」：`tv.alanzhu.dev/admin`，独立 Allow 策略：Include 只放 Alan 邮箱，Require Google 登录方式；Cookie Path attribute 开；session 1h。
2. 把新应用 AUD 填到 `wrangler.jsonc` 的 `ADMIN_ACCESS_AUD`（提交一个小 commit）。
3. 建 API token：**Account › Access: Apps and Policies › Edit**，Account Resources 只选本账户，建议设到期日；存 1Password。
4. `npx wrangler secret put CF_ACCESS_API_TOKEN`、`npx wrangler secret put ADMIN_EMAIL`（交互输入，不进命令行/日志）。
5. 按仓库流程构建 `site/private/` 后 `npx wrangler deploy`，按文档验证清单实测。

## Token 权限说明
最小可用权限是 **Access: Apps and Policies Write（UI 中为 Edit）**，范围仅本账户；更新可复用策略的接口只接受这一权限。Cloudflare 无法把 token 限到单条策略，所以它理论上能改本账户所有 Access 应用/策略（包括 Financial 等）。缓解：只存 1Password + Worker secret；代码只访问固定的账户与策略 ID；设到期日并轮换；泄露即撤销。改用 Access Group 也需要同样宽的 “Access: Organizations, Identity Providers, and Groups” 写权限，且要改现有策略，所以不采用。

## 测试
见下方评论（绑定 commit）。

## 不在本 PR
不建 token、不改 Access、不部署、不合并。
