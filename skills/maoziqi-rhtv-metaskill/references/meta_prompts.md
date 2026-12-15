# 猫子柒 rhTV 五级 Meta-Prompt 模板库（L3 Reference）

> 以下所有模板与字数预算均源自 20 份完整工作流（共 576 个节点）的无泄露统计实证，生成时须保留固定骨架词、角色铁律与 `原声：` 锚点，按当集具体题材替换大写槽位变量。

---

## 一、IP 常驻角色与视觉影调锁定词（贯穿全部层级）

以下设定在 20/20 工作流中稳定成立，拼装 `L0` 及校验后续各层时必须严格沿用：

- **主理人白猫锚点**：`修长纯白短毛中华田园猫，肩颈分明，前腿细直，长白尾，正对镜头时画面左眼冰蓝、右眼琥珀金，浅粉三角鼻，细白长须，神情冷静专注。`
- **搭档橘猫锚点**：`矮胖敦实浅暖橘色细虎斑猫，宽圆脸厚腮，额头细虎斑，浅白口鼻毛垫，圆琥珀眼，短颈圆腹，粗短四肢，环纹粗尾，神情憨拙贪吃。`
- **真实生物物理约束**：`保留真实猫科四足骨架、肉垫承重与绒毛压痕，后足踩实承重、前爪合抱按压器物；严禁直立拟人或卡通化。`
- **全片摄影基调（20/20 低饱和 + 18/20 胶片颗粒）**：`农家老院写实纪实摄影，全画幅定焦实景感，柔和自然漫射光，温润低饱和色彩，高光柔和滚降，细腻胶片颗粒。`

---

## 二、Role `01` — 总定妆与核心器物资产卡（`text-image-seedream-v5.5`）

- **实证字符预算**：`min=315` / `P10=341.7` / **`Median=413.0`** / `P90=496.4` / `max=595`
- **Meta-Prompt 模板**：

```text
单张2K九比十六竖屏角色与器物总定妆资产卡，{{REALISTIC_RURAL_STYLE_AND_LIGHTING}}（柔和漫射自然光，温润低饱和色彩，细腻胶片颗粒）。
上半部两只真实短毛家猫并排自然端坐，正面平视与侧身比例清楚：主理白猫修长挺拔，肩颈分明，前腿细直，纯白短毛，正对镜头时画面左眼冰蓝、右眼琥珀金，浅粉三角鼻，细白长须，专注沉稳；搭档橘猫矮胖敦实，浅暖橘细虎斑，宽圆厚腮，额头细纹，浅色口鼻垫，圆琥珀眼，短颈圆腹，环纹粗尾。两猫保留真实猫科骨骼与肉垫压毛质感。{{OPTIONAL_CAST_OR_COSTUME_PROPS}}
下半部同尺度分区平铺本集全部器物、原料与成品状态：{{EPISODE_PROPS_AND_INGREDIENTS_INVENTORY}}。背景为{{COURTYARD_OR_WORKSHOP_BACKDROP}}，统一暖调自然光影与材质层次。
```

---

## 三、Role `02A / 02B / ...` — 六宫格分镜母板（`image-image-google-nano-banana-3-edit`）

- **实证字符预算**：`min=208` / `P10=306.6` / **`Median=394.0`** / `P90=517.3` / `max=708`
- **格子索引映射约定**：每板固定 `3 列 × 2 行`，对应故事镜头按顺时针行序填放：
  - 第 1 镜：`左上格 (row1_col1)` → 第 2 镜：`中上格 (row1_col2)` → 第 3 镜：`右上格 (row1_col3)` → 第 4 镜：`左下格 (row2_col1)` → 第 5 镜：`中下格 (row2_col2)`；
  - **第 6 格 `右下格 (row2_col3)`**：固定保留为**当幕连续性校验静物/参照格**；若末组不足 5 镜，剩余剧情格填为等尺寸纯黑空镜或补充关键器物静物。
- **Meta-Prompt 模板**：

```text
沿用总定妆卡的双猫骨相体型比例与器物材质（{{OPTIONAL_PREV_ACT_CONTINUITY_NOTE}}），生成四比五竖幅、三列两行等宽等高六宫格摄影母板，各格独立竖幅纪实画面，边界整齐，主体居中留足上下裁切空间，{{ACT_LIGHTING_AND_ENV_TONE}}。
左上格：{{SHOT_1_FRAMING_CAST_PROP_STATE}}。
中上格：{{SHOT_2_FRAMING_CAST_PROP_STATE}}。
右上格：{{SHOT_3_FRAMING_CAST_PROP_STATE}}。
左下格：{{SHOT_4_FRAMING_CAST_PROP_STATE}}。
中下格：{{SHOT_5_FRAMING_OR_BLACK_FILLER}}。
右下格为连续性校验参照，陈列本幕核心状态道具、双猫细节比例与关键器物，统一自然光色温与写实材质。
```

