# 委派：按审查意见加强测试（只改 tests/admin-invitees.test.js）
分支 feat/invitee-admin（HEAD 7e79040）。另一工具对你写的测试的审查意见如下（行号指 7e79040）：

**结论：request-changes。** `7e79040` 的只读静态审查发现以下问题：

- **major** · [tests/admin-invitees.test.js:191](/workspace/tvshows-work/wt-invitees/tests/admin-invitees.test.js:191) 写接口唯一的匿名用例同时带错 CSRF，错误 AUD 和非管理员也只测了列表。即使写接口漏掉管理员鉴权，CSRF 仍可让这组测试全绿。建议对 add、remove 分别传入错误 AUD 和非管理员 JWT，配齐各自有效的 CSRF、Origin 和请求体，断言 403 且策略 API 调用为零。
- **major** · [tests/admin-invitees.test.js:629](/workspace/tvshows-work/wt-invitees/tests/admin-invitees.test.js:629) 真实的 15 ms `AbortSignal.timeout` 不会保持 Node 事件循环存活，可能导致用例被取消。mock 内第 633 行的断言失败也会被 Worker 捕获并转成预期的 502。建议用受控 `AbortController`，在 mock 中记录信号并触发中止，在 `worker.fetch` 返回后断言收到的是同一个信号、且中止事件确实发生。
- **minor** · [tests/admin-invitees.test.js:311](/workspace/tvshows-work/wt-invitees/tests/admin-invitees.test.js:311) 增删成功用例的 PUT mock 原样回显提交的名单，Worker 即使直接返回本地计算结果也能通过。建议让上游返回不同的邮箱顺序，并分别断言 PUT 请求体和客户端收到的顺序。
- **minor** · [tests/admin-invitees.test.js:582](/workspace/tvshows-work/wt-invitees/tests/admin-invitees.test.js:582) 两个非 2xx 样例的响应体本身也会触发 502，删掉 HTTP 状态检查仍可通过。建议用 HTTP 500 搭配结构完整的 `success: true` 策略响应，单独验证状态检查。
- **minor** · [tests/admin-invitees.test.js:560](/workspace/tvshows-work/wt-invitees/tests/admin-invitees.test.js:560) 所谓“缺少 Content-Type”的请求带字符串 body，`Request` 会自动补上 `text/plain;charset=UTF-8`。建议构造后删除该头，并在调用 Worker 前断言该头确实缺失。

逐条修复：让每条用例只因其目标条件失败（写接口的错误 AUD / 非管理员用例要配齐有效 CSRF、Origin、请求体并断言 403 + 零 API 调用；超时用受控 AbortController 或可控 mock 触发中止，不依赖真实计时；PUT mock 返回与请求不同的顺序并分别断言；非 2xx 用结构完整 success:true 的响应体；“缺 Content-Type” 用例确保头真的缺失）。
允许：只修改 tests/admin-invitees.test.js；运行 npm test、bash scripts/check-no-private.sh；git commit 该文件。禁止：改 src/ 或其它文件、push、联网、真实邮箱/密钥、skip 或弱化断言。若某条加强后的测试因代码缺陷失败，保留失败并报告，不要改 src。
返回：逐条处理说明、npm test 汇总、check-no-private 输出、commit SHA。
