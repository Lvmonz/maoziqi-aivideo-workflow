"""Offline contract checks. No creator, judge, media upload or remote tool runs."""
import copy
import io
import json
import os
import random
import re
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import Mock, patch

SKILL = Path(__file__).resolve().parents[1]
DATA = SKILL.parents[1] / "workspace"
sys.path.insert(0, str(SKILL / "scripts"))
import maoziqi_workflow_cli as cli


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


SLOTS = ["左上格", "上中格", "右上格", "左下格", "下中格", "右下格"]


def fixture(frames, slots=SLOTS, count=2):
    """Use symbolic fields only. These fixtures test structure, never film quality."""
    timeline, grids, shots = [], {}, {}
    for i, n in enumerate(frames):
        sid, gid = f"shot_{i+1:02d}", f"grid_{chr(65+i//5)}"
        grids[gid] = "4:5 三列两行 " + " ".join(slot + " X" for slot in slots)
        row = dict(mother_grid_id=gid, panel_slot=cli.PANEL_SLOTS[i % 5][0],
                   gen_duration_sec=cli._compute_empirical_gen_duration(n), nle_frames=n)
        use_wan = count > 0 and row["gen_duration_sec"] <= 10
        count -= int(use_wan)
        shots[sid] = dict(row, preferred_model="wan3" if use_wan else "flash",
                          panel_extract_prompt=slots[i % 5] + " 9:16 X",
                          visual_director_prompt="V", native_audio_prompt="A")
        timeline.append(dict(row, shot_id=sid))
    return dict(title="T", cast_bible_prompt="C", mother_grids=grids, shots=shots), timeline


def check(raw, timeline):
    return cli._validate_corpus_prose_parity(raw, timeline, 2, True, SLOTS)


