# 工程资产与外部依赖盘点（`docs/inventory.md`）

## 1. 代码与规范清单

| 路径 | 所属分层 | 用途 | 运行必需性 |
| :--- | :--- | :--- | :--- |
| `SKILL.md` | 统一入口 | Agent 技能自动发现与工作流路由入口 | 必需 |
| `references/maoziqi-style-bible.md` | 核心创作层（RSI） | 猫子柒风格田园宠物短片导演手册 | 必需 |
| `references/rhtv-oneclick-workflow-spec.md` | 核心创作层（RSI） | 四阶段纯内生 `0→1` 画布拓扑与剪辑预算规范 | 必需 |
| `templates/corpus_statistical_priors.json` | 核心创作层（RSI） | 20 部实测分镜帧表分布与 `wan3` 模型席位先验 | 必需 |
| `scripts/maoziqi_workflow_cli.py` | 核心创作层（RSI） | 蓝图采样、生成、按序复看、确定性编译与匿名评测 | 必需 |
| `scripts/pure_zero_validators.py` | 核心创作层（RSI） | 零外部私有仓库依赖的纯内生 `0→1` 双门禁校验器 | 必需 |
| `references/runninghub-platform-tools.md` | 外部平台工具层 | RunningHub 鉴权、画布增改、出片下载与总装指南 | 必需 |
| `tools/runninghub/rh_client.py` | 外部平台工具层 | OAuth 2.1 PKCE、UUIDv7、Streamable HTTP MCP 客户端 | 必需 |
| `tools/runninghub/rh_tool.py` | 外部平台工具层 | RunningHub 鉴权 / 画布创建修改 / 生成下载 / 总装 CLI | 必需 |
| `tools/runninghub/rh_mcp_server.py` | 外部平台工具层 | 本地 `stdio` MCP Server（11 个 `rh_*` 标准工具） | 可选（MCP 模式） |
| `tests/test_creative_workflow.py` | 离线测试 | 核心创作编译器与门禁 12 项确定性回归单测 | 测试必需 |
| `tests/test_rh_tools.py` | 离线测试 | RunningHub 解耦工具集 5 项协议、CRUD 与总装单测 | 测试必需 |

## 2. 运行环境与外部服务边界

- **Python 版本**：Python `3.10+`（兼容 `3.10` / `3.11` / `3.12` / `3.13` / `3.14`，内置纯 Python RFC 9562 `UUIDv7`）。
- **Python 依赖**（`requirements.txt`）：`numpy>=1.26.0`、`opencv-python-headless>=4.9.0`、`httpx>=0.27.0`。
- **系统多媒体工具**：`ffmpeg` 与 `ffprobe`（用于 `assemble` `1.0x` 成片总装与 `preanalyze-video` 原片切点分析）。
- **外部平台服务**：RunningHub（`https://www.runninghub.cn/canvas-api/v1/mcp`），通过 OAuth 2.1 PKCE 或用户环境变量 `RUNNINGHUB_CANVAS_TOKEN` / `RUNNINGHUB_API_KEY` 注入鉴权，仓库内**零硬编码凭据**。
