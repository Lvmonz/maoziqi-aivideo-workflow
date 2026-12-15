"""离线验证 maoziqi-rhtv-metaskill 与 rhTV MCP 全流程文档的完整性与卫生规范。"""

import json
import re
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
META_DIR = ROOT / "skills" / "maoziqi-rhtv-metaskill"
sys.path.insert(0, str(META_DIR / "scripts"))
import validate_invariants  # noqa: E402


def _synthetic_rhtv_workflow() -> dict:
    """Construct a minimal synthetic 3-shot (8-node) rhTV workflow in memory."""
    return {
        "name": "synthetic_3shot_test",
        "nodes": [
            {
                "nodeKey": "n0",
                "name": "01_总定妆与核心器物资产卡_2K",
                "type": "image",
                "nativeType": "rh-image",
                "data": {
                    "model": {"modelCode": "text-image-seedream-v5.5", "mode": "text-image"},
                    "params": {
                        "width": 1440,
                        "height": 2560,
                        "optimizePromptMode": "standard",
                        "outputFormat": "png",
                        "watermark": "false",
                        "prompt": "synthetic cast card",
                    },
                    "inputs": [],
                },
            },
            {
                "nodeKey": "n1",
                "name": "02A_第1组六宫格分镜母板_4K",
                "type": "image",
                "nativeType": "rh-image",
                "data": {
                    "model": {"modelCode": "image-image-google-nano-banana-3-edit", "mode": "image-image"},
                    "params": {
                        "aspectRatio": "4:5",
                        "outputFormat": "png",
                        "resolution": "4K",
                        "prompt": "synthetic 6-grid",
                    },
                    "inputs": [{"sourceNodeKey": "n0", "targetNodeKey": "n1"}],
                },
            },
            {
                "nodeKey": "k1",
                "name": "03_镜头01_首帧_2K",
                "type": "image",
                "nativeType": "rh-image",
                "data": {
                    "model": {"modelCode": "image-image-seedream-v5.5", "mode": "image-image"},
                    "params": {
                        "background": "auto",
                        "height": 2560,
                        "optimizePromptMode": "standard",
                        "outputFormat": "png",
                        "watermark": "false",
                        "width": 1440,
                        "prompt": "panel 1",
                    },
                    "inputs": [{"sourceNodeKey": "n1", "targetNodeKey": "k1"}],
                },
            },
            {
                "nodeKey": "k2",
                "name": "03_镜头02_首帧_2K",
                "type": "image",
                "nativeType": "rh-image",
                "data": {
                    "model": {"modelCode": "image-image-seedream-v5.5", "mode": "image-image"},
                    "params": {
                        "background": "auto",
                        "height": 2560,
                        "optimizePromptMode": "standard",
                        "outputFormat": "png",
                        "watermark": "false",
                        "width": 1440,
                        "prompt": "panel 2",
                    },
                    "inputs": [{"sourceNodeKey": "n1", "targetNodeKey": "k2"}],
                },
            },
            {
                "nodeKey": "k3",
                "name": "03_镜头03_首帧_2K",
                "type": "image",
                "nativeType": "rh-image",
                "data": {
                    "model": {"modelCode": "image-image-seedream-v5.5", "mode": "image-image"},
                    "params": {
                        "background": "auto",
                        "height": 2560,
                        "optimizePromptMode": "standard",
                        "outputFormat": "png",
                        "watermark": "false",
                        "width": 1440,
                        "prompt": "panel 3",
                    },
                    "inputs": [{"sourceNodeKey": "n1", "targetNodeKey": "k3"}],
                },
            },
            {
                "nodeKey": "v1",
                "name": "04_镜头01_视频_Flash720p",
                "type": "video",
                "nativeType": "rh-video",
                "data": {
                    "model": {"modelCode": "start-video-seedance-2.5-flash-token", "mode": "start-video"},
                    "params": {
                        "bitrateMode": None,
                        "conversionSlots": ["all"],
                        "duration": "4",
                        "generateAudio": True,
                        "outputFormat": None,
                        "ratio": "adaptive",
                        "realPersonMode": True,
                        "resolution": "720p",
                        "returnLastFrame": False,
                        "watermark": False,
                        "prompt": "shot 1 原声：测试。",
                    },
                    "inputs": [{"sourceNodeKey": "k1", "targetNodeKey": "v1"}],
                },
            },
            {
                "nodeKey": "v2",
                "name": "04_镜头02_视频_Wan3",
                "type": "video",
                "nativeType": "rh-video",
                "data": {
                    "model": {"modelCode": "start-video-alibaba-wan-3.0-image-to-video", "mode": "start-video"},
                    "params": {
                        "aspectRatio": "9:16",
                        "audio": True,
                        "duration": "4",
                        "resolution": "1080P",
                        "prompt": "shot 2 原声：测试。",
                    },
                    "inputs": [{"sourceNodeKey": "k2", "targetNodeKey": "v2"}],
                },
            },
            {
                "nodeKey": "v3",
                "name": "04_镜头03_视频_Flash720p",
                "type": "video",
                "nativeType": "rh-video",
                "data": {
                    "model": {"modelCode": "start-video-seedance-2.5-flash-token", "mode": "start-video"},
                    "params": {
                        "bitrateMode": None,
                        "conversionSlots": ["all"],
                        "duration": "4",
                        "generateAudio": True,
                        "outputFormat": None,
                        "ratio": "adaptive",
                        "realPersonMode": True,
                        "resolution": "720p",
                        "returnLastFrame": False,
                        "watermark": False,
                        "prompt": "shot 3 原声：测试。",
                    },
                    "inputs": [{"sourceNodeKey": "k3", "targetNodeKey": "v3"}],
                },
            },
        ],
        "edges": [
            {"id": "e1", "source": "n0", "target": "n1", "sourceHandle": "output", "targetHandle": "input"},
            {"id": "e2", "source": "n1", "target": "k1", "sourceHandle": "output", "targetHandle": "input"},
            {"id": "e3", "source": "n1", "target": "k2", "sourceHandle": "output", "targetHandle": "input"},
            {"id": "e4", "source": "n1", "target": "k3", "sourceHandle": "output", "targetHandle": "input"},
            {"id": "e5", "source": "k1", "target": "v1", "sourceHandle": "output", "targetHandle": "input"},
            {"id": "e6", "source": "k2", "target": "v2", "sourceHandle": "output", "targetHandle": "input"},
            {"id": "e7", "source": "k3", "target": "v3", "sourceHandle": "output", "targetHandle": "input"},
        ],
    }


