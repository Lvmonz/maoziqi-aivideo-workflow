#!/usr/bin/env python3
"""Deterministic Structural & Invariant Validator for Induced Workflow Meta-Skill.

Compares a candidate workflow JSON (raw rhTV or IR) against references/spec_snapshot.json.
"""

from __future__ import annotations

import argparse
import collections
import json
import math
import re
from pathlib import Path
from typing import Any

SKILL_DIR = Path(__file__).resolve().parent.parent


def load_spec() -> dict[str, Any]:
    return json.loads((SKILL_DIR / "references" / "spec_snapshot.json").read_text(encoding="utf-8"))


def _compute_dag_layers(node_ids: list[str], edges: list[dict[str, str]]) -> dict[str, int]:
    """Compute longest-path topological layer depth from source nodes (cycle-safe)."""
    preds: dict[str, set[str]] = {nid: set() for nid in node_ids}
    succs: dict[str, list[str]] = {nid: [] for nid in node_ids}
    for e in edges:
        src, dst = e["source"], e["target"]
        if src in preds and dst in preds and src != dst and src not in preds[dst]:
            preds[dst].add(src)
            succs[src].append(dst)

    in_deg = {nid: len(preds[nid]) for nid in node_ids}
    depth = {nid: 0 for nid in node_ids}
    queue = collections.deque(sorted(nid for nid, d in in_deg.items() if d == 0))
    visited: set[str] = set()

    while queue:
        u = queue.popleft()
        visited.add(u)
        for v in succs[u]:
            if depth[v] < depth[u] + 1:
                depth[v] = depth[u] + 1
            in_deg[v] -= 1
            if in_deg[v] == 0:
                queue.append(v)

    if len(visited) < len(node_ids):
        for _ in range(len(node_ids)):
            changed = False
            for nid in node_ids:
                for p in preds[nid]:
                    if p != nid and depth[nid] < depth[p] + 1 and depth[p] < len(node_ids):
                        depth[nid] = depth[p] + 1
                        changed = True
            if not changed:
                break
    return depth


def _parse_rhtv_to_ir(raw: dict[str, Any]) -> dict[str, Any]:
    """Built-in canonicalizer from rhTV workflow JSON to WorkflowIR (zero external deps)."""
    raw_nodes = raw.get("nodes") or []
    raw_edges = raw.get("edges") or []

    in_counts: dict[str, int] = collections.Counter()
    out_counts: dict[str, int] = collections.Counter()
    seen_edges: set[tuple[str, str, str, str]] = set()
    canon_edges_all: list[dict[str, str]] = []

    def _add_edge(src: str, dst: str, sh: str, th: str) -> None:
        key = (src, dst, sh, th)
        if key not in seen_edges:
            seen_edges.add(key)
            canon_edges_all.append(
                {
                    "source": src,
                    "target": dst,
                    "source_handle": sh or "output",
                    "target_handle": th or "input",
                }
            )
            out_counts[src] += 1
            in_counts[dst] += 1

    for e in raw_edges:
        if isinstance(e, dict) and e.get("source") and e.get("target"):
            _add_edge(
                str(e["source"]),
                str(e["target"]),
                str(e.get("sourceHandle") or "output"),
                str(e.get("targetHandle") or "input"),
            )
    for node in raw_nodes:
        if not isinstance(node, dict):
            continue
        nid = str(node.get("nodeKey") or "")
        for inp in (node.get("data") or {}).get("inputs") or []:
            if isinstance(inp, dict) and inp.get("sourceNodeKey"):
                _add_edge(
                    str(inp["sourceNodeKey"]),
                    str(inp.get("targetNodeKey") or nid),
                    str(inp.get("sourceHandle") or "output"),
                    str(inp.get("targetHandle") or "input"),
                )

    nodes_by_id: dict[str, dict[str, Any]] = {}
    for node in raw_nodes:
        if not isinstance(node, dict):
            continue
        nid = str(node.get("nodeKey") or "")
        if not nid:
            continue
        data = node.get("data") or {}
        ntype = str(node.get("type") or "unknown")
        native = str(node.get("nativeType") or ntype)
        if in_counts[nid] == 0 and out_counts[nid] == 0 and ntype == "text":
            continue

        model_info = data.get("model") if isinstance(data.get("model"), dict) else {}
        model_code = str(model_info.get("modelCode") or "").strip()
        node_type = model_code or native
        params = dict(data.get("params") or {})

        nodes_by_id[nid] = {
            "node_id": nid,
            "title": str(node.get("name") or nid),
            "node_type": node_type,
            "native_type": native,
            "media_kind": native,
            "params": params,
        }

    canon_edges = [
        e for e in canon_edges_all if e["source"] in nodes_by_id and e["target"] in nodes_by_id
    ]
    node_ids = sorted(nodes_by_id.keys())
    layers = _compute_dag_layers(node_ids, canon_edges)
    in_edges: dict[str, list[dict[str, str]]] = collections.defaultdict(list)
    out_edges: dict[str, list[dict[str, str]]] = collections.defaultdict(list)
    for e in canon_edges:
        in_edges[e["target"]].append(e)
        out_edges[e["source"]].append(e)

    for nid in node_ids:
        n = nodes_by_id[nid]
        ld = layers[nid]
        ind = len(in_edges[nid])
        outd = len(out_edges[nid])
        in_tag = "src" if ind == 0 else "in+"
        out_tag = "sink" if outd == 0 else "out+"
        dst_handles = sorted({e.get("target_handle", "input") for e in out_edges[nid]})
        handle_sig = f"->({','.join(dst_handles)})" if dst_handles else "->(end)"
        media = n.get("media_kind", "generic")
        n["layer_depth"] = ld
        n["stage_slot"] = f"L{ld}|{media}|{in_tag}_{out_tag}{handle_sig}"
        n["role_signature"] = f"L{ld}|{n['node_type']}|{in_tag}_{out_tag}{handle_sig}"

    return {"nodes": [nodes_by_id[nid] for nid in node_ids], "edges": canon_edges}


