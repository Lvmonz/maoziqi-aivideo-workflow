# 猫子柒风格田园宠物 AI 视频工作流 Skill（`maoziqi-aivideo-workflow`）

从一句想法开始，先写 30–60 秒短片，再生成**猫子柒风格田园宠物 AI 视频 RunningHub（rhTV）四阶段纯内生 `0→1` 工作流**，并附带**与核心创作规则完全解耦的 RunningHub 平台工具集**，支持跨设备 AI Agent（Claude Code、Codex CLI、Antigravity、Cursor、Windsurf、OpenClaw 等）全链路完成：
1. **核心导演创作与编译**（`SKILL.md` / `references/` / `scripts/`）：按猫子柒实拍短片美学与动物生物力学规律，生成「`01` 实景全资产定妆卡 → `02` 2K 六宫格分镜母板 → `03` 跨板双输入 1K 竖幅首帧 → `04` `Seedance 2.5 Flash 480p` + `Alibaba Wan 3.0 480P` 异构原生有声视频」四阶段工作流 JSON，支持默认双猫、自定义宠物实拍图/文字设定、指定剧情或按授权原片逆向还原。
2. **解耦 RunningHub 外部平台工具集**（`tools/runninghub/`）：与核心创作 Skill 的 RSI 迭代物理隔离，独立提供：
   - **RH 鉴权**（`auth`）：标准 RFC 7591 + OAuth 2.1 PKCE（`S256`）浏览器/无头登录、自动续期、个人积分核验、一键注册 Agent MCP；
   - **基于 RH 创建和修改 Workflow**（`workflow`）：一键在线上创建完整四阶段画布、列出/查看/导出画布、单节点改提示词或模型参数、增删连线、本地重编译后批量同步至线上画布；
   - **基于 RH Workflow 生成内容及下载总装**（`generate` / `download` / `assemble`）：零消耗积分预检、锁定个人积分（`billingScope=personal`，零现金消耗）分阶段或全自动运行轮询、下载全部首帧 PNG 与有声分镜 MP4、按锁定 30fps 帧表自动执行 `1.0x` 原速硬切与 `-18 LUFS` 响度标准化合成最终竖屏成片 MP4。

---

## 先写剧本，再决定画面和预算

给 [导演与编剧子技能](skills/maoziqi-director-writer/SKILL.md) 一句想法和不能改的条件。它先比较两种故事走向，再把选中的一版写成可修改的[导演稿](skills/maoziqi-director-writer/references/plan.md)。从每次动作和反应决定停留多久。参阅[短片创作研究与试剪方法](docs/short-film-research.md)。

已有导演稿时，以下命令只做本地编译和分镜复看。指定精确时长可在编译时加 `--seconds N`，偏一帧也会提示。用 `--view sound` 单独检查声音。导演笔记不会进入画布。

```sh
.venv/bin/python3 scripts/maoziqi_workflow_cli.py compile --director-plan director.json --out workflow.json
.venv/bin/python3 scripts/maoziqi_workflow_cli.py review-cut --workflow workflow.json --view picture
.venv/bin/python3 scripts/maoziqi_workflow_cli.py review-cut --workflow workflow.json --html preview.html
```

打开 `preview.html` 可按保留时长逐镜试读文字，切换画面和声音描述。配合 `--through` 或 `--span` 时，只导出选中的片段。页面可离线打开，未生成图片或音视频。

也可选用嵌套写作引擎，运行 `generate --seconds 45 --plot "$PLOT" --pet-desc "$CAST" --out workflow.json`。时长可设为 30–60 的整数秒。该路径使用写作引擎额度，额外保存 `workflow.director.json`。命令行不指定秒数时默认 30 秒。要沿用旧版随机帧表，单独传 `--sample-rhythm`。授权原片逆向不改写剧情。

## 画质与积分

`compile`、`generate`、`reverse-video` 默认用省积分档。三种方式都保留原声、模型分工、已有镜头时长及 30 fps 原速剪辑。升档前单独编译副本，对比积分后再选。

