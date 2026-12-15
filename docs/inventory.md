# 工程资产与外部依赖盘点（`docs/inventory.md`）

## 1. 代码与规范清单

| 路径 | 所属分层 | 用途 | 运行必需性 |
| :--- | :--- | :--- | :--- |
| `SKILL.md` | 统一入口 | Agent 技能自动发现与工作流路由入口 | 必需 |
| `references/maoziqi-style-bible.md` | 核心创作层（RSI） | 猫子柒风格田园宠物短片导演手册 | 必需 |
| `references/rhtv-oneclick-workflow-spec.md` | 核心创作层（RSI） | 四阶段纯内生 `0→1` 画布拓扑与剪辑预算规范 | 必需 |
| `skills/maoziqi-director-writer/` | 核心创作层 | 子技能、故事推演、导演稿格式 | 新创 |
| `skills/maoziqi-rhtv-metaskill/` | 核心创作与 `rhTV` MCP 子技能 | 五级 Meta-Prompt 模板、结构约束、`"4K"` 云端契约、独立校验脚本 `validate_invariants.py` 与 `rhTV` MCP 全流程手册 | Meta-Prompt 生成 / `rhTV` MCP 全流程 |
| `docs/rhtv-mcp-full-workflow-prompt.md` | 提示词与接入文档 | 完整五级 Meta-Prompt 提示词 + 官方 `rhTV` MCP 安装、建图、询价、出片与 `1.0x` 硬切总装全流程 | 可选参考 / 一键复用 |
| `scripts/director_plan.py` | 核心创作层 | 导演稿校验与四层分镜映射 | 必需 |
| `templates/review-cut.html` | 核心创作层 | 离线分镜文字试读页 | HTML 导出时必需 |
| `tests/test_director.py` | 离线测试 | 导演稿时长、交界、返修及隐私 | 测试必需 |
| `templates/corpus_statistical_priors.json` | 核心创作层（RSI） | 20 部实测分镜帧表分布与 `wan3` 模型席位先验 | 随机节奏 |
| `scripts/maoziqi_workflow_cli.py` | 核心创作层（RSI） | 蓝图采样、生成、按序复看、确定性编译与匿名评测 | 必需 |
| `scripts/pure_zero_validators.py` | 核心创作层（RSI） | 零外部私有仓库依赖的纯内生 `0→1` 双门禁校验器 | 必需 |
| `references/runninghub-platform-tools.md` | 外部平台工具层 | RunningHub 鉴权、画布增改、出片下载与总装指南 | 必需 |
| `tools/runninghub/rh_client.py` | 外部平台工具层 | OAuth 2.1 PKCE、UUIDv7、Streamable HTTP MCP 客户端 | 必需 |
| `tools/runninghub/rh_tool.py` | 外部平台工具层 | RunningHub 鉴权 / 画布创建修改 / 生成下载 / 总装 CLI | 必需 |
| `tools/runninghub/rh_budget.py` | 外部平台工具层 | 离线积分试算与分辨率方案对比 | 运行平台 CLI 和 MCP 时必需 |
| `tools/runninghub/rh_mcp_server.py` | 外部平台工具层 | 本地 `stdio` MCP Server（12 个 `rh_*` 标准工具） | 可选（MCP 模式） |
| `tests/test_creative_workflow.py` | 离线测试 | 核心创作编译器与门禁 12 项确定性回归单测 | 测试必需 |
| `tests/test_rh_tools.py` | 离线测试 | RunningHub 解耦工具集 5 项协议、CRUD 与总装单测 | 测试必需 |
| `tests/test_quality.py`、`tests/test_quality_sync.py` | 离线测试 | 画质档位、画布参数、绑定与双向同步 | 测试必需 |
| `tests/test_budget.py` | 离线测试 | 试算、未知费用、注册错误处理 | 测试必需 |
| `tests/test_mcp_lifecycle.py` | 离线测试 | stdio 握手和隔离客户端注册、更新、回退与移除 | 测试必需 |
| `tests/test_rhtv_metaskill.py` | 离线测试 | `maoziqi-rhtv-metaskill` 文件完整度、`"4K"` 契约、独立校验器与文档脱敏卫生检查 | 测试必需 |

## 2. 运行环境与外部服务边界

- **Python 版本**：Python `3.10+`（CI 使用 `3.12` 和 `requirements-ci-py312.txt`，其他版本需单独验证，内置纯 Python RFC 9562 `UUIDv7`）。
- **Python 依赖**（`requirements.txt`）：`numpy>=1.26.0`、`opencv-python-headless>=4.9.0`、`httpx>=0.27.0`。
- **系统多媒体工具**：`ffmpeg` 与 `ffprobe`（用于 `assemble` `1.0x` 成片总装与 `preanalyze-video` 原片切点分析）。
- **外部平台服务**：RunningHub（`https://www.runninghub.cn/canvas-api/v1/mcp`），通过 OAuth 2.1 PKCE 或用户环境变量 `RUNNINGHUB_CANVAS_TOKEN` / `RUNNINGHUB_API_KEY` 注入鉴权，仓库内**零硬编码凭据**。

## 3. 维护基线

- 接管时核对了公开仓库 [Lvmonz/maoziqi-aivideo-workflow](https://github.com/Lvmonz/maoziqi-aivideo-workflow) 的 `main`、本地安装副本和 `origin/main`，均为 `d7f2170`。原工作区无未提交改动和未推送提交，当时没有打开的 PR，[基线 CI](https://github.com/Lvmonz/maoziqi-aivideo-workflow/actions/runs/49476030041) 已通过。开发分支与已安装的 Skill 分离。
- 基线含 22 个跟踪文件，以 Git 源码和 Python 虚拟环境交付。测试使用代码构建样本，无外部测试素材。未发现需纳管的嵌套 Git、符号链接、定时任务、数据库、队列、容器、常驻 Web 服务、反向代理或部署目标。基线仅有依赖范围，未锁定精确版本。
- 可选的本地 MCP 入口通过标准输入输出提供工具，远端画布使用 Streamable HTTP。登录、账号数据和客户端注册位于仓库外。虚拟环境、缓存、工作流、绑定文件、原始媒体、成片及临时运行记录均由本地持有，不作为仓库输入。
- 现有维护风险包括画布接口字段变动、部分模型只提供实际用量计费、已完成节点重复提交的风险。离线测试使用模拟响应，未验证远端持续兼容性。实际费率、配额和到期时间以各账户为准。
