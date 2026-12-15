"""Translate an authored 30 fps short into production prompts, without creative resampling."""

from __future__ import annotations

import math
from typing import Any, Callable

SLOTS = ["左上格", "上中格", "右上格", "左下格", "下中格", "右下格"]


def plan_schema() -> dict[str, Any]:
    """Strict structured output for the optional nested writer."""
    def obj(**properties):
        return {"type": "object", "properties": properties,
                "required": list(properties), "additionalProperties": False}

    def array(items):
        return {"type": "array", "items": items}

    text = {"type": "string"}
    shot = obj(frames={"type": "integer"}, start=text, action=text, sound=text, change=text,
               cut=text, model={"type": "string", "enum": ["flash", "wan3"]})
    return obj(title=text, promise=text, payoff=text, cast_bible_prompt=text,
               shots=array(shot), boards=array(obj(bridge=text, refs=array(text))))


def _text(value: Any, label: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{label} 需要非空文字。")
    return value.strip()


def build_draft(plan: dict, seconds: int | None, slots: list, duration: Callable[[int], int]) -> dict:
    """Keep editorial notes local. Only positive, visible or audible instructions reach nodes."""
    if not isinstance(plan, dict):
        raise ValueError("导演稿应为 JSON 对象。")
    for key in ("title", "promise", "payoff", "cast_bible_prompt"):
        _text(plan.get(key), key)
    shots, boards = plan.get("shots"), plan.get("boards")
    if not isinstance(shots, list) or not 1 <= len(shots) <= 99:
        raise ValueError("shots 须为非空数组，镜号至多两位。")
    if not isinstance(boards, list) or len(boards) != math.ceil(len(shots) / 5):
        raise ValueError("boards 数量不符，按镜序每五镜一张母板，尾板可不足五镜。")

    raw = {"title": plan["title"].strip(), "cast_bible_prompt": plan["cast_bible_prompt"],
           "mother_grids": {}, "shots": {}}
    total = 0
    for i, shot in enumerate(shots):
        sid = f"shot_{i+1:02d}"
        if not isinstance(shot, dict):
            raise ValueError(f"{sid} 需要 JSON 对象。")
        for field in ("start", "action", "sound", "change", "cut"):
            _text(shot.get(field), f"{sid}.{field}")
        frames, model = shot.get("frames"), shot.get("model")
        if type(frames) is not int or not 1 <= frames <= 342:
            raise ValueError(f"{sid}.frames 须为 1–342 的整数。")
        gen = duration(frames)
        if model not in ("flash", "wan3") or (model == "wan3" and gen > 10):
            raise ValueError(f"{sid}.model 需为 flash 或 wan3，wan3 最多保留 282 帧。")
        total += frames
        raw["shots"][sid] = {
            "nle_frames": frames, "gen_duration_sec": gen, "preferred_model": model,
            "mother_grid_id": f"grid_{chr(65+i//5)}", "panel_slot": slots[i % 5][0],
            "panel_extract_prompt": f"从主母板{SLOTS[i%5]}取九比十六单幅实景。{shot['start'].strip()}",
            "visual_director_prompt": shot["action"], "native_audio_prompt": shot["sound"],
        }
    if seconds is not None and (type(seconds) is not int or not 30 <= seconds <= 60 or total != seconds * 30):
        raise ValueError(f"目标 {seconds} 秒，实际共 {total} 帧。按每秒 30 帧重排切点，总长限 30–60 秒。")
    if not 900 <= total <= 1800:
        raise ValueError(f"总长 {total} 帧，导演稿须为 900–1800 帧（30–60 秒）。")

    for b, board in enumerate(boards):
        offset = b * 5
        panels = [s["start"].strip() for s in shots[offset:offset+5]]
        if not isinstance(board, dict) or not isinstance(board.get("refs"), list) or len(board["refs"]) != 6 - len(panels):
            raise ValueError(f"boards[{b}].refs 需补 {6-len(panels)} 个静态参照，末格校验共用关系。")
        panels.extend(_text(ref, f"boards[{b}].refs") for ref in board["refs"])
        raw["mother_grids"][f"grid_{chr(65+b)}"] = (
            "依定妆卡拍四比五母板，三列两行等分，六格各自独立的竖幅实景。"
            + "。".join(slot + "，" + panel.rstrip("。") for slot, panel in zip(SLOTS, panels)) + "。"
        )
        if b == 0:
            if board.get("bridge") != "":
                raise ValueError("boards[0].bridge 应为空字符串。")
            continue
        bridge = _text(board.get("bridge"), f"boards[{b}].bridge")
        for index, source in ((offset-1, "下一母板"), (offset, "上一镜首帧")):
            if bridge not in shots[index]["start"]:
                raise ValueError(f"第 {offset}、{offset+1} 镜 start 都需写出共同可见的 bridge「{bridge}」。")
            target = raw["shots"][f"shot_{index+1:02d}"]
            target["panel_extract_prompt"] += f"。副输入{source}仅校准{bridge}的外观。"
    return raw
