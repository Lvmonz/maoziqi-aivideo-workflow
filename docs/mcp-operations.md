# Codex 本地 MCP 运维

每段都可单独复制给 Agent。这里维护的是 Codex 通过标准输入输出启动的 `maoziqi-rh`。它按需访问 RunningHub 画布。单独注册的远端 `rhTV`、其他客户端及 Skill 发现链接均保留。

## 首次安装

```text
请在本机 macOS 或 Linux 上为当前用户的 Codex CLI 安装 maoziqi-aivideo-workflow 的本地 stdio MCP，配置键为 maoziqi-rh。源码取自 https://github.com/Lvmonz/maoziqi-aivideo-workflow.git 的 main，记录实际安装的提交 SHA。除非发现安装冲突，无需额外输入。

1. 检查系统架构、Git、Codex CLI、Python 3.10+、venv、make、ffmpeg 和 ffprobe。使用当前 Codex 配置作用域，检查 codex mcp get maoziqi-rh --json，仅提取启动命令与参数。保存原有配置项的私有备份或记录该键原本不存在。不要输出环境变量或密钥。
2. 令 D="$HOME/.agents/skills/maoziqi-aivideo-workflow"。目录不存在时执行 git clone --branch main https://github.com/Lvmonz/maoziqi-aivideo-workflow.git "$D"。若已有安装，先核对来源、提交、工作区和配置归属。相同版本直接复验，旧版保留并提示单独更新。遇到来源不明、未提交改动或同名配置指向其他程序时停止，不覆盖。
3. 在 "$D" 执行 make bootstrap 和 make check。键不存在时执行 .venv/bin/python3 tools/runninghub/rh_tool.py auth setup-mcp --client codex --mode local。只注册这一项，保留 rhTV、其他 MCP、其他客户端及 Skill 链接。画布 OAuth 默认由 ~/.config/rh/ 或 RH_CONFIG_DIR 管理，离线安装无需登录或填写密钥。
4. 回读 Codex 配置确认 stdio 命令为 "$D/.venv/bin/python3"，唯一脚本参数为 "$D/tools/runninghub/rh_mcp_server.py"。用这组绝对路径启动子进程，逐行发送 JSON-RPC initialize、notifications/initialized 和 tools/list，核对服务名 maoziqi-runninghub-mcp 和该提交的 TOOLS 工具名集合。stdout 只应包含协议消息。关闭测试进程，不调用画布写入或生成工具，不重启现有会话。
5. 失败时仅对本次新注册且归属已确认的键执行 codex mcp remove maoziqi-rh，保留已有安装和用户文件。报告版本、安装路径、注册与握手结果、遗留问题及 docs/mcp-operations.md 卸载入口，不输出凭据。
```

## 后续更新

```text
请更新本机 macOS 或 Linux 当前用户 Codex CLI 的 maoziqi-rh 本地 stdio MCP。可信源码为 https://github.com/Lvmonz/maoziqi-aivideo-workflow.git。目标取自本次 git fetch origin main 解析的 FETCH_HEAD 完整 SHA。无需提供 RunningHub 密钥。

1. 检查系统架构、Git、Codex CLI、Python 3.10+、venv、make、ffmpeg 和 ffprobe。用 codex mcp get maoziqi-rh --json 在当前配置作用域确认解释器 "$D/.venv/bin/python3" 与脚本 "$D/tools/runninghub/rh_mcp_server.py" 均属于默认安装目录 D="$HOME/.agents/skills/maoziqi-aivideo-workflow"。仅提取必要字段，配置不符时先核实。保留 rhTV、其他 MCP、其他客户端、Skill 链接、作品及 ~/.config/rh/ 或 RH_CONFIG_DIR 中的 OAuth 数据，不输出秘密。
2. 在 "$D" 核对 origin、main 分支和工作区，要求没有未提交改动。记录 old=$(git rev-parse HEAD)，执行 git fetch origin main 并固定 target=$(git rev-parse FETCH_HEAD)。核对可快进、依赖和迁移差异。若版本相同只复验。遇到分叉、不可逆迁移或运行中的任务会受影响，先报告影响，不强制覆盖或重启。
3. 私下备份本键，将旧 .venv 移至可还原位置。执行 git merge --ff-only "$target"，在原路径运行 make bootstrap 和 make check。不要重写已有客户端配置。按配置启动独立 stdio 进程，依次发送 JSON-RPC initialize、notifications/initialized 和 tools/list，确认 maoziqi-runninghub-mcp 返回该提交 TOOLS 声明的完整集合。核对原配置和用户数据仍在。只验握手和工具发现，不操作线上画布。
4. 若失败，确认没有并发修改后用 git switch --detach "$old" 临时回到旧版，移开本次新建的虚拟环境，在原路径恢复旧 .venv 并复验。保留 main 指针和两版记录，不清理用户文件。报告更新前后 SHA、当前分支或分离状态、配置路径、验证结果、回滚位置和未完成事项。
```

## 卸载

```text
请在本机 macOS 或 Linux 仅卸载当前用户 Codex CLI 里的 maoziqi-rh 本地 stdio MCP 连接。它由 https://github.com/Lvmonz/maoziqi-aivideo-workflow.git 源码提供。保留共享 Skill 代码、虚拟环境和其他客户端。无需账号或密钥。

1. 核对系统、Codex 版本及配置作用域。用 codex mcp get maoziqi-rh --json 私下检查该项，核对 D="$HOME/.agents/skills/maoziqi-aivideo-workflow" 的 Git 来源和当前提交，预期启动命令为 "$D/.venv/bin/python3"，参数为 "$D/tools/runninghub/rh_mcp_server.py"。只记录必要路径，不打印环境变量。若键已不存在且列表可正常读取，报告已卸载。若命令出错或归属无法确认，保留配置并说明原因。
2. 列出拟移除的键，私下备份该项并记录其他 MCP 名称。对已确认的连接执行 codex mcp remove maoziqi-rh。不要终止其他进程或强制重启宿主。保留独立的 rhTV、其他 MCP、其他客户端、Skill 及其链接、作品、配置备份、~/.config/rh/ 或 RH_CONFIG_DIR 中的 OAuth 凭据。不要注销账号、吊销令牌、删除远端资源或调用任何生成工具。
3. 重新列举 Codex 的 MCP 名称，确认只有 maoziqi-rh 消失，其他配置和用户数据完好。在新会话核对该连接不再启动，旧会话仍有缓存时说明影响。验证失败时仅从备份恢复本键。若原为默认配置，可在 "$D" 用 .venv/bin/python3 tools/runninghub/rh_tool.py auth setup-mcp --client codex --mode local 恢复，再核对 stdio 初始化和 tools/list。报告移除项、保留项、验证结果和恢复位置，不输出凭据。
```
