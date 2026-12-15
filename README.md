# 猫子柒风格田园宠物 AI 视频工作流 Skill（`maoziqi-aivideo-workflow`）

一键生成约 1 分钟的**猫子柒风格田园宠物 AI 视频 RunningHub（rhTV）四阶段纯内生 `0→1` 工作流**，并附带**与核心创作规则完全解耦的 RunningHub 平台工具集**，支持跨设备 AI Agent（Claude Code、Codex CLI、Antigravity、Cursor、Windsurf、OpenClaw 等）全链路完成：
1. **核心导演创作与编译**（`SKILL.md` / `references/` / `scripts/`）：按猫子柒实拍短片美学与动物生物力学规律，生成「`01` 实景全资产定妆卡 → `02` 4K 六宫格分镜母板 → `03` 跨板双输入 2K 竖幅首帧 → `04` `Seedance 2.5 Flash 720p` + `Alibaba Wan 3.0 1080P` 异构原生有声视频」四阶段工作流 JSON，支持默认双猫、自定义宠物实拍图/文字设定、指定剧情或按授权原片逆向还原。
2. **解耦 RunningHub 外部平台工具集**（`tools/runninghub/`）：与核心创作 Skill 的 RSI 迭代物理隔离，独立提供：
   - **RH 鉴权**（`auth`）：标准 RFC 7591 + OAuth 2.1 PKCE（`S256`）浏览器/无头登录、自动续期、个人积分核验、一键注册 Agent MCP；
   - **基于 RH 创建和修改 Workflow**（`workflow`）：一键在线上创建完整四阶段画布、列出/查看/导出画布、单节点改提示词或模型参数、增删连线、本地重编译后批量同步至线上画布；
   - **基于 RH Workflow 生成内容及下载总装**（`generate` / `download` / `assemble`）：零消耗积分预检、锁定个人积分（`billingScope=personal`，零现金消耗）分阶段或全自动运行轮询、下载全部首帧 PNG 与有声分镜 MP4、按锁定 30fps 帧表自动执行 `1.0x` 原速硬切与 `-18 LUFS` 响度标准化合成最终竖屏成片 MP4。

---

## 🚀 其他电脑 Agent 一键安装与出片提示词（直接复制给任意 Agent）

将下方提示词完整复制发给任意电脑上的 AI Agent（可按需把末尾主题改成你想拍的内容，如“今天烤红薯”“今天熬梨膏”或附上你家宠物照片）：

```text
请帮我从 GitHub 一键安装最新版的 `maoziqi-aivideo-workflow` 技能，并完成 RunningHub 鉴权、生成猫子柒风格田园宠物 AI 视频 Workflow，以及在 RunningHub 上创建画布、生成并下载合成最终视频：

1. 【下载或更新最新版 Skill】
   - 公开仓库地址：`https://github.com/Lvmonz/maoziqi-aivideo-workflow.git`（分支：`main`）。
   - 将仓库克隆到通用技能目录 `~/.agents/skills/maoziqi-aivideo-workflow`（若已存在则执行 `git -C ~/.agents/skills/maoziqi-aivideo-workflow pull --ff-only origin main` 拉取最新版），并在本机已存在的 `~/.codex/skills`、`~/.claude/skills` 或 `~/.gemini/config/skills` 中创建同名软链接以便自动发现。

2. 【配置 Python 依赖与本地自检】
   - 在 `~/.agents/skills/maoziqi-aivideo-workflow/.venv` 创建 Python 3.10+ 虚拟环境并执行 `pip install -r ~/.agents/skills/maoziqi-aivideo-workflow/requirements.txt`，检查本机 `ffmpeg` 是否可用。
   - 运行 `~/.agents/skills/maoziqi-aivideo-workflow/.venv/bin/python3 -m unittest discover -s ~/.agents/skills/maoziqi-aivideo-workflow/tests -v` 确认单测全绿，随后阅读 `SKILL.md`、`references/maoziqi-style-bible.md`、`references/rhtv-oneclick-workflow-spec.md` 与 `references/runninghub-platform-tools.md`。

3. 【RunningHub 鉴权检查】
   - 运行 `~/.agents/skills/maoziqi-aivideo-workflow/.venv/bin/python3 ~/.agents/skills/maoziqi-aivideo-workflow/tools/runninghub/rh_tool.py auth status`。
   - 若未登录，运行 `rh_tool.py auth login` 完成浏览器 OAuth 2.1 PKCE 授权（无浏览器服务器加 `--manual`），核验个人积分 `remainPoint`。

