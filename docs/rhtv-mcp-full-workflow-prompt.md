# 猫子柒 AI 视频五级 Meta-Prompt 与 `rhTV` MCP 全流程实战指南

本文档整合**当前生成猫子柒风格田园宠物视频的完整五级 Meta-Prompt 提示词体系**，以及**安装并接入 RunningHub `rhTV` MCP、创建云端画布、全链询价、分阶段个人积分出片与 `1.0x` 原速硬切 `-18 LUFS` 响度对齐交付的完整工程过程**。所有步骤均可跨电脑直接复现，不含任何真实密钥或本机私有路径。

---

## 一、生成视频的完整五级 Meta-Prompt 提示词体系

> 以下命令与提示词模板对应 [maoziqi-rhtv-metaskill](../skills/maoziqi-rhtv-metaskill/SKILL.md) 与 [五级模板库](../skills/maoziqi-rhtv-metaskill/references/meta_prompts.md)，按 `L0 → L1 → L2/L3 → L4` 四层纯内生 `0→1` 链路顺序生成。

### 1. 常驻角色与全片影调锁定词（全层级统一继承）
- **主理白猫**：`修长纯白短毛中华田园猫，肩颈分明，前腿细直，长白尾，正对镜头时画面左眼冰蓝、右眼琥珀金，浅粉三角鼻，细白长须，神情冷静专注。`
- **搭档橘猫**：`矮胖敦实浅暖橘色细虎斑猫，宽圆脸厚腮，额头细虎斑，浅白口鼻毛垫，圆琥珀眼，短颈圆腹，粗短四肢，环纹粗尾，神情憨拙贪吃。`
- **物理与影调红线**：`保留真实猫科四足骨骼、肉垫承重与绒毛压痕，后足踩实承重、前爪合抱按压器物；严禁直立拟人或卡通化。农家老院写实纪实摄影，全画幅定焦实景感，阴天柔和自然漫射光，温润低饱和色彩，高光柔和滚降，细腻胶片颗粒。`

### 2. Level 0（`01` 节点）：总定妆与核心器物资产卡（`text-image-seedream-v5.5`，`9:16` `2K`）
```text
竖幅九比十六，农家老院写实纪实摄影定妆与器物资产卡，全画幅50mm定焦实景感，阴天柔和漫射自然光，温润低饱和色彩，高光柔和滚降，细腻胶片颗粒。
上半部两只真实短毛家猫并排自然端坐，正面与侧身轮廓清楚：{{WHITE_CAT_ANCHOR}}；{{ORANGE_CAT_ANCHOR}}。两猫保留真实猫科四足骨骼、肉垫承重与绒毛压痕。
下半部按实物比例陈列{{EPISODE_PROPS_AND_INGREDIENTS_INVENTORY}}（本集全部真实使用的器物、原料与阶段性成品状态，隐去品牌字标）。背景为{{COURTYARD_BACKDROP}}。
```

### 3. Level 1（`02A` / `02B` ... 节点）：`4:5` 三列两行 `4K` 六宫格分镜母板（`image-image-google-nano-banana-3-edit`）
> **云端参数铁律**：`aspectRatio: "4:5"`，**`resolution: "4K"`（必须传大写 `"4K"`）**，`outputFormat: "png"`，`background: "auto"`，`thinkingLevel: "medium"`；输入连线来自 `01` 总定妆卡。

```text
沿用总定妆卡的双猫骨相体型比例、眼色方位与器物材质（{{OPTIONAL_PREV_ACT_CONTINUITY}}），生成四比五竖幅、三列两行等宽等高六宫格摄影母板，各格独立竖幅纪实画面，边缘整齐，主体居中留足上下裁切空间，统一{{ACT_LIGHTING_AND_TONE}}。
左上格（row1_col1）：{{SHOT_1_FRAMING_CAST_PROP_ACTION_PREP}}。
中上格（row1_col2）：{{SHOT_2_FRAMING_CAST_PROP_ACTION_PREP}}。
右上格（row1_col3）：{{SHOT_3_FRAMING_CAST_PROP_ACTION_PREP}}。
左下格（row2_col1）：{{SHOT_4_FRAMING_OR_BLACK_TRANSITION_SPACER}}。
中下格（row2_col2）：{{SHOT_5_FRAMING_OR_BLACK_TRANSITION_SPACER}}。
右下格（row2_col3）：为连续性校验静物，陈列双猫与本幕关键器具原料状态，统一低饱和胶片色温。
```

### 4. Level 2 / 3（`03_镜头XX_首帧_2K` 节点）：`9:16` `2K` 竖屏首帧提炼（`image-image-seedream-v5.5`）
- **单输入常规首帧**（连线所属母板 `02*`）：
```text
从母板{{GRID_CELL_CN_AND_RC}}原样提炼单幅纯净9:16竖屏实拍照。{{CAMERA_DISTANCE_AND_COMPOSITION}}，{{CAT_POSITIONS_AND_INTERACTION_PROPS}}，{{BACKGROUND_DEPTH}}。保持角色骨相、道具材质、光影色温一致，满幅仅呈实景。
```
- **跨母板防漂移双输入首帧**（第 `5k` 镜连 `[02{k}, 02{k+1}]`；第 `5k+1` 镜连 `[02{k+1}, 03_镜头{5k}_首帧_2K]`）：
```text
以主母板{{GRID_CELL_CN_AND_RC}}定双猫站位与环境构图，以副输入校准共享外观与{{LOCKED_PROP_SHAPE_AXIS}}，独立提炼输出单幅纯净9:16竖屏实拍照。{{CURRENT_SUBJECT_PLACEMENT_AND_PROPS}}，保持光影色温与写实纹理连贯。
```

