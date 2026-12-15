# Environment Constraints & Parameter Provenance (L3 Reference)

Exact parameter contracts extracted directly from the corpus.

## Pinned Node Parameters & Variants

### `L0|text-image-seedream-v5.5|src_out+->(input)` (`text-image-seedream-v5.5`)

- `height` [**INVARIANT_CONST**]: `2560`
- `optimizePromptMode` [**INVARIANT_CONST**]: `"standard"`
- `outputFormat` [**INVARIANT_CONST**]: `"png"`
- `prompt` [**CONTENT_PROMPT_SLOT**]: median 413.0 chars
- `watermark` [**INVARIANT_CONST**]: `"false"`
- `width` [**INVARIANT_CONST**]: `1440`

### `L1|image-image-google-nano-banana-3-edit|in+_out+->(input)` (`image-image-google-nano-banana-3-edit`)

- `aspectRatio` [**INVARIANT_CONST**]: `"4:5"`
- `outputFormat` [**INVARIANT_CONST**]: `"png"`
- `prompt` [**CONTENT_PROMPT_SLOT**]: median 394.0 chars
- `resolution` [**INVARIANT_CONST**]: `"4K"`（云端 `canvas_model_get` 校验枚举为 `["1K", "2K", "4K", "8K"]`，提交 `rhTV` MCP 必须传大写 `"4K"`）

### `L2|image-image-seedream-v5.5|in+_out+->(input)` (`image-image-seedream-v5.5`)

- `background` [**INVARIANT_CONST**]: `"auto"`
- `height` [**INVARIANT_CONST**]: `2560`
- `optimizePromptMode` [**INVARIANT_CONST**]: `"standard"`
- `outputFormat` [**INVARIANT_CONST**]: `"png"`
- `prompt` [**CONTENT_PROMPT_SLOT**]: median 85.0 chars
- `watermark` [**INVARIANT_CONST**]: `"false"`
- `width` [**INVARIANT_CONST**]: `1440`

### `L3|image-image-seedream-v5.5|in+_out+->(input)` (`image-image-seedream-v5.5`)

- `background` [**INVARIANT_CONST**]: `"auto"`
- `height` [**INVARIANT_CONST**]: `2560`
- `optimizePromptMode` [**INVARIANT_CONST**]: `"standard"`
- `outputFormat` [**INVARIANT_CONST**]: `"png"`
- `prompt` [**CONTENT_PROMPT_SLOT**]: median 86.5 chars
- `watermark` [**INVARIANT_CONST**]: `"false"`
- `width` [**INVARIANT_CONST**]: `1440`

### `L3|start-video-alibaba-wan-3.0-image-to-video|in+_sink->(end)` (`start-video-alibaba-wan-3.0-image-to-video`)

- `aspectRatio` [**INVARIANT_CONST**]: `"9:16"`
- `audio` [**INVARIANT_CONST**]: `true`
- `duration` [**BRANCH_VARIANT**]: `"5"` (12x), `"4"` (10x), `"6"` (8x), `"7"` (6x), `"8"` (5x)
- `prompt` [**CONTENT_PROMPT_SLOT**]: median 141.0 chars
- `resolution` [**INVARIANT_CONST**]: `"1080P"`

### `L3|start-video-seedance-2.5-flash-token|in+_sink->(end)` (`start-video-seedance-2.5-flash-token`)

- `bitrateMode` [**INVARIANT_CONST**]: `null`
- `conversionSlots` [**INVARIANT_CONST**]: `["all"]`
- `duration` [**BRANCH_VARIANT**]: `"8"` (32x), `"6"` (31x), `"7"` (24x), `"4"` (23x), `"5"` (21x), `"9"` (20x)
- `generateAudio` [**INVARIANT_CONST**]: `true`
- `outputFormat` [**INVARIANT_CONST**]: `null`
- `prompt` [**CONTENT_PROMPT_SLOT**]: median 144.0 chars
- `ratio` [**INVARIANT_CONST**]: `"adaptive"`
- `realPersonMode` [**INVARIANT_CONST**]: `true`
- `resolution` [**INVARIANT_CONST**]: `"720p"`
- `returnLastFrame` [**INVARIANT_CONST**]: `false`
- `watermark` [**INVARIANT_CONST**]: `false`

### `L4|start-video-alibaba-wan-3.0-image-to-video|in+_sink->(end)` (`start-video-alibaba-wan-3.0-image-to-video`)

- `aspectRatio` [**INVARIANT_CONST**]: `"9:16"`
- `audio` [**INVARIANT_CONST**]: `true`
- `duration` [**BRANCH_VARIANT**]: `"4"` (4x), `"7"` (3x), `"5"` (1x), `"8"` (1x), `"6"` (1x), `"9"` (1x)
- `prompt` [**CONTENT_PROMPT_SLOT**]: median 144.0 chars
- `resolution` [**INVARIANT_CONST**]: `"1080P"`

### `L4|start-video-seedance-2.5-flash-token|in+_sink->(end)` (`start-video-seedance-2.5-flash-token`)

