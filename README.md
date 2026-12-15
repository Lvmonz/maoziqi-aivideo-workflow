# 猫子柒风格田园宠物 AI 视频工作流 Skill（`maoziqi-aivideo-workflow`）

从一句想法开始，先写 30–60 秒短片，再生成**猫子柒风格田园宠物 AI 视频 RunningHub（rhTV）四阶段纯内生 `0→1` 工作流**，并附带**与核心创作规则完全解耦的 RunningHub 平台工具集**，支持跨设备 AI Agent（Claude Code、Codex CLI、Antigravity、Cursor、Windsurf、OpenClaw 等）全链路完成：
1. **核心导演创作与编译**（`SKILL.md` / `references/` / `scripts/`）：按猫子柒实拍短片美学与动物生物力学规律，生成「`01` 实景全资产定妆卡 → `02` 2K 六宫格分镜母板 → `03` 跨板双输入 1K 竖幅首帧 → `04` `Seedance 2.5 Flash 480p` + `Alibaba Wan 3.0 480P` 异构原生有声视频」四阶段工作流 JSON，支持默认双猫、自定义宠物实拍图/文字设定、指定剧情或按授权原片逆向还原。
2. **解耦 RunningHub 外部平台工具集**（`tools/runninghub/`）：与核心创作 Skill 的 RSI 迭代物理隔离，独立提供：
   - **RH 鉴权**（`auth`）：标准 RFC 7591 + OAuth 2.1 PKCE（`S256`）浏览器/无头登录、自动续期、个人积分核验、一键注册 Agent MCP；
   - **基于 RH 创建和修改 Workflow**（`workflow`）：一键在线上创建完整四阶段画布、列出/查看/导出画布、单节点改提示词或模型参数、增删连线、本地重编译后批量同步至线上画布；
   - **基于 RH Workflow 生成内容及下载总装**（`generate` / `download` / `assemble`）：零消耗积分预检、锁定个人积分（`billingScope=personal`，零现金消耗）按已确认的阶段运行并轮询、下载全部首帧 PNG 与有声分镜 MP4、按锁定 30fps 帧表自动执行 `1.0x` 原速硬切与 `-18 LUFS` 响度标准化合成最终竖屏成片 MP4。

---

## 新创按四阶段计划推进

从 [SKILL.md](SKILL.md) 启动。宿主支持切换时启用 Plan 模式，否则在对话中展示并更新计划。完整规则见[创作计划与评审](references/creation-plan.md)。

1. **需求收集**　先整理已知要求，只追问缺项。必填信息不全时停在本阶段。
2. **三案创作与独立评审**　creator 按[导演与编剧子技能](skills/maoziqi-director-writer/SKILL.md) 创作三个独立剧本，每案附可查看的角色照。独立的 judge 逐案阅读剧本、查看实图，分别为创意和角色照打分（各 10 分）。任一项低于 8 分则退回重做，不计轮次。两项均达 8 分才计入有效轮，并反馈问题与改进建议，最多 5 轮。只有两项均超过 8 分且无重大缺陷才可提前定稿。付费角色照和每次付费重做均须事先询价并单独确认。
3. **选案、分镜试读、工作流与成本**　你选定方案后，才写[导演稿](skills/maoziqi-director-writer/references/plan.md)，本地编译、试读并分别列出已花费用、预计费用与未报价项。
4. **画布与出片**　你确认分镜和预算并指示上云后，优先用 MCP 创建画布并询价。每个付费环节都须先确认本次范围和费用。

授权原片逆向和执行已有工作流跳过三案创作，保留相关授权与计费确认。

已有导演稿时，以下命令只做本地编译和分镜复看。指定精确时长可在编译时加 `--seconds N`，偏一帧也会提示。用 `--view sound` 单独检查声音。导演笔记不会进入画布。

```sh
.venv/bin/python3 scripts/maoziqi_workflow_cli.py compile --director-plan director.json --out workflow.json
.venv/bin/python3 scripts/maoziqi_workflow_cli.py review-cut --workflow workflow.json --view picture
.venv/bin/python3 scripts/maoziqi_workflow_cli.py review-cut --workflow workflow.json --html preview.html
```

