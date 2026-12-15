# 架构设计：核心创作 Skill 与 RunningHub 平台工具集解耦（`docs/architecture.md`）

```mermaid
flowchart LR
    subgraph CoreSkill["核心创作层（参与 RSI 对抗进化 · 零平台 API 耦合）"]
        A["导演手册<br/>maoziqi-style-bible.md"]
        B["拓扑与剪辑规范<br/>rhtv-oneclick-workflow-spec.md"]
        C["纯数值节奏先验<br/>corpus_statistical_priors.json"]
        D["编译器与复核器<br/>maoziqi_workflow_cli.py"]
        E["纯内生 0->1 双门禁<br/>pure_zero_validators.py"]
        PLAN["新创计划与需求补全<br/>creation-plan.md"] --> CREATOR["creator · 三案及角色照"]
        CREATOR --> JUDGE["judge · 独立评审剧本与实图"]
        JUDGE -.退回修改.-> CREATOR
        JUDGE --> PICK["用户选案"]
        P["导演与编剧<br/>skills/maoziqi-director-writer"] --> CREATOR & JUDGE
        PICK --> T["导演稿转换<br/>director_plan.py"]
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
        F --> G --> PAY["按目标询价并逐次确认"] --> H
        M -.封装.-> F & G & H
    end

    WF --> BUDGET["离线积分试算 rh_workflow_budget"]
    M --> BUDGET
    WF --> APPROVE["确认分镜及预算并指示上云"]
    BUDGET --> APPROVE --> G
    H --> MP4[("最终成片<br/>1080x1920 · 30fps · 1.0x · -18 LUFS MP4")]
```

## 解耦设计收益

1. 创作手册、导演子技能和编译器独立演进。平台工具只读编译后的工作流。导演稿中的创作意图和切点说明仅保存在本地。
2. 宿主按[创作计划](../references/creation-plan.md)组织两个独立 Agent，用户选案后才编译导演稿。评审、轮次与授权由宿主管理。底层编译器只做工程校验。逆向与执行既有工作流跳过三案。
3. 优先调用 `maoziqi-rh` MCP，未加载时可用 `tools/runninghub/rh_tool.py`。两者都能离线读取工作流试算视频费用。付费角色照与后续每次付费操作均须单独询价和确认。
