# 本地版本交付与回滚

本项目以 Git 源码和 Python 虚拟环境交付。安装路径为 `~/.agents/skills/maoziqi-aivideo-workflow`，开发可使用独立克隆。没有需要在本仓库部署的画布服务器或数据库。

## 交付前

1. 核对 [源码仓库](https://github.com/Lvmonz/maoziqi-aivideo-workflow)、目标提交、当前安装的 `git rev-parse HEAD` 和 `git status --short --branch`。保留本地改动，记录解释器版本、依赖版本、技能软链接和本产品的 MCP 启动命令。
2. 在仓库外受保护的位置备份工作流、绑定文件、原片和剪辑记录，抽查文件可读。登录凭据和客户端共享配置按[凭据规则](../../SECRETS_INVENTORY.md)单独保护。
3. 从实际提交建立独立干净克隆，准备 Python 3.10+、Make、FFmpeg 和 ffprobe。在该克隆根目录运行以下检查。环境与配置目录应隔离，测试无需真实登录。

```sh
make bootstrap
make bootstrap
make check
.venv/bin/python3 scripts/maoziqi_workflow_cli.py sample-blueprint --seed 1 >/dev/null
```

仅对已通过检查的提交开 PR，核对最新提交的 CI。合并、正式安装与发布版本分别取得授权。GitHub 合并不会自动更新本地 Skill。

## 更新安装

确认没有进行中的任务。仅在安装目录确为干净的 `main` 且可快进到已批准版本时更新。执行 `git fetch origin main`，核对 `git rev-parse FETCH_HEAD` 与批准的提交一致后执行 `git merge --ff-only FETCH_HEAD`。重复上述检查并按 [MCP 运维说明](../../docs/mcp-operations.md)验证工具发现。不要以新建画布或运行生成任务做健康检查。

## 恢复

- 检查失败时保留失败版本与脱敏错误，在独立克隆检出记录的旧提交，按原版本依赖重建虚拟环境并复测。核对目标后将本产品软链接和 stdio 启动命令指回已验证版本，保留其他客户端配置。
- 本地素材损坏时从备份恢复至新目录，核对镜号、文件大小与可读性后再切换。避免用旧文件直接覆盖新数据。
- 代码回切无法撤销远端编辑、生成任务和积分消耗。单独核对原任务状态及结算，未经授权不要再次提交、取消任务或删除画布。
