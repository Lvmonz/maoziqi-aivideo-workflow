---
name: maoziqi-aivideo-workflow
description: >-
  创作 30–60 秒宠物 AI 短片，支持猫子柒田园风、用户指定的场景和真实动物行为。新创自动按 Plan 收集需求，由 creator 与独立 judge 迭代三份剧本与角色照片，再交付分镜试读、RunningHub 工作流、积分估算和按授权分步出片。也支持已有工作流执行与授权原片逆向。
---

# 猫子柒宠物视频工作流

## 先识别任务

- **全新创作、重新构思故事**，包括只给一句灵感、指定大纲或授权随机选题，先读并执行[四阶段 Plan 与评审规则](references/creation-plan.md)。自动启动计划，先补齐需求。主 Agent 负责调度和授权，另建独立的 `creator`、`judge`，按[导演与编剧子技能](skills/maoziqi-director-writer/SKILL.md)创作和审稿。不得自行补题、代评或先写一份工作流交差。
- **接着上次做**，先找本项目的计划、已选版本、评审记录和实际已生成内容，从首个未完成项恢复。已确认的单镜修改只复查受影响内容。用户只要剧本或只做本地工作时，遵守交付范围，提前说明角色照的可用来源与授权限制。
- **已有导演稿、分镜或工作流的编译、复核、试算、执行**，沿用用户给定材料，无需重写三案。只做所请求的环节，线上遵守同一套授权规则。
- **授权逆向**，先用 `preanalyze-video` 分析切点、故事板与声学信息，再用 `reverse-video` 还原可见可闻的事实。去除品牌和水印信息，生成节点从文字起步。不得上传原片、衍生片段或音频。
- 仅咨询、诊断或维护本 Skill 时不启动创作、鉴权、部署或生成。

## 新创的四个阶段

1. **需求收集**。能使用原生 Plan 模式时直接启用，否则在对话中显示并更新四步计划。只追问缺项和矛盾，信息不完整就停在第一步，不启动试写或生图。
2. **三案创作与独立评审**。每案含独立完整剧本和该案的实际角色照。评委看稿、看图后分开打分，各 10 分。任一项低于 8 分，退回重做，不计轮。三案均满足两项各 ≥ 8 分，整组才计一个有效轮次。两项均严格超过 8 分且没有重大问题才可提前定稿，最多 5 个有效轮次。按[评审规则](references/creation-plan.md)记录证据与修改建议，三案评审结束后交用户选定。付费试照及每次重拍都要事先询价并取得单次授权。
3. **选案、分镜试读、workflow 与成本**。只对用户选定的版本编写导演稿，本地编译、试读、复核和试算。给出可查看的文件，等待用户确认分镜、费用和是否上云。
4. **用户指引下的画布与出片**。优先用 `maoziqi-rh` 做鉴权、建画布及询价，先核实实际报价和已有产物。每个付费环节单独确认，验收图片再申请有声视频，最后按要求下载和总装。不得把选案、预算、建画布或通过评审当作扣费授权。

## 导演稿与本地试读

- 只读本次需求、本项目本轮材料与通用规范。根据[导演手册](references/maoziqi-style-bible.md)和[画布拓扑与剪辑预算](references/rhtv-oneclick-workflow-spec.md)安排表演及共同参照、母板起点、首帧取景与视频声画。用户指定的场地、动作、声音和真实感优先。先排事件，再分配时长与格位。
- 只把选中稿交给[本地编译器](scripts/maoziqi_workflow_cli.py)的 `compile --director-plan`。已有导演稿直接改稿重编，不要再次调用写作引擎。涉及用户自有宠物图时按子技能保持本地绑定。角色评审记录、授权信息和外部作品不能进入生成节点。
- 先用 `review-cut --view picture` 看动作，再用 `--view sound` 听读声音设计。揭示前用 `--through N` 隐藏后续，必要时 `--span FIRST LAST` 查相邻段落。核对即时导火索、动作起点与支撑、机位遮挡、道具去向、空间与声景连续性、延时边界，最后不加范围参数通看全片。自动校验只覆盖工程约束。预演是文字，实际图像和原速视频要另外验收。
- 低层 `generate` 仅在用户指定嵌套引擎且同意其额度消耗时使用，不能代替三案评审或覆盖已选稿。引擎的结构返修（含首稿至多四稿）与五轮创意评审独立。仅用户指定旧版随机节奏时才读[数值先验](templates/corpus_statistical_priors.json)，用 `generate --sample-rhythm` 或 `sample-blueprint` 加 `compile --genome`，说明无法保证目标秒数。不得借此自动随机选题。已有工作流盲评可用 `anonymize` 编号并去除来源。

## 省积分与操作边界

- 新创默认 30 秒，已有时长和剪辑表优先。默认 `--quality economy`，全片共用一张 2K 定妆卡，母板 2K，首帧 1K，简单动作优先 Wan，多主体复杂互动优先 Flash，均用 480p 并保留原声。成片 1080×1920，放大不能恢复细节。只有用户明确选择才用 `--hq-shots` 局部升档或 `--quality original` 全片升档，二者互斥。低清档不可用时不自动加价。
- 先看 `unused_seconds`，合并同构图能读清的短插镜。试算报告保留时长、请求时长、分镜模型、源画质、视频小计、图片与其他已付费用、未报价项和剩余预算。价格未知不计为免费。已确认的模型、剧情、剪辑表与首帧有变化，先更新受影响项并重新确认。
- 本地编译、试读、试算无需登录。用户要求逐次确认时，即便操作免费也先确认。按[平台工具手册](references/runninghub-platform-tools.md)优先调用已加载的 `maoziqi-rh`，缺少相应能力时用本地 `tools/runninghub/rh_mcp_server.py` 或 `rh_tool.py` 连接画布 MCP。核对是个人积分账户，禁止用现金或企业共享密钥接口替代。线上每个目标按[阶段四](references/creation-plan.md#阶段四)执行，显式指定范围，不省略目标或串跑。
- 仅在用户明确提供并授权上传自有宠物图后，才可启用 `--allow-custom-pet-upload`。外部原片、参考素材、预审生成照都不得自行上传。任何提交状态不明时查原任务，避免重复扣费。

## 本地命令

在 Skill 目录使用安装有 `numpy`、`opencv-python`（或 headless 版）和 `httpx` 的 Python 环境，总装另需 `ffmpeg`。根据已确认的选案和参数设定路径及整秒时长。

```sh
CLI=./scripts/maoziqi_workflow_cli.py
python3 "$CLI" compile --director-plan "$PLAN" --seconds "$DURATION" --quality economy --out "$WORKFLOW"
python3 "$CLI" review-cut --workflow "$WORKFLOW" --view picture
python3 "$CLI" review-cut --workflow "$WORKFLOW" --view sound
python3 "$CLI" review-cut --workflow "$WORKFLOW" --html "$PREVIEW"
```

优先使用 `rh_workflow_budget`。仅在走本地命令后备路径且有明确剩余积分上限时执行下行，无上限则省略 `--max-points`。

```sh
python3 tools/runninghub/rh_tool.py generate budget --file "$WORKFLOW" --max-points "$REMAINING"
```
