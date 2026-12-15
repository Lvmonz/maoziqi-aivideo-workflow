# 跨设备 Agent 一键安装与交互式分步创作提示词（`docs/one-click-agent-install-prompt.md`）

本文档提供**可直接完整复制给任意另一台电脑上的 AI Agent**（支持 Claude Code、Codex CLI、Antigravity、Cursor、Windsurf、OpenClaw 等）的一键安装与交互式创作引导提示词，以及配套的更新与卸载提示词。所有提示词均不依赖原维护人本机路径、不含硬编码密钥、**也不会擅自替用户跑固定示例选题**，而是安装就绪后一步步引导用户开启自己的创作。

---

## 一、一键安装最新 Skill + 一步步引导创作与生成视频（主提示词）

> 将下方代码块直接复制发给任意电脑上的 AI Agent 即可：

```text
请帮我从 GitHub 一键安装最新版的 `maoziqi-aivideo-workflow` 技能，配好环境与 RunningHub 鉴权后，一步步引导我创作并生成猫子柒风格田园宠物 AI 视频（注意：不要擅自使用预设示例主题直接生成，请在环境就绪后向我提问确认创作方案）：

### 第一步：自动下载/更新最新版 Skill 并完成本地自检
1. 公开仓库地址：`https://github.com/Lvmonz/maoziqi-aivideo-workflow.git`（分支：`main`）。
2. 将仓库克隆到通用技能目录 `~/.agents/skills/maoziqi-aivideo-workflow`（若已存在则执行 `git -C ~/.agents/skills/maoziqi-aivideo-workflow pull --ff-only origin main` 更新到最新版）。
3. 若本机存在 `~/.codex/skills`、`~/.claude/skills` 或 `~/.gemini/config/skills` 目录且尚无同名链接，同步创建指向 `~/.agents/skills/maoziqi-aivideo-workflow` 的软链接以便自动发现。
4. 在 `~/.agents/skills/maoziqi-aivideo-workflow/.venv` 创建 Python 3.10+ 虚拟环境，执行 `pip install -r ~/.agents/skills/maoziqi-aivideo-workflow/requirements.txt` 安装依赖（`numpy`、`opencv-python-headless`、`httpx`），检查本机 `ffmpeg` 是否可用，并运行单测确认安装完好：
   `~/.agents/skills/maoziqi-aivideo-workflow/.venv/bin/python3 -m unittest discover -s ~/.agents/skills/maoziqi-aivideo-workflow/tests -v`
5. 完整阅读 `SKILL.md`、`references/maoziqi-style-bible.md`、`references/rhtv-oneclick-workflow-spec.md` 与 `references/runninghub-platform-tools.md`。

### 第二步：检查并引导我完成 RunningHub 账号鉴权
1. 运行 `~/.agents/skills/maoziqi-aivideo-workflow/.venv/bin/python3 ~/.agents/skills/maoziqi-aivideo-workflow/tools/runninghub/rh_tool.py auth status`（零扣费检查）。
2. 若当前电脑尚未登录 RunningHub（`not_logged_in`），请协助我运行 `rh_tool.py auth login` 通过我自己的账号完成浏览器 OAuth 2.1 PKCE 授权（若为无浏览器远程服务器则用 `rh_tool.py auth login --manual` 把授权链接发给我完成回调），并可选执行 `rh_tool.py auth setup-mcp --client codex --mode local` 注册本地 `maoziqi-rh` MCP 工具。登录完成后告诉我当前账户可用个人积分（`remainPoint`）。

### 第三步：停下来向我提问，一步步引导我确定本次创作内容
在环境与鉴权就绪后，请先暂停执行生成命令，清晰引导我确认以下 3 项创作选择：
1. **主角设定**：是用经典的「异瞳白猫 + 矮胖橘猫」默认搭档，还是由我提供自家宠物照片/外貌性格描述（或提供授权参考视频做逆向还原）？
2. **今日主题与剧情**：我想拍什么主题或情节（例如某道乡野美食、传统手作或日常趣事），还是希望按当季乡村生活随机构思一个新题材？
3. **本次执行目标**：是先在本地生成并审看分镜方案，还是确认分镜后一路推送到 RunningHub 生成并下载合成最终视频？

### 第四步：按我的回答分关卡推进（每道关口由我确认）
1. 30–60 秒新创先读 `skills/maoziqi-director-writer/SKILL.md`，将粗略想法扩成两种不同走向，保留我指定的角色、情绪和结局。推荐一版，按动作写导演稿，运行 `scripts/maoziqi_workflow_cli.py compile --director-plan director.json --out workflow.json`。若选择嵌套写作则改用 `generate --seconds N` 并传入本次剧情和角色。用 `review-cut` 分别复看画面、声音及全片，给我逐镜梗概、总时长和可调整的镜头。逆向按授权原片处理。
   未指定时长时按 30 秒新创。默认省积分档，2K 定妆卡与母板、1K 首帧、480p 有声视频。只对我确认的关键镜头用 `--hq-shots`。先调用 rh_workflow_budget 或 rh_tool.py generate budget --file <workflow.json> 估算积分。分开报告视频、图片和未知费用，超预算时先给精简方案。
2. **创建/修改线上 RunningHub 画布并零扣费询价**：我确认分镜无误后，调用 `tools/runninghub/rh_tool.py workflow create --file <workflow.json> --estimate` 在我的 RunningHub 个人空间创建四阶段画布，向我汇报线上 `canvasId` 与预估消耗积分（如需在线微调节点或同步本地改动，使用 `workflow update-node` 或 `workflow sync`）。
3. **分阶段可控生成、下载与 `1.0x` 成片总装**：经我确认积分消耗后，可按我的偏好「先跑 `rh_tool.py generate run --target stage1-3 --wait` 下载定妆卡与首帧图给我过目 → 确认后再跑 `stage4` 生成有声视频」或「一键跑 `--target all --wait --download-dir <dir>`」，全程锁定 `billingScope=personal` 仅扣个人积分；最后调用 `rh_tool.py assemble` 按 30fps 锁定帧表执行 `1.0x` 原速硬切与 `-18 LUFS` 响度标准化，交付最终 `1080x1920` 竖屏成片 MP4。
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