class RhtvMetaskillTests(unittest.TestCase):
    def test_required_files_and_4k_contract(self):
        for rel in (
            "SKILL.md",
            "references/environment_constraints.md",
            "references/meta_prompts.md",
            "references/rhtv-mcp-end-to-end.md",
            "references/spec_snapshot.json",
            "scripts/validate_invariants.py",
            "templates/workflow_skeletons.json",
        ):
            self.assertTrue((META_DIR / rel).is_file(), rel)

        skel = json.loads((META_DIR / "templates" / "workflow_skeletons.json").read_text(encoding="utf-8"))
        l1_node = next(n for n in skel["nodes"] if n["role_signature"].startswith("L1|"))
        self.assertEqual(l1_node["params_template"]["resolution"], "4K")

        spec = validate_invariants.load_spec()
        self.assertEqual(
            spec["roles"]["L1|image-image-google-nano-banana-3-edit|in+_out+->(input)"]["params"]["resolution"]["constant_value"],
            "4K",
        )

    def test_standalone_validator_accepts_synthetic_workflow_and_rejects_bad_edge(self):
        wf = _synthetic_rhtv_workflow()
        res = validate_invariants.validate_workflow_dict(wf)
        self.assertTrue(res["ok"], res)
        self.assertEqual(res["node_count"], 8)
        self.assertEqual(res["edge_count"], 7)

        # Bad edge directly from L0 to V1 should be rejected
        bad = _synthetic_rhtv_workflow()
        bad["edges"].append({"id": "bad", "source": "n0", "target": "v1", "sourceHandle": "output", "targetHandle": "input"})
        bad_res = validate_invariants.validate_workflow_dict(bad)
        self.assertFalse(bad_res["ok"])
        self.assertGreater(bad_res["violation_count"], 0)

        # CLI invocation check with temp file
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "wf.json"
            p.write_text(json.dumps(wf, ensure_ascii=False), encoding="utf-8")
            import subprocess
            proc = subprocess.run(
                [sys.executable, str(META_DIR / "scripts" / "validate_invariants.py"), str(p)],
                capture_output=True, text=True, check=True,
            )
            self.assertTrue(json.loads(proc.stdout)["ok"])

    def test_docs_have_no_local_paths_secrets_or_example_leak(self):
        mcp_url_targets = [
            ROOT / "docs" / "rhtv-mcp-full-workflow-prompt.md",
            ROOT / "docs" / "one-click-agent-install-prompt.md",
            META_DIR / "references" / "rhtv-mcp-end-to-end.md",
        ]
        for path in mcp_url_targets:
            txt = path.read_text(encoding="utf-8")
            self.assertIn("https://www.runninghub.cn/canvas-api/v1/mcp", txt, str(path))

        skill_txt = (META_DIR / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("rhtv-mcp-end-to-end.md", skill_txt)
        self.assertIn('"4K"', skill_txt)

        forbidden_user_prefix = "/" + "Users/"
        forbidden_sample = "\u51b0\u897f\u74dc"
        for path in [*mcp_url_targets, META_DIR / "SKILL.md", META_DIR / "references" / "meta_prompts.md"]:
            txt = path.read_text(encoding="utf-8")
            self.assertNotIn(forbidden_user_prefix, txt, str(path))
            self.assertNotIn(forbidden_sample, txt, str(path))
            self.assertFalse(re.search(r"ghp_[A-Za-z0-9]{20,}|sk-[A-Za-z0-9]{20,}", txt), str(path))
