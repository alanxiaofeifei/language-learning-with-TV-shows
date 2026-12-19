## PR #12 复核（HEAD `d297279`，对比上次审查的 `7eccd7a`）

**结论：approve。** 没有 blocker 或 major。建议在同一个 PR 里顺手修掉下面几处文档问题，都是合并 main 后留下的 preview 旧描述。

我自己跑了 `npm test`：79 项全部通过。`bash scripts/check-no-private.sh` 结果为 ok（150 files）。agy 的 workerd 冒烟日志与我看代码的结论一致：所有 API 调用都是 `redirect: "manual"`，`"error"` 在 workerd 里会抛 TypeError。

### 上次的问题都已修好
- **Blocker（redirect）**：已修好。`src/invitees.js:84` 改成了 `"manual"`。`src/invitees.js:92` 把 3xx、status 0 和 opaqueredirect 都当作失败，返回 502。测试覆盖了 302 带 Location、opaqueredirect、`Response.error()` 三种情况，并断言 502 响应没有 Location 头、响应头和响应体都不含邮箱或 token。测试也断言了每次调用都是 `redirect === "manual"`、`cache === "no-store"`。
- **删除校验放宽**：已修好。`src/invitees.js:40-49` 删除时只要求非空且不超过 254 字符，并且确认邮箱一致。
  - 管理员邮箱不分大小写都会返回 409，删光邮箱返回 409，名单里不存在的条目（包括 `bad-email`）先 GET 后返回 404，不会 PUT。
  - `ruleEmail` 对非 email 规则返回空字符串，所以删除不可能误伤非 email 规则。
  - 新增时仍用严格正则，`user!tag@` 返回 400。
  - 新测试覆盖了名单中已有的非常规地址：可以删除，PUT 只少这一条。
- **PUT 保留字段**：已修好。`src/invitees.js:67-72` 只去掉只读字段（`id/uid/created_at/updated_at/app_count/reusable/precedence`）和值为 null 的字段，其余原样回传，只替换 include。测试断言了 `future_field` 被保留、只读字段被省略。
- **HEAD list**：已修好。`src/worker.js:150-152` 在认证和方法检查之后直接返回，不调 API。测试断言 HEAD 与 GET 的响应头一致，且调用次数没有增加。
- **`/admin` 跳转**：已修好。`src/worker.js:147-149` 在认证之后才返回 302 到 `/admin/invitees`，未认证仍是 403，缺配置仍是 503。测试覆盖了 `/admin` 和 `/admin/` 的 GET 和 HEAD。
- **AGENTS.md 硬约束**：已恢复。
  - `AGENTS.md:8`：“不得放宽 Access 策略”，即不加非 email 的 include 规则，不放松 require/exclude，也不放宽 /admin 应用的 Alan 专用策略。
  - `AGENTS.md:9`：恢复为“任何 Access 应用（生产、管理或遗留）都不得在未经 Alan 明确批准时删除”。
  - `workers_dev` 和 `preview_urls` 仍禁止设为 true。
  - Checks 段补上了 admin 测试和部署后的 `/admin` 检查。
- **AUD 提交流程**：已修好。`docs/INVITEE-ADMIN.md:17` 写明 AUD 是公开标识，必须通过 PR 提交并合并到 main 后再部署，也说明了只在本地填写的后果（管理入口返回 503）。
- **配置与 README**：`wrangler.jsonc` 删掉了 preview env，`workers_dev` 和 `preview_urls` 仍为 false。README 和 AGENTS.md 已改为用 `wrangler dev` 在本地测试。
- **仓库无真实邮箱或密钥**：在 src、tests、docs、scripts、AGENTS.md、README.md 和 wrangler.jsonc 里搜邮箱，只命中测试中的 `@example.com` 和 `@example.test`。`CF_ACCOUNT_ID`、`TV_POLICY_ID` 和 AUD 都是非机密标识。

### Blocker / Major
无。

### Minor
1. **`docs/INVITEE-ADMIN.md` 第 7、17、33 行还在写 preview 环境**
   - 第 7 行：“预览环境缺少管理配置，Worker 返回 503”。
   - 第 17 行：“保留预览环境的配置”。
   - 第 33 行：“预览的管理路径应返回 503”。
   - 原因：PR #11 已经删掉了 preview Worker 和 `env.preview`，所以第 17 和第 33 行在部署清单和验证清单里没法执行，第 7 行描述的情况也不存在了。
   - 建议：第 7 行改为“配置不全时（例如本地 `wrangler dev` 没有管理配置）返回 503”。第 17 行删掉那句。第 33 行改为“本地 `wrangler dev` 没有管理配置时，管理路径返回 503”，与 `AGENTS.md:35` 一致。
2. **`docs/INVITEE-ADMIN.md:3` 与 `AGENTS.md:7` 对共享策略关联了几个应用说法不一**
   - 原因：文档写“生产和预览的私有应用都使用……一次修改会同时影响两个应用”。按 `docs/STATUS.md:7`，孤立的 preview Access 应用确实还挂着这条策略，所以这句话目前没错，但说法像是 preview 环境还在运行。AGENTS.md 只提了生产应用。
   - 建议：改为“生产私有应用，以及待删除的孤立 preview Access 应用（删除须经 Alan 批准）”。
3. **`src/invitees.js:70`：字段透传只用 mock 验证过，没有对真实 API 验证**
   - 原因：如果真实 GET 响应里有一个不在 `READ_ONLY` 里、但 PUT 会拒绝的字段，所有写操作都会 502。这种失败是关闭的，安全上没问题，但功能会不可用。
   - 建议：不用改代码。上线后请按验证清单第 3 条，用 Alan 授权的测试邮箱实际添加和删除一次。如果出现 502，就把那个字段加进 `READ_ONLY`。

### Nit
4. `docs/STATUS.md:8` 还写着“配置不全或 preview 环境 → 503”，同样是 preview 旧描述。第 104-105 行是 preview 的历史记录，可以标成已退役后的历史信息，或者删掉。
5. `docs/STATUS.md:103` 的 “The orphaned preview Access app awaits separate removal” 建议补一句 “requires Alan's explicit approval”，和 `AGENTS.md:9` 呼应。
6. `src/invitees.js:92`：`!res.ok` 本身已经覆盖了 3xx 和 status 0，前面三个判断是多余的。读起来更明确，保留也可以。
7. `tests/admin-invitees.test.js:267` 的变量名 `preview` 改成 `unconfigured` 更贴切，现在已经没有 preview 环境了。

### 结论
**approve。** 上次的 1 个 blocker 和全部 minor、nit 都已修好，也没有引入新的安全问题。Access 相关硬约束已恢复为“不得放宽”和“任何 Access 应用都要 Alan 批准才能删”。测试断言是实打实的，有调用次数、请求参数、逐字段核对和泄露检查。建议合并前修正 minor 第 1、2 条，否则部署清单里会留着没法执行的步骤。
