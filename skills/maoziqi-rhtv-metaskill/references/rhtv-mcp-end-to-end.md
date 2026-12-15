# `rhTV` MCP 安装、线上建图、个人积分出片与 `1.0x` 原速总装全流程指南

本指南基于实际云端验证过的 RunningHub（`rhTV`）画布 MCP 协议，覆盖从 **安装接入 `rhTV` MCP → 零扣费建图与全链询价 → 分阶段个人积分出片 → 本地 `1.0x` 原速硬切与 `-18 LUFS` 响度对齐交付** 的完整闭环。

---

## 一、安装并接入 `rhTV` MCP（跨客户端通用）

RunningHub 官方远程画布 MCP 入口：
- **协议**：Streamable HTTP + RFC 7591 动态注册 + OAuth 2.1 PKCE（`S256`）
- **端点 URL**：`https://www.runninghub.cn/canvas-api/v1/mcp`

按当前使用的 AI Agent 客户端任选一种方式接入（仅新增 `rhTV` 项，不覆盖其他已有 MCP）：

### 1. Codex CLI
```bash
codex mcp add rhTV --url https://www.runninghub.cn/canvas-api/v1/mcp
codex mcp login rhTV
```
> 若遇到冷启动较慢，启动时可附加 `-c 'mcp_servers.rhTV.startup_timeout_sec=60.0'`。

### 2. Claude Code
```bash
claude mcp add --transport http rhTV https://www.runninghub.cn/canvas-api/v1/mcp
```
然后在 Claude Code 会话中输入 `/mcp`，选择 `rhTV` 完成浏览器 OAuth 授权。

### 3. Antigravity（AGY）/ Cursor / 支持 Streamable HTTP 的客户端
在客户端 MCP 配置（如 `~/.gemini/antigravity/mcp_config.json` 或独立插件 `mcp_config.json`）中写入（保留原有其他服务器）：
```json
{
  "mcpServers": {
    "rhTV": {
      "url": "https://www.runninghub.cn/canvas-api/v1/mcp"
    }
  }
}
```
然后在插件管理器或客户端授权入口登录个人 RunningHub 账号。

### 4. 备选：本仓库自带解耦 CLI 与本地 `maoziqi-rh` Stdio MCP
若客户端暂不支持远端 HTTP OAuth MCP，或需要无头服务器登录与自动总装，可使用本仓库的 `tools/runninghub/rh_tool.py`：
```bash
.venv/bin/python3 tools/runninghub/rh_tool.py auth login          # 无浏览器环境加 --manual
.venv/bin/python3 tools/runninghub/rh_tool.py auth setup-mcp --client codex --mode local
```

### 5. 接入后只读验活（0 积分）
调用 `canvas_account`（无参数），确认返回 `"ok": true` 且 `allowedActions` 包含 `canvas:read`、`canvas:edit`、`canvas:create`、`canvas:run`、`canvas:cancel`。

---

## 二、标准建图：创建画布、核对在线 Schema 与构建拓扑

> **硬规约**：所有写操作（`operationId`、`commandId`、`runRequestId`）必须使用**新鲜生成的 RFC 9562 UUIDv7**（如 Python 3.14 `uuid.uuid7()` 或等价纯 Python 实现；**过期约 5 分钟会报 `REQUEST_ID_EXPIRED`**）。计费域统一固定 `{"type": "personal"}`（仅扣个人积分，现金零消耗）。

### Step 1：新建画布并绑定上下文
1. 调用 `canvas_create`：
   ```json
   {
     "input": {
       "name": "<本集画布标题>",
       "operationId": "<fresh-uuidv7>",
       "billingScope": { "type": "personal" }
     }
   }
   ```
   记录返回的 `canvasId`。
2. 调用 `canvas_project_use({"id": "<canvasId>"})`，获取并全程透传返回的 `contextId`。

