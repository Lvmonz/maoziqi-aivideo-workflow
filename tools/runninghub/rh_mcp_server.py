#!/usr/bin/env python3
"""
Local Stdio MCP Server for Decoupled RunningHub (rhTV) Operations (`tools/runninghub/rh_mcp_server.py`).

Exposes RunningHub Auth, Canvas Workflow Creation/Modification, and Content Generation/Download/Assembly
as standard JSON-RPC 2.0 MCP tools (`stdout` is strictly protocol-only; diagnostics go to `stderr`).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

SKILL_ROOT = Path(__file__).resolve().parents[2]
if str(SKILL_ROOT) not in sys.path:
    sys.path.insert(0, str(SKILL_ROOT))

from tools.runninghub.rh_budget import FLASH_RATE, WAN_480P_RATE, WAN_RATE, workflow_budget
from tools.runninghub.rh_client import RhPlatformError, mask_secret  # noqa: E402
from tools.runninghub.rh_tool import (  # noqa: E402
    assemble_final_mp4,
    auth_status,
    create_remote_workflow_from_json,
    download_remote_outputs,
    estimate_remote_workflow,
    inspect_remote_workflow,
    list_remote_canvases,
    modify_remote_edge,
    run_remote_workflow,
    sync_local_workflow_to_canvas,
    update_remote_node,
)

TOOLS: list[dict[str, Any]] = [
    {
        "name": "rh_auth_status",
        "description": "Check RunningHub (rhTV) Canvas OAuth status, personal points balance (`remainPoint`), and OpenAPI Key status at 0 cost.",
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
    },
    {
        "name": "rh_canvas_list",
        "description": "List RunningHub canvases in the user's personal space.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "keyword": {"type": "string", "default": ""},
                "page": {"type": "integer", "default": 1},
                "size": {"type": "integer", "default": 20},
            },
            "additionalProperties": False,
        },
    },
    {
        "name": "rh_workflow_create",
        "description": "Create a new 4-Stage RunningHub (rhTV) online Canvas from a local compiled `workflow.json` (0 generation cost, runs connectivity & points estimate preflight).",
        "inputSchema": {
            "type": "object",
            "required": ["workflow_file"],
            "properties": {
                "workflow_file": {"type": "string", "description": "Absolute path to compiled workflow.json"},
                "canvas_name": {"type": "string"},
                "run_estimate": {"type": "boolean", "default": True},
                "allow_custom_pet_upload": {"type": "boolean", "default": False},
                "out_binding_file": {"type": "string"},
            },
            "additionalProperties": False,
        },
    },
    {
        "name": "rh_workflow_inspect",
        "description": "Inspect full metadata, nodes, edges, and execution groups of an online RunningHub Canvas.",
        "inputSchema": {
            "type": "object",
            "required": ["canvas_id"],
            "properties": {"canvas_id": {"type": "string"}},
            "additionalProperties": False,
        },
    },
    {
        "name": "rh_workflow_update_node",
        "description": "Update prompt, modelCode, or parameters of a specific node on an online RunningHub Canvas.",
        "inputSchema": {
            "type": "object",
            "required": ["canvas_id", "node_selector"],
            "properties": {
                "canvas_id": {"type": "string"},
                "node_selector": {"type": "string", "description": "Node name (e.g. `03_镜头01_首帧_2K`) or remote nodeId"},
                "prompt": {"type": "string"},
                "model_code": {"type": "string"},
                "mode": {"type": "string"},
                "params_patch": {"type": "object"},
                "new_name": {"type": "string"},
                "text_content": {"type": "string"},
            },
            "additionalProperties": False,
        },
    },
    {
        "name": "rh_workflow_modify_edge",
        "description": "Connect or disconnect an edge between two nodes on an online RunningHub Canvas.",
        "inputSchema": {
            "type": "object",
            "required": ["canvas_id", "source_selector", "target_selector"],
            "properties": {
                "canvas_id": {"type": "string"},
                "source_selector": {"type": "string"},
                "target_selector": {"type": "string"},
                "disconnect": {"type": "boolean", "default": False},
            },
            "additionalProperties": False,
        },
    },
    {
        "name": "rh_workflow_sync",
        "description": "Batch-sync prompts, models, and parameters from an updated local `workflow.json` onto an existing online RunningHub Canvas.",
        "inputSchema": {
            "type": "object",
            "required": ["canvas_id", "workflow_file"],
            "properties": {
                "canvas_id": {"type": "string"},
                "workflow_file": {"type": "string"},
                "binding_file": {"type": "string"},
            },
            "additionalProperties": False,
        },
    },
    {
        "name": "rh_workflow_budget",
        "description": "离线试算本地 workflow.json 的积分。仅读取文件，不登录、不改画布、不执行生成。预算仅作对照。",
        "annotations": {"readOnlyHint": True, "openWorldHint": False},
        "inputSchema": {
            "type": "object",
            "required": ["workflow_file"],
            "properties": {
                "workflow_file": {"type": "string", "description": "已编译的 workflow.json 绝对路径"},
                "shots": {"type": "array", "minItems": 1, "uniqueItems": True, "items": {"type": "integer", "minimum": 1}},
                "flash_480p": {"type": "array", "minItems": 1, "uniqueItems": True, "items": {"type": "integer", "minimum": 1},
                               "description": "模拟改用 480p 的 Flash 镜号"},
                "image_points": {"type": "integer", "minimum": 0, "description": "计入本次预算的图片总积分，未知时省略"},
                "max_points": {"type": "integer", "minimum": 0},
                "flash_per_million": {"type": "integer", "minimum": 1, "default": FLASH_RATE},
                "wan_per_second": {"type": "integer", "minimum": 1, "default": WAN_RATE,
                                   "description": "仅用于 Wan 3.0 1080P 的每秒积分"},
                "wan_480p_per_second": {"type": "integer", "minimum": 1, "default": WAN_480P_RATE,
                                        "description": "Wan 3.0 480P 每秒参考积分，按本次报价覆盖"},
            },
            "additionalProperties": False,
        },
    },
    {
        "name": "rh_workflow_estimate",
        "description": "Estimate personal points cost for running `all`, `stage1-3`, `stage4`, or a specific node on a RunningHub Canvas (0 cost).",
        "inputSchema": {
            "type": "object",
            "required": ["canvas_id"],
            "properties": {
                "canvas_id": {"type": "string"},
                "target": {"type": "string", "default": "all"},
            },
            "additionalProperties": False,
        },
    },
    {
        "name": "rh_workflow_run",
        "description": "Run generation on a RunningHub Canvas using personal points (`billingScope=personal`), optionally waiting for completion and downloading all outputs.",
        "inputSchema": {
            "type": "object",
            "required": ["canvas_id"],
            "properties": {
                "canvas_id": {"type": "string"},
                "target": {"type": "string", "default": "all", "description": "`all`, `stage1-3`, `stage4`, or node name/ID"},
                "wait": {"type": "boolean", "default": True},
                "poll_interval_sec": {"type": "integer", "default": 6},
                "max_wait_sec": {"type": "integer", "default": 1800},
                "download_dir": {"type": "string"},
            },
            "additionalProperties": False,
        },
    },
    {
        "name": "rh_workflow_download",
        "description": "Download all generated keyframe images and native-audio video clips from a RunningHub Canvas to a local directory.",
        "inputSchema": {
            "type": "object",
            "required": ["canvas_id", "out_dir"],
            "properties": {
                "canvas_id": {"type": "string"},
                "out_dir": {"type": "string"},
                "stage": {"type": "string", "enum": ["all", "images", "videos"], "default": "all"},
            },
            "additionalProperties": False,
        },
    },
    {
        "name": "rh_video_assemble",
        "description": "Assemble downloaded Stage 4 clips into a finished 1080x1920 30fps `1.0x` MP4 with 8ms micro-fades and -18 LUFS fixed-gain loudness normalization.",
        "inputSchema": {
            "type": "object",
            "required": ["workflow_file", "clips_dir", "out_mp4"],
            "properties": {
                "workflow_file": {"type": "string"},
                "clips_dir": {"type": "string"},
                "out_mp4": {"type": "string"},
                "smart_trim": {"type": "boolean", "default": False},
            },
            "additionalProperties": False,
        },
    },
]


def _dispatch(name: str, args: dict[str, Any]) -> dict[str, Any]:
    if name == "rh_auth_status":
        return auth_status()
    if name == "rh_canvas_list":
        return list_remote_canvases(str(args.get("keyword", "")), int(args.get("page", 1)), int(args.get("size", 20)))
    if name == "rh_workflow_create":
        return create_remote_workflow_from_json(
            Path(str(args["workflow_file"])).resolve(),
            canvas_name=args.get("canvas_name"),
            run_estimate=bool(args.get("run_estimate", True)),
            allow_custom_pet_upload=bool(args.get("allow_custom_pet_upload", False)),
            out_binding_path=Path(str(args["out_binding_file"])).resolve() if args.get("out_binding_file") else None,
        )
    if name == "rh_workflow_inspect":
        return inspect_remote_workflow(str(args["canvas_id"]))
    if name == "rh_workflow_update_node":
        return update_remote_node(
            str(args["canvas_id"]),
            str(args["node_selector"]),
            prompt=args.get("prompt"),
            model_code=args.get("model_code"),
            mode=args.get("mode"),
            params_patch=args.get("params_patch"),
            new_name=args.get("new_name"),
            text_content=args.get("text_content"),
        )
    if name == "rh_workflow_modify_edge":
        return modify_remote_edge(
            str(args["canvas_id"]),
            str(args["source_selector"]),
            str(args["target_selector"]),
            disconnect=bool(args.get("disconnect", False)),
        )
    if name == "rh_workflow_sync":
        return sync_local_workflow_to_canvas(
            str(args["canvas_id"]),
            Path(str(args["workflow_file"])).resolve(),
            binding_path=Path(str(args["binding_file"])).resolve() if args.get("binding_file") else None,
        )
    if name == "rh_workflow_budget":
        options = dict(args)
        path = Path(options.pop("workflow_file")).resolve()
        return workflow_budget(path, **options)
    if name == "rh_workflow_estimate":
        return estimate_remote_workflow(str(args["canvas_id"]), str(args.get("target", "all")))
    if name == "rh_workflow_run":
        return run_remote_workflow(
            str(args["canvas_id"]),
            target=str(args.get("target", "all")),
            wait=bool(args.get("wait", True)),
            poll_interval_sec=int(args.get("poll_interval_sec", 6)),
            max_wait_sec=int(args.get("max_wait_sec", 1800)),
            download_dir=Path(str(args["download_dir"])).resolve() if args.get("download_dir") else None,
        )
    if name == "rh_workflow_download":
        return download_remote_outputs(
            str(args["canvas_id"]),
            Path(str(args["out_dir"])).resolve(),
            stage=str(args.get("stage", "all")),
        )
    if name == "rh_video_assemble":
        return assemble_final_mp4(
            Path(str(args["workflow_file"])).resolve(),
            Path(str(args["clips_dir"])).resolve(),
            Path(str(args["out_mp4"])).resolve(),
            smart_trim=bool(args.get("smart_trim", False)),
        )
    raise ValueError(f"Unknown tool: {name}")


def main() -> None:
    for raw_line in sys.stdin:
        line = raw_line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except json.JSONDecodeError:
            continue
        req_id = msg.get("id")
        method = str(msg.get("method") or "")

        if method == "initialize":
            resp = {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "protocolVersion": "2024-11-05",
                    "capabilities": {"tools": {}},
                    "serverInfo": {"name": "maoziqi-runninghub-mcp", "version": "1.0.0"},
                },
            }
            sys.stdout.write(json.dumps(resp, ensure_ascii=False) + "\n")
            sys.stdout.flush()
        elif method.startswith("notifications/"):
            continue
        elif method == "tools/list":
            sys.stdout.write(json.dumps({"jsonrpc": "2.0", "id": req_id, "result": {"tools": TOOLS}}, ensure_ascii=False) + "\n")
            sys.stdout.flush()
        elif method == "tools/call":
            params = msg.get("params") or {}
            tname = str(params.get("name") or "")
            targs = params.get("arguments") or {}
            try:
                out = _dispatch(tname, targs if isinstance(targs, dict) else {})
                result = {"content": [{"type": "text", "text": json.dumps(out, ensure_ascii=False, indent=2)}]}
            except RhPlatformError as exc:
                result = {"isError": True, "content": [{"type": "text", "text": f"[{exc.code}] {mask_secret(exc.raw_message)}"}]}
            except Exception as exc:
                result = {"isError": True, "content": [{"type": "text", "text": f"Error: {mask_secret(str(exc))}"}]}
            sys.stdout.write(json.dumps({"jsonrpc": "2.0", "id": req_id, "result": result}, ensure_ascii=False) + "\n")
            sys.stdout.flush()
        elif req_id is not None:
            sys.stdout.write(
                json.dumps(
                    {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32601, "message": f"Method not found: {method}"}},
                    ensure_ascii=False,
                )
                + "\n"
            )
            sys.stdout.flush()


if __name__ == "__main__":
    main()