4. 【生成猫子柒风格四阶段 Workflow JSON】
   - 生成约 1 分钟的猫子柒风格工作流 `./maoziqi_output/workflow.json`（默认异瞳白猫与矮胖橘猫搭档，主题示例：“今天做桂花糕”）：若本机有 `codex`/`agy`/`claude` CLI 则直接运行 `scripts/maoziqi_workflow_cli.py generate --plot "今天做桂花糕" --out ./maoziqi_output/workflow.json`；否则运行 `scripts/maoziqi_workflow_cli.py sample-blueprint --plot "今天做桂花糕" --seed 42 --out ./maoziqi_output/blueprint.json`，由你按《导演手册》与《拓扑规范》编写四层分镜 JSON 后调用 `compile` 编译并用 `review-cut` 复核通过。

5. 【创建线上画布、生成下载并合成成片 MP4】
   - 调用 `tools/runninghub/rh_tool.py workflow create --file ./maoziqi_output/workflow.json --estimate` 创建线上四阶段画布并向我汇报 `canvasId` 与预估个人积分。
   - 经我确认后，调用 `rh_tool.py generate run --canvas <canvasId> --target all --wait --download-dir ./maoziqi_output/media` 生成并下载全部首帧与有声视频分镜，最后调用 `rh_tool.py assemble --workflow ./maoziqi_output/workflow.json --clips-dir ./maoziqi_output/media/raw_clips --out ./maoziqi_output/final_maoziqi_video.mp4` 输出最终 1080x1920 竖屏成片。
```

> 配套的**后续一键更新提示词**与**安全卸载提示词**详见：[docs/one-click-agent-install-prompt.md](./docs/one-click-agent-install-prompt.md)。

---

## 📂 目录导航与架构分层

- **技能主入口**：[SKILL.md](./SKILL.md)
- **核心创作层（RSI 独立演进，零平台接口耦合）**：
  - [references/maoziqi-style-bible.md](./references/maoziqi-style-bible.md) — 导演创作手册
  - [references/rhtv-oneclick-workflow-spec.md](./references/rhtv-oneclick-workflow-spec.md) — 四阶段拓扑与剪辑预算规范
  - [scripts/maoziqi_workflow_cli.py](./scripts/maoziqi_workflow_cli.py) — 生成、蓝图采样、按序复看与编译器
  - [scripts/pure_zero_validators.py](./scripts/pure_zero_validators.py) — 独立纯内生 `0→1` 双门禁校验器
  - [templates/corpus_statistical_priors.json](./templates/corpus_statistical_priors.json) — 纯数值节奏先验
- **外部 RunningHub 平台工具层（解耦执行适配）**：
  - [references/runninghub-platform-tools.md](./references/runninghub-platform-tools.md) — RunningHub 鉴权、画布增改、生成下载与成片总装手册
  - [tools/runninghub/rh_tool.py](./tools/runninghub/rh_tool.py) — CLI 主工具
  - [tools/runninghub/rh_mcp_server.py](./tools/runninghub/rh_mcp_server.py) — 本地 `stdio` MCP Server（暴露 11 个 `rh_*` 工具）
  - [tools/runninghub/rh_client.py](./tools/runninghub/rh_client.py) — OAuth 2.1 PKCE、UUIDv7 与 Streamable HTTP MCP 协议客户端
- **工程与架构文档**：
  - [AGENTS.md](./AGENTS.md) — 组件解耦边界与计费/密钥安全红线
  - [docs/architecture.md](./docs/architecture.md) — 分层解耦架构图
  - [docs/inventory.md](./docs/inventory.md) — 资产与外部依赖清单
  - [docs/one-click-agent-install-prompt.md](./docs/one-click-agent-install-prompt.md) — 跨设备 Agent 首次安装 / 后续更新 / 安全卸载完整提示词

---

## 🛠️ 本地快速启动与测试

```bash
make bootstrap   # 创建 .venv 并安装 numpy / opencv-python-headless / httpx
make check       # 运行全部 17 项离线契约与 RunningHub 解耦工具单元测试（零网络扣费）
```

### 外部权限与计费说明
- 生成本地 `workflow.json` 及运行离线测试无需 RunningHub 账号；
- 在 RunningHub 创建线上画布（`workflow create`）与预估积分（`generate estimate`）需完成 `rh_tool.py auth login` OAuth 登录，但**消耗 0 积分**；
- 实际触发云端渲染（`generate run`）将按 `billingScope=personal` 消耗个人积分 `remainPoint`（现金余额 `remainMoney` 保持 0 消耗），请在确认预估积分后执行。
