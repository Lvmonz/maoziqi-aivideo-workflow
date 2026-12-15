"""原稿、跨档复编、画布参数和离线审片应使用一致的镜号与时长。"""
import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_director import plan_for
from test_rh_tools import FakeMcpClient, mcli, rh_tool


class QualityTests(unittest.TestCase):
    def setUp(self):
        self.plan = plan_for([150] * 6)
        self.plan["shots"][1]["model"] = "wan3"
        self.genome = mcli._raw_codex_to_genome(mcli.director_draft(self.plan))

    def test_defaults_selective_upgrade_and_original_preserve_all_story_content(self):
        baseline = mcli.compile_rhtv_workflow(self.genome, "T", quality="original")
        for opts, board, videos, widths in (
            ({}, "2K", ["480p", "480P", "480p"], [720, 720, 720]),
            ({"hq_shots": [3, 2]}, "2K", ["480p", "1080P", "720p"], [720, 1440, 1440]),
            ({"quality": "original"}, "4K", ["720p", "1080P", "720p"], [1440, 1440, 1440]),
        ):
            with self.subTest(opts=opts):
                wf = mcli.compile_rhtv_workflow(self.genome, "T", **opts)
                for field in ("genome", "nle", "edges", "groups", "counts"):
                    self.assertEqual(wf[field], baseline[field])
                self.assertEqual(mcli.review_cut(wf), mcli.review_cut(baseline))
                nodes = wf["nodes"]
                def params(prefix):
                    return [n["data"]["params"] for n in nodes if n["name"].startswith(prefix)]

                self.assertEqual(params("01")[0]["height"], 2560)
                self.assertEqual([p["resolution"] for p in params("02")], [board, board])
                self.assertEqual([p["width"] for p in params("03")][:3], widths)
                self.assertEqual([p["resolution"] for p in params("04")][:3], videos)
                guide = next(n["data"]["content"][0] for n in nodes if n["type"] == "text")
                for spec in [board, *videos]:
                    self.assertIn(spec, guide)
                canonical = mcli.anonymize_workflow_for_arena(wf)
                self.assertEqual({n["name"]: n["data"]["params"] for n in nodes},
                                 {n["name"]: n["data"]["params"] for n in canonical["nodes"]})

    def test_archived_workflows_do_not_inherit_the_new_default(self):
        old = mcli.compile_rhtv_workflow(self.genome, "T", quality="original")
        old.pop("render_settings")
        anonymous = mcli.anonymize_workflow_for_arena(old)
        self.assertEqual([n["data"]["params"]["resolution"] for n in anonymous["nodes"]
                          if n["type"] == "video"][:2], ["720p", "1080P"])

    def test_invalid_upgrades(self):
        for opts in ({"quality": "ultra"}, {"hq_shots": [0]}, {"hq_shots": []}, {"hq_shots": [True]},
                     {"hq_shots": [1, 1]}, {"hq_shots": [7]}, {"quality": "original", "hq_shots": [2]}):
            with self.subTest(opts=opts), self.assertRaises(ValueError):
                mcli.compile_rhtv_workflow(self.genome, "T", **opts)

    def test_cli_to_canvas_create_with_mixed_quality(self):
        with tempfile.TemporaryDirectory() as td, redirect_stdout(io.StringIO()):
            src = Path(td) / "director.json"
            out = Path(td) / "workflow.json"
            src.write_text(json.dumps(self.plan), encoding="utf-8")
            with patch.object(sys, "argv", ["cli", "compile", "--director-plan", str(src),
                                            "--out", str(out), "--hq-shots", "3"]):
                mcli.main()
            before = out.read_bytes()
            fake = FakeMcpClient()
            with patch.object(rh_tool, "RhCanvasMcpClient", return_value=fake):
                rh_tool.create_remote_workflow_from_json(out)
            self.assertEqual(before, out.read_bytes())
            nodes = [a["input"]["node"] for name, a in fake.calls if name == "canvas_node_create"]
            params = {n["name"]: n["generator"]["params"] for n in nodes if n["type"] != "text"}
            self.assertEqual(params["03_镜头01_首帧_1K"]["whResolution"], "1K")
            self.assertEqual(params["03_镜头03_首帧_2K"]["whResolution"], "2K")
            self.assertNotIn("optimizePromptMode", params["03_镜头03_首帧_2K"])
            self.assertEqual(params["02A_第1组六宫格分镜母板_2K"]["resolution"], "2K")
            self.assertEqual(params["04_镜头01_视频_Flash480p"]["resolution"], "480p")
            self.assertNotIn("ratio", params["04_镜头01_视频_Flash480p"])
            self.assertEqual(params["04_镜头02_视频_Wan3"]["resolution"], "480P")
            self.assertEqual(params["04_镜头03_视频_Flash720p"]["resolution"], "720p")
            self.assertTrue(params["04_镜头01_视频_Flash480p"]["generateAudio"])
            self.assertTrue(params["04_镜头02_视频_Wan3"]["audio"])
            self.assertFalse(any(name.endswith("_run") for name, _ in fake.calls))

    def test_generate_cli_defaults_to_thirty_seconds_and_supports_legacy_rhythm(self):
        for flags, seconds in (([], 30), (["--seconds", "51"], 51), (["--sample-rhythm"], None)):
            with self.subTest(flags=flags), redirect_stdout(io.StringIO()), \
                    patch.object(sys, "argv", ["cli", "generate", "--out", "film.json", *flags]), \
                    patch.object(mcli, "generate_creative_workflow",
                                 return_value={"counts": {"nodes": 20}, "nle": {"seconds": 30}}) as gen:
                mcli.main()
                self.assertEqual(gen.call_args.kwargs["seconds"], seconds)
                self.assertEqual(gen.call_args.kwargs["quality"], "economy")
