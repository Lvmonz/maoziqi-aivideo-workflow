# 架构设计：核心创作 Skill 与 RunningHub 平台工具集解耦（`docs/architecture.md`）

```mermaid
flowchart LR
    subgraph CoreSkill["核心创作层（参与 RSI 对抗进化 · 零平台 API 耦合）"]
        A["导演手册<br/>maoziqi-style-bible.md"]
        B["拓扑与剪辑规范<br/>rhtv-oneclick-workflow-spec.md"]
        C["纯数值节奏先验<br/>corpus_statistical_priors.json"]
        D["编译器与复核器<br/>maoziqi_workflow_cli.py"]
        E["纯内生 0->1 双门禁<br/>pure_zero_validators.py"]
        P["导演与编剧<br/>skills/maoziqi-director-writer"] --> T["导演稿转换<br/>director_plan.py"]
        M0["五级 Meta-Prompt 元技能<br/>skills/maoziqi-rhtv-metaskill"] --> E
        T --> D
        C -.旧版随机节奏.-> D
        A & B --> D --> E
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

1. 创作手册、导演子技能和编译器独立演进。平台工具只读编译后的工作流。导演稿中的创作意图和切点说明仅保存在本地。
2. 宿主可直接按故事排演动作、撰写导演稿并运行 `compile --director-plan`。嵌套写作引擎通过 `generate --seconds N` 使用同一套创作规范和转换器。原有随机帧表仍可通过 `sample-blueprint` 或`generate --sample-rhythm` 使用。
3. 平台操作可用 `tools/runninghub/rh_tool.py` 或 `tools/runninghub/rh_mcp_server.py`。两者都能离线读取工作流试算视频费用。
