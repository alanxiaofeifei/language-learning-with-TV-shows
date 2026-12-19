# 委派：复核 PR #12 的修改（只读）
仓库当前目录，分支 feat/invitee-admin，HEAD d297279。你上次审查（7eccd7a）的报告：/workspace/tvshows-work/invitee-admin-logs/claude-review.md。之后的改动：commit 21f09fd（按报告修复）与 d297279（合并 main，PR #11 退役了 preview 环境，解决了 AGENTS.md 冲突）。查看：`git diff 7eccd7a..d297279 -- src tests docs/INVITEE-ADMIN.md AGENTS.md wrangler.jsonc`。
另一工具在本地 workerd（wrangler dev --local）冒烟的结果见 /workspace/tvshows-work/invitee-admin-logs/agy-smoke.log（仅供参考，请自行判断）。

复核范围：
1. 上次 blocker 与 minor/nit 是否真正修好、有无引入新问题（尤其 redirect:"manual" + 3xx→502；删除不再套严格正则但仍只能删名单中精确存在的条目、不能删管理员/删光；PUT 保留 GET 返回的全部字段，只去只读字段和 null，只改 include 的 email 规则；HEAD list 不调 API；/admin → 302）。
2. 合并 main 后：preview 相关描述与配置是否一致；AGENTS.md 是否保留硬约束——“不得放宽 Access 策略”（不加非 email include 规则、不放松 require/exclude）以及“未经 Alan 明确批准不得删除任何 Access 应用”（PR #11 曾把它缩窄为仅生产应用，需恢复为所有应用）。
3. docs/INVITEE-ADMIN.md 部署步骤是否正确可执行（ADMIN_ACCESS_AUD 先提交进 Git 再部署等）。
4. 仓库中无真实邮箱/密钥；测试仍是实打实的断言。
只读：可运行 npm test、bash scripts/check-no-private.sh、git 查看命令。禁止改文件、提交、联网、部署。
输出：简体中文，按 blocker/major/minor/nit 列问题（文件:行号、原因、建议），最后结论 approve / request-changes。不要写任何真实邮箱。
