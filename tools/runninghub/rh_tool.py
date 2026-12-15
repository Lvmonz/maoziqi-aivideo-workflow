#!/usr/bin/env python3
"""
RunningHub (rhTV) 外部平台解耦工具集 CLI (tools/runninghub/rh_tool.py)

本模块与猫子柒核心导演创作 Skill 的 RSI 规则迭代完全物理隔离，仅通过标准 `workflow.json` 契约交互，提供三大平台能力：
1. `auth`     — RH 鉴权（OAuth 2.1 PKCE 浏览器/无头授权、Token 注入、OpenAPI Key 配置、双通道账户积分核验、一键配置主流 Agent MCP）
2. `workflow` — 基于 RH 创建和修改 Workflow（从本地 `workflow.json` 创建线上画布、查看/导出画布、增删改节点与提示词参数、连线/断线、差量同步）
3. `generate` / `download` / `assemble` — 基于 RH Workflow 预估积分、分阶段或全流程生成（锁定个人积分 `billingScope=personal`）、轮询下载全部图片与原生有声视频、并按 `1.0x` 30fps `-18 LUFS` 自动总装成片 MP4。
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

SKILL_ROOT = Path(__file__).resolve().parents[2]
if str(SKILL_ROOT) not in sys.path:
    sys.path.insert(0, str(SKILL_ROOT))

from tools.runninghub.rh_budget import FLASH_RATE, WAN_480P_RATE, WAN_RATE, workflow_budget
from tools.runninghub.rh_client import (  # noqa: E402
    CANVAS_MCP_URL,
    RhCanvasMcpClient,
    RhPlatformError,
    check_openapi_account,
    download_url_to_file,
    load_oauth_record,
    mask_secret,
    oauth_token_path,
    openapi_config_path,
    perform_oauth_pkce_login,
    resolve_canvas_bearer_token,
    resolve_openapi_key,
    save_oauth_record,
    save_openapi_key,
    uuid7_str,
)

PERSONAL_BILLING = {"type": "personal"}
FFMPEG_BIN = os.environ.get("FFMPEG_BIN") or shutil.which("ffmpeg") or "/opt/homebrew/bin/ffmpeg"
FFPROBE_BIN = os.environ.get("FFPROBE_BIN") or shutil.which("ffprobe") or "/opt/homebrew/bin/ffprobe"


def _unwrap_data(resp: dict[str, Any]) -> dict[str, Any]:
    if isinstance(resp.get("data"), dict):
        return resp["data"]
    return resp


def _extract_id(resp: dict[str, Any], *keys: str) -> str:
    candidates = [resp, _unwrap_data(resp)]
    for obj in candidates:
        if not isinstance(obj, dict):
            continue
        for k in keys:
            val = obj.get(k)
            if isinstance(val, (str, int)) and str(val).strip():
                return str(val).strip()
            if isinstance(val, dict):
                for sub_k in ("id", "canvasId", "nodeId", "groupId", "taskId", "contextId"):
                    sv = val.get(sub_k)
                    if isinstance(sv, (str, int)) and str(sv).strip():
                        return str(sv).strip()
    return ""


def _extract_urls_recursive(obj: Any) -> list[str]:
    found: list[str] = []

    def _walk(x: Any) -> None:
        if isinstance(x, str):
            if x.startswith(("http://", "https://")) and any(
                ext in x.lower() for ext in (".mp4", ".png", ".jpg", ".jpeg", ".webp", ".mov", ".wav", ".mp3", "runninghub", "cos", "oss")
            ):
                if x not in found:
                    found.append(x)
        elif isinstance(x, dict):
            for k in ("downloadUrl", "download_url", "fileUrl", "url", "outputUrl", "mediaUrl", "src"):
                v = x.get(k)
                if isinstance(v, str) and v.startswith(("http://", "https://")) and v not in found:
                    found.append(v)
            for v in x.values():
                _walk(v)
        elif isinstance(x, list):
            for item in x:
                _walk(item)

    _walk(obj)
    return found


def _selector(val: str) -> str | dict[str, str]:
    s = val.strip()
    if s.isdigit() or s.startswith(("node_", "group_", "21")):
        return {"id": s} if s.isdigit() else s
    return {"name": s}


# ==============================================================================
# 1. RH 鉴权 (AUTH & MCP CLIENT REGISTRATION)
# ==============================================================================

def auth_status(token: str | None = None, api_key: str | None = None) -> dict[str, Any]:
    tok, tok_src = resolve_canvas_bearer_token(token)
    canvas_info: dict[str, Any] = {
        "configured": bool(tok),
        "source": tok_src,
        "mcp_url": CANVAS_MCP_URL,
        "token_file": str(oauth_token_path()),
    }
    if tok:
        canvas_info["token_prefix"] = tok[:6] + "****" if len(tok) >= 6 else "****"
        try:
            with RhCanvasMcpClient(bearer_token=tok, timeout=20.0) as mcp:
                acct = mcp.call_tool("canvas_account", {})
                canvas_info["status"] = "ready"
                canvas_info["account"] = acct
        except Exception as exc:
            canvas_info["status"] = "error"
            canvas_info["message"] = mask_secret(str(exc))
    else:
        canvas_info["status"] = "not_logged_in"

    openapi_info = check_openapi_account(api_key)
    openapi_info["config_file"] = str(openapi_config_path())
    return {
        "canvas_oauth_mcp": canvas_info,
        "openapi_key": openapi_info,
    }


def setup_agent_mcp(client_target: str = "all", mode: str = "both") -> dict[str, Any]:
    """Non-destructively register RunningHub MCP servers into Codex / Antigravity / Claude Code."""
    local_server = str((SKILL_ROOT / "tools" / "runninghub" / "rh_mcp_server.py").resolve())
    py_bin = sys.executable
    results: dict[str, Any] = {}

    targets = ["codex", "agy", "claude"] if client_target == "all" else [client_target]
    for cli_name in targets:
        bin_path = shutil.which(cli_name) or str(Path.home() / ".local" / "bin" / cli_name)
        if not Path(bin_path).exists():
            results[cli_name] = {"installed": False, "skipped": f"{cli_name} 未安装"}
            continue
        actions: list[str] = []
        result = results[cli_name] = {"installed": True, "actions": actions}
        try:
            if mode in ("local", "both"):
                sep = [] if cli_name == "agy" else ["--"]
                subprocess.run([bin_path, "mcp", "add", "maoziqi-rh", *sep, py_bin, local_server],
                               check=True, capture_output=True, text=True)
                actions.append(f"已注册本地 stdio 服务 maoziqi-rh → {local_server}")
            if mode in ("remote", "both"):
                if cli_name == "agy":
                    # 防止缓存的 OAuth 令牌进入进程参数和客户端配置。
                    result["skipped"] = "agy 不自动注册远端 rhTV，请用 --mode local 注册本地桥接。"
                    continue
                args = (["rhTV", "--url", CANVAS_MCP_URL] if cli_name == "codex"
                        else ["--transport", "http", "rhTV", CANVAS_MCP_URL])
                subprocess.run([bin_path, "mcp", "add", *args], check=True, capture_output=True, text=True)
                actions.append("已注册远端 rhTV，首次连接请在客户端完成授权。")
        except (OSError, subprocess.CalledProcessError) as exc:
            # 子进程输出可能包含客户端配置，只返回可操作的错误种类。
            result["error"] = f"{cli_name} 注册失败，请核对客户端版本和现有配置（{type(exc).__name__}）。"
    return results


# ==============================================================================
# 2. 基于 RH 创建和修改 WORKFLOW (CANVAS CRUD & LOCAL<->CLOUD SYNC)
# ==============================================================================

def _validate_pure_0to1_before_cloud(workflow_doc: dict[str, Any], allow_custom_pet: bool = False) -> None:
    custom = workflow_doc.get("custom_pet_binding") or {}
    if custom.get("enabled") and allow_custom_pet:
        return
    from scripts.pure_zero_validators import validate_canvas_dict
    errs = validate_canvas_dict(workflow_doc)
    if errs:
        raise RhPlatformError("DOCTRINE_ZERO_BLOCKED", "工作流未通过纯内生 0->1 画布校验:\n- " + "\n- ".join(errs))


def _canvas_params(model: str, params: dict[str, Any]) -> dict[str, Any]:
    """把本地像素尺寸转成画布可写的模型档位，保留原文件与镜头时长。"""
    out = dict(params)
    if model in ("text-image-seedream-v5.5", "image-image-seedream-v5.5"):
        size = (out.get("width"), out.get("height"))
        preset = {(720, 1280): "1K", (1440, 2560): "2K"}.get(size)
        if preset:
            out.pop("width")
            out.pop("height")
            out.update(whAspectRatio="9:16", whResolution=preset)
        out.setdefault("background", "auto")
        if out.get("optimizePromptMode") == "standard":
            out.pop("optimizePromptMode")
    elif model == "image-image-google-nano-banana-3-edit":
        if out.get("resolution") in ("2k", "4k"):
            out["resolution"] = out["resolution"].upper()
        out.setdefault("background", "auto")
        out.setdefault("thinkingLevel", "medium")
    elif model == "start-video-seedance-2.5-flash-token":
        # 画布中的只读默认值和空选项不随生成参数提交。
        for key, default in (("watermark", False), ("ratio", "adaptive"), ("realPersonMode", True),
                             ("conversionSlots", ["all"]), ("bitrateMode", None), ("outputFormat", None)):
            if key in out and out[key] == default:
                out.pop(key)
    return out


def create_remote_workflow_from_json(
    workflow_path: Path,
    *,
    canvas_name: str | None = None,
    run_estimate: bool = True,
    allow_custom_pet_upload: bool = False,
    out_binding_path: Path | None = None,
    token: str | None = None,
) -> dict[str, Any]:
    """Create a complete 4-Stage RunningHub (`rhTV`) online Canvas from a compiled `workflow.json` (0 generation cost)."""
    wf = json.loads(workflow_path.read_text(encoding="utf-8"))
    _validate_pure_0to1_before_cloud(wf, allow_custom_pet=allow_custom_pet_upload)

    title = (canvas_name or wf.get("name") or workflow_path.stem).strip()
    nodes: list[dict[str, Any]] = wf.get("nodes") or []
    edges: list[dict[str, Any]] = wf.get("edges") or []
    groups: list[dict[str, Any]] = wf.get("groups") or []

    # Sort nodes by stage prefix (`00_`, `01_`, `02`, `03_`, `04_`) so upstream anchors always exist before downstream
    ordered_nodes = sorted(nodes, key=lambda n: str(n.get("name") or ""))
    local_by_key = {str(n["nodeKey"]): n for n in ordered_nodes if n.get("nodeKey")}

    with RhCanvasMcpClient(bearer_token=token) as mcp:
        acct_before = mcp.call_tool("canvas_account", {})
        created = mcp.call_tool(
            "canvas_create",
            {"input": {"billingScope": PERSONAL_BILLING, "name": title, "operationId": uuid7_str()}},
        )
        canvas_id = _extract_id(created, "canvasId", "id", "canvas")
        if not canvas_id:
            raise RhPlatformError("CANVAS_CREATE_FAILED", f"创建画布未返回 canvasId: {json.dumps(created, ensure_ascii=False)[:500]}")

        used = mcp.call_tool("canvas_project_use", {"id": canvas_id})
        ctx_id = _extract_id(used, "contextId", "context") or None

        def _ctx() -> dict[str, Any]:
            base: dict[str, Any] = {"canvasId": canvas_id}
            if ctx_id:
                base["contextId"] = ctx_id
            return base

        node_key_to_remote_id: dict[str, str] = {}
        node_name_to_remote_id: dict[str, str] = {}
        wired_pairs: set[tuple[str, str]] = set()

        for n in ordered_nodes:
            lkey = str(n["nodeKey"])
            nname = str(n["name"])
            ntype = str(n.get("type") or "image")
            data = n.get("data") or {}
            pos = data.get("position") or {"x": 0, "y": 0}
            size = data.get("size") or {}

            upstream_local_keys = [
                str(inp["sourceNodeKey"])
                for inp in (data.get("inputs") or [])
                if isinstance(inp, dict) and inp.get("sourceNodeKey")
            ]
            upstream_selectors: list[Any] = []
            for uk in upstream_local_keys:
                if uk in node_key_to_remote_id:
                    upstream_selectors.append({"id": node_key_to_remote_id[uk]})
                elif uk in local_by_key:
                    upstream_selectors.append({"name": str(local_by_key[uk]["name"])})

            node_payload: dict[str, Any] = {
                "name": nname,
                "type": ntype,
                "position": pos,
            }
            if ntype == "text":
                content_list = data.get("content") or []
                txt_val = "\n".join(str(x) for x in content_list) if isinstance(content_list, list) else str(content_list)
                node_payload["properties"] = {
                    "name": nname,
                    "position": pos,
                    "content": content_list if isinstance(content_list, list) else [txt_val],
                    "text": txt_val,
                    **({"width": int(size["width"]), "height": int(size["height"])} if "width" in size and "height" in size else {}),
                }
            else:
                model_info = data.get("model") or {}
                m_code = model_info.get("modelCode") if isinstance(model_info, dict) else str(model_info)
                m_mode = model_info.get("mode") if isinstance(model_info, dict) else None
                node_payload["generator"] = {
                    "model": m_code,
                    **({"mode": m_mode} if m_mode else {}),
                    "params": _canvas_params(m_code, data.get("params") or {}),
                }
                if upstream_selectors:
                    node_payload["inputs"] = {"add": upstream_selectors}

            n_res = mcp.call_tool(
                "canvas_node_create",
                {**_ctx(), "commandId": uuid7_str(), "input": {"node": node_payload}},
            )
            rid = _extract_id(n_res, "nodeId", "id", "node")
            if rid:
                node_key_to_remote_id[lkey] = rid
                node_name_to_remote_id[nname] = rid
            if upstream_local_keys and "inputs" in node_payload:
                for uk in upstream_local_keys:
                    wired_pairs.add((uk, lkey))

        # Ensure every edge in `edges` is explicitly connected if not already satisfied by `inputs.add`
        edge_count_verified = len(wired_pairs)
        for e in edges:
            src_k = str(e.get("source") or e.get("sourceNodeKey") or "")
            dst_k = str(e.get("target") or e.get("targetNodeKey") or "")
            if not src_k or not dst_k or (src_k, dst_k) in wired_pairs:
                continue
            src_sel: Any = (
                {"id": node_key_to_remote_id[src_k]}
                if src_k in node_key_to_remote_id
                else {"name": str(local_by_key[src_k]["name"])}
            )
            dst_sel: Any = (
                {"id": node_key_to_remote_id[dst_k]}
                if dst_k in node_key_to_remote_id
                else {"name": str(local_by_key[dst_k]["name"])}
            )
            mcp.call_tool(
                "canvas_edge_connect",
                {**_ctx(), "commandId": uuid7_str(), "input": {"source": src_sel, "target": dst_sel}},
            )
            wired_pairs.add((src_k, dst_k))
            edge_count_verified += 1

        # Create Stage 1-3 and Stage 4 execution groups
        group_map: dict[str, dict[str, Any]] = {}
        for grp in groups:
            gname = str(grp.get("name") or "")
            child_keys = grp.get("childNodeIds") or []
            member_sels: list[Any] = []
            for ck in child_keys:
                cks = str(ck)
                if cks in node_key_to_remote_id:
                    member_sels.append({"id": node_key_to_remote_id[cks]})
                elif cks in local_by_key:
                    member_sels.append({"name": str(local_by_key[cks]["name"])})
            if not gname or not member_sels:
                continue
            g_res = mcp.call_tool(
                "canvas_group_create",
                {**_ctx(), "commandId": uuid7_str(), "input": {"name": gname, "nodes": member_sels}},
            )
            gid = _extract_id(g_res, "groupId", "id", "group")
            group_map[gname] = {"remote_group_id": gid or None, "member_count": len(member_sels)}

        estimates: dict[str, Any] = {}
        if run_estimate:
            for gname, gmeta in group_map.items():
                gsel: Any = {"id": gmeta["remote_group_id"]} if gmeta.get("remote_group_id") else {"name": gname}
                try:
                    estimates[gname] = mcp.call_tool(
                        "canvas_group_estimate",
                        {**_ctx(), "billingScope": PERSONAL_BILLING, "selector": gsel},
                    )
                except Exception as exc:
                    estimates[gname] = {"note": mask_secret(str(exc))}

        binding = {
            "canvasId": canvas_id,
            "contextId": ctx_id,
            "name": title,
            "source_workflow": str(workflow_path.resolve()),
            "billingScope": PERSONAL_BILLING,
            "counts": {"nodes": len(ordered_nodes), "edges": edge_count_verified, "groups": len(group_map)},
            "node_key_map": node_key_to_remote_id,
            "node_name_map": node_name_to_remote_id,
            "groups": group_map,
            "estimates": estimates,
            "account_before": acct_before,
            "nle": wf.get("nle"),
        }
        bind_p = out_binding_path or workflow_path.with_suffix(".rh_binding.json")
        bind_p.parent.mkdir(parents=True, exist_ok=True)
        bind_p.write_text(json.dumps(binding, ensure_ascii=False, indent=2), encoding="utf-8")
        binding["binding_file"] = str(bind_p.resolve())
        return binding


def inspect_remote_workflow(canvas_id: str, token: str | None = None) -> dict[str, Any]:
    with RhCanvasMcpClient(bearer_token=token) as mcp:
        used = mcp.call_tool("canvas_project_use", {"id": canvas_id})
        ctx_id = _extract_id(used, "contextId", "context") or None
        ctx = {"canvasId": canvas_id, **({"contextId": ctx_id} if ctx_id else {})}
        meta = mcp.call_tool("canvas_get", ctx)
        nodes = mcp.call_tool(
            "canvas_node_list",
            {**ctx, "input": {"entity": "node", "include": ["params", "inputs", "outputs", "content"], "limit": 200}},
        )
        edges = mcp.call_tool("canvas_edge_list", {**ctx, "input": {"entity": "edge", "limit": 300}})
        groups = mcp.call_tool("canvas_group_list", {**ctx, "input": {"entity": "group", "limit": 50}})
        return {"canvasId": canvas_id, "contextId": ctx_id, "canvas": meta, "nodes": nodes, "edges": edges, "groups": groups}


def list_remote_canvases(keyword: str = "", page: int = 1, size: int = 20, token: str | None = None) -> dict[str, Any]:
    with RhCanvasMcpClient(bearer_token=token) as mcp:
        args: dict[str, Any] = {"space": "personal", "page": page, "size": size, "queryScope": "CANVAS"}
        if keyword.strip():
            args["keyword"] = keyword.strip()
        return mcp.call_tool("canvas_list", args)


def update_remote_node(
    canvas_id: str,
    node_selector: str,
    *,
    prompt: str | None = None,
    model_code: str | None = None,
    mode: str | None = None,
    params_patch: dict[str, Any] | None = None,
    new_name: str | None = None,
    text_content: str | None = None,
    token: str | None = None,
) -> dict[str, Any]:
    """Modify prompt, model, or parameters of a node on an existing RunningHub Canvas."""
    with RhCanvasMcpClient(bearer_token=token) as mcp:
        used = mcp.call_tool("canvas_project_use", {"id": canvas_id})
        ctx_id = _extract_id(used, "contextId", "context") or None
        ctx = {"canvasId": canvas_id, **({"contextId": ctx_id} if ctx_id else {})}

        sel = _selector(node_selector)
        merged_params: dict[str, Any] = {}
        cur_model: str | None = model_code
        cur_mode: str | None = mode

        if prompt is not None or params_patch is not None:
            existing = mcp.call_tool(
                "canvas_node_get",
                {**ctx, "input": {"entity": "node", "selector": sel, "include": ["params", "content"]}},
            )
            ex_data = _unwrap_data(existing)
            node_obj = ex_data.get("node") if isinstance(ex_data.get("node"), dict) else ex_data
            gen = (node_obj.get("generator") or (node_obj.get("data") or {}).get("generator") or {}) if isinstance(node_obj, dict) else {}
            old_params = (gen.get("params") or (node_obj.get("data") or {}).get("params") or {}) if isinstance(node_obj, dict) else {}
            if isinstance(old_params, dict):
                merged_params.update(old_params)
            if not cur_model and isinstance(gen, dict):
                m_val = gen.get("model")
                if isinstance(m_val, str):
                    cur_model = m_val
                elif isinstance(m_val, dict):
                    cur_model = str(m_val.get("modelCode") or m_val.get("id") or m_val.get("name") or "") or None
            if not cur_mode and isinstance(gen, dict) and isinstance(gen.get("mode"), str):
                cur_mode = gen["mode"]

        if params_patch:
            merged_params.update(params_patch)
        if prompt is not None:
            merged_params["prompt"] = prompt

        update_input: dict[str, Any] = {"selector": sel}
        if prompt is not None or params_patch is not None or cur_model is not None:
            gen_patch: dict[str, Any] = {}
            if cur_model:
                gen_patch["model"] = cur_model
            if cur_mode:
                gen_patch["mode"] = cur_mode
            if merged_params:
                gen_patch["params"] = _canvas_params(cur_model or "", merged_params)
            update_input["generator"] = gen_patch

        props: dict[str, Any] = {}
        if new_name:
            props["name"] = new_name
        if text_content is not None:
            props["text"] = text_content
            props["content"] = [text_content]
        if props:
            update_input["properties"] = props

        return mcp.call_tool("canvas_node_update", {**ctx, "commandId": uuid7_str(), "input": update_input})


def modify_remote_edge(
    canvas_id: str,
    source_selector: str,
    target_selector: str,
    *,
    disconnect: bool = False,
    token: str | None = None,
) -> dict[str, Any]:
    with RhCanvasMcpClient(bearer_token=token) as mcp:
        used = mcp.call_tool("canvas_project_use", {"id": canvas_id})
        ctx_id = _extract_id(used, "contextId", "context") or None
        ctx = {"canvasId": canvas_id, **({"contextId": ctx_id} if ctx_id else {})}
        tool_name = "canvas_edge_disconnect" if disconnect else "canvas_edge_connect"
        return mcp.call_tool(
            tool_name,
            {
                **ctx,
                "commandId": uuid7_str(),
                "input": {"source": _selector(source_selector), "target": _selector(target_selector)},
            },
        )


def _other_quality_name(name: str) -> str | None:
    """Only compiler-owned resolution suffixes may differ."""
    flash = re.fullmatch(r"(04_镜头[0-9]{2}_视频_Flash)(720p|480p)", name)
    if flash:
        return flash[1] + ("480p" if flash[2] == "720p" else "720p")
    board = re.fullmatch(r"(02[A-Z]_第[1-9][0-9]*组六宫格分镜母板_)(4K|2K)", name)
    if board:
        return board[1] + ("2K" if board[2] == "4K" else "4K")
    start = re.fullmatch(r"(03_镜头[0-9]{2}_首帧_)(2K|1K)", name)
    if start:
        return start[1] + ("1K" if start[2] == "2K" else "2K")
    return None


def _bound_sync_ids(canvas_id: str, nodes: list[dict[str, Any]], path: Path) -> dict[str, str]:
    """同步前一次核对所有节点，兼容切换回原档。"""
    try:
        binding = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise RhPlatformError("INVALID_BINDING", f"无法读取画布绑定文件 {path}。") from exc
    bound_canvas = binding.get("canvasId") if isinstance(binding, dict) else None
    if type(bound_canvas) not in (str, int) or not str(bound_canvas).strip() or str(bound_canvas) != str(canvas_id):
        raise RhPlatformError("BINDING_MISMATCH", "绑定文件缺少画布 ID 或与目标画布不符。")

    def read_map(field: str) -> dict[str, str]:
        values = binding.get(field, {})
        if not isinstance(values, dict) or any(
                not key.strip() or type(value) not in (str, int) or not str(value).strip()
                for key, value in values.items()):
            raise RhPlatformError("INVALID_BINDING", f"绑定文件的 {field} 无效。")
        result = {key: str(value).strip() for key, value in values.items()}
        if len(set(result.values())) != len(result):
            raise RhPlatformError("INVALID_BINDING", f"绑定文件的 {field} 存在重复节点 ID。")
        return result

    by_key, by_name = read_map("node_key_map"), read_map("node_name_map")
    previous_names = {rid: name for name, rid in by_name.items()}
    targets: dict[str, str] = {}
    used = set()
    for node in nodes:
        name = str(node.get("name") or "")
        key = str(node.get("nodeKey") or "")
        alias = _other_quality_name(name)
        matches = {by_key.get(key), by_name.get(name), by_name.get(alias) if alias else None} - {None}
        if not name or len(matches) != 1:
            raise RhPlatformError("INVALID_BINDING", f"节点 {name} 的画布绑定缺失或存在冲突。")
        rid = matches.pop()
        if name in targets or rid in used or previous_names.get(rid, name) not in (name, alias):
            raise RhPlatformError("INVALID_BINDING", f"节点 {name} 与原画布绑定不一致。")
        targets[name] = rid
        used.add(rid)
    return targets


def sync_local_workflow_to_canvas(
    canvas_id: str,
    workflow_path: Path,
    *,
    binding_path: Path | None = None,
    token: str | None = None,
) -> dict[str, Any]:
    """Patch all nodes on an existing RunningHub Canvas from an updated local `workflow.json`."""
    wf = json.loads(workflow_path.read_text(encoding="utf-8"))
    _validate_pure_0to1_before_cloud(wf)

    nodes = sorted(wf.get("nodes") or [], key=lambda x: str(x.get("name") or ""))
    if binding_path is None:
        sibling = workflow_path.with_suffix(".rh_binding.json")
        if sibling.exists():
            binding_path = sibling
    name_to_id = _bound_sync_ids(canvas_id, nodes, binding_path) if binding_path is not None else {}

    updated_nodes: list[str] = []
    with RhCanvasMcpClient(bearer_token=token) as mcp:
        used = mcp.call_tool("canvas_project_use", {"id": canvas_id})
        ctx_id = _extract_id(used, "contextId", "context") or None
        ctx = {"canvasId": canvas_id, **({"contextId": ctx_id} if ctx_id else {})}

        for n in nodes:
            nname = str(n.get("name") or "")
            ntype = str(n.get("type") or "")
            data = n.get("data") or {}
            sel: Any = {"id": name_to_id[nname]} if nname in name_to_id else {"name": nname}
            upd_in: dict[str, Any] = {"selector": sel}
            if ntype == "text":
                clist = data.get("content") or []
                tval = "\n".join(str(x) for x in clist) if isinstance(clist, list) else str(clist)
                upd_in["properties"] = {"content": clist if isinstance(clist, list) else [tval], "text": tval}
            else:
                minfo = data.get("model") or {}
                mcode = minfo.get("modelCode") if isinstance(minfo, dict) else str(minfo)
                mmode = minfo.get("mode") if isinstance(minfo, dict) else None
                upd_in["generator"] = {
                    "model": mcode,
                    **({"mode": mmode} if mmode else {}),
                    "params": _canvas_params(mcode, data.get("params") or {}),
                }
                # 绑定中记录的是创建时的名称，切换后同步更新显示名称。
                if nname in name_to_id and _other_quality_name(nname):
                    upd_in["properties"] = {"name": nname}
            mcp.call_tool("canvas_node_update", {**ctx, "commandId": uuid7_str(), "input": upd_in})
            updated_nodes.append(nname)

    return {"canvasId": canvas_id, "synced_node_count": len(updated_nodes), "updated_nodes": updated_nodes}


# ==============================================================================
# 3. 基于 RH WORKFLOW 生成内容、下载内容与 1.0x 成片总装
# ==============================================================================

def _resolve_stage_groups(mcp: RhCanvasMcpClient, ctx: dict[str, Any]) -> dict[str, Any]:
    g_resp = mcp.call_tool("canvas_group_list", {**ctx, "input": {"entity": "group", "limit": 50}})
    raw_groups = _unwrap_data(g_resp).get("groups") or _unwrap_data(g_resp).get("items") or _unwrap_data(g_resp).get("list") or []
    stage13_sel: Any = None
    stage4_sel: Any = None
    for g in raw_groups if isinstance(raw_groups, list) else []:
        if not isinstance(g, dict):
            continue
        gname = str(g.get("name") or "")
        gid = str(g.get("id") or g.get("groupId") or g.get("groupNodeKey") or "")
        sel = {"id": gid} if gid else {"name": gname}
        if "Stage1-3" in gname or "视觉锚点" in gname:
            stage13_sel = sel
        elif "Stage4" in gname or "视频组" in gname or "音画" in gname:
            stage4_sel = sel
    return {
        "stage1_3": stage13_sel or {"name": "🚀 Stage1-3_一键运行全片纯内生视觉锚点组"},
        "stage4": stage4_sel or {"name": "🎬 Stage4"},
        "raw_groups": raw_groups,
    }


def estimate_remote_workflow(canvas_id: str, target: str = "all", token: str | None = None) -> dict[str, Any]:
    with RhCanvasMcpClient(bearer_token=token) as mcp:
        used = mcp.call_tool("canvas_project_use", {"id": canvas_id})
        ctx_id = _extract_id(used, "contextId", "context") or None
        ctx = {"canvasId": canvas_id, **({"contextId": ctx_id} if ctx_id else {})}
        acct = mcp.call_tool("canvas_account", {})
        groups = _resolve_stage_groups(mcp, ctx)

        if target == "stage1-3":
            est = mcp.call_tool("canvas_group_estimate", {**ctx, "billingScope": PERSONAL_BILLING, "selector": groups["stage1_3"]})
            return {"canvasId": canvas_id, "target": target, "estimate": est, "account": acct}
        if target == "stage4":
            est = mcp.call_tool("canvas_group_estimate", {**ctx, "billingScope": PERSONAL_BILLING, "selector": groups["stage4"]})
            return {"canvasId": canvas_id, "target": target, "estimate": est, "account": acct}
        if target == "all":
            out: dict[str, Any] = {}
            for label, gsel in (("stage1_3", groups["stage1_3"]), ("stage4", groups["stage4"])):
                try:
                    out[label] = mcp.call_tool("canvas_group_estimate", {**ctx, "billingScope": PERSONAL_BILLING, "selector": gsel})
                except Exception as exc:
                    out[label] = {"note": mask_secret(str(exc))}
            return {"canvasId": canvas_id, "target": "all", "estimates": out, "account": acct}

        est = mcp.call_tool("canvas_node_estimate", {**ctx, "billingScope": PERSONAL_BILLING, "selector": _selector(target)})
        return {"canvasId": canvas_id, "target": target, "estimate": est, "account": acct}


def poll_canvas_task(
    mcp: RhCanvasMcpClient,
    task_id: str,
    *,
    poll_interval_sec: int = 6,
    max_wait_sec: int = 1800,
) -> dict[str, Any]:
    elapsed = 0
    while elapsed <= max_wait_sec:
        res = mcp.call_tool("canvas_task_get", {"taskId": task_id})
        data = _unwrap_data(res)
        status = str(data.get("status") or res.get("status") or "").upper()
        print(f"[RunningHub Task {task_id}] +{elapsed}s status={status or 'RUNNING'}", file=sys.stderr, flush=True)
        if status in ("SUCCESS", "SUCCEEDED", "COMPLETED", "DONE"):
            return res
        if status in ("FAILED", "ERROR", "CANCELLED", "CANCELED"):
            err_msg = res.get("errorMessage") or data.get("errorMessage") or json.dumps(res, ensure_ascii=False)[:600]
            raise RhPlatformError("CANVAS_TASK_FAILED", f"画布生成任务 {task_id} 失败: {err_msg}", details=res)
        time.sleep(max(2, poll_interval_sec))
        elapsed += max(2, poll_interval_sec)
    raise RhPlatformError("CANVAS_TASK_TIMEOUT", f"画布任务 {task_id} 超过 {max_wait_sec}s 仍未完成。")


def run_remote_workflow(
    canvas_id: str,
    *,
    target: str = "all",
    wait: bool = True,
    poll_interval_sec: int = 6,
    max_wait_sec: int = 1800,
    download_dir: Path | None = None,
    token: str | None = None,
) -> dict[str, Any]:
    """Trigger Stage 1-3, Stage 4, full workflow, or single node on RunningHub Canvas (`billingScope=personal`)."""
    with RhCanvasMcpClient(bearer_token=token) as mcp:
        acct_before = mcp.call_tool("canvas_account", {})
        used = mcp.call_tool("canvas_project_use", {"id": canvas_id})
        ctx_id = _extract_id(used, "contextId", "context") or None
        ctx = {"canvasId": canvas_id, **({"contextId": ctx_id} if ctx_id else {})}
        groups = _resolve_stage_groups(mcp, ctx)

        def _run_group(gsel: Any, stage_label: str) -> dict[str, Any]:
            req_id = uuid7_str()
            submitted = mcp.call_tool(
                "canvas_group_run",
                {**ctx, "billingScope": PERSONAL_BILLING, "runRequestId": req_id, "selector": gsel},
            )
            tid = _extract_id(submitted, "taskId", "id", "task")
            info: dict[str, Any] = {"stage": stage_label, "runRequestId": req_id, "taskId": tid, "submitted": submitted}
            if wait and tid:
                info["final_task"] = poll_canvas_task(mcp, tid, poll_interval_sec=poll_interval_sec, max_wait_sec=max_wait_sec)
            return info

        runs: list[dict[str, Any]] = []
        if target == "stage1-3":
            runs.append(_run_group(groups["stage1_3"], "stage1-3"))
        elif target == "stage4":
            runs.append(_run_group(groups["stage4"], "stage4"))
        elif target == "all":
            if not wait:
                raise RhPlatformError("WAIT_REQUIRED_FOR_ALL", "`--target all` 需先等待 Stage 1-3 首帧完成再启动 Stage 4，请开启 `--wait`（默认开启）。")
            runs.append(_run_group(groups["stage1_3"], "stage1-3"))
            runs.append(_run_group(groups["stage4"], "stage4"))
        else:
            req_id = uuid7_str()
            submitted = mcp.call_tool(
                "canvas_node_run",
                {**ctx, "billingScope": PERSONAL_BILLING, "runRequestId": req_id, "selector": _selector(target)},
            )
            tid = _extract_id(submitted, "taskId", "id", "task")
            step: dict[str, Any] = {"stage": target, "runRequestId": req_id, "taskId": tid, "submitted": submitted}
            if wait and tid:
                step["final_task"] = poll_canvas_task(mcp, tid, poll_interval_sec=poll_interval_sec, max_wait_sec=max_wait_sec)
            runs.append(step)

        acct_after = mcp.call_tool("canvas_account", {})

    result: dict[str, Any] = {
        "canvasId": canvas_id,
        "billingScope": PERSONAL_BILLING,
        "runs": runs,
        "account_before": acct_before,
        "account_after": acct_after,
    }
    if download_dir and wait:
        result["downloaded"] = download_remote_outputs(canvas_id, download_dir, stage="all", token=token)
    return result


def download_remote_outputs(
    canvas_id: str,
    out_dir: Path,
    *,
    stage: str = "all",
    token: str | None = None,
) -> dict[str, Any]:
    """Download all generated images and native-audio video clips from a RunningHub Canvas."""
    out_dir.mkdir(parents=True, exist_ok=True)
    img_dir = out_dir / "images"
    vid_dir = out_dir / "raw_clips"
    if stage in ("all", "images"):
        img_dir.mkdir(parents=True, exist_ok=True)
    if stage in ("all", "videos"):
        vid_dir.mkdir(parents=True, exist_ok=True)

    saved_images: dict[str, str] = {}
    saved_videos: dict[str, str] = {}
    missing_nodes: list[str] = []

    with RhCanvasMcpClient(bearer_token=token) as mcp:
        used = mcp.call_tool("canvas_project_use", {"id": canvas_id})
        ctx_id = _extract_id(used, "contextId", "context") or None
        ctx = {"canvasId": canvas_id, **({"contextId": ctx_id} if ctx_id else {})}
        n_resp = mcp.call_tool(
            "canvas_node_list",
            {**ctx, "input": {"entity": "node", "include": ["outputs", "content"], "limit": 200}},
        )
        raw_nodes = _unwrap_data(n_resp).get("nodes") or _unwrap_data(n_resp).get("items") or _unwrap_data(n_resp).get("list") or []

        for n in sorted(raw_nodes if isinstance(raw_nodes, list) else [], key=lambda x: str((x or {}).get("name") or "")):
            if not isinstance(n, dict):
                continue
            nname = str(n.get("name") or "")
            ntype = str(n.get("type") or "").lower().removeprefix("rh-")
            nid = str(n.get("id") or n.get("nodeId") or n.get("nodeKey") or "")
            if ntype not in ("image", "video"):
                continue
            if stage == "images" and ntype != "image":
                continue
            if stage == "videos" and ntype != "video":
                continue

            sel: Any = {"id": nid} if nid else {"name": nname}
            urls = _extract_urls_recursive(n.get("outputs") or (n.get("data") or {}).get("outputs"))
            if not urls:
                try:
                    o_resp = mcp.call_tool("canvas_node_outputs", {**ctx, "selector": sel})
                    urls = _extract_urls_recursive(o_resp)
                except Exception:
                    pass
            if not urls:
                try:
                    d_resp = mcp.call_tool("canvas_media_download", {**ctx, "node": sel})
                    urls = _extract_urls_recursive(d_resp)
                except Exception:
                    pass

            if not urls:
                missing_nodes.append(nname or nid)
                continue

            url = urls[0]
            clean_slug = re.sub(r"[^0-9A-Za-z_\u4e00-\u9fff-]+", "_", nname or nid).strip("_")
            if ntype == "video":
                m_shot = re.search(r"镜头(\d+)", nname)
                clip_key = f"shot_{int(m_shot.group(1)):02d}" if m_shot else clean_slug
                ext = Path(url.split("?", 1)[0]).suffix or ".mp4"
                dest = vid_dir / f"{clip_key}{ext}"
                download_url_to_file(url, dest)
                saved_videos[clip_key] = str(dest.resolve())
            else:
                ext = Path(url.split("?", 1)[0]).suffix or ".png"
                dest = img_dir / f"{clean_slug}{ext}"
                download_url_to_file(url, dest)
                saved_images[nname or nid] = str(dest.resolve())

    manifest = {
        "canvasId": canvas_id,
        "output_dir": str(out_dir.resolve()),
        "image_count": len(saved_images),
        "video_count": len(saved_videos),
        "images": saved_images,
        "videos": saved_videos,
        "nodes_without_output": missing_nodes,
    }
    manifest_p = out_dir / "download_manifest.json"
    manifest_p.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    manifest["manifest_file"] = str(manifest_p.resolve())
    return manifest


def _find_best_action_window_sec(clip_path: Path, target_dur_sec: float) -> float:
    """Select contiguous `target_dur_sec` window with strongest motion energy via OpenCV (graceful 0.0 fallback)."""
    try:
        import cv2
        import numpy as np
    except ImportError:
        return 0.0

    cap = cv2.VideoCapture(str(clip_path))
    fps = float(cap.get(cv2.CAP_PROP_FPS) or 30.0)
    if fps <= 1.0:
        fps = 30.0
    energies: list[float] = []
    prev_g = None
    while True:
        ok, frm = cap.read()
        if not ok:
            break
        small = cv2.resize(cv2.cvtColor(frm, cv2.COLOR_BGR2GRAY), (90, 160)).astype(np.float32)
        energies.append(float(np.mean(np.abs(small - prev_g))) if prev_g is not None else 0.0)
        prev_g = small
    cap.release()

    total_dur = len(energies) / fps
    if total_dur <= target_dur_sec + 0.12:
        return 0.0
    win_frames = max(1, int(round(target_dur_sec * fps)))
    arr = np.array(energies, dtype=np.float32)
    csum = np.concatenate([[0.0], np.cumsum(arr)])
    best_i, best_v = 0, -1.0
    for start_i in range(0, max(1, len(arr) - win_frames + 1)):
        v = float(csum[start_i + win_frames] - csum[start_i])
        if v > best_v:
            best_v, best_i = v, start_i
    return round(max(0.0, min(best_i / fps, total_dur - target_dur_sec - 0.02)), 3)


def assemble_final_mp4(
    workflow_path: Path,
    clips_dir: Path,
    out_mp4_path: Path,
    *,
    smart_trim: bool = False,
) -> dict[str, Any]:
    """
    Assemble downloaded Stage 4 clips into a finished 1080x1920 30fps `1.0x` MP4 following the Maoziqi spec:
    - Exact `nle.framesPerShot` per shot at 30 fps (`1.0x` native speed, default start at 0.0s as staged from first frame)
    - 8 ms audio micro-fade at each cut boundary
    - EBU R128 loudness measurement (`I` LUFS, `TP` dBTP) + single fixed linear gain `min(-18.0 - I, -1.0 - TP)` dB
    """
    if not Path(FFMPEG_BIN).exists() or not Path(FFPROBE_BIN).exists():
        raise RhPlatformError("FFMPEG_MISSING", "未检测到 `ffmpeg` / `ffprobe`，请先通过 `brew install ffmpeg` 或 `apt install ffmpeg` 安装。")

    wf = json.loads(workflow_path.read_text(encoding="utf-8"))
    frames_per_shot: list[int] = [int(x) for x in (wf.get("nle") or {}).get("framesPerShot") or []]
    if not frames_per_shot:
        raise RhPlatformError("INVALID_WORKFLOW_NLE", f"{workflow_path} 缺少有效的 `nle.framesPerShot`。")

    clip_files: list[Path] = []
    for idx in range(1, len(frames_per_shot) + 1):
        candidates = sorted(clips_dir.glob(f"shot_{idx:02d}.*")) + sorted(clips_dir.glob(f"*镜头{idx:02d}*.mp4"))
        if not candidates:
            raise RhPlatformError("MISSING_SHOT_CLIP", f"在 {clips_dir} 中未找到第 {idx:02d} 镜视频文件（期望 `shot_{idx:02d}.mp4`）。")
        clip_files.append(candidates[0])

    ff_inputs: list[str] = []
    filter_parts: list[str] = []
    concat_pairs: list[str] = []
    cut_sheet: list[dict[str, Any]] = []

    for idx, (clip_p, keep_frames) in enumerate(zip(clip_files, frames_per_shot)):
        probe_out = json.loads(
            subprocess.check_output(
                [FFPROBE_BIN, "-v", "error", "-show_entries", "stream=codec_type,width,height,duration:format=duration", "-of", "json", str(clip_p)],
                text=True,
            )
        )
        streams = probe_out.get("streams") or []
        v_st = next((s for s in streams if s.get("codec_type") == "video"), {})
        has_audio = any(s.get("codec_type") == "audio" for s in streams)
        w = int(v_st.get("width") or 1080)
        h = int(v_st.get("height") or 1920)
        dur_s = round(keep_frames / 30.0, 4)
        in_s = _find_best_action_window_sec(clip_p, dur_s) if smart_trim else 0.0
        out_s = round(in_s + dur_s, 4)
        fade_out_st = max(0.008, dur_s - 0.008)

        ff_inputs += ["-i", str(clip_p)]
        scale_expr = "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,setsar=1"
        filter_parts.append(
            f"[{idx}:v]fps=30,trim=start={in_s:.4f}:end={out_s:.4f},setpts=PTS-STARTPTS,{scale_expr},format=yuv420p[v{idx}]"
        )
        if has_audio:
            filter_parts.append(
                f"[{idx}:a]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,"
                f"atrim=start={in_s:.4f}:end={out_s:.4f},asetpts=PTS-STARTPTS,"
                f"afade=t=in:st=0:d=0.008,afade=t=out:st={fade_out_st:.4f}:d=0.008[a{idx}]"
            )
        else:
            filter_parts.append(f"anullsrc=r=48000:cl=stereo,atrim=0:{dur_s:.4f},asetpts=PTS-STARTPTS[a{idx}]")
        concat_pairs.append(f"[v{idx}][a{idx}]")
        cut_sheet.append({"shot": idx + 1, "file": str(clip_p), "in_sec": in_s, "keep_frames": keep_frames, "source_size": [w, h]})

    total_frames = sum(frames_per_shot)
    filter_parts.append("".join(concat_pairs) + f"concat=n={len(frames_per_shot)}:v=1:a=1[vcat][acat]")
    out_mp4_path.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.NamedTemporaryFile(suffix=".mp4", delete=False) as tf:
        tmp_concat = Path(tf.name)
    try:
        subprocess.run(
            [
                FFMPEG_BIN, "-y", *ff_inputs, "-filter_complex", ";".join(filter_parts),
                "-map", "[vcat]", "-map", "[acat]", "-frames:v", str(total_frames), "-r", "30",
                "-c:v", "libx264", "-preset", "medium", "-crf", "17", "-pix_fmt", "yuv420p",
                "-c:a", "pcm_s16le", "-ar", "48000", "-ac", "2", str(tmp_concat),
            ],
            check=True, capture_output=True, text=True,
        )
        ebur = subprocess.run(
            [FFMPEG_BIN, "-nostats", "-i", str(tmp_concat), "-af", "ebur128=peak=true:framelog=quiet", "-f", "null", "-"],
            capture_output=True, text=True,
        )
        m_i = re.findall(r"I:\s*(-?\d+(?:\.\d+)?)\s*LUFS", ebur.stderr)
        m_tp = re.findall(r"Peak:\s*(-?\d+(?:\.\d+)?)\s*dBFS", ebur.stderr)
        measured_i = float(m_i[-1]) if m_i else -18.0
        measured_tp = float(m_tp[-1]) if m_tp else -1.0
        fixed_gain_db = round(min(-18.0 - measured_i, -1.0 - measured_tp), 3)

        subprocess.run(
            [
                FFMPEG_BIN, "-y", "-i", str(tmp_concat), "-c:v", "copy",
                "-af", f"volume={fixed_gain_db:+.3f}dB",
                "-c:a", "aac", "-ar", "48000", "-ac", "2", "-b:a", "192k", str(out_mp4_path),
            ],
            check=True, capture_output=True, text=True,
        )
    finally:
        tmp_concat.unlink(missing_ok=True)

    return {
        "output_mp4": str(out_mp4_path.resolve()),
        "shot_count": len(frames_per_shot),
        "total_frames_30fps": total_frames,
        "duration_sec": round(total_frames / 30.0, 3),
        "measured_lufs_before": measured_i,
        "measured_true_peak_dbtp_before": measured_tp,
        "applied_fixed_gain_db": fixed_gain_db,
        "cut_sheet": cut_sheet,
    }


# ==============================================================================
# 4. CLI ENTRYPOINT
# ==============================================================================

def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="RunningHub (rhTV) 外部解耦平台工具集 — 鉴权 / 画布创建修改 / 生成下载与原速总装")
    sub = p.add_subparsers(dest="domain", required=True)

    # --- Domain 1: auth ---
    p_auth = sub.add_parser("auth", help="RunningHub 鉴权与 Agent MCP 注册")
    auth_sub = p_auth.add_subparsers(dest="auth_cmd", required=True)

    p_login = auth_sub.add_parser("login", help="通过 OAuth 2.1 PKCE 登录 RunningHub (rhTV) 画布服务")
    p_login.add_argument("--manual", action="store_true", help="无头服务器模式：打印授权链接并粘贴回调 URL/code")
    p_login.add_argument("--code-or-url", default=None, help="配合 --manual 直接传入已获取的回调 URL 或 code")
    p_login.add_argument("--no-browser", action="store_true", help="仅启动本地回调监听并打印授权 URL，不自动弹窗")
    p_login.add_argument("--timeout", type=int, default=300)

    p_stoken = auth_sub.add_parser("set-token", help="直接写入已获取的 RunningHub 画布 OAuth Bearer Token")
    p_stoken.add_argument("--token", required=True)

    p_skey = auth_sub.add_parser("set-key", help="保存并验证 RunningHub OpenAPI Key")
    p_skey.add_argument("--api-key", required=True)

    auth_sub.add_parser("status", help="零消耗检查 RunningHub 画布个人积分与 OpenAPI 账户状态")

    p_mcp = auth_sub.add_parser("setup-mcp", help="一键为 Codex / Antigravity / Claude Code 配置 RunningHub MCP")
    p_mcp.add_argument("--client", choices=["all", "codex", "agy", "claude"], default="all")
    p_mcp.add_argument("--mode", choices=["both", "remote", "local"], default="both")

    p_logout = auth_sub.add_parser("logout", help="清除本地缓存的 RunningHub 鉴权凭据")
    p_logout.add_argument("--clear-openapi-key", action="store_true")

    # --- Domain 2: workflow ---
    p_wf = sub.add_parser("workflow", help="在 RunningHub 上创建、查看、修改和同步 Workflow 画布")
    wf_sub = p_wf.add_subparsers(dest="wf_cmd", required=True)

    p_wcreate = wf_sub.add_parser("create", help="从本地编译的 workflow.json 在 RunningHub 新建完整四阶段画布（0 生成扣费）")
    p_wcreate.add_argument("--file", type=Path, required=True, help="本地编译好的 workflow.json 路径")
    p_wcreate.add_argument("--name", default=None, help="自定义线上画布名称")
    p_wcreate.add_argument("--estimate", action="store_true", default=True, help="创建后执行零扣费积分预检")
    p_wcreate.add_argument("--no-estimate", dest="estimate", action="store_false")
    p_wcreate.add_argument("--allow-custom-pet-upload", action="store_true")
    p_wcreate.add_argument("--out-binding", type=Path, default=None)

    p_wlist = wf_sub.add_parser("list", help="列出当前账号个人空间下的 RunningHub 画布")
    p_wlist.add_argument("--keyword", default="")
    p_wlist.add_argument("--page", type=int, default=1)
    p_wlist.add_argument("--size", type=int, default=20)

    p_winsp = wf_sub.add_parser("inspect", help="查看线上 RunningHub 画布完整节点、连线与分组拓扑")
    p_winsp.add_argument("--canvas", required=True, help="线上 canvasId")

    p_wexp = wf_sub.add_parser("export", help="将线上 RunningHub 画布完整拓扑导出为本地 JSON")
    p_wexp.add_argument("--canvas", required=True)
    p_wexp.add_argument("--out", type=Path, required=True)

    p_wupd = wf_sub.add_parser("update-node", help="修改线上画布指定节点的提示词、模型或参数")
    p_wupd.add_argument("--canvas", required=True)
    p_wupd.add_argument("--node", required=True, help="节点名称（如 `03_镜头01_首帧_2K`）或远端 nodeId")
    p_wupd.add_argument("--prompt", default=None)
    p_wupd.add_argument("--model", default=None)
    p_wupd.add_argument("--mode", default=None)
    p_wupd.add_argument("--params-json", default=None, help="JSON 字符串格式的参数补丁")
    p_wupd.add_argument("--rename", default=None)
    p_wupd.add_argument("--text", default=None, help="文本说明节点的新文本内容")

    p_wconn = wf_sub.add_parser("connect", help="在线上画布新增连线")
    p_wconn.add_argument("--canvas", required=True)
    p_wconn.add_argument("--source", required=True)
    p_wconn.add_argument("--target", required=True)

    p_wdisc = wf_sub.add_parser("disconnect", help="在线上画布断开连线")
    p_wdisc.add_argument("--canvas", required=True)
    p_wdisc.add_argument("--source", required=True)
    p_wdisc.add_argument("--target", required=True)

    p_wsync = wf_sub.add_parser("sync", help="将本地修改并重编译后的 workflow.json 批量同步到已有线上画布")
    p_wsync.add_argument("--canvas", required=True)
    p_wsync.add_argument("--file", type=Path, required=True)
    p_wsync.add_argument("--binding", type=Path, default=None)

    # --- Domain 3: generate / download / assemble ---
    p_gen = sub.add_parser("generate", help="本地预算试算、线上积分预检、分阶段生成与轮询")
    gen_sub = p_gen.add_subparsers(dest="gen_cmd", required=True)

    p_budget = gen_sub.add_parser("budget", help="离线试算本地工作流，不登录、不提交")
    p_budget.add_argument("--file", type=Path, required=True, help="已编译的 workflow.json")
    p_budget.add_argument("--shots", type=int, nargs="+", help="仅计算指定镜号，默认为全部")
    p_budget.add_argument("--flash-480p", type=int, nargs="+", help="将指定 Flash 镜头按 480p 对比试算")
    p_budget.add_argument("--image-points", type=int, help="这次需计入的图片积分总额，复用全部图片时可填 0")
    p_budget.add_argument("--max-points", type=int, help="仅作预算对照，不限制线上消费")
    p_budget.add_argument("--flash-per-million", type=int, default=FLASH_RATE, help="Flash 每百万 Token 对应积分")
    p_budget.add_argument("--wan-per-second", type=int, default=WAN_RATE, help="Wan 1080p 每秒积分")
    p_budget.add_argument("--wan-480p-per-second", type=int, default=WAN_480P_RATE, help="Wan 480p 每秒积分，独立于 1080p")

    p_est = gen_sub.add_parser("estimate", help="零扣费预估画布运行所需个人积分")
    p_est.add_argument("--canvas", required=True)
    p_est.add_argument("--target", default="all", help="`all`、`stage1-3`、`stage4` 或具体节点名称/ID")

    p_run = gen_sub.add_parser("run", help="运行线上画布（默认锁定个人积分 billingScope=personal）并可选自动等待与下载")
    p_run.add_argument("--canvas", required=True)
    p_run.add_argument("--target", default="all", help="`all`（先跑 Stage1-3 再跑 Stage4）、`stage1-3`、`stage4` 或具体节点名/ID")
    p_run.add_argument("--wait", action="store_true", default=True)
    p_run.add_argument("--no-wait", dest="wait", action="store_false")
    p_run.add_argument("--poll-interval", type=int, default=6)
    p_run.add_argument("--max-wait", type=int, default=1800)
    p_run.add_argument("--download-dir", type=Path, default=None, help="完成后自动下载全部生成图片与视频到此目录")

    p_poll = gen_sub.add_parser("poll", help="轮询单个 RunningHub 画布生成任务直至完成")
    p_poll.add_argument("--task-id", required=True)
    p_poll.add_argument("--poll-interval", type=int, default=6)
    p_poll.add_argument("--max-wait", type=int, default=1800)

    p_dl = sub.add_parser("download", help="从线上 RunningHub 画布下载所有已生成的首帧图片与有声视频分镜")
    p_dl.add_argument("--canvas", required=True)
    p_dl.add_argument("--out-dir", type=Path, required=True)
    p_dl.add_argument("--stage", choices=["all", "images", "videos"], default="all")

    p_asm = sub.add_parser("assemble", help="将下载的分镜视频按 workflow.json 帧表执行 1.0x 原速硬切与 -18 LUFS 响度总装")
    p_asm.add_argument("--workflow", type=Path, required=True)
    p_asm.add_argument("--clips-dir", type=Path, required=True)
    p_asm.add_argument("--out", type=Path, required=True)
    p_asm.add_argument("--smart-trim", action="store_true", help="启用运动能量窗口优选切入点（默认从 0.0s 首帧锚点起切）")

    return p


def main(argv: list[str] | None = None) -> None:
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        if args.domain == "auth":
            if args.auth_cmd == "login":
                tok = perform_oauth_pkce_login(
                    open_browser=not args.no_browser,
                    manual=args.manual,
                    manual_code_or_url=args.code_or_url,
                    callback_timeout_sec=args.timeout,
                )
                status = auth_status(token=str(tok.get("access_token") or ""))
                print(json.dumps({"login": "SUCCESS", "token_saved_to": str(oauth_token_path()), "status": status}, ensure_ascii=False, indent=2))
            elif args.auth_cmd == "set-token":
                p = save_oauth_record({"access_token": args.token.strip(), "token_type": "Bearer"})
                print(json.dumps({"saved": str(p), "status": auth_status()}, ensure_ascii=False, indent=2))
            elif args.auth_cmd == "set-key":
                p = save_openapi_key(args.api_key)
                print(json.dumps({"saved": str(p), "openapi_status": check_openapi_account()}, ensure_ascii=False, indent=2))
            elif args.auth_cmd == "status":
                print(json.dumps(auth_status(), ensure_ascii=False, indent=2))
            elif args.auth_cmd == "setup-mcp":
                report = setup_agent_mcp(args.client, args.mode)
                print(json.dumps(report, ensure_ascii=False, indent=2))
                if any("error" in entry for entry in report.values()) or not any(
                    entry.get("actions") for entry in report.values()
                ):
                    sys.exit(1)
            elif args.auth_cmd == "logout":
                removed = []
                if oauth_token_path().exists():
                    oauth_token_path().unlink()
                    removed.append(str(oauth_token_path()))
                if args.clear_openapi_key and openapi_config_path().exists():
                    openapi_config_path().unlink()
                    removed.append(str(openapi_config_path()))
                print(json.dumps({"logged_out": True, "removed_files": removed}, ensure_ascii=False, indent=2))

        elif args.domain == "workflow":
            if args.wf_cmd == "create":
                out = create_remote_workflow_from_json(
                    args.file.resolve(),
                    canvas_name=args.name,
                    run_estimate=args.estimate,
                    allow_custom_pet_upload=args.allow_custom_pet_upload,
                    out_binding_path=args.out_binding.resolve() if args.out_binding else None,
                )
                print(json.dumps(out, ensure_ascii=False, indent=2))
            elif args.wf_cmd == "list":
                print(json.dumps(list_remote_canvases(args.keyword, args.page, args.size), ensure_ascii=False, indent=2))
            elif args.wf_cmd == "inspect":
                print(json.dumps(inspect_remote_workflow(args.canvas), ensure_ascii=False, indent=2))
            elif args.wf_cmd == "export":
                doc = inspect_remote_workflow(args.canvas)
                args.out.parent.mkdir(parents=True, exist_ok=True)
                args.out.write_text(json.dumps(doc, ensure_ascii=False, indent=2), encoding="utf-8")
                print(json.dumps({"exported": str(args.out.resolve()), "canvasId": args.canvas}, ensure_ascii=False, indent=2))
            elif args.wf_cmd == "update-node":
                patch_obj = json.loads(args.params_json) if args.params_json else None
                out = update_remote_node(
                    args.canvas,
                    args.node,
                    prompt=args.prompt,
                    model_code=args.model,
                    mode=args.mode,
                    params_patch=patch_obj,
                    new_name=args.rename,
                    text_content=args.text,
                )
                print(json.dumps(out, ensure_ascii=False, indent=2))
            elif args.wf_cmd in ("connect", "disconnect"):
                out = modify_remote_edge(args.canvas, args.source, args.target, disconnect=(args.wf_cmd == "disconnect"))
                print(json.dumps(out, ensure_ascii=False, indent=2))
            elif args.wf_cmd == "sync":
                out = sync_local_workflow_to_canvas(
                    args.canvas,
                    args.file.resolve(),
                    binding_path=args.binding.resolve() if args.binding else None,
                )
                print(json.dumps(out, ensure_ascii=False, indent=2))

        elif args.domain == "generate":
            if args.gen_cmd == "budget":
                try:
                    result = workflow_budget(
                        args.file, shots=args.shots, flash_480p=args.flash_480p,
                        image_points=args.image_points, max_points=args.max_points,
                        flash_per_million=args.flash_per_million, wan_per_second=args.wan_per_second,
                        wan_480p_per_second=args.wan_480p_per_second,
                    )
                except (OSError, ValueError) as exc:
                    raise RhPlatformError("INVALID_BUDGET", str(exc)) from exc
                print(json.dumps(result, ensure_ascii=False, indent=2))
            elif args.gen_cmd == "estimate":
                print(json.dumps(estimate_remote_workflow(args.canvas, args.target), ensure_ascii=False, indent=2))
            elif args.gen_cmd == "run":
                out = run_remote_workflow(
                    args.canvas,
                    target=args.target,
                    wait=args.wait,
                    poll_interval_sec=args.poll_interval,
                    max_wait_sec=args.max_wait,
                    download_dir=args.download_dir.resolve() if args.download_dir else None,
                )
                print(json.dumps(out, ensure_ascii=False, indent=2))
            elif args.gen_cmd == "poll":
                with RhCanvasMcpClient() as mcp:
                    out = poll_canvas_task(mcp, args.task_id, poll_interval_sec=args.poll_interval, max_wait_sec=args.max_wait)
                print(json.dumps(out, ensure_ascii=False, indent=2))

        elif args.domain == "download":
            out = download_remote_outputs(args.canvas, args.out_dir.resolve(), stage=args.stage)
            print(json.dumps(out, ensure_ascii=False, indent=2))

        elif args.domain == "assemble":
            out = assemble_final_mp4(args.workflow.resolve(), args.clips_dir.resolve(), args.out.resolve(), smart_trim=args.smart_trim)
            print(json.dumps(out, ensure_ascii=False, indent=2))

    except RhPlatformError as exc:
        print(json.dumps({"ok": False, "error_code": exc.code, "message": mask_secret(exc.raw_message)}, ensure_ascii=False, indent=2), file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
