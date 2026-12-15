# RunningHub（rhTV）外部平台解耦工具手册

> **架构解耦边界说明**：本手册对应的 `tools/runninghub/` 工具集属于 **RunningHub 平台连接与执行适配层**，与猫子柒核心创作 Skill（`references/maoziqi-style-bible.md`、`references/rhtv-oneclick-workflow-spec.md`、`scripts/maoziqi_workflow_cli.py`）的导演规则 RSI 迭代**完全解耦**。核心创作层升级时无需修改本模块，两边仅通过编译后的标准 `workflow.json` 交互。

---

## 一、RH 鉴权与 MCP 注册（`auth`）

优先调用已加载的 `maoziqi-rh` MCP。下文命令供本地 CLI 连接画布 MCP 时按需选用。需求收集、本地编译和离线试算无需鉴权。按[创作计划](creation-plan.md)推进新创时，用户确认分镜、预算并指示上云后才创建或同步画布。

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
python3 "$RH" auth setup-mcp --client codex --mode local
```

---

推荐按目标客户端注册本地桥。Codex 和 Claude 可选远端方式，agy 不支持本工具自动注册远端连接，以避免把登录令牌写入命令参数。可按 [MCP 运维说明](../docs/mcp-operations.md) 单独管理 Codex 本地连接。

## 离线积分试算

`generate budget` 和 `rh_workflow_budget` 读取编译后的 `workflow.json`，不读取凭据，也不写入本地或远端画布。先用 `review-cut` 检查原稿。以下镜号仅说明参数用法，需与实际工作流相符。

```bash
# 全片只估视频。图片费用未知时，total_points 为 null
python3 "$RH" generate budget --file workflow.json --max-points 4000
# 对于旧档或局部升档项目，假定第 3、4 镜是 720p Flash，试算这两镜降至 480p，图片已全部复用
python3 "$RH" generate budget --file workflow.json --shots 1 2 3 4 --flash-480p 3 4 --image-points 0 --max-points 4000
```

- 每个选中的视频节点按一次计。参考 [Wan 图生视频价格](https://www.runninghub.cn/call-api/api-detail/2133100000000700018)和 [Flash 图生视频价格](https://www.runninghub.cn/call-api/api-detail/2134110200000200016)，沿用个人积分样本的比例折算。Wan 3.0 的 480P 和 1080P 分别按每秒 21 和 84 分试算，可用 `--wan-480p-per-second`、`--wan-per-second` 独立覆盖。Flash 每百万输出 Token 按 5,750 分试算，可用 `--flash-per-million` 覆盖。公开 API 标价和个人空间结算可能不同。
- Flash 按每秒 24 帧、每段另加 1 帧的样本规律试算。用量按宽 × 高 × 帧数 ÷ 1024 估算，乘费率后每镜向上取整。720p 按 720 × 1280，480p 暂按 480 × 854。实际尺寸、计费方式和舍入可能变化。
- `--shots` 只试算指定镜号。`--flash-480p` 仅模拟指定 Flash 镜头降档，`resolution_savings` 只比较相同镜号的分辨率差额。试算不改变锁定帧表或模型。确认改动后仍需另行编译、复核和询价。
- `--image-points` 传本次需承担的图片总积分，省略表示未知。`--max-points` 只作对照。状态 `over_budget` 表示已知金额超预算，`image_cost_unknown` 表示视频小计未超但图片成本待定，`within_estimate` 表示试算合计在预算内，`not_set` 表示没有预算目标。
- `unused_seconds` 等于生成请求总秒数减去剪辑保留秒数，包括必要余量。先核对很短的插镜能否并入同场动作。若只有少数镜头要提升清晰度，可重新编译副本加 `--hq-shots 2 5`，无需整片换档。
- 线上预估遇到 `ACTUAL_USAGE_UNKNOWN` 时，注明按实际用量计价。不要把本地试算当成平台保证的价格。实际运行前另行确认，尤其检查已完成节点是否会被重复运行。

## 二、基于 RH 创建和修改 Workflow（`workflow`）

切换档位时，`sync` 优先用显式 `--binding`，其次查工作流旁的同名 `.rh_binding.json`。核对目标画布和全部节点后才写入。没有绑定时按当前名称查找，名称发生变化须传入原绑定。同步会修改远端节点，不能复用无关项目的绑定。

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
  --node "03_镜头01_首帧_1K" \
  --prompt "提取左上格重构为九比十六竖幅农家院落全景，异瞳白猫与矮胖橘猫蹲在木案旁。"

python3 "$RH" workflow update-node \
  --canvas "$CANVAS_ID" \
  --node "04_镜头06_视频_Wan3" \
  --model "start-video-alibaba-wan-3.0-image-to-video" \
  --params-json '{"duration": "6", "resolution": "480P", "audio": true}'

# 4. 在线上画布新增或断开节点连线
python3 "$RH" workflow connect --canvas "$CANVAS_ID" --source "02B_第2组六宫格分镜母板_2K" --target "03_镜头05_首帧_1K"
python3 "$RH" workflow disconnect --canvas "$CANVAS_ID" --source "02B_第2组六宫格分镜母板_2K" --target "03_镜头05_首帧_1K"

# 5. 本地修改分镜并重新 compile 后，一键将全部节点变更批量同步到已有线上画布
python3 "$RH" workflow sync --canvas "$CANVAS_ID" --file ./out/maoziqi_workflow.json
```

