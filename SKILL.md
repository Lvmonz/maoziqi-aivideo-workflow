---
name: maoziqi-aivideo-workflow
description: >-
  将一句想法扩写为 30–60 秒原创剧本、镜头和原声设计，生成猫子柒风格田园宠物 AI 视频 RunningHub（rhTV）工作流，并提供解耦的 RunningHub 平台工具集完成鉴权、线上画布创建与修改、内容生成下载及 1.0x 原速总装成片。支持随机新创、选填宠物图片或角色设定和剧情、按授权原片逆向还原。
---

# 猫子柒田园宠物视频工作流

收到新创点子，先调用内置的[导演与编剧子技能](skills/maoziqi-director-writer/SKILL.md)，从故事决定分镜和保留时长；若直接按五级 Meta-Prompt 与官方 `rhTV` MCP 端到端规划画布与出片，参阅[元技能 `maoziqi-rhtv-metaskill`](skills/maoziqi-rhtv-metaskill/SKILL.md)与[全流程实战指南](docs/rhtv-mcp-full-workflow-prompt.md)。已有工作流执行和授权逆向跳过编剧步骤。读[导演手册](./references/maoziqi-style-bible.md)确定角色和拍法，再按[画布拓扑与剪辑预算](./references/rhtv-oneclick-workflow-spec.md)组织工作流。使用[本地生成与编译器](./scripts/maoziqi_workflow_cli.py)产出标准 `workflow.json`；当需要连接 RunningHub 平台执行线上鉴权、画布增改、生图生视频与下载成片时，可直接使用已授权的官方 `rhTV` MCP（`https://www.runninghub.cn/canvas-api/v1/mcp`）或物理隔离的[RunningHub 平台解耦工具集](./references/runninghub-platform-tools.md)（`tools/runninghub/rh_tool.py` / `tools/runninghub/rh_mcp_server.py`），二者互不耦合。

## 默认先省积分

- 没指定时长的新点子先做 30 秒。用户指定了时长或已经有剪辑表时保留原长。先用当前宿主写导演稿，复核剧情后本地编译和试读，不为同一稿重复调用写作引擎。
- 新编译默认 `--quality economy`。全片共用一张 2K 定妆卡，母板 2K，首帧 1K，Flash 与 Wan 均用 480p 并保留原声。成片仍按 1080×1920 导出，放大无法补回毛发、细爪等细节。如需个别镜头保真，建议 `--hq-shots 2 5`，用户明确选择全片原档才加 `--quality original`。两种可选参数不能同时使用。旧工作流和已建画布不会自动改档。
- 单主体简单动作优先考虑 Wan，多主体相互遮挡或复杂移动优先考虑 Flash。用户指定的模型优先。用本次导演稿试算，检查 `unused_seconds`。优先合并能在同一构图读清的短插镜。不得擅改已确认的模型、剧情、剪辑表或首帧。
- 展示总时长、请求时长、模型分配、源画质、视频积分和未报价项。严守原来的分镜和计费确认。优先用已加载的 `maoziqi-rh`，否则直接用本地 CLI 连接画布 MCP。不得因低清档不可用而自动升级到更贵的档位。

## 交互式分步引导原则（面向真实用户）

当用户首次安装或直接唤起本技能但未一次性明确全部参数时，**严禁擅自写死示例主题直接开跑**，必须按以下关卡分步引导用户决策：
1. 仅做本地创作、复核或预算试算时无需登录。需要上线时，**先备妥环境与鉴权**：确认本地依赖已就绪，调用 `rh_tool.py auth status` 检查 RunningHub 登录状态；若未登录，先协助用户用自己的账号完成 `auth login` 并告知当前个人积分余额。
2. **询问创作定制项（未指定时先问清，不替用户擅自拍板）**：
   - **创作模式与主角**：① 默认「异瞳白猫 + 矮胖橘猫」双猫搭档；② 上传自有宠物实拍图（`--pet-image`）及文字性格外貌设定（`--pet-desc`）；③ 提供授权原片进行逆向还原（`reverse-video`）。
   - **今日主题与剧情**：由用户输入想拍的田园美食/手作/日常主题或指定情节结局，或由用户明确选择“随机抽一个当季新题材”。
3. **分镜预演确认后再上云**：本地生成并 `review-cut` 自检通过后，先向用户展示简明分镜梗概与总时长；用户要求修改某镜时先在本地改稿重编译，满意后再推送线上。
   - 本地复核时，优先用 `rh_workflow_budget` 或 `rh_tool.py generate budget --file <workflow.json>` 报告生成秒数、保留秒数与积分试算。用户有预算时传 `--max-points`，图片费用未知时明确单列。若超预算，先列出可精简的镜头和分辨率对比供选择。试算不会改稿、约束远端扣费或授权执行。
4. **先零扣费建画布与询价，再分阶段出片**：先调用 `rh_tool.py workflow create --estimate` 新建线上画布并汇报 `canvasId` 与预估消耗积分；获得用户明确确认后，优先推荐「先跑 `stage1-3` 验收定妆卡与首帧图 → 满意后再跑 `stage4` 生成有声视频」（或按用户意愿一键跑 `all`），最后下载并 `assemble` 合成成片 MP4。

通过本地 MCP 或 CLI 操作画布。远端报价只覆盖部分节点时单列未报价项，勿把未报价当作免费。若分组已经有成品，先核对复用范围，再对缺失节点逐个询价。提交状态不明时先核查原任务，避免重复扣费。

