# RunningHub 与外部服务边界

## 什么时候会联网

| 操作 | 数据流与副作用 |
| --- | --- |
| `sample-blueprint`、`compile`、`review-cut`、`assemble` | 本地处理分镜或媒体，无需 RunningHub 凭据。使用自定义校验器前先审核其源码。 |
| 创作 CLI 的 `generate`、`reverse-video`、盲评 | 可能调用 Codex、Antigravity 或 Claude Code，把提示词、参考图或抽帧交给对应模型。宿主的权限、用量与账单独立核查。 |
| `auth login`、`auth status` | 用户自行在浏览器完成 OAuth PKCE。状态检查可能刷新授权并查询账户，未提交生成任务。 |
| `workflow create`、节点编辑、连线与同步 | 将工作流内容写入远端个人空间。导入失败后先检查是否已建画布，避免重复创建。 |
| `generate budget`、`rh_workflow_budget` | 按本地工作流与费率假设试算，无需登录。预算对照不限制线上扣费。 |
| `generate estimate` | 查询预估费用。部分模型按实际用量计费，缺少报价时须标明未知项。 |
| `generate run`、`rh_workflow_run` | 提交生成，消耗个人积分。运行前确认分组、已有产物、预计积分和用户授权。提交结果不明时先按原请求号或任务号核实状态。 |
| `download` | 从平台返回的媒体地址下载，写入指定目录的 `images/`、`raw_clips/` 和 `download_manifest.json`。建议按批次分目录，避免同名覆盖。 |

## 接入与资源归属

- 本地桥 `maoziqi-rh` 走 stdio，远程画布 `rhTV` 默认使用 `https://www.runninghub.cn/canvas-api/v1/mcp`，协议为 Streamable HTTP。Antigravity 通过 `auth setup-mcp --client agy --mode local` 注册本地桥。两种入口的客户端授权可能彼此独立。
- `tools/runninghub/rh_client.py` 从 `/.well-known/oauth-authorization-server/canvas-api/v1/mcp` 发现 OAuth 端点。浏览器回调仅在本机回环地址临时监听，无头环境用 `auth login --manual`。
- 画布使用 OAuth。可选 OpenAPI Key 由用户从 RunningHub 获取，供 `/uc/openapi/accountStatus` 核对余额。以账户结算复核实际用量。仅允许个人计费 `billingScope={"type":"personal"}`。
- 远程服务、域名、TLS 证书和媒体存储由平台管理。未发现本仓库管理的云主机、数据库、存储桶或续费任务。模型费率、配额、素材保留期和到期日需由账户持有人核实。
- 源码和 CI 使用 GitHub，安装 Python 依赖使用 pip 配置的包源。开发和 CI 不需要真实平台密钥。

[配置样例](../../ops/env/example.env) · [凭据清单](../../SECRETS_INVENTORY.md) · [平台操作手册](../../references/runninghub-platform-tools.md)