class CreativeWorkflowTests(unittest.TestCase):
    def test_punctuation_changes_neither_action_nor_time(self):
        raw, _ = fixture([120] * 9)
        shot = raw["shots"]["shot_01"]
        shot["visual_director_prompt"] = "A，。B。。C，D。"
        genome = cli._raw_codex_to_genome(raw)
        clean, errors = cli.normalize_and_validate_genome(genome)
        self.assertEqual(errors, [])
        got = clean["genes"]["shots"]["shot_01"]
        self.assertEqual((got["visual_director_prompt"], got["nle_frames"]), ("A。B。C，D。", 120))
        self.assertEqual(genome["genes"]["shots"]["shot_01"]["visual_director_prompt"], "A，。B。。C，D。")
        shot["visual_director_prompt"] = "，。"
        self.assertTrue(cli.normalize_and_validate_genome(cli._raw_codex_to_genome(raw))[1])

    def test_archived_anonymization_preserves_media_and_graph(self):
        if not (DATA / "workflow_turing_arena" / "round_05").is_dir():
            raw, _ = fixture([120] * 9)
            wf = cli.compile_rhtv_workflow(cli._raw_codex_to_genome(raw), "T")
            actual = cli.anonymize_workflow_for_arena(wf)
            self.assertEqual(actual["nle"], wf["nle"])
            self.assertEqual(actual["counts"], wf["counts"])
            return
        for arena in ("workflow_turing_arena", "workflow_turing_arena_v2"):
            folder = DATA / arena / "round_05"
            wf = load(folder / "creator_synthetic_workflow.json")
            archived = load(folder / (load(folder / "round_summary.json")["true_synthetic_slot"] + ".json"))
            actual = cli.anonymize_workflow_for_arena(wf)
            self.assertEqual(actual["nle"], wf["nle"])
            self.assertEqual(actual["counts"], wf["counts"])
            if arena.endswith("v2"):
                old = [s["visual_director_prompt"] for s in wf["genome"]["genes"]["shots"].values()]
                self.assertEqual(sum(t.count("，。") for t in old), 24)
                self.assertEqual(sum("，。" in t for t in old), 11)
            # Compare every field except the updated generic operating instructions.
            for doc in (actual, archived):
                guide = next(n for n in doc["nodes"] if n["type"] == "text")
                self.assertIn("1.0x", guide["data"].pop("content")[0])
            for node in archived["nodes"]:
                if node["type"] == "video":
                    params = node["data"]["params"]
                    params["prompt"] = params["prompt"].replace("，。", "。")
            self.assertEqual(actual, archived)

    def test_duration_and_limits(self):
        arch_wf = DATA / "workflow_turing_arena/round_05/creator_synthetic_workflow.json"
        if arch_wf.is_file():
            wf = load(arch_wf)
            videos = [n["data"]["params"] for n in wf["nodes"] if n["type"] == "video"]
            self.assertEqual([i for i, (n, v) in enumerate(zip(wf["nle"]["framesPerShot"], videos), 1)
                              if int(v["duration"]) != cli._compute_empirical_gen_duration(n)], [3, 7, 9, 13])
        for nf in range(1, 343):
            self.assertEqual(cli._compute_empirical_gen_duration(nf), max(4, (nf + 18 + 29) // 30))
        for invalid in (True, -1, 0, 343):
            with self.assertRaises(ValueError):
                cli._compute_empirical_gen_duration(invalid)

    def test_measured_priors_and_feasible_cuts(self):
        doc = load(SKILL / "templates/corpus_statistical_priors.json")
        self.assertEqual(set(doc), {"empirical_corpus_size", "real_top20_profiles"})
        self.assertTrue(all(set(p) == {"frames_per_shot", "wan3_count"} for p in doc["real_top20_profiles"]))
        profiles = cli._creative_profiles(doc)
        self.assertEqual(len(profiles), 20)
        for i, (target, _) in enumerate(profiles, 1):
            ref_file = DATA / f"maoziqi_corpus_20/workflow_{i:02}.json"
            if ref_file.is_file():
                ref = load(ref_file)
                self.assertEqual(target, ref["nle"]["framesPerShot"])
            if not (9 <= len(target) <= 16 and 1260 <= sum(target) <= 2640):
                continue
            windows = [(120, 179)] * (len(target) - 1) + [(167, 167)]
            for seed in range(5):
                result = cli._sample_empirical_rhythm_blueprint(random.Random(seed), profiles, target, windows)
                self.assertEqual(len(result), len(target))
                self.assertTrue(1260 <= sum(result) <= 2640)
                self.assertTrue(all(a <= x <= b for x, (a, b) in zip(result, windows)))
                if all(x % 3 == 0 for x in target[:-1]):
                    self.assertTrue(all(x % 3 == 0 for x in result[:-1]))
                self.assertNotIn(result, [a for a, _ in profiles])
            with self.assertRaises(ValueError):
                cli._check_timeline(target, profiles)

    def test_wording_and_presence_are_not_engineering_requirements(self):
        raw, rows = fixture([150] * 11)
        for cast in ("C", "双猫", "白猫与橘猫"):
            for text in ("V", "两猫" * 20, "了个往来着的一" * 12):
                raw["cast_bible_prompt"] = cast
                for shot in raw["shots"].values():
                    shot.update(visual_director_prompt=text, native_audio_prompt="A" * 55)
                self.assertEqual(check(raw, rows), [])
        self.assertEqual(cli._validate_corpus_prose_parity(raw, rows, 2, False, SLOTS, pair_shots=set()), [])

    def test_constraints_cannot_be_erased_by_sanitizing(self):
        raw, rows = fixture([150] * 11)
        for field, value in (("panel_extract_prompt", "X"), ("panel_extract_prompt", "左上格 9:16 " + "X" * 138),
                             ("native_audio_prompt", "A" * 56), ("visual_director_prompt", "V" * 141),
                             ("visual_director_prompt", "10ms"), ("native_audio_prompt", " "),
                             ("visual_director_prompt", "https://invalid.example/asset"),
                             ("visual_director_prompt", "8K"), ("preferred_model", "invalid")):
            bad = copy.deepcopy(raw)
            bad["shots"]["shot_01"][field] = value
            with self.subTest(field=field, value=value):
                self.assertTrue(check(bad, rows))
        for key in ("title", "cast_bible_prompt", "mother_grids", "shots"):
            self.assertTrue(check({k: v for k, v in raw.items() if k != key}, rows))
        raw["mother_grids"]["grid_A"] = raw["mother_grids"]["grid_A"].replace(SLOTS[-1], "")
        self.assertTrue(check(raw, rows))

    def test_locked_coordinates_capacity_and_route(self):
        raw, rows = fixture([150] * 11)
        raw["shots"]["shot_01"].update(nle_frames=1, gen_duration_sec=1, mother_grid_id="?", panel_slot="?")
        self.assertEqual(check(raw, rows), [])
        for k, value in rows[0].items():
            if k != "shot_id":
                self.assertEqual(raw["shots"]["shot_01"][k], value)
        for field, value in (("nle_frames", 0), ("panel_slot", "?"), ("mother_grid_id", "?"),
                             ("gen_duration_sec", 4), ("gen_duration_sec", 11)):
            bad = copy.deepcopy(raw)
            bad["shots"]["shot_01"][field] = value
            with self.assertRaises(ValueError):
                cli.compile_rhtv_workflow(cli._raw_codex_to_genome(bad), "T")
        raw, _ = fixture([150] * 11, count=0)
        self.assertTrue(check(raw, rows))
        wf = cli.compile_rhtv_workflow(cli._raw_codex_to_genome(raw), "T")
        self.assertTrue(all("flash" in n["data"]["model"]["modelCode"] for n in wf["nodes"] if n["type"] == "video"))

    def test_boundary_edges_do_not_require_calibration_prose(self):
        for k in range(9, 17):
            raw, rows = fixture([150] * k)
            self.assertEqual(check(raw, rows), [])
            wf = cli.compile_rhtv_workflow(cli._raw_codex_to_genome(raw), "T")
            boards, starts, videos = [[n for n in wf["nodes"] if n["name"].startswith(prefix)]
                                       for prefix in ("02", "03", "04")]
            def parents(node):
                return [edge["sourceNodeKey"] for edge in node["data"]["inputs"]]
            for i, node in enumerate(starts):
                expected = [boards[i // 5]["nodeKey"]]
                if i % 5 == 4 and i + 1 < k:
                    expected.append(boards[i // 5 + 1]["nodeKey"])
                elif i and i % 5 == 0:
                    expected.append(starts[i - 1]["nodeKey"])
                self.assertEqual(parents(node), expected)
                self.assertEqual(parents(videos[i]), [node["nodeKey"]])
                self.assertEqual(videos[i]["data"]["params"]["prompt"], "V 原声：A")

    def test_generation_paths_use_live_rules_and_repair_only_contract_failures(self):
        for engine, custom, has_image in (("codex", False, False), ("codex", True, False),
                                           ("codex", False, True), ("agy", True, True), ("agy", False, True)):
            prompts, rooms = [], []
            def writer(prompt, schema, images, workdir, **kwargs):
                self.assertEqual(images, [image.resolve()] if has_image else [])
                self.assertEqual(list(workdir.iterdir()), [])
                rooms.append(workdir)
                prompts.append(prompt)
                rows, _ = json.JSONDecoder().raw_decode(prompt[prompt.index('[{"shot_id"'):])
                slots = [x["panel_slot_cn"] for x in rows[:5]]
                slots.append("下排右格" if slots[0] == "上排左格" else "右下格")
                count = int(re.search(r"选 (\d+) 段 preferred_model", prompt).group(1))
                draft, _ = fixture([r["nle_frames"] for r in rows], slots, count)
                if len(prompts) == 1:
                    draft["shots"]["shot_01"]["native_audio_prompt"] = "A" * 56
                return draft

            with tempfile.TemporaryDirectory() as td, redirect_stdout(io.StringIO()), \
                    patch.dict(os.environ, {"MAOZIQI_CREATOR_ENGINE": ""}), \
                    patch.object(cli, "CODEX_BIN", sys.executable), \
                    patch.object(cli, "AGY_BIN", sys.executable), \
                    patch.object(cli, "_run_codex_structured", side_effect=writer) as codex, \
                    patch.object(cli, "_run_agy_structured", side_effect=writer) as agy:
                image = Path(td) / "input.png"
                if has_image:
                    image.touch()
                result = cli.generate_creative_workflow(Path(td) / "wf.json", seed=7, engine=engine,
                                                        pet_image=image if has_image else None,
                                                        pet_desc="USER_CAST" if custom else None,
                                                        plot_desc="USER_PLOT" if custom else None)
                self.assertEqual(result, load(Path(td) / "wf.json"))
                self.assertEqual((codex.call_count, agy.call_count), (0, 2) if engine == "agy" else (2, 0))
                self.assertTrue(prompts[1].startswith(prompts[0]))
                self.assertIn("shot_01.native_audio_prompt", prompts[1])
                self.assertIn((SKILL / "references/maoziqi-style-bible.md").read_text(), prompts[0])
                self.assertEqual("默认双猫" in prompts[0], not (custom or has_image))
                self.assertEqual(result["custom_pet_binding"]["enabled"], has_image)
                self.assertNotIn(str(image), json.dumps(result["nodes"]))
                self.assertNotIn(str(image), json.dumps(cli.anonymize_workflow_for_arena(result)))
                self.assertFalse(any(room.exists() for room in rooms))
                self.assertEqual("USER_CAST" in prompts[0] and "USER_PLOT" in prompts[0], custom)
                self.assertNotIn("Specimen_", prompts[1])
                self.assertNotIn("标准差", prompts[1])

    def test_legacy_routing_and_minimum_durations(self):
        raw, _ = fixture([90, 90, 90], count=0)
        first = raw["shots"]["shot_01"]
        first.pop("preferred_model")
        first.update(model_code="start-video-alibaba-wan-3.0-image-to-video", gen_duration_sec=3)
        doc = cli.compile_rhtv_workflow(cli._raw_codex_to_genome(raw), "T")
        nodes = [n["data"] for n in doc["nodes"] if n["type"] == "video"]
        self.assertEqual(nodes[0]["model"]["modelCode"], first["model_code"])
        self.assertEqual(nodes[0]["params"]["duration"], "3")
        self.assertTrue(nodes[0]["params"]["audio"])
        self.assertEqual([n["params"]["duration"] for n in nodes[1:]], ["4", "4"])
        raw["shots"]["shot_02"]["gen_duration_sec"] = 3
        with self.assertRaises(ValueError):
            cli.compile_rhtv_workflow(cli._raw_codex_to_genome(raw), "T")

    def test_legacy_judge_preserves_contract(self):
        ids = [f"Specimen_{n+1}" for n in range(5)]
        fake = Mock()
        def judge(folder, out, **kwargs):
            kwargs["panel_votes"]["codex_predicted"] = ids[0]
            self.assertNotEqual(folder, out.parent)
            self.assertEqual(kwargs["judge_cli"], "cross")
            return dict(director_previsualization_review="X", suspicion_ranking_most_to_least_synthetic=ids,
                        predicted_synthetic_specimen=ids[0], confidence_0_to_1=0.8,
                        core_directorial_gaps=["G"], generalizable_principle_prescriptions=["P"])
        fake.run_director_odd_one_out_judge.side_effect = judge
        with tempfile.TemporaryDirectory() as td, patch.object(cli, "_load_arena", return_value=fake):
            room = Path(td) / "anonymous"
            room.mkdir()
            out = Path(td) / "result.json"
            for sid in ids:
                (room / f"{sid}.json").write_text("{}")
            verdict = cli.run_odd_one_out_blind_judge(room, out, "cross")
            self.assertEqual(verdict, load(out))
            self.assertEqual(verdict["detection_tells_of_predicted_specimen"], ["G"])
            self.assertEqual(verdict["skill_evolution_prescriptions"], ["P"])
            self.assertEqual(verdict["panel_votes"]["codex_predicted"], ids[0])
            (room / "Specimen_6.json").write_text("{}")
            with self.assertRaises(ValueError):
                cli.run_odd_one_out_blind_judge(room, out)
            self.assertEqual(fake.run_director_odd_one_out_judge.call_count, 1)

    def test_reverse_preserves_forensic_table(self):
        raw, rows = fixture([120, 270, 150], count=1)
        evidence = dict(video_path="SOURCE", storyboard_path="SHEET", audio_wav_path="AUDIO",
                        shots=rows, mother_grid_ids=["grid_A"])
        raw["shots"]["shot_01"]["nle_frames"] = 1
        with tempfile.TemporaryDirectory() as td, patch.object(cli, "preanalyze_video", return_value=evidence), \
                patch.object(cli, "_run_codex_structured", return_value=raw) as writer:
            wf = cli.reverse_video_to_workflow(Path(td) / "in", Path(td) / "out.json")
            self.assertEqual(wf["nle"]["framesPerShot"], [120, 270, 150])
            self.assertNotIn("默认双猫", writer.call_args.args[0])
            self.assertEqual(writer.call_args.args[2], [Path("SHEET")])


if __name__ == "__main__":
    unittest.main()