| 设置 | 共同定妆卡 | 六宫格母板 | 逐镜首帧 | Flash / Wan |
| --- | --- | --- | --- | --- |
| 默认 `--quality economy` | 2K | 2K | 1K | 480p / 480P |
| `--hq-shots 2 5` | 2K | 2K | 仅第 2、5 镜为 2K | 仅所选镜恢复 720p / 1080P |
| `--quality original` | 2K | 4K | 2K | 720p / 1080P |

```sh
.venv/bin/python3 scripts/maoziqi_workflow_cli.py compile --director-plan director.json --out economy.json
.venv/bin/python3 tools/runninghub/rh_tool.py generate budget --file economy.json
# 假设导演稿至少五镜，只提高第 2 和第 5 镜的首帧与视频画质
.venv/bin/python3 scripts/maoziqi_workflow_cli.py compile --director-plan director.json --hq-shots 2 5 --out selective.json
.venv/bin/python3 tools/runninghub/rh_tool.py generate budget --file selective.json
```

最终竖屏仍按 1080×1920 导出。低分辨率片段会放大，毛发、脚爪与远景细节可能模糊。先验收首帧，避免整片付费后才发现关键动作读不清。已编译文件、已创建画布不会跟着 Git 更新。线上修改前核对绑定、已有产物与新报价，避免重跑已完成镜头。

## 开发与维护入口

