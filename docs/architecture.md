# 架构设计：核心创作 Skill 与 RunningHub 平台工具集解耦（`docs/architecture.md`）

```mermaid
flowchart LR
    subgraph CoreSkill["核心创作层（参与 RSI 对抗进化 · 零平台 API 耦合）"]
        A["导演手册<br/>maoziqi-style-bible.md"]
        B["拓扑与剪辑规范<br/>rhtv-oneclick-workflow-spec.md"]
        C["纯数值节奏先验<br/>corpus_statistical_priors.json"]
        D["编译器与复核器<br/>maoziqi_workflow_cli.py"]
        E["纯内生 0->1 双门禁<br/>pure_zero_validators.py"]
        A & B & C --> D --> E
    end

    WF[("标准交付契约<br/>workflow.json")]
    E --> WF

    subgraph RHTools["外部平台工具层（tools/runninghub/ · 与 RSI 迭代物理隔离）"]
        F["1. RH 鉴权<br/>OAuth 2.1 PKCE / Token / MCP 注册"]
        G["2. 画布创建与修改<br/>create / inspect / update-node / connect / sync"]
        H["3. 内容生成、下载与总装<br/>estimate / run (personal) / download / assemble"]
        M["可选本地 Stdio MCP<br/>rh_mcp_server.py (12 tools)"]
        F --> G --> H
        M -.封装.-> F & G & H
    end

    WF --> BUDGET["离线积分试算 rh_workflow_budget"]
    M --> BUDGET
    WF --> G
    H --> MP4[("最终成片<br/>1080x1920 · 30fps · 1.0x · -18 LUFS MP4")]
```

## 解耦设计收益

1. **RSI 迭代零耦合**：核心创作层只关心如何把一个简短日常主题词（如“今天烤红薯”“今天熬梨膏”）编排成符合猫子柒实拍质感、解剖物理自洽、零外部素材注入的四阶段 `workflow.json`；当创作手册继续进化时，直接替换 `references/` 与 `scripts/maoziqi_workflow_cli.py` 即可，`tools/runninghub/` 无需任何改动。
2. **全宿主 Agent 兼容**：
   - 若本机装有 `codex`、`agy`（Antigravity）或 `claude`（Claude Code）CLI，可直接运行 `maoziqi_workflow_cli.py generate` 一键生成 `workflow.json`；
   - 若运行在无嵌套 CLI 的 IDE Agent（如 Cursor / Windsurf）中，Agent 可直接调用 `maoziqi_workflow_cli.py sample-blueprint` 获取锁定帧表，由自身大模型按手册撰写四层 JSON 后调用 `compile` 与 `review-cut` 完成校验。
3. **双形态平台操作**：任何 Agent 既可直接通过 `python3 tools/runninghub/rh_tool.py ...` CLI 调用 RunningHub 鉴权、画布增改与生成下载，也可通过 `tools/runninghub/rh_mcp_server.py` 以原生 MCP 工具方式调用。
