# 委派：全量测试 + workerd 本地冒烟（feat/invitee-admin，HEAD d297279）

## 目标
1. 运行 `npm test` 与 `bash scripts/check-no-private.sh`，记录汇总。
2. 在真实 workerd 运行时（本仓库 node_modules 里的 wrangler 4.167.0 / workerd，用 `npx wrangler dev --local` 或 `wrangler dev` 的本地模式）冒烟验证：`src/invitees.js` 调 Cloudflare API 时传给 fetch 的参数在 workerd 中合法（之前 `redirect: "error"` 在 workerd 会抛 TypeError，已改为 "manual"）。
   做法建议：在 /tmp 下（不要放进仓库）建一个冒烟 Worker 入口，例如 /tmp/invitee-smoke/smoke.js：import 仓库的 `src/worker.js`；在模块里替换 `globalThis.fetch`：对每次调用先执行 `new Request(url, init)`（workerd 会校验 redirect/cache 等参数，非法即抛错），记录 method/url/redirect/cache，然后返回 mock 响应——JWKS（`.../cdn-cgi/access/certs`）返回冒烟内用 WebCrypto 生成的 RSA 公钥，Cloudflare 策略 GET/PUT 返回假策略（@example.com 假邮箱）。在 fetch handler 中签一个有效管理 JWT，依次调用 `worker.fetch` 请求 GET `/admin/invitees`（取页面里的 CSRF token）、GET `/admin/invitees/list`、POST add、POST remove（带正确 Origin/Content-Type/X-CSRF-Token），把各状态码与记录的 fetch 参数作为 JSON 返回。用独立的 /tmp wrangler 配置（name 随意、`workers_dev`/路由都不要、compatibility_date 2026-11-24、vars 用假值：ACCESS_TEAM_DOMAIN=https://team.example.com、ACCESS_AUD=aud-private、ADMIN_ACCESS_AUD=aud-admin、CF_ACCOUNT_ID=acc、TV_POLICY_ID=pol、CF_ACCESS_API_TOKEN=test-token-not-real、ADMIN_EMAIL=admin@example.com）启动本地 dev，`curl http://127.0.0.1:<port>/` 拿结果，然后停止 dev 进程。
   期望：list 200、add 200、remove 200，所有对 api.cloudflare.com 的调用 redirect=="manual"；再用 `redirect:"error"` 构造一次 `new Request` 证明 workerd 确实会拒绝（作对照）。
   另外直接用仓库 wrangler.jsonc 本地起一次 `wrangler dev --local`（不加 admin secret），curl `/`（应 200）与 `/admin/invitees`（应 503，因为本地无 ADMIN 配置），确认 Worker 能在 workerd 中加载。

## 允许 / 禁止
- 允许：读仓库；在 /tmp 下建文件；运行 npm test、check-no-private、本地 wrangler dev（仅 --local / 本地模式）、curl 127.0.0.1。
- 禁止：修改仓库任何文件、git commit/push、`wrangler deploy`、`wrangler login`、secret 操作、远程模式 dev、任何对 api.cloudflare.com 或其它外部地址的真实请求；真实邮箱或密钥。结束时务必杀掉你启动的 wrangler dev 进程。
- 若 wrangler dev 因缺登录/网络而无法本地启动，如实报告错误原文后停止，不要尝试登录。

## 返回
npm test 汇总（tests/pass/fail）、check-no-private 输出、冒烟每步状态码与 fetch 参数、对照实验结果、所用命令、遇到的问题。