打开 `preview.html` 可按保留时长逐镜试读文字，切换画面和声音描述。配合 `--through` 或 `--span` 时，只导出选中的片段。页面可离线打开，未生成图片或音视频。

底层命令 `generate --seconds N`（30–60 秒，默认 30 秒）会使用嵌套写作引擎额度并另存 `workflow.director.json`。`--sample-rhythm` 仅适用于旧版随机帧表。命令行工具不会自动组织独立评审，不能用于跳过新创流程。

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

复制下方提示词可在另一台电脑上安装 Skill 并开启创作。优先选择能分派独立 Agent、生成和查看角色照片的宿主。本地需求收集、编译及试算无需登录 RunningHub。

```text
请帮我从 GitHub 安装最新版 `maoziqi-aivideo-workflow`，完成本地自检后引导我开始原创宠物短片。不要套用预设剧情。

### 第一步：自动下载/更新最新版 Skill 并完成本地自检
1. 公开仓库地址：`https://github.com/Lvmonz/maoziqi-aivideo-workflow.git`（分支：`main`）。
2. 将仓库克隆到通用技能目录 `~/.agents/skills/maoziqi-aivideo-workflow`（若已存在则执行 `git -C ~/.agents/skills/maoziqi-aivideo-workflow pull --ff-only origin main` 更新到最新版），并在本机已存在的 `~/.codex/skills`、`~/.claude/skills` 或 `~/.gemini/config/skills` 中创建同名软链接以便自动发现。
3. 在 `~/.agents/skills/maoziqi-aivideo-workflow/.venv` 创建 Python 3.10+ 虚拟环境并执行 `pip install -r ~/.agents/skills/maoziqi-aivideo-workflow/requirements.txt`，检查本机 `ffmpeg` 是否可用。
4. 运行 `~/.agents/skills/maoziqi-aivideo-workflow/.venv/bin/python3 -m unittest discover -s ~/.agents/skills/maoziqi-aivideo-workflow/tests -v` 确认单测全绿，随后完整阅读 `SKILL.md`、`references/maoziqi-style-bible.md`、`references/rhtv-oneclick-workflow-spec.md` 与 `references/runninghub-platform-tools.md`。

### 第二步　按技能入口启动新创
按 `SKILL.md` 引用的 `references/creation-plan.md` 自动推进四阶段计划。先整理需求，缺项只追问，不提前创作。需求完整后由两个独立 Agent 分工，creator 提交三个剧本及对应角色照，judge 逐案看图评审。我选定后再本地编译、试读并估算成本。

### 第三步　按需连接 RunningHub
优先使用 `maoziqi-rh` MCP。需要平台服务时才检查鉴权，未登录时协助我用本人账号运行 `rh_tool.py auth login`（无浏览器时加 `--manual`），告知可用个人积分。等我确认分镜和预算并指示上云后再建画布。所有付费环节，包括前期角色照和每次付费重做，都须先告知本次范围与预估费用并等我明确确认。
```

> 配套的**后续一键更新提示词**与**安全卸载提示词**详见：[docs/one-click-agent-install-prompt.md](./docs/one-click-agent-install-prompt.md)。

---

## 📂 目录导航与架构分层

- **技能主入口**：[SKILL.md](./SKILL.md)
- **核心创作层（RSI 独立演进，零平台接口耦合）**：
  - [references/creation-plan.md](./references/creation-plan.md) — 新创计划与独立评审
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
  - [docs/short-film-research.md](./docs/short-film-research.md) — 短片创作研究与试剪方法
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
- 本地编译和离线测试无需 RunningHub 账号。
- 线上建画布和询价需鉴权，消耗 0 积分。
- `generate run` 按 `billingScope=personal` 消耗个人积分。每次付费运行前先询价并获得用户对本次目标的明确授权，显式指定 `target`。