def validate_workflow_dict(raw: dict[str, Any], spec: dict[str, Any] | None = None) -> dict[str, Any]:
    spec = spec or load_spec()
    if "nodes" in raw and isinstance(raw["nodes"], list) and raw["nodes"] and "role_signature" in raw["nodes"][0]:
        ir = raw
    else:
        ir = _parse_rhtv_to_ir(raw)

    violations: list[str] = []
    nmap = {n["node_id"]: n for n in ir["nodes"]}
    role_counts = collections.Counter(n["role_signature"] for n in ir["nodes"])
    op_counts = collections.Counter(re.sub(r"^L\d+\|", "", n["role_signature"]) for n in ir["nodes"])
    stage_counts = collections.Counter(n["stage_slot"] for n in ir["nodes"])
    family_counts = collections.Counter(re.sub(r"^L\d+\|", "", n["stage_slot"]) for n in ir["nodes"])

    # 1. Roles & INVARIANT_CONST checks
    for n in ir["nodes"]:
        r = n["role_signature"]
        if r not in spec["roles"]:
            violations.append(f"Unknown node role {r} on node {n['node_id']}")
            continue
        rspec = spec["roles"][r]
        for pk, pspec in rspec["params"].items():
            if pspec["provenance_class"] == "INVARIANT_CONST" and pk in (n.get("params") or {}):
                actual_val = n["params"][pk]
                expected_val = pspec["constant_value"]
                # Normalize L1 legacy lowercase "4k" vs cloud-validated "4K" when validating raw JSON
                if (
                    n.get("layer_depth") == 1
                    and pk == "resolution"
                    and isinstance(actual_val, str)
                    and actual_val.upper() == str(expected_val).upper()
                ):
                    continue
                if actual_val != expected_val:
                    violations.append(
                        f"Const mismatch {n['node_id']}.{pk}: got {actual_val!r}, expected {expected_val!r}"
                    )

    # 2. Edges check
    allowed_edges = {
        (e["source_role"], e["target_role"], e["source_handle"], e["target_handle"])
        for e in spec["edges"]
    }
    for e in ir["edges"]:
        ek = (
            nmap[e["source"]]["role_signature"],
            nmap[e["target"]]["role_signature"],
            e["source_handle"],
            e["target_handle"],
        )
        if ek not in allowed_edges:
            violations.append(f"Unexpected edge pattern: {ek}")

    # 3. Cardinality invariants
    def _cnt(label: str) -> int:
        kind, key = label.split(":", 1)
        return {"role": role_counts, "op": op_counts, "stage": stage_counts, "family": family_counts}[kind].get(key, 0)

    for inv in spec["cardinality_invariants"]:
        if inv["kind"] == "COUNT_BIJECTION":
            a, b = _cnt(inv["lhs"]), _cnt(inv["rhs"])
            if a != b:
                violations.append(f"Cardinality violation {inv['formula']}: {a} != {b}")
        elif inv["kind"] == "CEIL_CAPACITY_FANOUT":
            p, c, cap = _cnt(inv["parent"]), _cnt(inv["child"]), int(inv["capacity"])
            if c <= 0 or p != math.ceil(c / cap):
                violations.append(f"Fanout capacity violation {inv['formula']}: p={p}, c={c}")

    return {
        "ok": len(violations) == 0,
        "node_count": len(ir["nodes"]),
        "edge_count": len(ir["edges"]),
        "violation_count": len(violations),
        "violations": violations,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate generated workflow JSON against induced invariants.")
    parser.add_argument("workflow_json", help="Path to generated workflow JSON or *.ir.json")
    parser.add_argument("--inducer-script", default="", help="Optional path to wf_meta_inducer.py")
    args = parser.parse_args()

    spec = load_spec()
    wf_path = Path(args.workflow_json)
    raw = json.loads(wf_path.read_text(encoding="utf-8"))

    if args.inducer_script:
        inducer = Path(args.inducer_script)
        import importlib.util
        spec_mod = importlib.util.spec_from_file_location("wf_meta_inducer", inducer)
        mod = importlib.util.module_from_spec(spec_mod)
        assert spec_mod and spec_mod.loader
        spec_mod.loader.exec_module(mod)
        raw = mod.parse_workflow_file(wf_path, blind=True)

    result = validate_workflow_dict(raw, spec)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