- Codex 本地 MCP 独立提示词 · [首次安装](docs/mcp-operations.md#首次安装) · [后续更新](docs/mcp-operations.md#后续更新) · [卸载](docs/mcp-operations.md#卸载)
- [离线积分试算](references/runninghub-platform-tools.md#离线积分试算) · [外部服务和资源](docs/vendors/runninghub.md) · [环境变量](ops/env/example.env) · [凭据管理](SECRETS_INVENTORY.md) · [交付与回滚](ops/deploy/README.md)

在 macOS 或 Linux 上准备 Python 3.10+、Make、FFmpeg 和 ffprobe。先运行 `make bootstrap` 和 `make check`。`make dev` 启动本地 stdio MCP，等待客户端逐行发送 JSON-RPC 消息。离线开发无需登录，CI 在 Python 3.12 上使用 `requirements-ci-py312.txt` 约束依赖版本。

已有分镜可直接运行以下命令。将文件路径和预算换成自己的值。返回每镜用量、视频小计及预算状态，图片费用未知时整片合计为 `null`。试算不会创建画布、替换模型或提交任务。

```bash
.venv/bin/python3 tools/runninghub/rh_tool.py generate budget --file workflow.json --max-points 4000
```

## 🚀 其他电脑 Agent 一键安装与交互式创作引导提示词（直接复制给任意 Agent）

将下方提示词完整复制发给任意电脑上的 AI Agent——Agent 会自动装好最新版 Skill 与依赖、引导登录你自己的 RunningHub 账号，**然后停下来一步步询问你想拍的角色、主题与出片方式，在每个关键节点让你把关确认**（绝不会擅自跑固定示例消耗积分）：

```text
请帮我从 GitHub 一键安装最新版的 `maoziqi-aivideo-workflow` 技能，配好环境与 RunningHub 鉴权后，一步步引导我创作并生成猫子柒风格田园宠物 AI 视频（注意：不要擅自使用预设示例主题直接生成，请在环境就绪后向我提问确认创作方案）：

### 第一步：自动下载/更新最新版 Skill 并完成本地自检
1. 公开仓库地址：`https://github.com/Lvmonz/maoziqi-aivideo-workflow.git`（分支：`main`）。
2. 将仓库克隆到通用技能目录 `~/.agents/skills/maoziqi-aivideo-workflow`（若已存在则执行 `git -C ~/.agents/skills/maoziqi-aivideo-workflow pull --ff-only origin main` 更新到最新版），并在本机已存在的 `~/.codex/skills`、`~/.claude/skills` 或 `~/.gemini/config/skills` 中创建同名软链接以便自动发现。
3. 在 `~/.agents/skills/maoziqi-aivideo-workflow/.venv` 创建 Python 3.10+ 虚拟环境并执行 `pip install -r ~/.agents/skills/maoziqi-aivideo-workflow/requirements.txt`，检查本机 `ffmpeg` 是否可用。
4. 运行 `~/.agents/skills/maoziqi-aivideo-workflow/.venv/bin/python3 -m unittest discover -s ~/.agents/skills/maoziqi-aivideo-workflow/tests -v` 确认单测全绿，随后完整阅读 `SKILL.md`、`references/maoziqi-style-bible.md`、`references/rhtv-oneclick-workflow-spec.md` 与 `references/runninghub-platform-tools.md`。

### 第二步：检查并引导我完成 RunningHub 账号鉴权
1. 运行 `~/.agents/skills/maoziqi-aivideo-workflow/.venv/bin/python3 ~/.agents/skills/maoziqi-aivideo-workflow/tools/runninghub/rh_tool.py auth status`。
2. 若尚未登录（`not_logged_in`），协助我运行 `rh_tool.py auth login` 用我自己的账号完成浏览器 OAuth 2.1 PKCE 授权（无浏览器服务器加 `--manual`），登录完成后告诉我当前账户可用个人积分（`remainPoint`）。

### 第三步：停下来向我提问，一步步引导我确定本次创作内容
在环境与鉴权就绪后，请先暂停执行生成命令，清晰引导我确认以下 3 项选择：
1. **主角设定**：是用经典的「异瞳白猫 + 矮胖橘猫」默认搭档，还是由我上传自家宠物照片/描述性格外貌（或提供授权参考视频做逆向还原）？
2. **今日主题与剧情**：我想拍什么田园美食、手作或日常趣事，还是希望按当季乡村生活随机构思一个新题材？
3. **本次执行目标**：是先在本地生成并审看分镜方案，还是确认分镜后继续推送到 RunningHub 生成并下载合成最终视频？

### 第四步：按我的回答分关卡推进（每道关口由我确认）
1. 30–60 秒新创先读 `skills/maoziqi-director-writer/SKILL.md`，将粗略想法扩成两种不同走向，保留我指定的角色、情绪和结局。推荐一版，按动作写导演稿，运行 `scripts/maoziqi_workflow_cli.py compile --director-plan director.json --out workflow.json`。若选择嵌套写作则改用 `generate --seconds N` 并传入本次剧情和角色。用 `review-cut` 分别复看画面、声音及全片，给我逐镜梗概、总时长和可调整的镜头。逆向按授权原片处理。
   未指定时长时按 30 秒新创。默认省积分档，2K 定妆卡与母板、1K 首帧、480p 有声视频。只对我确认的关键镜头用 `--hq-shots`。先调用 rh_workflow_budget 或 rh_tool.py generate budget --file <workflow.json> 估算积分。分开报告视频、图片和未知费用，超预算时先给精简方案。
2. **线上画布创建与零扣费询价**：我确认分镜后，调用 `tools/runninghub/rh_tool.py workflow create --file <workflow.json> --estimate` 创建四阶段线上画布，向我汇报 `canvasId` 与预估积分（如需微调用 `workflow update-node` 或 `workflow sync`）。
3. **分阶段可控出片、下载与成片总装**：经我确认积分消耗后，按我的偏好「先跑 `stage1-3` 下载定妆卡与首帧图给我过目 → 满意后再跑 `stage4` 生成有声视频」或「一键跑 `--target all --wait --download-dir <dir>`」（锁定 `billingScope=personal` 仅扣个人积分），最后调用 `rh_tool.py assemble` 按 30fps 锁定帧表执行 `1.0x` 原速硬切与 `-18 LUFS` 响度标准化，交付最终 `1080x1920` 竖屏成片 MP4。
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
  - [tools/runninghub/rh_mcp_server.py](./tools/runninghub/rh_mcp_server.py) — 本地 `stdio` MCP Server（暴露 12 个 `rh_*` 工具）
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
make check       # 运行全部离线契约与 RunningHub 解耦工具单元测试（零网络扣费）
```

### 外部权限与计费说明
- 生成本地 `workflow.json` 及运行离线测试无需 RunningHub 账号；
- 在 RunningHub 创建线上画布（`workflow create`）与预估积分（`generate estimate`）需完成 `rh_tool.py auth login` OAuth 登录，但**消耗 0 积分**；
- 实际触发云端渲染（`generate run`）将按 `billingScope=personal` 消耗个人积分 `remainPoint`（现金余额 `remainMoney` 保持 0 消耗），请在确认预估积分后执行。
