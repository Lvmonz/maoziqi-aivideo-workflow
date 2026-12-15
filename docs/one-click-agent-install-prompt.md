# 跨设备 Agent 一键安装与全流程创作提示词（`docs/one-click-agent-install-prompt.md`）

本文档提供**可直接完整复制给任意另一台电脑上的 AI Agent**（支持 Claude Code、Codex CLI、Antigravity、Cursor、Windsurf、OpenClaw 等）的一键安装、接入 `rhTV` MCP、五级 Meta-Prompt 创作、云端建图出片与 `1.0x` 原速总装引导提示词，以及配套的更新与卸载提示词。所有提示词均不依赖原维护人本机路径、不含硬编码密钥、**也不会擅自替用户跑固定示例选题**，而是在环境与 `rhTV` MCP 就绪后一步步引导用户开启自己的创作。

---

## 一、一键安装最新 Skill + 接入 `rhTV` MCP + 引导创作出片（主提示词）

> 将下方代码块直接复制发给任意电脑上的 AI Agent 即可：

```text
请帮我从 GitHub 一键安装最新版的 `maoziqi-aivideo-workflow`（含内置五级 Meta-Prompt 元技能 `skills/maoziqi-rhtv-metaskill`），配置好 RunningHub `rhTV` MCP 与 Python 剪辑环境后，引导我完成猫子柒风格田园宠物 AI 视频的创作、线上画布创建、询价、出片与总装（注意：不要擅自使用预设示例主题直接消耗积分，请在环境就绪后向我提问确认创作方案）：

### 第一步：下载/更新最新版 Skill 并完成本地自检
1. 公开仓库地址：`https://github.com/Lvmonz/maoziqi-aivideo-workflow.git`（分支：`main`）。
2. 将仓库克隆到通用技能目录 `~/.agents/skills/maoziqi-aivideo-workflow`（若已存在则执行 `git -C ~/.agents/skills/maoziqi-aivideo-workflow pull --ff-only origin main` 更新到最新版）。
3. 若本机存在 `~/.codex/skills`、`~/.claude/skills` 或 `~/.gemini/config/skills` 目录，为其同步创建指向 `~/.agents/skills/maoziqi-aivideo-workflow` 及 `~/.agents/skills/maoziqi-aivideo-workflow/skills/maoziqi-rhtv-metaskill` 的软链接以便自动发现。
4. 在 `~/.agents/skills/maoziqi-aivideo-workflow/.venv` 创建 Python 3.10+ 虚拟环境，执行 `pip install -r ~/.agents/skills/maoziqi-aivideo-workflow/requirements.txt` 安装依赖（`numpy`、`opencv-python-headless`、`httpx`），检查本机 `ffmpeg` 与 `ffprobe` 是否可用，并运行全套离线单测确认安装完好：
   `~/.agents/skills/maoziqi-aivideo-workflow/.venv/bin/python3 -m unittest discover -s ~/.agents/skills/maoziqi-aivideo-workflow/tests -v`
5. 完整阅读以下核心规范：
   - `~/.agents/skills/maoziqi-aivideo-workflow/SKILL.md`
   - `~/.agents/skills/maoziqi-aivideo-workflow/skills/maoziqi-rhtv-metaskill/SKILL.md`
   - `~/.agents/skills/maoziqi-aivideo-workflow/skills/maoziqi-rhtv-metaskill/references/meta_prompts.md`
   - `~/.agents/skills/maoziqi-aivideo-workflow/skills/maoziqi-rhtv-metaskill/references/rhtv-mcp-end-to-end.md`
   - `~/.agents/skills/maoziqi-aivideo-workflow/docs/rhtv-mcp-full-workflow-prompt.md`

### 第二步：安装接入 `rhTV` MCP 并完成个人账号 OAuth 鉴权（0 积分）
1. 优先接入官方远程 `rhTV` MCP（Streamable HTTP：`https://www.runninghub.cn/canvas-api/v1/mcp`，不覆盖现有其他 MCP）：
   - Codex CLI：`codex mcp add rhTV --url https://www.runninghub.cn/canvas-api/v1/mcp` 后引导我执行 `codex mcp login rhTV`；
   - Claude Code：`claude mcp add --transport http rhTV https://www.runninghub.cn/canvas-api/v1/mcp` 后引导我在会话中 `/mcp` 完成授权；
   - Antigravity / Cursor：在客户端 `mcp_config.json` 中保留已有服务器并新增 `"rhTV": {"url": "https://www.runninghub.cn/canvas-api/v1/mcp"}` 完成授权登录；
   - 若本机无法使用远端 HTTP OAuth（如无浏览器环境）或偏好本地桥接，改用 `~/.agents/skills/maoziqi-aivideo-workflow/.venv/bin/python3 ~/.agents/skills/maoziqi-aivideo-workflow/tools/runninghub/rh_tool.py auth login`（无头加 `--manual`）及 `auth setup-mcp --client <codex|agy|claude> --mode local` 注册本地 `maoziqi-rh`。
2. 调用 `canvas_account`（或 `rh_tool.py auth status`）做零积分只读检查，确认账号权限就绪。

### 第三步：停下来向我提问，引导我确认本次创作方案
环境与 `rhTV` MCP 就绪后，请先暂停运行任何生成任务，清晰向我确认以下 3 项：
1. **主角设定**：是用经典的「异瞳白猫（正对镜头左冰蓝右琥珀金）+ 矮胖橘猫」默认搭档，还是由我提供自家宠物照片/文字外貌性格设定（或授权原片逆向）？
2. **今日主题与结构规模**：我想拍什么主题/剧情（如 10 秒 3 镜快节奏小品，或 30–60 秒 9–14 镜完整手作/美食日常），以及期望的总时长与积分预算上限？
3. **画质与执行偏好**：是用高保真原档（`L1` 六宫格 `4K` + `2K` 首帧 + `Wan 3.0 1080P` / `Seedance 2.5 Flash 720p`）还是省积分档（`2K` 母板 + `1K` 首帧 + `480p/480P` 视频）？

