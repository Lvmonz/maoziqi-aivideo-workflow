"""积分试算只接受本地样本，测试中禁止触发远端操作。"""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_rh_tools import ROOT, _make_sample_workflow, mcli  # noqa: E402
from tools.runninghub import rh_mcp_server, rh_tool
from tools.runninghub.rh_budget import workflow_budget


class BudgetTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "workflow.json"
        wf = _make_sample_workflow()
        self.doc = mcli.compile_rhtv_workflow(wf["genome"], wf["name"], quality="original")
        self.doc["nodes"].reverse()
        self.path.write_text(json.dumps(self.doc), encoding="utf-8")

    def test_unknown_image_cost_is_not_zero(self):
        out = workflow_budget(self.path, max_points=2000)
        self.assertEqual([r["points"] for r in out["shots"]], [502, 336, 502])
        self.assertEqual((out["request_seconds"], out["keep_seconds"]), (12, 9))
        self.assertEqual(out["budget_status"], "image_cost_unknown")
        self.assertIsNone(out["total_points"])
        self.assertEqual(workflow_budget(self.path, max_points=1339)["budget_status"], "over_budget")

    def test_subset_and_estimate_only(self):
        original = self.path.read_bytes()
        out = workflow_budget(self.path, shots=[3, 2], flash_480p=[3], image_points=10, max_points=570)
        self.assertEqual(out["resolution_savings"], 278)
        self.assertEqual(out["video_points"], 560)
        self.assertEqual(out["total_points"], 570)
        self.assertEqual(out["budget_status"], "within_estimate")
        self.assertEqual(self.path.read_bytes(), original)
        self.assertEqual(workflow_budget(self.path, image_points=10, max_points=1340)["budget_status"], "over_budget")

    def test_custom_rates(self):
        out = workflow_budget(self.path, image_points=0, flash_per_million=10000, wan_per_second=42)
        self.assertEqual([r["points"] for r in out["shots"]], [873, 168, 873])
        self.assertEqual(out["total_points"], 1914)

    def test_wan_480p_never_uses_the_1080p_rate(self):
        wf = _make_sample_workflow()
        self.path.write_text(json.dumps(wf), encoding="utf-8")
        out = workflow_budget(self.path, image_points=20, max_points=468, wan_per_second=5, wan_480p_per_second=None)
        self.assertEqual([r["points"] for r in out["shots"]], [224, None, 224])
        self.assertIsNone(out["shots"][1]["original_points"])
        self.assertIsNone(out["video_points"])
        self.assertIsNone(out["total_points"])
        self.assertEqual(out["known_video_points"], 448)
        self.assertEqual(out["unknown_video_shots"], [2])
        self.assertEqual(out["budget_status"], "video_cost_unknown")
        self.assertIn("--wan-480p-per-second", out["notice"])
        self.assertEqual(out["unused_seconds"], 3)
        reference = workflow_budget(self.path, wan_per_second=5)
        self.assertEqual([r["points"] for r in reference["shots"]], [224, 84, 224])
        self.assertEqual(reference["video_points"], 532)
        self.assertIsNone(reference["total_points"])
        self.assertEqual(workflow_budget(self.path, image_points=20, max_points=467, wan_480p_per_second=None)["budget_status"], "over_budget")
        self.assertEqual(workflow_budget(self.path, max_points=447, wan_480p_per_second=None)["budget_status"], "over_budget")
        subset = workflow_budget(self.path, shots=[1], image_points=0, max_points=224)
        self.assertEqual(subset["unknown_video_shots"], [])
        self.assertEqual(subset["total_points"], 224)
        self.assertEqual(subset["budget_status"], "within_estimate")

    def test_separate_wan_rates_and_flash_savings(self):
        genome = self.doc["genome"]
        genome["genes"]["shots"]["shot_03"]["preferred_model"] = "wan3"
        wf = mcli.compile_rhtv_workflow(genome, self.doc["name"], hq_shots=[1, 2])
        self.path.write_text(json.dumps(wf), encoding="utf-8")
        out = workflow_budget(self.path, flash_480p=[1], wan_per_second=50, wan_480p_per_second=None)
        self.assertEqual(out["unknown_video_shots"], [3])
        self.assertEqual(out["known_video_points"], 424)
        self.assertEqual(out["resolution_savings"], 278)
        self.assertEqual(out["budget_status"], "not_set")
        priced = workflow_budget(self.path, flash_480p=[1], wan_per_second=50, wan_480p_per_second=15, image_points=0)
        self.assertEqual([r["points"] for r in priced["shots"]], [224, 200, 60])
        self.assertEqual(priced["total_points"], 484)
        self.assertEqual(priced["resolution_savings"], 278)
        with self.assertRaises(ValueError):
            workflow_budget(self.path, flash_480p=[3])

    def test_invalid_options(self):
        for options in ({"shots": []}, {"shots": [0]}, {"shots": [3, 3]}, {"shots": [False]},
                        {"shots": [1], "flash_480p": [3]}, {"flash_480p": [2]}, {"image_points": -1},
                        {"max_points": True}, {"flash_per_million": 0}, {"wan_per_second": -1},
                        {"wan_480p_per_second": 0}, {"wan_480p_per_second": -1},
                        {"wan_480p_per_second": True}, {"wan_480p_per_second": 0.5}):
            with self.subTest(options=options), self.assertRaises(ValueError):
                workflow_budget(self.path, **options)

    def test_unsupported_or_incomplete_workflows(self):
        for field, value in (("duration", "2"), ("resolution", "540p"), ("modelCode", "other"),
                             ("count", 2), ("name", "04_镜头02_重复")):
            doc = json.loads(json.dumps(self.doc))
            node = next(n for n in doc["nodes"] if n["type"] == "video")
            data = node["data"]
            target = {"name": node, "modelCode": data["model"], "count": data}.get(field, data["params"])
            target[field] = value
            self.path.write_text(json.dumps(doc), encoding="utf-8")
            with self.subTest(field=field), self.assertRaises(ValueError):
                workflow_budget(self.path)

    def test_cli_and_mcp_return_same_offline_result(self):
        cli = [sys.executable, str(ROOT / "tools/runninghub/rh_tool.py"), "generate", "budget",
               "--file", str(self.path), "--shots", "1", "2", "--flash-480p", "1"]
        run = subprocess.run(cli, capture_output=True, text=True, check=True)
        with patch.object(rh_tool, "RhCanvasMcpClient", side_effect=AssertionError("禁止访问画布")):
            result = rh_mcp_server._dispatch("rh_workflow_budget", {
                "workflow_file": str(self.path), "shots": [1, 2], "flash_480p": [1],
            })
        self.assertEqual(json.loads(run.stdout), result)
        self.assertIn("rh_workflow_budget", [d["name"] for d in rh_mcp_server.TOOLS])
        bad = subprocess.run(cli + ["--max-points", "-5"], capture_output=True, text=True)
        self.assertNotEqual(bad.returncode, 0)
        self.assertEqual(json.loads(bad.stderr)["error_code"], "INVALID_BUDGET")

    def test_cli_and_mcp_wan_480p_quote(self):
        self.path.write_text(json.dumps(_make_sample_workflow()), encoding="utf-8")
        tool = next(d for d in rh_mcp_server.TOOLS if d["name"] == "rh_workflow_budget")
        self.assertIn("wan_480p_per_second", tool["inputSchema"]["properties"])
        for rate in (None, 15):
            cli = [sys.executable, str(ROOT / "tools/runninghub/rh_tool.py"), "generate", "budget",
                   "--file", str(self.path), "--shots", "2"]
            args = {"workflow_file": str(self.path), "shots": [2]}
            if rate is not None:
                cli += ["--wan-480p-per-second", str(rate)]
                args["wan_480p_per_second"] = rate
            with self.subTest(rate=rate):
                result = rh_mcp_server._dispatch("rh_workflow_budget", args)
                run = subprocess.run(cli, capture_output=True, text=True, check=True)
                self.assertEqual(json.loads(run.stdout), result)
                self.assertEqual(result["video_points"], 84 if rate is None else 60)


class SetupTests(unittest.TestCase):
    def test_agy_never_passes_bearer_on_command_line(self):
        with patch.object(rh_tool.shutil, "which", return_value=sys.executable), \
                patch.object(rh_tool, "resolve_canvas_bearer_token", side_effect=AssertionError), \
                patch.object(rh_tool.subprocess, "run") as command:
            result = rh_tool.setup_agent_mcp("agy", "both")["agy"]
        self.assertIn("skipped", result)
        command.assert_called_once()
        self.assertNotIn("--header", command.call_args.args[0])

    def test_cli_does_not_report_failed_registration_as_success(self):
        failure = subprocess.CalledProcessError(1, "mcp", stderr="private output")
        with patch.object(rh_tool.shutil, "which", return_value=sys.executable), \
                patch.object(rh_tool.subprocess, "run", side_effect=failure):
            result = rh_tool.setup_agent_mcp("codex", "local")["codex"]
        self.assertEqual(result["actions"], [])
        self.assertIn("error", result)
        self.assertNotIn("private output", str(result))