---

## 四、Role `03` — 2K 竖屏首帧提炼（`image-image-seedream-v5.5`）

### 4.1 常规单输入首帧（`L2`，占约 78% 镜头）

- **实证字符预算**：`min=61` / `P10=68.0` / **`Median=85.0`** / `P90=121.0` / `max=136`
- **Meta-Prompt 模板**：

```text
仅提炼母板{{GRID_CELL_CN_AND_RC}}为九比十六单幅纯净竖屏实拍照。{{CAMERA_DISTANCE_AND_COMPOSITION}}，{{CAT_POSITIONS_AND_CONTACT_PROPS}}，{{BACKGROUND_DEPTH_ELEMENTS}}。保持角色骨相、道具材质、光影色温一致，满幅仅呈实景。
```

### 4.2 跨母板双输入连续性首帧（`L3`，固定作用于 `5k` 与 `5k+1` 边界）

- **实证字符预算**：`min=66` / `P10=71.9` / **`Median=86.5`** / `P90=125.2` / `max=133`
- **第 $5k$ 镜（连 `[母板 k, 母板 k+1]`）与第 $5k+1$ 镜（连 `[母板 k+1, 03_镜头5k]`）Meta-Prompt 模板**：

```text
{{DUAL_REF_DIRECTIVE}}，独立提炼当前母板{{GRID_CELL_CN_AND_RC}}扩展为九比十六竖幅实景。严格延续前序参照帧的{{LOCKED_PROP_SHAPE_AXIS_AND_ORIENTATION}}，{{CURRENT_SUBJECT_PLACEMENT_AND_ENV}}，保持光影色温与写实纹理连贯。
```

---

## 五、Role `04` — 异构原生音画视频（`Wan 3.0` vs `Seedance 2.5 Flash`）

> **全语料硬规定（249/249 = 100% 匹配）**：无论选择哪条引擎路径、处于 `L3` 还是 `L4`，视频提示词都必须包含清晰分段的 **`原声：`** 标注，建议字符长度严格贴近 **`137~150` 字**。

### 5.1 精工质检支线：`Wan 3.0 1080P`（约 20%，含 `L3` / `L4`）

- **适用场景**：固定/稳推近景、微距特写、液体倾倒与水纹波荡、受热冒汽/融化、精准切拌或延时过程；中后段关键物理节点优先选用。
- **实证字符预算**：`min=133` / `P10=137.0` / **`Median=141.0~144.0`** / `P90=150.0` / `max=160`
- **Meta-Prompt 模板**：

```text
{{FIXED_OR_SLOW_PUSH_CLOSE_CAMERA}}。{{PRECISION_MATERIAL_PHYSICS_SEQUENCE}}，清晰交代着力点、形态/液面渐进变化与环境光线反射，末尾稳住{{END_STILL_OR_SUBTLE_SETTLE}}。 原声：{{CONTINUOUS_COURTYARD_AMBIENCE}}轻垫。{{DETAILED_CONTACT_FOLEY_AND_LIQUID_OR_TOOL_SOUNDS}}。
```

### 5.2 主力动态支线：`Seedance 2.5 Flash 720p`（约 80%，含 `L3` / `L4`）

- **适用场景**：双猫协作搬运、抢食扑打、追逐跟拍、门院内外景切换、尴尬停顿反应与较长节奏调度（4~11s）。
- **实证字符预算**：`min=130` / `P10=137.5` / **`Median=143.0~144.0`** / `P90=149.0` / `max=163`
- **Meta-Prompt 模板**：

```text
{{DYNAMIC_OR_FOLLOW_CAMERA_FRAMING}}，{{ACTION_TRIGGER_AND_DUAL_CAT_INTERACTION}}，推演动作先后节奏、双爪推压与肢体反应，收尾切至/落定{{END_REACTION_AND_ENVIRONMENT_LOOK}}。 原声：{{CONTINUOUS_AMBIENCE_PAD}}。{{SYNCHRONIZED_STEP_PROP_SFX_AND_BRIEF_MEOW}}。
```
