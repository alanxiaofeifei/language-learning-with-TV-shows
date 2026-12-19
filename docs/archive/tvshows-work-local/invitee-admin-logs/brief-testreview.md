# 委派：简短审查测试代码（只读）
仓库当前目录，分支 feat/invitee-admin，审查 commit 7e79040 新增的 `tests/admin-invitees.test.js`（被测代码：src/worker.js 的 /admin 路由、src/invitees.js）。需求见 docs/INVITEE-ADMIN.md。
检查：测试是否真的在断言需求（而非恒真/断言过弱/mock 掩盖问题）；是否覆盖：无 JWT、aud 不对、非管理员拒绝；列出/增加/删除；不能删自己、不能删光；400/409/上限；CSRF 与 Origin；API 失败 502；PUT 保留其他规则；fetch mock 是否在每个测试后恢复、是否有测试间串扰或不稳定（计时/超时）；文件里是否只有 @example.com 假邮箱、无真实密钥。
只读：可运行 `npm test`、`bash scripts/check-no-private.sh`、git 查看命令。禁止修改文件、提交、联网。
返回：只列真正的问题（blocker/major/minor，文件:行号、原因、建议改法），没有就明确说没有；结论 approve / request-changes。简短。
