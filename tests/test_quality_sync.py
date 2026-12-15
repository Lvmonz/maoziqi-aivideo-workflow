"""模拟绑定初次创建的画布，检查双向切换画质。"""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_rh_tools import FakeMcpClient, _make_sample_workflow, mcli, rh_tool


class QualitySyncTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.workflow = Path(folder.name) / "workflow.json"
        self.remote = FakeMcpClient()
        client = patch.object(rh_tool, "RhCanvasMcpClient", return_value=self.remote)
        self.client = client.start()
        self.addCleanup(client.stop)
        self.write_quality("720p", "4K")
        self.binding = rh_tool.create_remote_workflow_from_json(self.workflow)
        self.canvas = self.binding["canvasId"]
        self.path = Path(self.binding["binding_file"])
        self.remote.calls.clear()
        self.client.reset_mock()

    def write_quality(self, flash, board):
        wf = _make_sample_workflow()
        if flash == "720p":
            wf = mcli.compile_rhtv_workflow(wf["genome"], wf["name"], quality="original")
        self.assertEqual(next(n for n in wf["nodes"] if n["name"].startswith("02"))["data"]["params"]["resolution"], board)
        self.workflow.write_text(json.dumps(wf), encoding="utf-8")

    def test_switch_in_both_directions_with_creation_binding(self):
        for mapping in ("both", "node_key_map", "node_name_map"):
            binding = dict(self.binding)
            if mapping != "both":
                binding.pop(mapping)
            self.path.write_text(json.dumps(binding), encoding="utf-8")
            for flash, board in (("480p", "2K"), ("720p", "4K")):
                with self.subTest(removed=mapping, flash=flash):
                    self.write_quality(flash, board)
                    self.remote.calls.clear()
                    rh_tool.sync_local_workflow_to_canvas(self.canvas, self.workflow)
                    updates = {a["input"]["selector"]["id"]: a["input"]
                               for name, a in self.remote.calls if name == "canvas_node_update"}
                    by_name = self.binding["node_name_map"]
                    self.assertEqual(set(updates), set(by_name.values()))
                    for old, new, resolution in [
                        ("04_镜头01_视频_Flash720p", f"04_镜头01_视频_Flash{flash}", flash),
                        ("02A_第1组六宫格分镜母板_4K", f"02A_第1组六宫格分镜母板_{board}", board),
                    ]:
                        update = updates[by_name[old]]
                        self.assertEqual(update["properties"]["name"], new)
                        self.assertEqual(update["generator"]["params"]["resolution"], resolution)
                    first = updates[by_name["03_镜头01_首帧_2K"]]
                    size = "1K" if board == "2K" else "2K"
                    self.assertEqual(first["properties"]["name"], f"03_镜头01_首帧_{size}")
                    self.assertEqual(first["generator"]["params"]["whResolution"], size)
                    self.assertEqual(first["generator"]["params"]["whAspectRatio"], "9:16")
                    wan = updates[by_name["04_镜头02_视频_Wan3"]]
                    self.assertNotIn("properties", wan)
                    self.assertEqual(wan["generator"]["params"]["resolution"], "480P" if flash == "480p" else "1080P")

    def test_bad_binding_aborts_before_connecting(self):
        self.write_quality("480p", "2K")
        names = self.binding["node_name_map"]
        old = "04_镜头03_视频_Flash720p"
        remaining = {name: rid for name, rid in names.items() if name != old}
        for change in [
            {"canvasId": "other"}, {"canvasId": None}, {"node_key_map": []},
            {"node_name_map": {**names, old: "different"}},
            {"node_name_map": {**names, "04_镜头03_视频_Flash480p": "ambiguous"}},
            {"node_name_map": {**remaining, "04_镜头03_视频_Wan3": names[old]}},
            {"node_name_map": {**remaining, "04_镜头03_视频_Flash540p": names[old]}},
            {"node_name_map": {**remaining, "04_镜头04_视频_Flash720p": names[old]}},
            {"node_key_map": {}, "node_name_map": remaining},
        ]:
            self.path.write_text(json.dumps({**self.binding, **change}), encoding="utf-8")
            with self.subTest(change=change), self.assertRaises(rh_tool.RhPlatformError):
                rh_tool.sync_local_workflow_to_canvas(self.canvas, self.workflow, binding_path=self.path)
        self.client.assert_not_called()

    def test_stale_sibling_does_not_fall_back_to_name_updates(self):
        with self.assertRaises(rh_tool.RhPlatformError):
            rh_tool.sync_local_workflow_to_canvas("other", self.workflow)
        self.client.assert_not_called()

    def test_no_binding_keeps_exact_names_but_explicit_missing_file_fails(self):
        self.path.unlink()
        with self.assertRaises(rh_tool.RhPlatformError):
            rh_tool.sync_local_workflow_to_canvas(self.canvas, self.workflow, binding_path=self.path)
        self.client.assert_not_called()
        rh_tool.sync_local_workflow_to_canvas(self.canvas, self.workflow)
        names = sorted(self.binding["node_name_map"])
        self.assertEqual([name for name, _ in self.remote.calls],
                         ["canvas_project_use"] + ["canvas_node_update"] * len(names))
        self.assertEqual([a["input"]["selector"] for _, a in self.remote.calls[1:]],
                         [{"name": name} for name in names])
