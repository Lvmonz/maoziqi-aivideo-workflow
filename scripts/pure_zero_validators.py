#!/usr/bin/env python3
"""
独立纯内生 0->1 分镜 Genome 与 RunningHub (rhTV) 画布拓扑确定性门禁校验器。
用于在未安装私有 `aigc-reverse-forge` 元仓库的独立设备上提供等价离线校验保障。
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from graphlib import CycleError, TopologicalSorter
from pathlib import Path
from typing import Any

BANNED_MICRO_PATTERNS = [
    r"\d+(?:\.\d+)?\s*(?:ms|毫秒|秒|s\b|帧|frames?|px|像素|dB|分贝)",
    r"第\s*\d+\s*(?:帧|秒|小节)",
    r"亮度\s*(?:从\s*)?\d+",
    r"\b(?!9:16\b)\d{1,2}:\d{2}(?:\.\d+)?\b",
]

BANNED_POISON_TOKENS = [
    "8K",
    "4K超清",
    "极致锐利",
    "纤毫毕现",
    "完美无瑕",
    "高对比高饱和",
    "极致纯净无底噪",
    "极致响亮满格母带",
]

PINK_ELEPHANT_NEGATION = re.compile(r"(?:不要|禁止出现|不得出现)\s*[^\s，。；,.;]{2,12}")

BANNED_REFERENCE_INJECTION_PATTERNS = [
    r"\b(?:upload|transfer)[_-]?id\b",
    r"canvas_media_upload|upload_media",
    r"ref_anchor",
    r"stems_demucs",
    r"raw_capture\.wav",
    r"/project/plugin/transfer",
]

MEDIA_LITERAL = re.compile(
    r"(?:https?|file|s3|blob)://|data:(?:image|video|audio)/|/input/openapi/|"
    r'"(?:(?:first|last)?(?:frame|image|audio|video)Urls?|refAudio\d+)"\s*:\s*(?:"[^"]+|\[\s*[^\s\]]|\{\s*[^\s}]|\d)|'
    r"\.(?:png|jpe?g|webp|gif|heic|mp4|m4v|mov|webm|mkv|wav|mp3|m4a|aac|flac|ogg)\b",
    re.I,
)


def validate_genome_dict(genome: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    raw_serialized = json.dumps(genome, ensure_ascii=False)
    if MEDIA_LITERAL.search(raw_serialized):
        errors.append("DOCTRINE ZERO: pass generated media by canvas edges, never by literal URL or file path.")
    for rpat in BANNED_REFERENCE_INJECTION_PATTERNS:
        m_ref = re.search(rpat, raw_serialized, flags=re.IGNORECASE)
        if m_ref:
            errors.append(
                f"DOCTRINE ZERO VIOLATION: genome references external/original media injection token '{m_ref.group(0)}'. "
                "Workflows must be 100% pure 0->1 generative without uploading original assets or derived stems/frames."
            )

    modality = str(genome.get("modality", "video")).lower()
    invariants = genome.get("hard_invariants", {})
    genes = genome.get("genes", {})

    max_vis = int(invariants.get("max_visual_chars_per_shot", 165))
    max_aud = int(invariants.get("max_audio_chars_per_shot", 65))
    max_seg = int(invariants.get("max_segment_chars", 220))

    units = genes.get("shots") or genes.get("segments") or {}
    if not units:
        errors.append("genes must contain non-empty 'shots' (video) or 'segments' (audio/music).")

    def positives(obj: Any, path: str = ""):
        if isinstance(obj, list):
            for i, item in enumerate(obj):
                yield from positives(item, f"{path}[{i}]")
        elif isinstance(obj, dict):
            for key, value in obj.items():
                if key.endswith("negative_prompt"):
                    continue
                label = f"{path}.{key}" if path else key
                if key == "mother_grids" and isinstance(value, dict):
                    for grid, prompt in value.items():
                        yield f"{label}.{grid}", key, str(prompt)
                elif key == "prompt" or key.endswith("_prompt"):
                    yield label, key, str(value)
                else:
                    yield from positives(value, label)

    caps = dict(prompt=max_seg, director_prompt=max_seg, style_prompt=max_seg)
    if modality == "video":
        caps.update(visual_director_prompt=max_vis, native_audio_prompt=max_aud)
    for label, key, txt in positives(genome):
        if key in caps and len(txt) > caps[key]:
            errors.append(f"{label} length {len(txt)} > industrial cap {caps[key]}")
        for tok in BANNED_POISON_TOKENS:
            if tok.lower() in txt.lower():
                errors.append(f"{label} contains banned digital poison token '{tok}'")
        for pat in BANNED_MICRO_PATTERNS:
            m = re.search(pat, txt, flags=re.IGNORECASE)
            if m:
                errors.append(f"{label} contains overfitted micro-management token '{m.group(0)}'")
        if nm := PINK_ELEPHANT_NEGATION.search(txt):
            errors.append(f"{label} contains pink-elephant negation '{nm.group(0)}' in positive prompt")
    return errors


def validate_canvas_dict(canvas_data: dict[str, Any]) -> list[str]:
    """Trace rhTV node-list and graph exports to text generators, including every input branch."""
    errors: list[str] = []
    raw = json.dumps(canvas_data, ensure_ascii=False)
    if re.search(r'"(?:upload|transfer)[_-]?id"\s*:\s*(?!""|null)\S|canvas_media_upload|upload_media|ref_anchor|原曲参考锚点', raw, re.I):
        errors.append("DOCTRINE ZERO: external upload or reference trace.")

    query = canvas_data.get("query") or {}
    graph = canvas_data if "nodes" in canvas_data else (canvas_data.get("data") or query or canvas_data)
    if any(x.get("truncated") or x.get("hasMore") or x.get("selectionComplete") is False for x in (graph, query)):
        errors.append("Incomplete canvas. Export all nodes and edges.")
    graph = graph.get("graph", graph)
    nodes = graph.get("nodes") or []
    by_id = {str(n.get("nodeKey") or n.get("id") or ""): n for n in nodes}
    if not nodes or "" in by_id or len(by_id) != len(nodes):
        return errors + ["Expected a complete canvas with unique nodeKey/id values."]

    def edge_pairs(view: dict[str, Any]) -> set[tuple[str, str]]:
        return {
            (str(e.get("sourceNodeKey") or e.get("source")), str(e.get("targetNodeKey") or e.get("target")))
            for e in view.get("edges", [])
        }

    parents: dict[str, set[str]] = {key: set() for key in by_id}
    links = edge_pairs(graph)
    for src, dst in links:
        if src not in by_id or dst not in by_id:
            errors.append("Canvas edge refers to an absent node.")
        else:
            parents[dst].add(src)

    if "nodes" in canvas_data and "graph" in query:
        errors.extend(validate_canvas_dict(query))
        if links != edge_pairs(query["graph"]):
            errors.append("Canvas edge sets disagree between exports.")

    media, roots, images, single_frame = set(), set(), set(), set()
    for key, n in by_id.items():
        d = {**(n.get("properties") or {}), **(n.get("data") or {})}
        inputs = d.get("inputs", n.get("inputs"))
        if inputs is not None:
            in_links = inputs.get("add", []) if isinstance(inputs, dict) else inputs
            ids = {str(i.get("sourceNodeKey") or i.get("id")) if isinstance(i, dict) else str(i) for i in in_links}
            if not ids <= by_id.keys() or ("edges" in graph and ids != parents[key]):
                errors.append(f"{key}: unresolved inputs or inputs disagree with canvas edges.")
            else:
                parents[key] = ids

        gen = n.get("generator") or d.get("generator") or {}
        if isinstance(gen, str):
            gen = {"model": gen}
        model = gen.get("model") or d.get("model") or d.get("modelCode") or gen.get("modelCode")
        if isinstance(model, dict):
            gen = {**model, **gen}
            model = model.get("modelCode") or model.get("id")
        mode = str(gen.get("mode") or model).lower().replace("_", "-")
        kind = str(n.get("type") or n.get("nativeType")).lower().removeprefix("rh-")
        if kind in ("image", "video", "audio", "music"):
            media.add(key)
            if kind == "image":
                images.add(key)
            if mode == "start-video" or mode.startswith("start-video-"):
                single_frame.add(key)
            if not model:
                errors.append(f"{key}: media node has no generator.")
            if mode.startswith("text-") and "inspo" not in str(model).lower():
                roots.add(key)
        elif kind not in ("text", "script", "storyboard", "group"):
            errors.append(f"{key}: unverified node type {kind}.")

        payload = {**n, **d}
        for field in ("data", "properties", "outputs", "content"):
            payload.pop(field, None)
        outputs = {o.get("url") for o in d.get("outputs") or [] if isinstance(o, dict)}
        content = d.get("content") or n.get("content") or []
        payload["content"] = [
            v for v in (content if isinstance(content, list) else [content])
            if not isinstance(v, str) or v not in outputs
        ]
        if MEDIA_LITERAL.search(json.dumps(payload, ensure_ascii=False)):
            errors.append(f"{key}: literal media input bypasses canvas edges.")

    if not roots:
        errors.append("No pure text-to-media generator.")
    try:
        for key in TopologicalSorter(parents).static_order():
            if key in single_frame and len(parents[key] & images) != 1:
                errors.append(f"{key}: START_VIDEO needs exactly one generated first image.")
            if key in media and key not in roots and not parents[key].intersection(media):
                errors.append(f"{key}: media input must come from an upstream generator.")
    except CycleError:
        errors.append("Canvas generation graph contains a cycle.")
    return errors


def main() -> None:
    parser = argparse.ArgumentParser(description="猫子柒纯内生 0->1 分镜与画布门禁离线校验器")
    sub = parser.add_subparsers(dest="cmd", required=True)
    p1 = sub.add_parser("validate-prompts")
    p1.add_argument("genome_path", type=Path)
    p2 = sub.add_parser("validate-canvas")
    p2.add_argument("canvas_path", type=Path)
    args = parser.parse_args()
    if args.cmd == "validate-prompts":
        doc = json.loads(args.genome_path.read_text(encoding="utf-8"))
        target = doc["genome"] if "genome" in doc and isinstance(doc["genome"], dict) else doc
        errs = validate_genome_dict(target)
        if errs:
            print("INDUSTRIAL PROMPT VALIDATION FAILED:\n- " + "\n- ".join(errs))
            sys.exit(1)
        print(f"[INDUSTRIAL PROMPT GATE PASSED] {args.genome_path}")
    elif args.cmd == "validate-canvas":
        doc = json.loads(args.canvas_path.read_text(encoding="utf-8"))
        errs = validate_canvas_dict(doc)
        if errs:
            print("PURE 0->1 CANVAS VALIDATION FAILED:\n- " + "\n- ".join(errs))
            sys.exit(1)
        print(f"[PURE 0->1 CANVAS GATE PASSED] {args.canvas_path}")


if __name__ == "__main__":
    main()
