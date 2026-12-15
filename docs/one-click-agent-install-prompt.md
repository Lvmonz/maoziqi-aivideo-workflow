# 跨设备 Agent 一键安装、生成 Workflow 与生成视频提示词（`docs/one-click-agent-install-prompt.md`）

本文档提供**可直接完整复制给任意另一台电脑上的 AI Agent**（支持 Claude Code、Codex CLI、Antigravity、Cursor、Windsurf、OpenClaw 等）的一键执行提示词，以及配套的更新与卸载运维提示词。所有提示词均不依赖任何原维护人本机绝对路径，也不包含任何硬编码密钥。

---

## 一、一键安装最新 Skill + 生成 Workflow + 生成并下载成片视频（主提示词）

> 将下方代码块完整复制发给任意电脑上的 Agent（可按需修改末尾你想拍的选题，例如“今天做桂花糕”或传入你家宠物的照片）：

```text
请帮我从 GitHub 一键安装最新版的 `maoziqi-aivideo-workflow` 技能，并完成 RunningHub 鉴权、生成猫子柒风格田园宠物 AI 视频 Workflow，以及在 RunningHub 上创建画布、生成并下载合成最终视频：

1. 【下载或更新最新版 Skill】
   - 公开仓库地址：`https://github.com/Lvmonz/maoziqi-aivideo-workflow.git`（分支：`main`）。
   - 将仓库克隆到通用技能目录 `~/.agents/skills/maoziqi-aivideo-workflow`（若该目录已存在则执行 `git -C ~/.agents/skills/maoziqi-aivideo-workflow pull --ff-only origin main` 拉取最新版）。
   - 若本机存在 `~/.codex/skills`、`~/.claude/skills` 或 `~/.gemini/config/skills` 目录且其中尚无 `maoziqi-aivideo-workflow`，请同步创建指向 `~/.agents/skills/maoziqi-aivideo-workflow` 的软链接，以便当前及后续会话自动发现该 Skill。

2. 【配置 Python 依赖与本地自检】
   - 在 `~/.agents/skills/maoziqi-aivideo-workflow/.venv` 创建独立 Python 虚拟环境（Python 3.10+），执行 `pip install -r ~/.agents/skills/maoziqi-aivideo-workflow/requirements.txt` 安装依赖（`numpy`、`opencv-python-headless`、`httpx`），并检查本机 `ffmpeg` 是否可用（若缺失请提示或按本机包管理器安装）。
   - 运行离线回归测试验证安装完整性：
     `~/.agents/skills/maoziqi-aivideo-workflow/.venv/bin/python3 -m unittest discover -s ~/.agents/skills/maoziqi-aivideo-workflow/tests -v`
   - 完整阅读该技能目录下的 `SKILL.md`、`references/maoziqi-style-bible.md`、`references/rhtv-oneclick-workflow-spec.md` 与 `references/runninghub-platform-tools.md`。

3. 【RunningHub 鉴权检查（外部解耦工具）】
   - 运行 `~/.agents/skills/maoziqi-aivideo-workflow/.venv/bin/python3 ~/.agents/skills/maoziqi-aivideo-workflow/tools/runninghub/rh_tool.py auth status` 检查当前电脑是否已完成 RunningHub 画布鉴权。
   - 若状态为 `not_logged_in`，请运行 `rh_tool.py auth login` 发起标准 OAuth 2.1 PKCE 浏览器登录（若当前为无浏览器远程服务器则用 `rh_tool.py auth login --manual` 把授权链接发给我完成回调），登录成功后再次核验个人积分 `remainPoint`；可选运行 `rh_tool.py auth setup-mcp --client all` 注册本地 `maoziqi-rh` MCP 工具，保留本机原有其他 MCP 配置不变。

4. 【生成猫子柒风格四阶段纯 0->1 Workflow JSON】
   - 按 `SKILL.md` 规范生成一套约 1 分钟的猫子柒风格田园宠物工作流 `./maoziqi_output/workflow.json`（若我未在消息末尾另行指定宠物和剧情，默认采用异瞳白猫与矮胖橘猫搭档，从当季乡村日常自拟一个简短主题，例如“今天做桂花糕”）：
     - 若本机装有 `codex`、`agy` 或 `claude` CLI，可直接调用 `scripts/maoziqi_workflow_cli.py generate --plot "<主题>" --out ./maoziqi_output/workflow.json`；
     - 若当前环境无上述嵌套 CLI，请调用 `scripts/maoziqi_workflow_cli.py sample-blueprint --plot "<主题>" --seed 42 --out ./maoziqi_output/blueprint.json` 获取锁定剪辑帧表与 Schema，由你直接严格按《导演手册》与《拓扑规范》编写四层分镜 JSON，再调用 `scripts/maoziqi_workflow_cli.py compile --genome ./maoziqi_output/genome.json --out ./maoziqi_output/workflow.json` 编译，并用 `review-cut` 顺序复核通过。