### 第四步：按 `rhTV` MCP 全流程标准执行（每道关口由我确认）
1. **五级 Meta-Prompt 生成与离线校验**：依据 `maoziqi-rhtv-metaskill/references/meta_prompts.md`（或导演稿 `compile --director-plan`）产出本地 `workflow.json`，运行 `validate_invariants.py` 确认结构、跨板双连线与 `原声：` 锚点全部通过后，向我展示分镜梗概。
2. **云端建图与全节点/全链询价（0 积分）**：
   - 使用新鲜 RFC 9562 `UUIDv7`，调用 `canvas_create` + `canvas_project_use` + `canvas_model_get` + `canvas_graph_actions`（先 `preview: true` 后 `preview: false`）构建全部节点、连线与 `Stage 1–3` / `Stage 4` 两大分组（注意 `L1` 在云端校验中必须使用大写 `"4K"`）。
   - 对全部节点调用 `canvas_node_estimate` 并临时合组调用 `canvas_group_estimate`（随后恢复原始 2 分组），按 `1 CNY = 100 积分` 汇总预估总消耗；若实际预估不在我期望的预算区间，必须暂停向我汇报明细并等我确认！
3. **分阶段个人积分出片与 `1.0x` 原速总装**：
   - 经我确认消耗后，锁定 `billingScope={"type":"personal"}`：先用 `canvas_group_run` 跑 `Stage 1–3` 视觉锚点组并下载首帧供我验收；验收通过后再用 `canvas_node_run`（遵循 `canvas_run_request_get` 幂等防重扣）跑 `Stage 4` 全部视频节点。
   - 下载全部原生视频片段，按 `30 fps`、`1080×1920`、`1.0x` 原速硬切（接缝两侧各 8 ms 微淡化）+ `ebur128=peak=true` 单一固定线性增益 `min(-18.0 - I, -1.0 - TP)`（禁用 `alimiter` 与压缩器）无损封装音频，复测真峰值 `<= -1.0 dBTP` 后交付最终成片 `.mp4` 与 `.otio`。
```

---

## 二、后续一键更新提示词（独立复制块）

```text
请帮我将本机的 `maoziqi-aivideo-workflow`（含 `skills/maoziqi-rhtv-metaskill`）与可选本地 `maoziqi-rh` MCP 工具更新到 GitHub 最新版本：
- 可信源码仓库：`https://github.com/Lvmonz/maoziqi-aivideo-workflow.git`（目标分支：`main`）。
- 先检查本机已安装路径（默认 `~/.agents/skills/maoziqi-aivideo-workflow` 及 `~/.codex/skills`、`~/.claude/skills`、`~/.gemini/config/skills` 下指向本仓库和 `skills/maoziqi-rhtv-metaskill` 的软链），记录当前 Git commit SHA 以便失败时回滚；保护用户本机 `~/.config/rh/` 下的鉴权凭据、已配置好的官方 `rhTV` MCP 连接及任何已生成的本地作品目录，严禁覆盖或删除用户数据。
- 执行 `git fetch origin main` 与 `git pull --ff-only origin main` 更新到最新提交，并在技能自带 `.venv` 中执行 `pip install -r requirements.txt` 同步依赖。
- 运行 `.venv/bin/python3 -m unittest discover -s tests -v`（零扣费离线验证）以及若已登录则只读检查 `canvas_account` / `tools/runninghub/rh_tool.py auth status`；若单测失败，立即 `git checkout <原commit>` 回退并报告原因。完成后汇报更新前后 commit 版本与验证结果，不输出任何敏感 Token。
```

---

## 三、安全卸载提示词（独立复制块）

```text
请帮我从本机安全卸载 `maoziqi-aivideo-workflow`（含 `maoziqi-rhtv-metaskill`）技能及其独有的 `maoziqi-rh` 本地 MCP 配置项：
- 安装目录与独有配置键：技能目录 `~/.agents/skills/maoziqi-aivideo-workflow`（及指向它与 `skills/maoziqi-rhtv-metaskill` 的软链接 `~/.codex/skills/maoziqi-aivideo-workflow`、`~/.codex/skills/maoziqi-rhtv-metaskill`、`~/.claude/skills/maoziqi-aivideo-workflow`、`~/.claude/skills/maoziqi-rhtv-metaskill`、`~/.gemini/config/skills/maoziqi-aivideo-workflow`、`~/.gemini/config/skills/maoziqi-rhtv-metaskill`），MCP 独有键名 `maoziqi-rh`（注意：默认保留用户可能独立共享使用的官方远端 `rhTV` MCP、其他所有 MCP 服务、用户生成的视频作品目录，以及 `~/.config/rh/` 下的账号凭据备份；除非我另行明确要求移除 `rhTV` 或清除凭据，否则不删除它们）。
- 先列出将移除的技能目录、软链接和客户端 `maoziqi-rh` MCP 配置项，仅移除上述属于本技能的条目与目录，严禁删除父级 `skills` 目录或改写其他 MCP 配置。
- 完成后验证 `maoziqi-rh` 已从客户端 MCP 列表中移除、其他 MCP（含共享 `rhTV`）与用户本地作品文件完好保留，并汇报移除清单与保留项路径。
```
