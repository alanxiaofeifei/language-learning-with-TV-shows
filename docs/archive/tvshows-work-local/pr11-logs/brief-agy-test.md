# 委派：运行测试（可安装依赖，但不要改仓库内容）

## 任务目标
在工作目录 `/workspace/tvshows-work/wt-pr11`（分支 `chore/retire-cf-instances-20261129`，HEAD 应为 `06a2921c98e973373a9b3c56752a08146765f703`）上运行本仓库的测试。依赖已执行过 `npm ci`。

## 必须运行
1. 先确认 `git rev-parse HEAD` 和 `git status --porcelain`（工作区应干净，只允许 node_modules 这类被忽略的文件）。
2. `npm test`
3. `bash scripts/check-no-private.sh`

## 允许 / 禁止
允许为跑测试读取文件、运行上述命令。若必须补依赖，可再跑 `npm ci`，但不要改 package.json / lockfile。禁止修改源码或文档、提交、推送、部署、调用 wrangler/Cloudflare、把真实邮箱或密钥写入输出。不要安装与测试无关的软件。

## 返回
把完整输出写在标准输出（不要写仓库内文件）。必须包含：
- 实际 HEAD SHA
- 每条命令的完整调用与退出码
- `npm test` 的通过/失败条数（或 node:test 摘要）
- `check-no-private.sh` 的结果
- 任何失败的具体测试名和错误
- 结论：pass 或 fail
