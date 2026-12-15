# AGENTS.md — 组件解耦边界与运维红线

本仓库将 **猫子柒核心导演创作 Skill** 与 **RunningHub（rhTV）外部平台执行工具集** 物理隔离，防止平台接口适配与导演创作规则的 RSI（递归自我进化）相互污染。

## 一、两大解耦层边界

1. **核心创作层（RSI 进化域，零平台 API 耦合）**：
   - `skills/maoziqi-director-writer/` 与 `scripts/director_plan.py` 负责 30–60 秒短片的编剧、排演和导演稿转换。研究材料留在 `docs/`，不作为创作样片。
   - `references/maoziqi-style-bible.md`：导演创作手册（角色解剖力学、乡野空间换气、冲突导火索、延时边界、多场次同期声）。
   - `references/rhtv-oneclick-workflow-spec.md`：四阶段纯内生 `0→1` 拓扑与 30fps 原速剪辑预算规范。
   - `templates/corpus_statistical_priors.json`：纯数值分镜帧表与异构模型席位统计先验。
   - `scripts/maoziqi_workflow_cli.py` & `scripts/pure_zero_validators.py`：分镜生成、按序复看（`review-cut`）、确定性编译（`compile`）与纯内生 `0→1` 双门禁校验。
   - **迭代准则**：当核心创作层在 RSI 训练中产出新版手册或编译器时，直接同步更新上述文件即可，无需改动 `tools/runninghub/`。

2. **RunningHub 外部平台工具层（执行适配域，不参与导演规则 RSI 迭代）**：
   - `references/runninghub-platform-tools.md`：RunningHub 平台操作说明。
   - `tools/runninghub/rh_client.py`：OAuth 2.1 PKCE 动态注册与续期、Streamable HTTP MCP JSON-RPC/SSE 客户端、UUIDv7 生成器、敏感凭据脱敏。
   - `tools/runninghub/rh_tool.py`：CLI 统一入口（`auth` 鉴权、`workflow` 创建/查看/修改/同步画布、`generate` 预估/运行/轮询、`download` 素材下载、`assemble` `1.0x` 原速硬切与 `-18 LUFS` 成片总装）。
   - `tools/runninghub/rh_budget.py`：离线预算、单镜对比及未知费用提示。
   - `tools/runninghub/rh_mcp_server.py`：可选本地 `stdio` MCP Server（暴露 12 个 `rh_*` 标准 MCP 工具）。

## 二、本地维护

用 `make bootstrap` 建立虚拟环境，`make check` 跑离线测试，`make dev` 启动 stdio 服务。测试用临时配置及模拟数据。新模型或新费率先补离线样例，未知价格不能当零处理。维护边界见 [资产清单](docs/inventory.md) 和 [凭据说明](SECRETS_INVENTORY.md)。

## 三、安全与计费红线

- **严禁提交任何密钥或 OAuth 凭据**：所有 RunningHub OAuth Token 与 API Key 仅保存在用户本机 `~/.config/rh/`（权限 `0600`）或运行时环境变量中，严禁写入仓库文件、测试 fixture、日志或提交信息。
- **锁定个人积分计费与事前授权**：一切线上运行操作固定使用 `billingScope: {"type": "personal"}`（扣减个人积分 `remainPoint`，零现金消耗）。`workflow create` 与 `generate estimate` 为零扣费操作；调用 `generate run` 实际触发生成前必须先执行积分预检并取得用户明确同意。
- **严守第零铁律（纯内生 `0→1`）**：除用户显式传入自有宠物图片并开启 `--allow-custom-pet-upload` 外，禁止上传外部参考原片、切片或音频。
