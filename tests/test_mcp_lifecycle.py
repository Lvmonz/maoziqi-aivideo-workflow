"""离线验证本地 MCP 协议和 Codex 注册流程，不访问真实客户端配置。"""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


TOOLS = Path(__file__).resolve().parents[1] / "tools" / "runninghub"
SERVER = "maoziqi-rh"


class LocalMcpLifecycleTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name).resolve()
        self.codex = self.home / ".codex"
        self.rh = self.home / "rh"
        self.codex.mkdir()
        self.rh.mkdir()
        # 白名单传递环境，隔离宿主凭据、代理、配置目录及当前项目。
        self.env = {k: os.environ[k] for k in ("PATH", "SYSTEMROOT") if k in os.environ}
        self.env.update(
            HOME=str(self.home), USERPROFILE=str(self.home),
            CODEX_HOME=str(self.codex), RH_CONFIG_DIR=str(self.rh),
            PYTHONDONTWRITEBYTECODE="1", PYTHONUTF8="1",
        )

    def _run(self, *cmd, stdin=""):
        return subprocess.run(
            cmd, input=stdin, text=True, capture_output=True, timeout=20,
            cwd=self.home, env=self.env, check=True,
        ).stdout

    def _discover(self, server):
        requests = [
            {"id": 1, "method": "initialize", "params": {
                "protocolVersion": "2024-11-05", "capabilities": {},
                "clientInfo": {"name": "offline-test", "version": "1"},
            }},
            {"method": "notifications/initialized"},
            {"id": 2, "method": "tools/list"},
        ]
        lines = "".join(json.dumps({"jsonrpc": "2.0", **r}) + "\n" for r in requests)
        output = self._run(sys.executable, server, stdin=lines)
        # 标准输出只允许两条协议响应，通知不应收到回包。
        init, listing = [json.loads(line) for line in output.splitlines()]
        self.assertEqual([(r["jsonrpc"], r["id"]) for r in (init, listing)], [("2.0", 1), ("2.0", 2)])
        self.assertEqual(init["result"]["protocolVersion"], "2024-11-05")
        self.assertEqual(init["result"]["serverInfo"]["name"], "maoziqi-runninghub-mcp")
        self.assertIn("tools", init["result"]["capabilities"])
        names = [tool["name"] for tool in listing["result"]["tools"]]
        self.assertEqual(len(names), len(set(names)))
        required = {"rh_auth_status", "rh_workflow_estimate", "rh_workflow_run", "rh_video_assemble"}
        self.assertFalse(required - set(names))

    def test_stdio_discovery(self):
        self._discover(TOOLS / "rh_mcp_server.py")

    @unittest.skipUnless(shutil.which("codex"), "未安装 Codex CLI，跳过隔离注册测试")
    def test_codex_install_update_rollback_remove(self):
        marker = self.rh / "canvas_oauth.json"
        original = b'{"note":"offline fixture"}'
        marker.write_bytes(original)
        self._run("codex", "mcp", "add", "other-local", "--", sys.executable, "-V")

        def registered():
            entries = json.loads(self._run("codex", "mcp", "list", "--json"))
            self.assertEqual(marker.read_bytes(), original)
            return {e["name"]: e["transport"] for e in entries}

        before = registered()
        self.assertIn("other-local", before)
        self.assertNotIn(SERVER, before)

        def install(folder):
            self._run(
                sys.executable, folder / "rh_tool.py", "auth", "setup-mcp",
                "--client", "codex", "--mode", "local",
            )
            current = registered()
            entry = current.pop(SERVER)
            self.assertEqual(current, before)
            self.assertEqual(entry["type"], "stdio")
            self.assertEqual(entry["command"], sys.executable)
            self.assertEqual(entry["args"], [str(folder / "rh_mcp_server.py")])
            self._discover(entry["args"][0])

        install(TOOLS)
        install(TOOLS)
        # 通过临时副本模拟更新、启动失败与回退，故障只注入副本。
        candidate = self.home / "candidate" / "tools" / "runninghub"
        candidate.mkdir(parents=True)
        for module in TOOLS.glob("*.py"):
            shutil.copyfile(module, candidate / module.name)
        install(candidate)
        (candidate / "rh_mcp_server.py").write_text("raise SystemExit(1)\n", encoding="utf-8")
        with self.assertRaises(subprocess.CalledProcessError):
            self._discover(candidate / "rh_mcp_server.py")
        install(TOOLS)
        for _ in range(2):
            self._run("codex", "mcp", "remove", SERVER)
            self.assertEqual(registered(), before)
