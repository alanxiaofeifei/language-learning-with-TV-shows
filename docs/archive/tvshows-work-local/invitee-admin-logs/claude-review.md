# PR #12 独立审查报告（`feat/invitee-admin`，HEAD `7eccd7a`，对比 `fdeb82a`）

**结论：request-changes。** 共 1 个 blocker：管理入口部署到生产后，每一次 Cloudflare API 调用都会失败，名单的读取、添加、删除全部返回 502。失败方向是关闭的，不会泄露数据或放行越权访问。其余是 minor 和 nit。

`npm test` 78 项全部通过，`check-no-private.sh` 结果为 ok（150 files）。diff 里出现的邮箱都是 `@example.com` 的各种大小写写法，新增代码没有任何 `console.*`。

## Blocker

**1. `src/invitees.js:90`：`redirect: "error"` 在 Workers 运行时不可用**
- **问题**：`requestPolicy` 调用 fetch 时用了 `{ redirect: "error", ... }`。workerd 只接受 `"follow"` 和 `"manual"`，传入 `"error"` 会直接抛 TypeError。本仓库 `node_modules/@cloudflare/workerd-linux-64/bin/workerd`（1.20261123.1）里能找到报错原文：`Invalid redirect value, must be one of "follow" or "manual" ("error" won't be implemented since it does not make sense at the edge; use "manual" and check the response status code).`
- **为何有害**：这个异常会被第 105 行的 `catch` 吞掉并转成 502。结果是生产上 `/admin/invitees/list`、`add`、`remove` 全部返回 502，功能完全不可用。测试跑在 Node 里，Node 支持 `"error"`，fetch mock 也不检查 `init.redirect`，所以测试发现不了。
- **核实程度**：我试过用本地 Miniflare 实际运行，但这个 beta 版的配置格式和 README 不一致，没能跑起来。上述结论依据的是二进制里的报错字符串，这段字符串正好对应 workerd 的参数校验逻辑。
- **修改建议**：
  - 改为 `redirect: "manual"`。现有的 `if (!res.ok) throw` 已经会把 3xx 当作失败，安全语义不变。
  - 测试 mock 记录 `init.redirect` 和 `init.cache`，断言 `redirect === "manual"`。
  - 最好在部署前用 `wrangler dev` 或 vitest-pool-workers 在 workerd 里冒烟一次 list 请求（上游用 mock）。
- 浏览器页面脚本里的 `redirect: "error"`（`src/invitees-page.js:64`）在浏览器中是合法的，不需要改。
- `cache: "no-store"` 在 compat date 2024-11-11 之后的 workerd 中受支持，本项目的 `2026-11-24` 没问题。

## Minor

**2. `src/invitees.js:39-41`：删除也套用新增时的严格邮箱正则**
- **问题**：`prepareRemove` 先调用 `validatedEmail`。如果策略里已有的邮箱不符合本地正则，删除时会直接返回 400。例如：顶级域是 punycode `xn--…`、顶级域含数字、本地部分含 `!#$&*=?^{|}~`，或者是在 Cloudflare 控制台加进去的地址。
- **为何有害**：这类邮箱会出现在列表里，也有删除按钮，但永远删不掉，只能回 Cloudflare 控制台处理。
- **修改建议**：新增时保留严格正则。删除时只要求非空、≤254 字符、规范化后与 `confirm` 相同，再由现有的“不存在 → 404”逻辑把关。

**3. `src/invitees.js:66-78`：PUT 字段用白名单，未知字段会被悄悄丢弃**
- **问题**：需求要求更新时其他字段原样保留。现在 `buildPolicyUpdate` 只复制 WRITABLE 列出的字段。如果 Cloudflare 以后给策略加了新的可写字段，GET 能读到，但 PUT 时会丢掉，被重置成默认值。
- **修改建议**：维护一个已知只读字段列表（`id`、`created_at`、`updated_at`、`app_count`、`reusable`、`precedence`）。如果 GET 结果里出现不在“WRITABLE ∪ 只读 ∪ include”中的非空字段，就以 502 拒绝写入（fail closed），并补一个测试。
- 按我对当前 API 的了解，现有白名单是全的。我没有联网核对（任务禁止）。

**4. `docs/INVITEE-ADMIN.md` 第 3 步：没说明 AUD 要提交进 Git**
- **问题**：`wrangler.jsonc` 里的 vars 每次部署都会覆盖线上值。文档只写了“填入”，没写“提交”。
- **为何有害**：如果只在本地改、不提交，下次从 `main` 部署时 `ADMIN_ACCESS_AUD` 会被重置为空字符串，管理入口静默变成 503。安全上没问题，但会让人困惑。
- **修改建议**：写明 AUD 不是机密，应通过 PR 提交到 `wrangler.jsonc`，并且先合并再部署。

**5. `AGENTS.md:7`：删掉了 “never widen the Access policy”**
- **问题**：新文字只写了“Agents may change the list only at Alan's explicit request”。原来那条更宽的硬性约束没有了：禁止往共享策略里加 `everyone`、域名、组或 IP 这类非邮箱规则。
- **修改建议**：恢复类似的规定，例如 “Never add non-email include rules or relax require/exclude on the shared policy.”

