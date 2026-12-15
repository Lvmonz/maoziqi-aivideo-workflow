# 跨设备 Agent 一键安装与交互式分步创作提示词（`docs/one-click-agent-install-prompt.md`）

本文档提供**可直接完整复制给任意另一台电脑上的 AI Agent**（支持 Claude Code、Codex CLI、Antigravity、Cursor、Windsurf、OpenClaw 等）的一键安装与交互式创作引导提示词，以及配套的更新与卸载提示词。所有提示词均不依赖原维护人本机路径、不含硬编码密钥、**也不会擅自替用户跑固定示例选题**，而是安装就绪后一步步引导用户开启自己的创作。

---

## 一、一键安装最新 Skill + 一步步引导创作与生成视频（主提示词）

> 将下方代码块直接复制发给任意电脑上的 AI Agent 即可：

```text
请帮我从 GitHub 安装最新版 `maoziqi-aivideo-workflow`，完成本地自检后引导我开始原创宠物短片。不要套用预设剧情。

### 第一步：自动下载/更新最新版 Skill 并完成本地自检
1. 公开仓库地址：`https://github.com/Lvmonz/maoziqi-aivideo-workflow.git`（分支：`main`）。
2. 将仓库克隆到通用技能目录 `~/.agents/skills/maoziqi-aivideo-workflow`（若已存在则执行 `git -C ~/.agents/skills/maoziqi-aivideo-workflow pull --ff-only origin main` 更新到最新版）。
3. 若本机存在 `~/.codex/skills`、`~/.claude/skills` 或 `~/.gemini/config/skills` 目录且尚无同名链接，同步创建指向 `~/.agents/skills/maoziqi-aivideo-workflow` 的软链接以便自动发现。
4. 在 `~/.agents/skills/maoziqi-aivideo-workflow/.venv` 创建 Python 3.10+ 虚拟环境，执行 `pip install -r ~/.agents/skills/maoziqi-aivideo-workflow/requirements.txt` 安装依赖（`numpy`、`opencv-python-headless`、`httpx`），检查本机 `ffmpeg` 是否可用，并运行单测确认安装完好：
   `~/.agents/skills/maoziqi-aivideo-workflow/.venv/bin/python3 -m unittest discover -s ~/.agents/skills/maoziqi-aivideo-workflow/tests -v`
5. 完整阅读 `SKILL.md`、`references/maoziqi-style-bible.md`、`references/rhtv-oneclick-workflow-spec.md` 与 `references/runninghub-platform-tools.md`。

### 第二步　按技能入口启动新创
按 `SKILL.md` 引用的 `references/creation-plan.md` 自动推进四阶段计划。先整理需求，缺项只追问，不提前创作。需求完整后由两个独立 Agent 分工，creator 提交三个剧本及对应角色照，judge 逐案看图评审。我选定后再本地编译、试读并估算成本。

### 第三步　按需连接 RunningHub
优先使用 `maoziqi-rh` MCP。需要时可按 `docs/mcp-operations.md` 的安装说明注册本地服务。需要平台服务时才检查鉴权，未登录时协助我用本人账号运行 `rh_tool.py auth login`（无浏览器时加 `--manual`），告知可用个人积分。等我确认分镜和预算并指示上云后再建画布。所有付费环节，包括前期角色照和每次付费重做，都须先告知本次范围与预估费用并等我明确确认。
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
