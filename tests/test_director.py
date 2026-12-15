"""Offline director-plan contracts. Only the authoring engine is simulated."""
import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import maoziqi_workflow_cli as cli


def plan_for(frames):
    shots = [
        dict(frames=n, start=f"START{i}", action=f"ACTION{i}", sound=f"SOUND{i}",
             change=f"NOTE_CHANGE{i}", cut=f"NOTE_CUT{i}", model="flash")
        for i, n in enumerate(frames, 1)
    ]
    boards = []
    for pos in range(0, len(shots), 5):
        bridge = f"LINK{pos}" if pos else ""
        if bridge:
            for shot in shots[pos - 1:pos + 1]:
                shot["start"] += " " + bridge
        remaining = 6 - len(shots[pos:pos + 5])
        boards.append(dict(bridge=bridge, refs=[f"REF{pos}_{i}" for i in range(remaining)]))
    return dict(title="TITLE", promise="NOTE_PROMISE", payoff="NOTE_PAYOFF",
                cast_bible_prompt="CAST", boards=boards, shots=shots)


class DirectorTests(unittest.TestCase):
    def test_keeps_each_cut_and_model_headroom(self):
        cases = [(30, [150] * 6), (45, [282, 342, 177, 179, 181, 189]),
                 (60, [91, 209, 111, 189, 181, 119] * 2)]
        for seconds, frames in cases:
            with self.subTest(seconds=seconds):
                plan = plan_for(frames)
                plan["shots"][0]["model"] = "wan3"
                raw = cli.director_draft(plan, seconds=seconds)
                workflow = cli.compile_rhtv_workflow(cli._raw_codex_to_genome(raw), raw["title"])
                self.assertEqual(workflow["nle"]["framesPerShot"], frames)
                self.assertEqual(workflow["nle"]["frames"], seconds * 30)
                self.assertEqual(workflow["nle"]["seconds"], seconds)
                videos = [n["data"] for n in workflow["nodes"] if n["type"] == "video"]
                self.assertIn("wan-3.0", videos[0]["model"]["modelCode"])
                self.assertEqual([int(v["params"]["duration"]) for v in videos],
                                 [max(4, (n + 18 + 29) // 30) for n in frames])
                for row, shot in zip(cli.review_cut(workflow), plan["shots"]):
                    self.assertIn(shot["start"], row["first_frame"])
                    self.assertEqual(row["action"], shot["action"])
                    self.assertEqual(row["sound"], shot["sound"])
                self.assertNotIn("NOTE_", json.dumps(workflow["nodes"]))

    def test_host_compile_uses_the_same_board_boundaries(self):
        plan = plan_for([150] * 11)
        with tempfile.TemporaryDirectory() as td, redirect_stdout(io.StringIO()):
            src, out = Path(td) / "director.json", Path(td) / "workflow.json"
            src.write_text(json.dumps(plan), encoding="utf-8")
            with patch.object(sys, "argv", ["cli", "compile", "--director-plan", str(src), "--out", str(out)]):
                cli.main()
            workflow = json.loads(out.read_text(encoding="utf-8"))
        self.assertIn(plan["title"], workflow["name"])
        boards = [n for n in workflow["nodes"] if n["name"].startswith("02")]
        starts = [n for n in workflow["nodes"] if n["name"].startswith("03")]
        self.assertEqual((len(boards), len(starts)), (3, 11))
        for b, board in enumerate(boards):
            text = board["data"]["params"]["prompt"]
            for shot in plan["shots"][5 * b:5 * (b + 1)]:
                self.assertIn(shot["start"], text)
            for ref in plan["boards"][b]["refs"]:
                self.assertIn(ref, text)
        for b, pos in enumerate((5, 10)):
            for i, pair in [(pos - 1, [boards[b], boards[b + 1]]), (pos, [boards[b + 1], starts[pos - 1]])]:
                parents = [link["sourceNodeKey"] for link in starts[i]["data"]["inputs"]]
                self.assertEqual(parents, [node["nodeKey"] for node in pair])

    def test_rejects_wrong_timing_without_rounding_or_resampling(self):
        for frames, seconds in [([149] + [150] * 5, None), ([301] + [300] * 5, None),
                                ([151] + [150] * 5, 30), ([150] * 6, 45)]:
            with self.subTest(frames=frames, seconds=seconds), self.assertRaises(ValueError):
                cli.director_draft(plan_for(frames), seconds=seconds)
        for bad in (True, 150.0, "150", 0, -1, 343):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                cli.director_draft(plan_for([bad] + [180] * 6))
        plan = plan_for([283] + [150] * 5)
        plan["shots"][0]["model"] = "wan3"
        with self.assertRaises(ValueError):
            cli.director_draft(plan)

    def test_rejects_missing_bridges_references_and_unusable_prompts(self):
        for key, pos, updates in [
            ("boards", 0, {"refs": []}), ("boards", 1, {"refs": ["R"] * 6}),
            ("boards", 1, {"bridge": ""}), ("shots", 4, {"start": "MISSING"}),
            ("shots", 5, {"start": "MISSING"}), ("shots", 0, {"model": "unknown"}),
            ("shots", 0, {"action": "V" * 141}), ("shots", 0, {"sound": "A" * 56}),
            ("shots", 0, {"start": "https://invalid.example/asset"}),
            ("shots", 0, {"action": "V 原声：S"}), ("shots", 0, {"sound": "S 原声：S"}),
            ("shots", 0, {"change": " "}), ("shots", 0, {"cut": None}),
        ]:
            plan = plan_for([150] * 6)
            plan[key][pos].update(updates)
            with self.subTest(key=key, pos=pos, updates=updates), self.assertRaises(ValueError):
                cli.director_draft(plan)

    def test_host_compile_can_lock_an_exact_runtime(self):
        with tempfile.TemporaryDirectory() as td, redirect_stderr(io.StringIO()), redirect_stdout(io.StringIO()):
            src, out = Path(td) / "director.json", Path(td) / "workflow.json"
            argv = ["cli", "compile", "--director-plan", str(src), "--seconds", "30", "--out", str(out)]
            src.write_text(json.dumps(plan_for([151] + [150] * 5)), encoding="utf-8")
            with patch.object(sys, "argv", argv), self.assertRaises(SystemExit):
                cli.main()
            self.assertFalse(out.exists())
            src.write_text(json.dumps(plan_for([150] * 6)), encoding="utf-8")
            with patch.object(sys, "argv", argv):
                cli.main()
            self.assertEqual(json.loads(out.read_text(encoding="utf-8"))["nle"]["frames"], 900)

    def test_timed_review_only_exports_selected_shots_and_channels(self):
        plan = plan_for([150] * 6)
        plan["shots"][1]["action"] = "</script><p>unsafe</p>"
        wf = cli.compile_rhtv_workflow(cli._raw_codex_to_genome(cli.director_draft(plan)), "PRIVATE_TITLE")
        with tempfile.TemporaryDirectory() as td, redirect_stdout(io.StringIO()):
            src, out = Path(td) / "wf.json", Path(td) / "preview.html"
            src.write_text(json.dumps(wf), encoding="utf-8")
            for selection, expected in ((["--through", "2"], [1, 2]), (["--span", "2", "4"], [2, 3, 4])):
                argv = ["cli", "review-cut", "--workflow", str(src), "--html", str(out), "--view", "picture"]
                with patch.object(sys, "argv", argv + selection):
                    cli.main()
                page = out.read_text(encoding="utf-8")
                for hidden in ("SOUND", "PRIVATE_TITLE", "NOTE_", "ACTION5", "<p>unsafe</p>"):
                    self.assertNotIn(hidden, page)
                rows = json.loads(page.split('id="cut">')[1].split("</script>")[0])
                self.assertEqual([r["shot"] for r in rows], expected)
                self.assertIn("</script>", next(r["action"] for r in rows if r["shot"] == 2))

    def test_director_repairs_wrong_total_and_saves_the_accepted_plan(self):
        wrong = plan_for([151] + [150] * 5)
        accepted = plan_for([150] * 6)
        with tempfile.TemporaryDirectory() as td, redirect_stdout(io.StringIO()), \
                patch.dict(os.environ, {"MAOZIQI_CREATOR_ENGINE": ""}), \
                patch.object(cli, "CODEX_BIN", sys.executable), \
                patch.object(cli, "_sample_creative_timeline", side_effect=AssertionError("resampled")), \
                patch.object(cli, "_run_codex_structured", side_effect=[wrong, accepted]) as writer:
            out = Path(td) / "workflow.json"
            result = cli.generate_creative_workflow(out, seconds=30, engine="codex",
                                                    plot_desc="USER_PLOT", pet_desc="USER_CAST")
            self.assertEqual(writer.call_count, 2)
            for call in writer.call_args_list:
                self.assertIn("USER_PLOT", call.args[0])
                self.assertIn("USER_CAST", call.args[0])
            self.assertNotEqual(writer.call_args_list[0].args[0], writer.call_args_list[1].args[0])
            saved = json.loads((Path(td) / "workflow.director.json").read_text(encoding="utf-8"))
            self.assertEqual(saved, accepted)
            self.assertEqual(result, json.loads(out.read_text(encoding="utf-8")))
            self.assertEqual(result["nle"]["framesPerShot"], [150] * 6)
            self.assertNotIn("NOTE_", json.dumps(result["nodes"]))


if __name__ == "__main__":
    unittest.main()