### 5. Level 3 / 4（`04_镜头XX_视频_*` 节点）：异构双强原生音画视频（必须包含 `原声：` 锚点，总长约 `137~150` 字）
- **精工物理特写镜（`start-video-alibaba-wan-3.0-image-to-video`，`9:16` / `1080P` / `audio: true`）**：
```text
{{FIXED_OR_SLOW_PUSH_CLOSE_CAMERA}}。{{PRECISION_CONTACT_OR_MATERIAL_CHANGE_SEQUENCE}}，清晰呈现受力落点、材质裂变或液面变化与环境柔光反射，收尾稳住{{END_SETTLE_BEAT}}。 原声：{{CONTINUOUS_AMBIENCE}}轻垫。{{CLEAR_CONTACT_FOLEY_AND_REACTION_SFX}}。
```
- **日常动作与喜剧反应主干镜（`start-video-seedance-2.5-flash-token`，`720p` / `generateAudio: true`）**：
```text
{{DYNAMIC_OR_FIXED_FRAMING}}，{{ACTION_TRIGGER_AND_DUAL_CAT_INTERACTION}}，推演动作因果先后、四爪推压与生物反应用力，末尾落定{{END_REACTION_SHOT}}。 原声：{{CONTINUOUS_AMBIENCE}}。{{SYNC_STEP_PROP_SFX_AND_CAT_VOCAL}}。
```

---

## 二、安装与使用 `rhTV` MCP 创建画布与生成视频全过程

### 第 1 步：安装并连接 `rhTV` MCP 服务
- **官方远程 Streamable HTTP 端点**：`https://www.runninghub.cn/canvas-api/v1/mcp`（采用 OAuth 2.1 PKCE 授权，不写入密钥到源码）：
  - **Codex CLI**：
    ```bash
    codex mcp add rhTV --url https://www.runninghub.cn/canvas-api/v1/mcp
    codex mcp login rhTV
    ```
  - **Claude Code**：
    ```bash
    claude mcp add --transport http rhTV https://www.runninghub.cn/canvas-api/v1/mcp
    # 在 Claude Code 会话内运行 /mcp 完成浏览器 OAuth 授权
    ```
  - **Antigravity / Cursor 等 MCP 客户端**：在客户端 `mcp_config.json` 中增加（保留原有其他配置）：
    ```json
    {
      "mcpServers": {
        "rhTV": {
          "url": "https://www.runninghub.cn/canvas-api/v1/mcp"
        }
      }
    }
    ```
  - **或使用本仓库解耦本地工具/MCP 桥接**（适合无头环境或自动化总装）：
    ```bash
    .venv/bin/python3 tools/runninghub/rh_tool.py auth login
    .venv/bin/python3 tools/runninghub/rh_tool.py auth setup-mcp --client codex --mode local
    ```

### 第 2 步：鉴权验活与创建云端画布（0 积分）
1. 调用 `canvas_account` 验证账号权限包含 `canvas:create / canvas:edit / canvas:run`。
2. 用新鲜 RFC 9562 `UUIDv7`（注意约 5 分钟内有效）作为 `operationId`，调用 `canvas_create`：
   - 参数：`input: { name, operationId, billingScope: { type: "personal" } }`。
3. 调用 `canvas_project_use({ id: canvasId })` 获取 `contextId`。
4. 调用 `canvas_model_get` 抽检模型参数：确认 `image-image-google-nano-banana-3-edit` 的 `resolution` 枚举为大写 **`"4K"`**，`text-image-seedream-v5.5` / `image-image-seedream-v5.5` 使用 `whAspectRatio: "9:16"` + `whResolution: "2K"` + `background: "auto"`。

### 第 3 步：原子建图与全链路询价门禁（0 积分）
1. 调用 `canvas_graph_actions`（先 `"preview": true` 校验通过，再用同一 `commandId` + `expectedViewVersion` 设 `"preview": false` 提交）：
   - 依次创建 `01` → `02*` → `03_*` → `04_*` 节点（节点连线通过 `inputs.add: [{"name": "<上游节点名>"}]` 完成）；
   - 建立 `🚀 Stage1-3_一键运行全片纯内生视觉锚点组` 与 `🎬 Stage4_全片{K}镜异构原生音画视频组`。