### Step 2：用 `canvas_model_get` 核对在线参数契约（切忌写错枚举大小写）
| 节点层 | 模型 ID (`modelCode`) | `mode` | 线上建图关键 `params`（按实测契约） |
| :--- | :--- | :--- | :--- |
| `L0` 总定妆卡 | `text-image-seedream-v5.5` | `TEXT_IMAGE` | `whAspectRatio: "9:16"`, `whResolution: "2K"`, `outputFormat: "png"`, `watermark: "false"`, `background: "auto"`, `prompt` |
| `L1` 六宫格母板 | `image-image-google-nano-banana-3-edit` | `IMAGE_IMAGE` | `aspectRatio: "4:5"`, **`resolution: "4K"`（必须大写 `"4K"`）**, `outputFormat: "png"`, `background: "auto"`, `thinkingLevel: "medium"`, `prompt` |
| `L2`/`L3` 竖屏首帧 | `image-image-seedream-v5.5` | `IMAGE_IMAGE` | `whAspectRatio: "9:16"`, `whResolution: "2K"`, `outputFormat: "png"`, `watermark: "false"`, `background: "auto"`, `prompt` |
| `Stage 4` 精工视频 | `start-video-alibaba-wan-3.0-image-to-video` | `START_VIDEO` | `aspectRatio: "9:16"`, `resolution: "1080P"`, `duration: "<整秒字符串>"`, `audio: true`, `prompt` |
| `Stage 4` 常态视频 | `start-video-seedance-2.5-flash-token` | `START_VIDEO` | `resolution: "720p"`, `duration: "<整秒字符串>"`, `generateAudio: true`, `prompt`（`watermark=false`/`ratio="adaptive"` 为默认只读项） |

### Step 3：用 `canvas_graph_actions` 原子构建节点、连线与双分组
- 每次提交前先传 `"preview": true` 预览校验，确认返回 `"status": "PREVIEW"` 且全部参数无误后，使用**同一个 `commandId`**（以及 `expectedViewVersion`）传 `"preview": false` 提交。
- 图像/视频输入槽位通过 `inputs.add`（如 `[{"name": "<上游节点名>"}]`）连入，**禁止手填 `imageUrls` / `firstFrameUrl` 字符串**，也不使用 `canvas_media_upload` 上传外部参考原片（除非用户明确绑定自有宠物实拍图）。
- 严格建立两大分组：
  1. `🚀 Stage1-3_一键运行全片纯内生视觉锚点组`（包含 `01` + 全部 `02*` + 全部 `03_*`）
  2. `🎬 Stage4_全片{K}镜异构原生音画视频组`（包含全部 `04_*`）

---

## 三、零扣费询价门禁（确认区间后再出片）

1. **逐节点询价**：对全部节点调用 `canvas_node_estimate(billingScope={"type": "personal"}, ...)`。
   - **重要实测现象**：在未生成上游图像前，仅无上游输入的根节点 `L0` 会直接返回 `AVAILABLE` 报价（如 `0.23 CNY`）；所有下游节点（`L1`、`03_*`、`04_*`）会返回 `MODEL_INPUT_REQUIRED`。此外，即使上游首帧已生成，Token 计费的 `Seedance 2.5 Flash` 单独调 `canvas_node_estimate` 仍可能返回 `UNAVAILABLE`（`ACTUAL_USAGE_UNKNOWN`）。
2. **全链路整组询价**：若需在运行前一次性核算全片所有节点预估消耗：
   - 可通过 `canvas_graph_actions` 临时将全部生成节点合并到同一分组 → 调用 `canvas_group_estimate(billingScope={"type": "personal"})` 获取每个节点的名义金额 `amount` → 立即用 `canvas_graph_actions` 恢复原始 2 个分组。
   - 按个人空间实证口径 **`1 CNY = 100 积分`** 汇总折算总积分（并注记模型按实际用量动态浮动）。
3. **取得用户明确预算确认后**，才进入第四步触发任何收费运行。

---

## 四、分阶段可控出片、幂等防重扣与下载