## Nit
6. AGENTS.md 的 Checks 段没有提到新增的 admin 测试，也没有列部署后的 /admin 检查：预览环境 `/admin/invitees` 应为 503，生产匿名访问应跳转 Access 登录。
7. `src/worker.js:166-167`：对 list 接口的 HEAD 请求会真实请求一次 Cloudflare API。只有管理员能触发，影响很小，可以直接返回。
8. `/admin` 根路径在认证后返回 404，可以 302 跳转到 `/admin/invitees`，方便使用。
9. 测试还可以补几项断言：
   - 页面 HTML 不含 `innerHTML`，并且只用 `textContent` 渲染。
   - 预览环境的形状（env 里没有任何 ADMIN_*、请求不带 JWT）返回 503。
   - 第 1 条提到的 redirect 选项断言。

## 核对通过的关键项
- **名单来源**：名单只来自共享策略 include 中的 email 规则，代码、KV、vars 里没有第二份。写入流程是先 GET 再整体 PUT，只改 include 中的 email 规则。include 里的非邮箱规则保持原顺序，require 和 exclude 原样回传。只读字段和值为 null 的字段会被省略，值为 false 或空字符串的字段会保留。页面显示的是 PUT 返回的结果。
- **身份校验**：
  - 用 `verifyAccess` 校验 RS256 签名、kid、`ADMIN_ACCESS_AUD`、iss、exp 和 nbf，再把 email 规范化后与 `ADMIN_EMAIL` 比对。
  - 持 private AUD 的 JWT、受邀人邮箱、缺 email 的 JWT（含服务令牌）、坏签名、错误签发者、过期 JWT、无 JWT，一律返回 403，且不会调用 API。
  - 6 项配置中任一缺失或为空白，或者 `ADMIN_ACCESS_AUD` 与 `ACCESS_AUD` 相同（去空白后比较），返回 503。
  - 预览环境的 vars 里没有管理配置，访问返回 503。`wrangler.jsonc` 顶层的 `assets.run_worker_first` 会被预览环境继承，所以预览的 /admin 也会先进 Worker。
- **写操作校验**：
  - 非法邮箱、`confirm` 不一致、试图删除管理员，都会在调用 API 之前被拒绝。
  - 重复添加返回 409（不区分大小写），删除不存在的邮箱返回 404，删光最后一个邮箱返回 409，上限 50 条（从 49 加到 50 允许，从 50 再加返回 409）。
  - 每次只调用配置中固定的账户和策略 URL，带 10 秒超时。
  - 所有上游失败统一返回 502，响应体不含上游内容、token 或邮箱（测试断言了响应里没有 `@` 和 token）。
- **CSRF**：同源 Origin（scheme、host、port 都核对）、`application/json` 类型、绑定当前 JWT 的 `X-CSRF-Token` 三者缺一即 403。这个检查放在认证之后，不会调用 API。
- **页面安全**：
  - 管理响应都带 `no-store`、`noindex`、`X-Frame-Options: DENY`、`nosniff`、`no-referrer`。
  - CSP 是 `default-src 'none'`，script 和 style 用每次请求重新生成的 nonce，并设置了 `frame-ancestors 'none'`、`form-action 'none'`、`base-uri 'none'`、`connect-src 'self'`。
  - HTML 里只插入 nonce（hex）和 CSRF token（base64url），邮箱通过 JSON 获取后用 `textContent` 渲染。添加和删除都先经过 `window.confirm`。
- **无泄露**：日志不打印邮箱或 token（没有任何日志语句）。仓库里没有真实邮箱或密钥。`CF_ACCOUNT_ID`、`TV_POLICY_ID` 和 AUD 都不是机密。
- **无回归**：/admin 分支在 /private 之前处理，并且只匹配 `/admin` 和 `/admin/*`。`/private/*` 的 JWT 校验、`me.json` 和缓存头都没有变化；用 admin AUD 的 JWT 访问 /private 会返回 403。公开路径照常转给 ASSETS。
- **文档**：
  - token 权限写的是 Account › Access: Apps and Policies › Edit、仅限本账户，这与可复用策略接口的要求一致。文档也如实说明了这个权限可以修改账户内所有 Access 应用和策略，并写了到期轮换和撤销流程。
  - Cookie Path attribute、管理应用只关联 Alan 专用的 Google 策略、secret 用交互方式输入、部署前要先构建 `site/private`、验证清单、回滚步骤（删除 secret 后返回 503，名单变更不会随之回滚），这些都写到了。
- **测试质量**：
  - `withMockFetch` 和 `AbortSignal.timeout` 的替换都在 `finally` 中恢复，并且每个测试都重置 JWKS 缓存。node:test 每个文件单独一个进程，文件内的测试按顺序执行，不会互相串扰。
  - 断言是实打实的：PUT 请求体逐字段核对，校验失败的用例断言 API 调用次数为 0，坏签名用的是同一个 kid 的另一把密钥。不存在恒真的断言。
  - 测试数据只用了 `@example.com` 和 `test-token-not-real`。
  - 唯一被 mock 掩盖的问题就是第 1 条：Node 和 workerd 的 fetch 行为不一样。
