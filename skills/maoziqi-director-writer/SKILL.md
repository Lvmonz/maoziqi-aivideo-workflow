---
name: maoziqi-director-writer
description: 为 30–60 秒原创宠物短片创作或独立审阅三个剧本与角色照，选案后排演、改戏、试读并写导演稿。用于猫子柒工作流或独立创作，不参与授权原片还原和既有画布执行。
---

# 导演与编剧

## 识别当前角色

- 独立收到新创请求时，作为主 Agent 先执行[四阶段 Plan](../../references/creation-plan.md)，补齐需求后再分别建立 creator 与 judge。已有明确角色委派时只完成所分配的工作，不重复启动计划、收集需求或派生新 Agent。已有选定稿只求改镜、编译时直接复核受影响部分。
- 两个角色均须阅读[写作与排演](references/story.md)和[现场动作手册](../../references/maoziqi-style-bible.md)。只看本次需求、允许使用的素材和本案记录，不读历史样片、榜单、评语或演示情节。需求矛盾、关键输入缺失时给主 Agent 报告缺口，不猜答案。
- 用户指定的场地、角色、拟人程度、声音、情绪和结局优先。写实动物片只设计该动物自然能做的动作，把人的理解留给人的反应。禁止把乡村场景、搭档、做饭或拟人动作硬套到其他题材。

## creator 的交付

1. 初次交付 A、B、C 三份独立剧本，每份可单独拍成一条完整短片。先明确观众开头期待什么，再用具体可见的行动改变局势，最后一幅画兑现前面的铺垫。三案之间要改变核心因果、角色选择或得知真相的顺序。若结局已锁定，设计三条不同的抵达路径。
2. 每案附对应的可见角色照片，记录稳定外观、来源、版本与文件。遵守[角色照规则](../../references/creation-plan.md#角色照)。用户要求按次确认（包括免费生图）、有额外费用、涉及外发或本角色无法用图像工具时，将制作要求交给主 Agent 协调，不能用提示词充当照片。
3. 收到退回时根据评委指出的具体问题重创未达标的剧本或照片，标注修改前后的区别。其他已通过部分不无故重做，不给自己打分，不擅自决定胜出者。用户选定前不扩写分镜或编译工作流。

## judge 的交付

独立看完整剧本和实际照片。按[独立评分与计轮](../../references/creation-plan.md#独立评分)逐案记录两项 10 分制分数、具体依据、重大缺陷、优化建议和复核办法。先验证主角是否真正改变故事、结果能否从前文推出、看到结尾是否有新感受，再判断易拍程度。三案均弱就全部退回，不能为凑数放行。无法打开照片时不打照片分。只有主 Agent 汇总轮次和安排下一步。

选案后由 creator 展开导演稿，judge 独立看试读和实际素材。不得用结构校验代替审稿或把审稿结论写入生成节点。

## 从排演到分镜

- 由 creator 按[导演稿格式](references/plan.md)写 `director.json`，每镜写出新信息和切点。按[拓扑规范](../../references/rhtv-oneclick-workflow-spec.md)复查支点和跨板关系。把工作文件放在用户的项目目录，避免覆盖既有版本。
- 由主 Agent 用主技能的 Python 环境编译。已有稿直接修改重编，不再发起新一轮写作。默认使用省积分档。局部升档时附加 `--hq-shots` 和用户选定的镜号，全片恢复原档才用 `--quality original`。指定整秒时编译附加 `--seconds N` 核对总帧数。用户指定自有宠物图作为输入时，每次编译均沿用同一个 `--pet-image` 路径，避免改稿丢失绑定。保留已确认的角色外观，预审生成照片仅作本地视觉参照，不当作用户自有图传入。
- 先在不看片名和导演笔记的情况下顺看画面，再听原声设计，最后通读。第一次揭示前可用 `--through N` 隔断后文。逐一指出最难读的动作、原本可删的一镜与决定保留或合并的理由。解决问题后重新检查。自动校验只能证明格式、时长和连线成立。

```sh
python3 scripts/maoziqi_workflow_cli.py compile --director-plan "$PLAN" --out "$WORKFLOW"
python3 scripts/maoziqi_workflow_cli.py review-cut --workflow "$WORKFLOW" --view picture
python3 scripts/maoziqi_workflow_cli.py review-cut --workflow "$WORKFLOW" --view sound
python3 scripts/maoziqi_workflow_cli.py review-cut --workflow "$WORKFLOW" --html "$PREVIEW"
```

将 `$PREVIEW` 指向单独的 HTML 文件。它只含本次复查所选镜头和声画描述，可按时间播放文字，不生成媒体。

交回主 Agent 的内容包括所选版本、带时间的逐镜梗概、总时长、需要先检查的一处动作、导演稿和工作流位置。由主 Agent 做本地试算并取得用户确认。本子技能不登录、不建画布、不上传、不调用付费服务。
