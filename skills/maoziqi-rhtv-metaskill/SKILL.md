---
name: maoziqi-rhtv-metaskill
description: 根据一条田园主题创意与镜头规模，自动化规划并生成「猫子柒双猫实拍风」RunningHub rhTV 四层全链路工作流，并通过 rhTV MCP 完成安装接入、线上画布创建、全链询价、个人积分分阶段出片与 1.0x 原速硬切 -18 LUFS 总装成片。
---

# 猫子柒 AI 视频 RH 工作流元技能（`maoziqi-rhtv-metaskill`）

> 本 Skill 由 `workflow-to-metaskill` 对 20 份原生 `rhTV` 工作流（共 576 个运行节点、632 条有向连线、249 组独立分镜）在严格盲测下归纳升维而成，全面固化四层锚定架构、双猫物理设定、跨母板防漂移连线、云端 `"4K"` 参数校验、rhTV MCP 全流程执行与 NLE 音画时序约束。

---

## 核心定位与适用边界

- **IP 创作范式**：面向 **9:16 竖屏田园农家纪实叙事**。全片以固定主理白猫与搭档橘猫为核心劳动搭档，围绕特定乡野劳作、传统手艺或食饮制作展开物理质感丰富的轻喜剧日常，全程禁用拟人化直立或卡通变形。
- **典型输入**：仅需一句主题/选题梗概、当集器物/材料列表（含可选阶段性状态或客串角色）及预期镜头数 $K$（常见短片 `3~6` 镜或完整集 `9~19` 镜）。
- **核心交付**：
  1. 经 [validate_invariants.py](scripts/validate_invariants.py) 验证通过的标准 `rhTV` 四阶段工作流（含 `🚀 Stage1-3` 视觉锚点组与 `🎬 Stage4` 异构视频组）；
  2. 通过 `rhTV` MCP 在线建图、全链询价、分阶段个人积分出片，并按 `30 fps`、`1.0x` 原速硬切与 `-18 LUFS / -1.0 dBTP` 单一固定线性增益交付竖屏成片 MP4 与 `.otio`。

---

## 四层固定角色拓扑与数量定律

| 层级与角色签名 | 模型引擎 (`modelCode`) | 数量规划 | 核心职责与字数预算 | 固定工程参数 |
|---|---|---|---|---|
| `L0\|text-image-seedream-v5.5\|src_out+->(input)` | `text-image-seedream-v5.5` | **严格 1 节点** | 双猫全身比例 + 全集同尺度器物与材质总表（约 342~496 字） | `1440×2560` (`whAspectRatio="9:16"`, `whResolution="2K"`), `png`, `background="auto"`, 无水印 |
| `L1\|image-image-google-nano-banana-3-edit\|in+_out+->(input)` | `image-image-google-nano-banana-3-edit` | **$M = \lceil K/5 \rceil$ 节点** | `4:5` 三列两行六宫格母板：前 5 格叙事，第 6 格连续性校验（约 307~517 字） | `aspectRatio="4:5"`, **`resolution="4K"`**, `outputFormat="png"`, `background="auto"`, `thinkingLevel="medium"` |
| `L2` / `L3` 首帧 `image-image-seedream-v5.5` | `image-image-seedream-v5.5` | **严格 $K$ 节点** | 逐格纯景无边框提炼 2K 首帧；遇 `5k`/`5k+1` 跨段边界启双输入（约 68~125 字） | `1440×2560` (`whAspectRatio="9:16"`, `whResolution="2K"`), `background="auto"`, `png`, 无水印 |
| `L3` / `L4` 精工视频 `start-video-alibaba-wan-3.0-image-to-video` | `start-video-alibaba-wan-3.0-image-to-video` | 约 **20% 镜**（每集 1~3 镜） | 精密物理接触、液体流变、延时变化或近景厨艺/手爪特写（137~150 字，含 `原声：`） | `aspectRatio="9:16"`, `resolution="1080P"`, `audio=true`, `4~9s` |
| `L3` / `L4` 常态视频 `start-video-seedance-2.5-flash-token` | `start-video-seedance-2.5-flash-token` | 约 **80% 镜**（其余主干镜） | 跑跳追逐、跟拍转场、双猫斗嘴抢食、喜剧反应长镜（137~150 字，含 `原声：`） | `resolution="720p"`, `generateAudio=true`, `4~11s` |

### 必须严守的跨节点铁律（100% 实证通过）

1. **母板容量律**：`count(L1 母板) == ceil(count(所有 03_首帧) / 5)`。
2. **镜音双射律**：`count(所有 03_首帧) == count(所有 04_视频) == K`。
3. **跨母板防漂移双输入法则**：
   - 第 $5k$ 镜（满组下中格，且存在下一母板 $k+1$ 时）：同时连线 **[第 $k$ 组母板, 第 $k+1$ 组母板]**，预先绑定下一幕器物形态；
   - 第 $5k+1$ 镜（第 $k+1$ 组母板左上格）：同时连线 **[第 $k+1$ 组母板, `03_镜头{5k}_首帧_2K`]**，强制锁死跨幕机位轴线与前景朝向。