2. 对全部节点调用 `canvas_node_estimate(billingScope={"type":"personal"})`；对尚未出图返回 `MODEL_INPUT_REQUIRED` 的下游节点或 Token 计费节点，可临时把全部生成节点合并到同一组调用 `canvas_group_estimate` 获取全链名义金额后恢复原始 2 分组。
3. 按 `1 CNY = 100 积分` 核算总积分并与预设预算比对，**向用户确认后再触发实际收费运行**。

### 第 4 步：分阶段触发个人积分运行与质量卡控
1. **先跑 `Stage 1–3` 视觉锚点组**：
   - 调用 `canvas_group_run(selector=视觉组ID, billingScope={"type":"personal"}, runRequestId=<fresh-uuidv7>)`，轮询 `canvas_task_get(taskId)` 至 `SUCCESS`。
   - 从 `canvas_results` 下载定妆卡、4K 母板与全部首帧图到本地核对双猫外貌、道具物理与构图，确认无误后再跑视频。
2. **再跑 `Stage 4` 全部视频节点**：
   - 为每个 `04_*` 视频节点生成独立新鲜 `UUIDv7`，逐一调用 `canvas_node_run`（间隔 ~0.5s 避免并发 `RATE_LIMITED`）；遇到状态未知或限流先调 `canvas_run_request_get(runRequestId)` 确认后再决定是否安全重试。
   - 调用 `canvas_runs_query(input={"taskIds": [...], "includeResults": true})` 等待全部 `SUCCESS` 并下载全部原生 `.mp4`。

### 第 5 步：`1.0x` 原速硬切与 `-18 LUFS` 响度对齐交付
1. 探测各段原片帧率/时长与音画能量峰，确定每镜 `30 fps` 精确入点帧号与保留帧数 `nle_frames`。
2. 使用 `ffmpeg` 按 `30 fps`、`1080×1920`、`1.0x` 原速硬切，接缝两侧各加 `8 ms`（384 采样 @ 48 kHz）三角淡化，输出临时浮点 PCM。
3. 使用 `ebur128=peak=true` 测得全片 `I`（LUFS）与线性真峰值上界 `TP`（dBTP），**仅施加单一固定线性增益** `gain_db = min(-18.0 - I, -1.0 - TP)`（严禁使用 `alimiter` 或压缩器），无损封装音频（如 `ALAC` 48 kHz 进 `.mp4`），复测确认 `true_peak_dbtp <= -1.0 dBTP` 且削波采样为 `0.0%`，同步导出 `.otio` 工程。

---

## 三、可直接复制给任意电脑 AI Agent 的全流程使用提示词

> 若他人已有想拍的主题，把下方提示词里的 `【填写你的视频主题/要求】` 替换后直接发给任意电脑上的 AI Agent（安装入口见 [one-click-agent-install-prompt.md](./one-click-agent-install-prompt.md)）：

```text
请从 GitHub 安装并使用最新版的 `maoziqi-aivideo-workflow`（包含 `skills/maoziqi-rhtv-metaskill`）完成我的猫子柒风格 AI 视频创作与 RunningHub 出片：

1. 安装与自检：
   - 克隆/更新 `https://github.com/Lvmonz/maoziqi-aivideo-workflow.git` 到 `~/.agents/skills/maoziqi-aivideo-workflow`（并软链接 `maoziqi-aivideo-workflow` 与 `skills/maoziqi-rhtv-metaskill` 到本机 Codex/Claude/Antigravity 技能目录）。
   - 创建 `.venv` 安装 `requirements.txt`，检查 `ffmpeg`/`ffprobe` 并运行 `make check` 验证通过。
   - 阅读 `skills/maoziqi-rhtv-metaskill/SKILL.md`、`skills/maoziqi-rhtv-metaskill/references/meta_prompts.md`、`skills/maoziqi-rhtv-metaskill/references/rhtv-mcp-end-to-end.md` 与 `docs/rhtv-mcp-full-workflow-prompt.md`。
2. 接入与鉴权 `rhTV` MCP：
   - 检查本机是否已配置 `rhTV` MCP（`https://www.runninghub.cn/canvas-api/v1/mcp`）；若未接入，按我的客户端自动配置并引导我完成 OAuth 授权（或使用 `tools/runninghub/rh_tool.py auth login`）。
   - 调用 `canvas_account` 确认账号只读状态就绪（0 积分）。
3. 创作与校验：
   - 本次主题/要求：【填写你的视频主题、时长（如 10 秒 3 镜或 30–60 秒）及预算区间；若留空请停下来先问我】。
   - 严格按 `maoziqi-rhtv-metaskill` 五级 Meta-Prompt 生成本地工作流 JSON 并运行 `validate_invariants.py` 校验（注意云端 `L1` 必须传 `"4K"`）。
4. 云端建图、询价与个人积分出片：
   - 通过 `rhTV` MCP 建图并完成全节点/全链询价（`billingScope={"type":"personal"}`），向我汇报预估总积分并等我确认后，再分阶段运行 `Stage 1–3`（验收首帧）→ `Stage 4`（视频生成），全部完成后下载原片并按 `30 fps / 1080×1920 / 1.0x 原速硬切` 与 `min(-18.0 - I, -1.0 - TP)` 单一固定线性增益交付最终 MP4 与 `.otio`。
```