---

## 三、基于 RH Workflow 生成内容、下载内容与成片总装（`generate` / `download` / `assemble`）

每次付费前，先核对已有产物和任务状态。用 `rh_workflow_estimate` 询价，列出本次目标、已花积分、预估增量和未报价项。等用户确认这一笔后才用 `rh_workflow_run` 运行同一目标。付费角色照、重做、加镜和升档均须重新询价和确认。若有可复用产物，仅对缺失节点逐项操作。

MCP 和 CLI 的付费运行省略 `target` 时默认执行 `all`。必须显式指定已获准的分组或单节点，逐阶段确认时禁止用 `all` 连跑。所有运行请求使用 `billingScope: {"type": "personal"}` 与 RFC 9562 `UUIDv7` 幂等请求号。提交状态不明时先核查原任务。

**1. 先询价**。将 `TARGET` 设为本次分组（`stage1-3`、`stage4`）或单节点名称。询价不会触发生成。

```bash
python3 "$RH" generate estimate --canvas "$CANVAS_ID" --target "$TARGET"
```

**2. 用户确认本次报价及范围后，只运行这一项**。首帧验收后，再为视频单独询价并等待确认。

```bash
if [ -n "$TARGET" ] && [ "$TARGET" != all ]; then
  python3 "$RH" generate run --canvas "$CANVAS_ID" --target "$TARGET" --wait --download-dir ./out/media
fi
```

**3. 按需下载与总装**

```bash
# 随时从任意已完成画布单独下载全部或指定模态素材（生成 download_manifest.json）
python3 "$RH" download --canvas "$CANVAS_ID" --out-dir ./out/media --stage all

# 按 workflow.json 锁定的 30fps 剪辑帧表执行 1.0x 原速硬切、8ms 接缝微淡化与 -18 LUFS / -1 dBTP 响度总装，输出最终 1080x1920 竖屏成片 MP4
python3 "$RH" assemble \
  --workflow ./out/maoziqi_workflow.json \
  --clips-dir ./out/media/raw_clips \
  --out ./out/final_maoziqi_short.mp4
```

---

## 四、本地 Stdio MCP 服务接入（可选）

若需注册 `tools/runninghub/rh_mcp_server.py`，参阅上方 MCP 注册说明。本地 `stdio` 服务提供以下 12 个标准工具。
- 离线积分试算使用 `rh_workflow_budget`。
- 鉴权与查询：`rh_auth_status`、`rh_canvas_list`、`rh_workflow_inspect`、`rh_workflow_estimate`
- 画布创建与修改：`rh_workflow_create`、`rh_workflow_update_node`、`rh_workflow_modify_edge`、`rh_workflow_sync`
- 生成、下载与总装：`rh_workflow_run`、`rh_workflow_download`、`rh_video_assemble`
