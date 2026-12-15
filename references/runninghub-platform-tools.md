# RunningHub（rhTV）外部平台解耦工具手册

> **架构解耦边界说明**：本手册对应的 `tools/runninghub/` 工具集属于 **RunningHub 平台连接与执行适配层**，与猫子柒核心创作 Skill（`references/maoziqi-style-bible.md`、`references/rhtv-oneclick-workflow-spec.md`、`scripts/maoziqi_workflow_cli.py`）的导演规则 RSI 迭代**完全解耦**。核心创作层升级时无需修改本模块，两边仅通过编译后的标准 `workflow.json` 交互。

---

## 一、RH 鉴权与 MCP 注册（`auth`）

RunningHub 画布服务（`https://www.runninghub.cn/canvas-api/v1/mcp`）采用标准 **RFC 7591 动态客户端注册 + OAuth 2.1 PKCE (`S256`)** 鉴权；凭据默认以 `0600` 权限保存在当前用户本机 `~/.config/rh/canvas_oauth.json`（及 `~/.config/rh/config.toml`），绝不写入项目代码库。

```bash
RH=./tools/runninghub/rh_tool.py

# 1. 零消耗检查当前鉴权状态、个人积分 (remainPoint) 与现金钱包余额
python3 "$RH" auth status

# 2. 桌面环境一键浏览器 OAuth 2.1 PKCE 登录（自动完成动态客户端注册、本地回调接收与 Refresh Token 续期）
python3 "$RH" auth login

# 3. 远程 SSH / 无浏览器环境登录（打印授权链接，粘贴回调 URL 或 code 即可换取 Token）
python3 "$RH" auth login --manual

# 4. 可选：直接注入已有画布 Bearer Token 或配置 OpenAPI Key
python3 "$RH" auth set-token --token "$RUNNINGHUB_CANVAS_TOKEN"
python3 "$RH" auth set-key --api-key "$RUNNINGHUB_API_KEY"

# 5. 可选：为本机已安装的 Codex / Antigravity (agy) / Claude Code 一键注册 RunningHub MCP 服务（保留原有其他 MCP）
python3 "$RH" auth setup-mcp --client all --mode both
```

---

## 二、基于 RH 创建和修改 Workflow（`workflow`）

支持将本地编译通过的 `workflow.json` 一键推送为线上四阶段画布，或对任意已有线上 `canvasId` 进行节点查看、提示词/模型参数修改、连线增删及整表差量同步：

```bash
# 1. 从本地 workflow.json 新建线上画布（自动创建 00 指南、Stage 1-3 视觉锚点、Stage 4 异构视频节点、跨板双输入连线与两大运行分组，默认 0 消耗预估积分，输出 *.rh_binding.json）
python3 "$RH" workflow create --file ./out/maoziqi_workflow.json --estimate

# 2. 列出个人空间下的画布 / 查看指定画布完整节点与连线拓扑 / 导出到本地 JSON
python3 "$RH" workflow list --keyword "猫子柒"
python3 "$RH" workflow inspect --canvas "$CANVAS_ID"
python3 "$RH" workflow export --canvas "$CANVAS_ID" --out ./out/exported_canvas.json

# 3. 修改线上画布单个节点的提示词、模型或参数（支持按节点中文名或远端 nodeId 定位）
python3 "$RH" workflow update-node \
  --canvas "$CANVAS_ID" \
  --node "03_镜头01_首帧_2K" \
  --prompt "提取左上格重构为九比十六竖幅农家院落全景，异瞳白猫与矮胖橘猫蹲在木案旁。"

python3 "$RH" workflow update-node \
  --canvas "$CANVAS_ID" \
  --node "04_镜头06_视频_Wan3" \
  --model "start-video-alibaba-wan-3.0-image-to-video" \
  --params-json '{"duration": "6", "resolution": "1080P", "audio": true}'

# 4. 在线上画布新增或断开节点连线
python3 "$RH" workflow connect --canvas "$CANVAS_ID" --source "02B_第2组六宫格分镜母板_4K" --target "03_镜头05_首帧_2K"
python3 "$RH" workflow disconnect --canvas "$CANVAS_ID" --source "02B_第2组六宫格分镜母板_4K" --target "03_镜头05_首帧_2K"

# 5. 本地修改分镜并重新 compile 后，一键将全部节点变更批量同步到已有线上画布
python3 "$RH" workflow sync --canvas "$CANVAS_ID" --file ./out/maoziqi_workflow.json
```

---

## 三、基于 RH Workflow 生成内容、下载内容与成片总装（`generate` / `download` / `assemble`）

所有运行请求均强制绑定 `billingScope: {"type": "personal"}`（仅扣减个人积分 `remainPoint`，零现金 `remainMoney` 消耗）与 RFC 9562 `UUIDv7` 幂等请求号：

```bash
# 1. 运行前零扣费积分预检（支持 all / stage1-3 / stage4 / 单节点名）
python3 "$RH" generate estimate --canvas "$CANVAS_ID" --target all

# 2. 分阶段可控出片（推荐：先跑 Stage 1-3 验收首帧，再跑 Stage 4 有声视频）
python3 "$RH" generate run --canvas "$CANVAS_ID" --target stage1-3 --wait --download-dir ./out/media
python3 "$RH" generate run --canvas "$CANVAS_ID" --target stage4 --wait --download-dir ./out/media

# 3. 或一键全自动串行跑完 Stage 1-3 -> Stage 4 并自动下载全部首帧 PNG 与分镜有声 MP4
python3 "$RH" generate run --canvas "$CANVAS_ID" --target all --wait --download-dir ./out/media

# 4. 随时从任意已完成画布单独下载全部或指定模态素材（生成 download_manifest.json）
python3 "$RH" download --canvas "$CANVAS_ID" --out-dir ./out/media --stage all

# 5. 按 workflow.json 锁定的 30fps 剪辑帧表执行 1.0x 原速硬切、8ms 接缝微淡化与 -18 LUFS / -1 dBTP 响度总装，输出最终 1080x1920 竖屏成片 MP4
python3 "$RH" assemble \
  --workflow ./out/maoziqi_workflow.json \
  --clips-dir ./out/media/raw_clips \
  --out ./out/final_maoziqi_short.mp4
```

---

## 四、本地 Stdio MCP 服务接入（可选）

若宿主 Agent 偏好直接通过 MCP 工具调用（而非执行 CLI 子命令），可将 `tools/runninghub/rh_mcp_server.py` 注册为本地 `stdio` MCP 服务（`python3 "$RH" auth setup-mcp` 会自动完成注册），暴露以下 11 个标准工具：
- 鉴权与查询：`rh_auth_status`、`rh_canvas_list`、`rh_workflow_inspect`、`rh_workflow_estimate`
- 画布创建与修改：`rh_workflow_create`、`rh_workflow_update_node`、`rh_workflow_modify_edge`、`rh_workflow_sync`
- 生成、下载与总装：`rh_workflow_run`、`rh_workflow_download`、`rh_video_assemble`