### Step 1：先跑 `Stage 1–3` 视觉锚点组（出图验收关）
1. 调用 `canvas_group_run` 运行 `🚀 Stage1-3` 分组（传新鲜 UUIDv7 `runRequestId` 和 `billingScope: {"type": "personal"}`），记录返回的 `taskId`。
2. 周期性调用 `canvas_task_get(taskId)`（不要死循环密集轮询），直至 `status == "SUCCESS"`。
3. 调用 `canvas_results(taskId)` 或 `canvas_node_list(include=["outputs"])` 拿到 `L0`、`L1` 与全部 `03_*` 首帧 URL 并下载到本地 `visual_anchors/`，人工或视觉模型检查猫种骨相、异瞳方位（左冰蓝/右琥珀金）、道具材质与构图无误后，再跑 Stage 4。

### Step 2：运行 `Stage 4` 全部视频节点
- 由于 `🎬 Stage4` 分组依赖分组外的 `03_*` 首帧，直接调 `canvas_group_run` 可能返回 `RUN_INPUT_PREPARATION_REQUIRED`；应为每个 `04_*` 视频节点分别生成新鲜 UUIDv7 `runRequestId`，依次调用 `canvas_node_run`（建议间隔约 0.5–1 秒避免瞬时并发触发 `RATE_LIMITED`）。
- **幂等防重扣铁律**：若遇超时或不确定结果，**严禁直接换新 `runRequestId` 重试**！先调用 `canvas_run_request_get(runRequestId)` 核实状态；仅当返回 `NOT_ACCEPTED` 且 `safeToRetrySameRequestId == true` 时才可重用该 `runRequestId` 重新提交；若遇 `REQUEST_ID_EXPIRED`，重新生成新 UUIDv7 再提交。
- 使用 `canvas_runs_query(input={"taskIds": [...], "includeResults": true})` 批量查询全部视频任务，直至全部 `SUCCESS`，将返回的 `.mp4` 下载到本地 `raw_clips/shot_01.mp4 ...`。

---

## 五、`1.0x` 原速硬切与 `-18 LUFS` 响度对齐交付

> **工业音画红线**：严禁二次调色、锐化/模糊、伪造运镜、时间变速（`speed == 1.000x`），**严禁使用 `alimiter` 或任何动态压缩器掩盖削波**。

1. **按视频帧与动作能量选定 `1.0x` 入点**：
   - 使用 `ffprobe` 确认每段原生视频的分辨率、帧率（Flash 常为 `24 fps`，Wan 3.0 常为 `30 fps`）和总时长，结合画面动作能量与音频 RMS 波形，确定每镜精确 `in_frame_30`（30fps 整数起帧）与保留帧数 `nle_frames`。
2. **前置 `30 fps` 对齐、硬切与接缝微淡化**：
   - 视频轨：`fps=30,scale=1080:1920:flags=lanczos,setsar=1,trim=start_frame=OFF:end_frame=END,setpts=PTS-STARTPTS,format=yuv420p`
   - 音频轨：`aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,atrim=start_sample=OFF*1600:end_sample=END*1600,asetpts=PTS-STARTPTS`，内部接缝两侧各加 `384` 采样（`8 ms @ 48 kHz`）三角淡变（`afade=t=in/out:curve=tri`），无损导出临时 `pcm_f32le` WAV。
3. **EBU R128 两遍测量与单一固定线性增益**：
   - 运行 `ffmpeg -af ebur128=peak=true:metadata=1,ametadata=print:key=lavfi.r128.true_peak -f null -` 测得全片 `integrated_lufs`（`I`）与 3 位线性真峰值上界 `tp_upper`；
   - 计算唯一固定线性增益：
     ```text
     gain_db = min(-18.0 - integrated_lufs, -1.0 - tp_upper)
     ```
   - 仅施加 `-af "volume={gain_db:+.2f}dB"`，封装无损音轨（如 `-c:a alac -sample_fmt s32p` 进 `.mp4`，避免有损编码过冲），复测确认最终 `true_peak_dbtp <= -1.0 dBTP` 且近满幅削波采样为 `0.0%`，并同步导出 `.otio` 时间线工程。
