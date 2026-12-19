# 委派：按审查意见修复（feat/invitee-admin，HEAD 17be0a7）

## 任务目标
在当前 worktree 修复独立审查提出的以下问题（审查原文：/workspace/tvshows-work/invitee-admin-logs/agy-review.log）。不要写新测试文件（测试由另一工具负责）。

1. 移除生产代码里的测试注入钩子 `env.__fetch`：`requestPolicy` 直接用全局 `fetch`（测试会替换 `globalThis.fetch`）。删除未使用的 `maskEmail`（及 worker.js 中对它的再导出）；其它纯函数导出保留（测试要用）。
2. `buildPolicyUpdate`：跳过值为 `null`/`undefined` 的字段，保留 `false`、`""`、`[]`、`0` 等；同步改注释。
3. `docs/INVITEE-ADMIN.md` 部署步骤：为 `/admin` Access 应用开启 Cookie 的 **Path attribute**（使 `CF_Authorization` 仅作用于 `/admin`，避免与 `/private` 会话互相覆盖）；说明若不开启会出现的现象。
4. 管理响应加 `X-Content-Type-Options: nosniff`；所有管理配置（ADMIN_ACCESS_AUD、ADMIN_EMAIL、CF_ACCOUNT_ID、TV_POLICY_ID、CF_ACCESS_API_TOKEN、ACCESS_TEAM_DOMAIN）统一 trim 后再使用；若 `ADMIN_ACCESS_AUD` 与 `ACCESS_AUD`（trim 后）相同，视为配置错误 → 503 fail closed。
5. POST 的无状态校验（邮箱格式/长度、remove 的 confirm 一致、禁止删管理员）提前到调用 Cloudflare GET 之前；依赖名单的校验（重复、不存在、上限、最后一个）仍在 GET 之后。上游 `fetch` 加 `signal: AbortSignal.timeout(10_000)`，超时按 API 失败处理（502）。

## 允许 / 禁止
- 允许：修改本 worktree 文件，运行 `npm test`、`bash scripts/check-no-private.sh`、/tmp 下临时自测。
- 禁止：git commit/push（Git 元数据在沙箱外，编排者负责提交）、部署、联网、真实 Cloudflare 调用、改其它目录；文件中不得出现真实邮箱（仅 `@example.com`）或任何 token。现有 66 个测试必须通过。

## 返回
改动清单（文件:要点）、`npm test` 与 check-no-private 结果、未处理项及理由。
