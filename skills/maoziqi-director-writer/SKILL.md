---
name: maoziqi-director-writer
description: 在猫子柒工作流中，把用户一句粗略点子扩写成可静音试读、可改镜头的 30–60 秒原创田园宠物剧本和导演稿。用于构思、改戏、压时长、安排喜剧停顿与温情结尾。授权原片还原和仅执行已有画布时跳过。
---

# 导演与编剧

由主技能按需读取。可独立构思，也可在主技能根目录离线编译。直接使用本轮用户的意图，不读取历史作品、示例片或研究报告里的演示情节。

## 先做一次编剧选择

1. 读[写作与排演](references/story.md)和[现场动作手册](../../references/maoziqi-style-bible.md)。复述用户指定的角色数、性格、招牌动作、结局、情绪和时长。空白处能合理补足就标明提案，已回答的别再问。没有主题且未授权随机选题时停下来问。
2. 粗点子先写两种因果走向，各用一句话说出最后一个画面。两版要改变角色的选择或谁先知道真相。推荐一个，指出另一个少了什么或多花哪一镜。用户已定大纲则直接打磨薄弱处，保住原有结局。
3. 先讲出推荐版的开场、转折和最后一拍，说明相较原点子删改的理由。只要故事就停在这里。需要分镜则继续本地排演，保留已有审批点。未定时长时先按 30 秒排演。若情感或因果确需更多时间，说明新增段落的作用和代价。禁止用抽来的时长倒逼添戏。

## 从排演到分镜

- 本地优先由当前宿主按[导演稿格式](references/plan.md)写 `director.json`，每镜写出新信息和切点。按[拓扑规范](../../references/rhtv-oneclick-workflow-spec.md)复查支点和跨板关系。把工作文件放在用户的项目目录，避免覆盖既有版本。
- 用主技能的 Python 环境编译。已有稿直接修改重编，不再发起新一轮写作。默认使用省积分档。局部升档时附加 `--hq-shots` 和用户选定的镜号，全片恢复原档才用 `--quality original`。指定整秒时编译附加 `--seconds N` 核对总帧数。有用户自有宠物图时每次编译或写作均沿用同一个 `--pet-image` 路径，避免改稿丢失绑定。仅当选用嵌套写作引擎时，用 `generate --seconds N --plot "$PLOT" --pet-desc "$CAST" --out "$WORKFLOW"` 代替下面第一条命令。它同步保存同名 `.director.json`，会使用对应引擎的额度。
- 先在不看片名和导演笔记的情况下顺看画面，再听原声设计，最后通读。第一次揭示前可用 `--through N` 隔断后文。逐一指出最难读的动作、原本可删的一镜与决定保留或合并的理由。解决问题后重新检查。自动校验只能证明格式、时长和连线成立。

```sh
python3 scripts/maoziqi_workflow_cli.py compile --director-plan "$PLAN" --out "$WORKFLOW"
python3 scripts/maoziqi_workflow_cli.py review-cut --workflow "$WORKFLOW" --view picture
python3 scripts/maoziqi_workflow_cli.py review-cut --workflow "$WORKFLOW" --view sound
python3 scripts/maoziqi_workflow_cli.py review-cut --workflow "$WORKFLOW" --html "$PREVIEW"
```

将 `$PREVIEW` 指向单独的 HTML 文件。它只含本次复查所选镜头和声画描述，可按时间播放文字，不生成媒体。

向用户给出两句提案、所选剧情、带时间的逐镜梗概、总时长、最值得先看的一处风险。将导演稿与工作流路径交回主技能做本地预算。用户确认分镜前停在这里。不得在本子技能中登录、建画布、上传或生成媒体。