## 选择任务

- **30–60 秒新创或改戏**优先按[导演与编剧](skills/maoziqi-director-writer/SKILL.md)推演两种走向，选一版写本地导演稿，运行 `compile --director-plan`。无需另调写作模型。如果使用嵌套引擎，传 `generate --seconds N` 让编剧按目标时长写导演稿。分镜审看时说明推荐理由和替代结尾。已明确的角色、剧情、情绪、结局优先。无明确角色时沿用默认搭档。只需要剧本时不编译或上线。
- **沿用旧版随机节奏**时用 `generate --sample-rhythm` 或 `sample-blueprint` 加 `compile --genome`。这条路径从数值先验取帧表，不能保证目标秒数。随机题材仍需用户明确选择。
- **逆向**用 `reverse-video`。先用 `preanalyze-video` 的本地探针分析切点、故事板和声学信息，再结合授权原片还原可见可闻的事实。去除品牌和水印信息，生成节点从文字起步。新创的剧情判断不改写原片。
- **已有分镜**用 `compile` 编译 `genome`，即包含四层提示词和工程字段的分镜数据。`anonymize` 将工作流副本统一编号、移除来源信息。盲评只向评委提供匿名材料。
- **线上 RunningHub 鉴权、画布创建修改与出片下载**用外部解耦模块 `tools/runninghub/rh_tool.py`（详见[RunningHub 平台工具手册](./references/runninghub-platform-tools.md)）。

## 新创与复核

1. **只读本次任务与通用规范。** 只有旧版随机节奏从[数值先验](./templates/corpus_statistical_priors.json)读取帧表和模型数。没有可用数据时报告缺口，不回读单部作品。创作者不读取原作分镜、考场、历史差异或评语。`--engine auto` 自动检测可用引擎（`codex` → `agy` → `claude`）。`generate` 在输出旁写入 `*.creator_run.json`，记录请求的引擎、每稿实际返回的引擎与回退、手册和规范指纹。该记录不进入匿名副本。
2. **先排事件，再对时长和格位。** 从各自的打算推到行动改变的地方。优先为观众需要辨认的变化留时间，再安排能并行的动作和可省去的步骤。
3. **一次交付四层。** 按拓扑规范分配共同参照、母板起点、首帧取景与视频声画。`_validate_corpus_prose_parity` 检查工程约束。返修沿用锁定表，联动核对相关层，含首稿最多四稿。
4. **按初看顺序复核。** `review-cut --through N` 只展示开头至第 N 镜的保留时长、所连首帧、动作与声音，`--span FIRST LAST` 顺看相邻段落的变化，可配合 `--view picture` 或 `--view sound` 单独核对画面与声音。重点检查空间和声景是否随故事需要变化、每次争抢制止前是否有可见的即时导火索而非为凑残缺道具硬切入拔河僵持、摄影机高度下前景台面是否遮挡低处支点或与邻接灶墙干涉、重物与圆物搬移是否符合短力臂嘴爪协同且无多截悬空对夹粘连风险、同场相近机位是否跳接了手中工具、纯延时是否仅用于跨昼夜晾晒发酵沉淀。最后不加范围选项通看全片。
5. **核对交付状态。** 预演只检查文字设计，自查留在工作流之外。改稿后重新编译复看。出图后沿实际输入核对关键特征，出片后按目标画幅和原速验收运动、声音和接缝。

## 命令

在本 Skill 目录使用安装了 `numpy`、`opencv-python`（或 `opencv-python-headless`）与 `httpx` 的 Python 环境（剪辑总装另需 `ffmpeg`）。

```bash
# 一、核心创作与本地编译（与平台执行层解耦）
CLI=./scripts/maoziqi_workflow_cli.py
# 目标为整秒时传 --seconds，未指定则省略该参数
python3 "$CLI" compile --director-plan "$PLAN" --seconds "$DURATION" --out "$WORKFLOW"
python3 "$CLI" review-cut --workflow "$WORKFLOW" --html "$PREVIEW"
```

按服务阶段选择下列单条命令。线上操作分别遵守分镜和扣费确认要求。

```bash
RH=./tools/runninghub/rh_tool.py
python3 "$RH" auth status                                                      # 零消耗检查 OAuth / API Key 与积分余额
python3 "$RH" auth login                                                       # 浏览器 OAuth 2.1 PKCE 授权（无桌面加 --manual）
python3 "$RH" workflow create --file "$WORKFLOW" --estimate                    # 新建线上四阶段画布并做零消耗积分预估
python3 "$RH" workflow update-node --canvas "$CANVAS_ID" --node "$NODE_NAME" --prompt "$NEW_PROMPT"
python3 "$RH" workflow sync --canvas "$CANVAS_ID" --file "$WORKFLOW"           # 本地改稿重编译后批量同步至线上画布
python3 "$RH" generate run --canvas "$CANVAS_ID" --target all --wait --download-dir "$OUT_DIR"
python3 "$RH" download --canvas "$CANVAS_ID" --out-dir "$OUT_DIR"              # 单独下载线上已生成的全部图片与分镜视频
python3 "$RH" assemble --workflow "$WORKFLOW" --clips-dir "$OUT_DIR/raw_clips" --out "$FINAL_MP4"
```

线上创建与预估不消耗积分；`generate run` 实际触发生成会按 `billingScope=personal` 扣减个人积分 `remainPoint`（现金钱包 `remainMoney` 保持零消耗），触发付费生成前须确认积分预估并获得用户授权。
