"""Offline unit tests for the decoupled RunningHub (`tools/runninghub/`) platform toolset."""
from __future__ import annotations

import base64
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import maoziqi_workflow_cli as mcli  # noqa: E402
from tools.runninghub import rh_client, rh_tool  # noqa: E402


def _make_sample_workflow() -> dict:
    slots = ["左上格", "上中格", "右上格", "左下格", "下中格", "右下格"]
    frames = [90, 90, 90]
    grids = {"grid_A": "4:5 三列两行 " + " ".join(s + " 田园小院白猫与橘猫备菜" for s in slots)}
    shots = {}
    for i, nf in enumerate(frames):
        sid = f"shot_{i+1:02d}"
        shots[sid] = {
            "mother_grid_id": "grid_A",
            "panel_slot": mcli.PANEL_SLOTS[i][0],
            "gen_duration_sec": 4,
            "nle_frames": nf,
            "preferred_model": "wan3" if i == 1 else "flash",
            "panel_extract_prompt": f"{slots[i]} 9:16 农家院落中景，白猫与橘猫围在木案旁。",
            "visual_director_prompt": "固定中景，白猫双爪按稳木盆揉面，橘猫探爪偷沾面粉。",
            "native_audio_prompt": "院风鸟鸣轻垫，揉面沙沙声，短促喵叫。",
        }
    raw = {
        "title": "测试小院揉面",
        "cast_bible_prompt": "九比十六农家院落自然光实景，陈列异瞳白猫、矮胖橘猫、木案、木盆与面团原料。",
        "mother_grids": grids,
        "shots": shots,
    }
    return mcli.compile_rhtv_workflow(mcli._raw_codex_to_genome(raw), "猫子柒测试工作流")


class FakeMcpClient:
    """In-memory mock of `RhCanvasMcpClient` recording every tool call."""

    def __init__(self, bearer_token=None, **kwargs):
        self.calls: list[tuple[str, dict]] = []
        self._node_seq = 100
        self._group_seq = 500
        self._task_seq = 900

    def __enter__(self):
        return self

    def __exit__(self, *_exc):
        return None

    def call_tool(self, name: str, arguments: dict | None = None) -> dict:
        args = arguments or {}
        self.calls.append((name, args))
        if name == "canvas_account":
            return {"data": {"remainPoint": 88000, "remainMoney": "0.00"}}
        if name == "canvas_create":
            return {"data": {"canvasId": "21999900001"}}
        if name == "canvas_project_use":
            return {"data": {"contextId": "ctx_test_01"}}
        if name == "canvas_node_create":
            self._node_seq += 1
            return {"data": {"nodeId": f"rnode_{self._node_seq}"}}
        if name == "canvas_edge_connect" or name == "canvas_edge_disconnect":
            return {"ok": True}
        if name == "canvas_group_create":
            self._group_seq += 1
            return {"data": {"groupId": f"rgrp_{self._group_seq}"}}
        if name in ("canvas_group_estimate", "canvas_node_estimate"):
            return {"data": {"canRun": True, "estimatedPoints": 3200}}
        if name == "canvas_group_list":
            return {
                "data": {
                    "groups": [
                        {"id": "rgrp_501", "name": "🚀 Stage1-3_一键运行全片纯内生视觉锚点组"},
                        {"id": "rgrp_502", "name": "🎬 Stage4_全片3镜异构原生音画视频组"},
                    ]
                }
            }
        if name in ("canvas_group_run", "canvas_node_run"):
            self._task_seq += 1
            return {"data": {"taskId": f"rtask_{self._task_seq}"}}
        if name == "canvas_task_get":
            return {"data": {"taskId": args.get("taskId"), "status": "SUCCESS"}}
        if name == "canvas_node_get":
            return {"data": {"node": {"generator": {"model": "image-image-seedream-v5.5", "params": {"prompt": "old", "width": 1440}}}}}
        if name == "canvas_node_update":
            return {"ok": True, "updated": args["input"]}
        if name == "canvas_node_list":
            return {
                "data": {
                    "nodes": [
                        {"id": "rnode_1", "name": "01_总定妆与核心器物资产卡_2K", "type": "image", "outputs": [{"url": "https://cdn.example/cast.png"}]},
                        {"id": "rnode_2", "name": "04_镜头01_视频_Flash720p", "type": "video", "outputs": [{"url": "https://cdn.example/s1.mp4"}]},
                        {"id": "rnode_3", "name": "04_镜头02_视频_Wan3", "type": "video", "outputs": []},
                    ]
                }
            }
        if name == "canvas_node_outputs":
            return {"data": {"outputs": [{"downloadUrl": "https://cdn.example/s2.mp4"}]}}
        return {"ok": True}