4. **NLE 时序包络律**：全片基准 `30 fps / 1080×1920 / speed=1.0`，单镜生成参数 `duration`（整数秒字符串）必须满足 **`duration >= nle_shot_seconds`**（实证余量 `+0.33s ~ +2.20s`）；音频响度按 `min(-18.0 - integrated_lufs, -1.0 - true_peak_dbtp)` 施加单一固定线性增益（严禁使用 `alimiter` 或动态压缩器）。

---

## 六步标准化端到端生产与出片工作流

1. **收集最小创意变量（禁问工程常数）**：
   - 向用户确认：（a）核心题材/制作主题与场景季节昼夜；（b）专属器物/原料清单及阶段变化或客串角色；（c）预期总时长（如 10 秒 3 镜或 30–60 秒 9–14 镜）与预算上限。
   - **禁止询问**分辨率、输出格式、水印开关或宫格宽高比——全部严格锁定见 [environment_constraints.md](references/environment_constraints.md)。
2. **切分 $M = \lceil K/5 \rceil$ 幕与异构视频路由**：
   - 每 5 镜划为 1 组母板（`02A`, `02B`, ...），预留右下角第 6 格作当幕状态与器物连续性校验区；末组不足 5 个故事格时用统一黑场空镜或补充器物静物填平网格。
   - 涉及**液体倾倒、切劈破碎、熔化起泡、精准投放、慢工细节或延时**的近景高潮镜选 `Wan 3.0 1080P`；其余动作交互、跟拍与喜剧反应镜选 `Seedance 2.5 Flash 720p`。
3. **分层渲染五级 Meta-Prompt**：
   - 严格套用 [meta_prompts.md](references/meta_prompts.md) 中的 IP 角色铁律、分镜格子对齐词汇、极简提纯句式及 `原声：` 双轨结构模板生成 `01` → `02*` → `03_*` → `04_*`。
4. **组装 JSON 并通过离线门禁**：
   - 参照 [workflow_skeletons.json](templates/workflow_skeletons.json) 与 [environment_constraints.md](references/environment_constraints.md) 坐标排布节点与双 Group，执行：
     ```bash
     python3 skills/maoziqi-rhtv-metaskill/scripts/validate_invariants.py <output_workflow.json>
     ```
5. **通过 `rhTV` MCP 在线建图与全链询价（0 积分）**：
   - 按 [rhtv-mcp-end-to-end.md](references/rhtv-mcp-end-to-end.md) 完成 `rhTV` MCP 接入与 `canvas_account` 验活；
   - `canvas_create` → `canvas_project_use` → `canvas_model_get` 核对（特别确保 `L1` `resolution` 为大写 **`"4K"`**）→ `canvas_graph_actions` 预览并提交；
   - 先对全部节点做 `canvas_node_estimate`，并临时合组执行 `canvas_group_estimate` 核算全链路名义总额（`1 CNY = 100 积分`）后恢复原 2 分组，取得用户预算确认。
6. **分阶段个人积分出片与 `1.0x` 硬切总装**：
   - 全程锁定 `billingScope: {"type": "personal"}` 与新鲜 `UUIDv7` `runRequestId`：先用 `canvas_group_run` 跑 `Stage 1–3` 视觉锚点组并视觉验收全部首帧 → 再用 `canvas_node_run` 触发 `Stage 4` 全部视频节点 → `canvas_runs_query` 轮询下载 `.mp4`；
   - 本地用 `ffmpeg` 按 `30 fps`、`1080×1920`、`1.0x` 原速硬切（接缝两侧各 8 ms 微淡化）+ `ebur128=peak=true` 单一固定线性增益封装无损音轨输出最终成片 `.mp4` 与 `.otio`。

---

## 硬禁令（Hard Prohibitions）

- **禁止修改双猫基础设定与镜像方位**：白猫左眼冰蓝/右眼琥珀金的设定必须标注“正对镜头时画面左眼冰蓝、右眼琥珀金”；橘猫必须保留矮胖宽腮浅暖橘细虎斑与琥珀圆眼特征。
- **禁止改变六宫格跨段双连线与第 6 格功能定位**：绝不可在母板中混入第 6 个独立剧情镜头或删去 `5k`/`5k+1` 双输入边界线。
- **禁止丢失视频 `原声：` 分段锚点或超出字符预算**：每条 `04` 节点提示词都必须显式包含 `原声：` 音景描述，总长尽量收敛在 `135~155` 字之间。
- **禁止篡改任何 `INVARIANT_CONST` 参数或绕过 `"4K"` 校验**：云端提交 `L1` 必须使用大写 `"4K"`；除用户明确传入自有宠物照片外，严禁上传外部参考片/音频。
- **禁止未经询价确认擅自触发付费运行，禁止用 `alimiter`/压缩器替代单一固定线性增益**。