- `bitrateMode` [**INVARIANT_CONST**]: `null`
- `conversionSlots` [**INVARIANT_CONST**]: `["all"]`
- `duration` [**BRANCH_VARIANT**]: `"6"` (10x), `"8"` (5x), `"5"` (4x), `"7"` (2x), `"10"` (2x), `"9"` (2x)
- `generateAudio` [**INVARIANT_CONST**]: `true`
- `outputFormat` [**INVARIANT_CONST**]: `null`
- `prompt` [**CONTENT_PROMPT_SLOT**]: median 143.0 chars
- `ratio` [**INVARIANT_CONST**]: `"adaptive"`
- `realPersonMode` [**INVARIANT_CONST**]: `true`
- `resolution` [**INVARIANT_CONST**]: `"720p"`
- `returnLastFrame` [**INVARIANT_CONST**]: `false`
- `watermark` [**INVARIANT_CONST**]: `false`

## Canonical Directed Edges

- `L0|text-image-seedream-v5.5|src_out+->(input)` (`output`) -> `L1|image-image-google-nano-banana-3-edit|in+_out+->(input)` (`input`) [presence=100%]
- `L1|image-image-google-nano-banana-3-edit|in+_out+->(input)` (`output`) -> `L2|image-image-seedream-v5.5|in+_out+->(input)` (`input`) [presence=100%]
- `L1|image-image-google-nano-banana-3-edit|in+_out+->(input)` (`output`) -> `L3|image-image-seedream-v5.5|in+_out+->(input)` (`input`) [presence=100%]
- `L2|image-image-seedream-v5.5|in+_out+->(input)` (`output`) -> `L3|image-image-seedream-v5.5|in+_out+->(input)` (`input`) [presence=100%]
- `L2|image-image-seedream-v5.5|in+_out+->(input)` (`output`) -> `L3|start-video-alibaba-wan-3.0-image-to-video|in+_sink->(end)` (`input`) [presence=100%]
- `L2|image-image-seedream-v5.5|in+_out+->(input)` (`output`) -> `L3|start-video-seedance-2.5-flash-token|in+_sink->(end)` (`input`) [presence=100%]
- `L3|image-image-seedream-v5.5|in+_out+->(input)` (`output`) -> `L4|start-video-alibaba-wan-3.0-image-to-video|in+_sink->(end)` (`input`) [presence=55%]
- `L3|image-image-seedream-v5.5|in+_out+->(input)` (`output`) -> `L4|start-video-seedance-2.5-flash-token|in+_sink->(end)` (`input`) [presence=85%]

## Timeline / NLE Constraints

```json
{
  "fps_values": [
    30.0
  ],
  "speed_values": [
    1.0
  ],
  "audio_gain_formulas": [
    "min(-18.0 - integrated_lufs, -1.0 - true_peak_dbtp)"
  ],
  "total_frames_range": [
    1095.0,
    3312.0
  ],
  "shot_frames_range": [
    54.0,
    303.0
  ]
}
```

## Canvas Layout, Groups & Cross-Grid Continuity Rules (Empirical 20/20)

以下画布序列化规范由 20 份原始 `workflow.json`（249 镜全匹配）统计验证得出：

1. **两级标准节点分组 (`groups[]`)**：
   - 视觉组：`🚀 Stage1-3_一键运行全片纯内生视觉锚点组`（包含 `01` 总定妆 + 全部 `02*` 六宫格母板 + 全部 `03_*` 首帧，成员数 $= 1 + M + K$）
   - 视频组：`🎬 Stage4_全片{K}镜异构原生音画视频组`（包含全部 `04_*` 视频节点，成员数 $= K$）
2. **标准网格坐标布局 (`data.position` & `data.size`)**：
   - `00` 说明文本框（可选）：`x = 0`，`size = 650 × 1360`
   - `01` 总定妆：`x = 940`，`y` 居中于视觉区垂直中轴，`size = 380 × 220`
   - `02A / 02B / 02C / ...` 母板（索引 $g = 0, 1, \dots, M-1$）：`x = 1660`，`y = 900 + g × 2050`，`size = 380 × 220`
   - `03` 首帧（镜号 $i = 1, \dots, K$）：`x = 2990`，`y = 180 + (i - 1) × 410`，`size = 380 × 220`
   - `04` 视频（镜号 $i = 1, \dots, K$）：`x = 3850`，`y = 180 + (i - 1) × 410`（与同号 `03` 严格同行对齐），`size = 380 × 220`
3. **跨母板边界连线规则（249/249 精确成立）**：
   - 对每个 `03` 节点（镜号 $i$，所属母板索引 $g = \lfloor(i-1)/5\rfloor$）：
     - 必连接主母板 `02{chr(65+g)}`；
     - 若 $i \bmod 5 == 0$ 且 $g + 1 < M$（满组下中格衔接下一幕）：**额外追加连线下一母板 `02{chr(65+g+1)}`**；
     - 若 $i > 1$ 且 $i \bmod 5 == 1$（新母板第 1 格衔接上一幕末镜）：**额外追加连线前序首帧 `03_镜头{i-1:02d}_首帧_2K`**。