class RunningHubPlatformToolsTests(unittest.TestCase):
    def test_uuid7_and_pkce_and_secret_masking(self):
        u1 = rh_client.uuid7_str()
        u2 = rh_client.uuid7_str()
        self.assertNotEqual(u1, u2)
        self.assertEqual(u1[14], "7")

        verifier, challenge = rh_client.build_pkce_pair()
        expected = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode("ascii")).digest()).rstrip(b"=").decode("ascii")
        self.assertEqual(challenge, expected)

        leaked = 'Authorization: Bearer secret_tok_12345 {"access_token": "abc999", "apikey": "k_888"}?apiKey=xyz'
        masked = rh_client.mask_secret(leaked)
        for secret in ("secret_tok_12345", "abc999", "k_888", "xyz"):
            self.assertNotIn(secret, masked)

    def test_sse_and_json_mcp_parsing_and_private_token_store(self):
        sse = "event: message\ndata: {\"jsonrpc\":\"2.0\",\"id\":1,\"result\":{\"tools\":[]}}\n\n"
        parsed = rh_client._parse_mcp_http_body("text/event-stream", sse)
        self.assertEqual(parsed["result"]["tools"], [])

        with tempfile.TemporaryDirectory() as td, patch.dict(os.environ, {"RH_CONFIG_DIR": td, "RUNNINGHUB_CANVAS_TOKEN": ""}):
            p = rh_client.save_oauth_record({"access_token": "tok_test_abc", "expires_in": 3600})
            self.assertTrue(p.is_file())
            tok, src = rh_client.resolve_canvas_bearer_token()
            self.assertEqual((tok, src), ("tok_test_abc", "oauth_file"))

    def test_workflow_create_update_run_and_download_contract(self):
        wf = _make_sample_workflow()
        with tempfile.TemporaryDirectory() as td:
            wf_path = Path(td) / "sample_workflow.json"
            wf_path.write_text(json.dumps(wf, ensure_ascii=False), encoding="utf-8")

            fake_mcp = FakeMcpClient()
            with patch.object(rh_tool, "RhCanvasMcpClient", return_value=fake_mcp):
                binding = rh_tool.create_remote_workflow_from_json(wf_path)
                self.assertEqual(binding["canvasId"], "21999900001")
                self.assertEqual(binding["counts"]["nodes"], len(wf["nodes"]))
                self.assertEqual(binding["counts"]["groups"], 2)
                self.assertTrue(Path(binding["binding_file"]).is_file())

                upd = rh_tool.update_remote_node("21999900001", "03_镜头01_首帧_2K", prompt="新首帧提示词")
                self.assertEqual(upd["updated"]["generator"]["params"]["prompt"], "新首帧提示词")
                self.assertEqual(upd["updated"]["generator"]["params"]["width"], 1440)

                synced = rh_tool.sync_local_workflow_to_canvas("21999900001", wf_path, binding_path=Path(binding["binding_file"]))
                self.assertEqual(synced["synced_node_count"], len(wf["nodes"]))

                def fake_dl(url: str, dest: Path, timeout: float = 300.0) -> Path:
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    dest.write_bytes(b"FAKE_MEDIA_BYTES")
                    return dest

                out_dir = Path(td) / "downloads"
                with patch.object(rh_tool, "download_url_to_file", side_effect=fake_dl):
                    run_res = rh_tool.run_remote_workflow("21999900001", target="all", wait=True, poll_interval_sec=0, download_dir=out_dir)
                self.assertEqual(len(run_res["runs"]), 2)
                self.assertEqual(run_res["downloaded"]["image_count"], 1)
                self.assertEqual(run_res["downloaded"]["video_count"], 2)
                self.assertTrue((out_dir / "raw_clips" / "shot_01.mp4").is_file())
                self.assertTrue((out_dir / "raw_clips" / "shot_02.mp4").is_file())

    def test_stdio_mcp_server_protocol_purity(self):
        server_py = ROOT / "tools" / "runninghub" / "rh_mcp_server.py"
        reqs = "\n".join([
            json.dumps({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2024-11-05"}}),
            json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"}),
            json.dumps({"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}}),
        ]) + "\n"
        proc = subprocess.run([sys.executable, str(server_py)], input=reqs, capture_output=True, text=True, check=True)
        lines = [json.loads(line) for line in proc.stdout.strip().splitlines()]
        self.assertEqual(len(lines), 2)
        self.assertEqual(lines[0]["result"]["serverInfo"]["name"], "maoziqi-runninghub-mcp")
        tool_names = {t["name"] for t in lines[1]["result"]["tools"]}
        self.assertIn("rh_auth_status", tool_names)
        self.assertIn("rh_workflow_create", tool_names)
        self.assertIn("rh_workflow_update_node", tool_names)
        self.assertIn("rh_workflow_run", tool_names)
        self.assertIn("rh_workflow_download", tool_names)
        self.assertIn("rh_video_assemble", tool_names)

    def test_ffmpeg_1x_nle_assembly_when_ffmpeg_present(self):
        if not Path(rh_tool.FFMPEG_BIN).exists() or not Path(rh_tool.FFPROBE_BIN).exists():
            self.skipTest("ffmpeg/ffprobe not installed on runner")
        with tempfile.TemporaryDirectory() as td:
            td_p = Path(td)
            wf = {"nle": {"fps": 30, "frames": 60, "seconds": 2.0, "framesPerShot": [30, 30], "speed": 1.0}}
            wf_p = td_p / "wf.json"
            wf_p.write_text(json.dumps(wf), encoding="utf-8")
            clips_d = td_p / "clips"
            clips_d.mkdir()
            for i, freq in ((1, 440), (2, 660)):
                subprocess.run(
                    [
                        rh_tool.FFMPEG_BIN, "-y",
                        "-f", "lavfi", "-i", "color=c=forestgreen:s=360x640:r=30:d=1.5",
                        "-f", "lavfi", "-i", f"sine=frequency={freq}:sample_rate=48000:duration=1.5",
                        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac",
                        str(clips_d / f"shot_{i:02d}.mp4"),
                    ],
                    check=True, capture_output=True,
                )
            out_mp4 = td_p / "final.mp4"
            res = rh_tool.assemble_final_mp4(wf_p, clips_d, out_mp4)
            self.assertTrue(out_mp4.is_file())
            self.assertEqual(res["total_frames_30fps"], 60)
            self.assertEqual(res["duration_sec"], 2.0)


if __name__ == "__main__":
    unittest.main()