5. 【在 RunningHub 创建/修改线上画布、生成并下载总装视频】
   - 调用 `tools/runninghub/rh_tool.py workflow create --file ./maoziqi_output/workflow.json --estimate` 在我的 RunningHub 个人空间创建完整四阶段线上画布并获取 `canvasId` 与零扣费个人积分预估（若需微调某镜提示词或参数，可用 `rh_tool.py workflow update-node` 或 `workflow sync` 修改）。
   - 向我展示线上 `canvasId` 与预估消耗积分；在我确认运行后，调用：
     `rh_tool.py generate run --canvas <canvasId> --target all --wait --download-dir ./maoziqi_output/media`
     依次完成 Stage 1-3 视觉锚点与 Stage 4 异构原生有声视频生成并自动下载全部首帧图与分镜 MP4（全程锁定 `billingScope=personal` 仅用个人积分）。
   - 最后调用：
     `rh_tool.py assemble --workflow ./maoziqi_output/workflow.json --clips-dir ./maoziqi_output/media/raw_clips --out ./maoziqi_output/final_maoziqi_video.mp4`
     按 30fps 锁定帧表执行 `1.0x` 原速硬切、8ms 微淡化与 `-18 LUFS` 响度标准化，输出最终竖屏成片路径与验收摘要。
```

---

## 二、后续一键更新提示词（独立复制块）

```text
请帮我将本机的 `maoziqi-aivideo-workflow` 技能及关联的 `maoziqi-rh` 本地 MCP 工具更新到 GitHub 最新版本：
- 可信源码仓库：`https://github.com/Lvmonz/maoziqi-aivideo-workflow.git`（目标分支：`main`）。
- 先检查本机已安装路径（默认 `~/.agents/skills/maoziqi-aivideo-workflow` 及可能存在的 `~/.codex/skills`、`~/.claude/skills`、`~/.gemini/config/skills` 软链），记录当前 Git commit SHA 以便失败时回滚；保护用户本机 `~/.config/rh/` 下的鉴权凭据及任何已生成的本地作品目录，严禁覆盖或删除用户数据。
- 执行 `git fetch origin main` 与 `git pull --ff-only origin main` 更新到最新提交，并在技能自带 `.venv` 中执行 `pip install -r requirements.txt` 同步依赖。
- 运行 `.venv/bin/python3 -m unittest discover -s tests -v` 与 `tools/runninghub/rh_tool.py auth status`（零扣费只读检查）验证代码完整性、MCP 协议握手与鉴权配置完好；若单测失败，立即 `git checkout <原commit>` 回退并报告原因。完成后汇报更新前后 commit 版本与验证结果，不输出任何敏感 Token。
```

---

## 三、安全卸载提示词（独立复制块）

```text
请帮我从本机安全卸载 `maoziqi-aivideo-workflow` 技能及其注册的 `maoziqi-rh` 本地 MCP 配置项：
- 安装目录与独有配置键：技能目录 `~/.agents/skills/maoziqi-aivideo-workflow`（及指向它的软链接 `~/.codex/skills/maoziqi-aivideo-workflow`、`~/.claude/skills/maoziqi-aivideo-workflow`、`~/.gemini/config/skills/maoziqi-aivideo-workflow`），MCP 独有键名 `maoziqi-rh`（注意：保留用户可能共享使用的官方 `rhTV` MCP、其他所有 MCP 服务、用户生成的视频作品目录，以及 `~/.config/rh/` 下的账号凭据备份；除非我另行明确要求清除凭据，否则不调用 `auth logout` 删除凭据）。
- 先列出将移除的技能目录、软链接和客户端 `maoziqi-rh` MCP 配置项，仅移除上述属于本技能的条目与目录，严禁删除父级 `skills` 目录或改写其他 MCP 配置。
- 完成后验证 `maoziqi-rh` 已从客户端 MCP 列表中移除、其他 MCP 与用户本地作品文件完好保留，并汇报移除清单与保留项路径。
```
