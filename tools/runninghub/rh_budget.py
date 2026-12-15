"""离线试算编译产物的积分用量。仅处理本地 JSON，不访问账户或改写工作流。"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

WAN = "start-video-alibaba-wan-3.0-image-to-video"
FLASH = "start-video-seedance-2.5-flash-token"
# 示例费率可由调用方按当次个人空间报价覆盖。Wan 两档独立，价格来源见平台手册。
FLASH_RATE = 5750
WAN_RATE = 84
WAN_480P_RATE = 21
PIXELS = {"720p": 720 * 1280, "480p": 480 * 854}


def _indices(values: list[int] | None, valid: set[int], name: str) -> set[int]:
    if values is None:
        return valid
    if (not isinstance(values, list) or not values or any(type(i) is not int for i in values)
            or len(values) != len(set(values)) or not set(values) <= valid):
        raise ValueError(f"{name} 需要不重复的有效镜号。")
    return set(values)


def _flash_points(seconds: int, resolution: str, rate: int) -> int:
    # 实测样本每段含一个额外起始帧，按段向上取整。避免浮点误差多算一分。
    numerator = (seconds * 24 + 1) * PIXELS[resolution] * rate
    denominator = 1024 * 1_000_000
    return (numerator + denominator - 1) // denominator


def workflow_budget(
    workflow_file: Path, *, shots: list[int] | None = None, flash_480p: list[int] | None = None,
    image_points: int | None = None, max_points: int | None = None,
    flash_per_million: int = FLASH_RATE, wan_per_second: int = WAN_RATE,
    wan_480p_per_second: int | None = WAN_480P_RATE,
) -> dict[str, Any]:
    """按镜号估算一次生成的费用，存在未报价的镜头或图片时只报告已知小计。"""
    rates = [flash_per_million, wan_per_second]
    if wan_480p_per_second is not None:
        rates.append(wan_480p_per_second)
    for value in rates:
        if type(value) is not int or value <= 0:
            raise ValueError("费率必须为正整数。")
    for value in (image_points, max_points):
        if value is not None and (type(value) is not int or value < 0):
            raise ValueError("图片积分与预算必须为非负整数。")
    doc = json.loads(workflow_file.read_text(encoding="utf-8"))
    if not isinstance(doc, dict):
        raise ValueError("需要编译后的 workflow.json。")
    nle = doc.get("nle")
    frames = nle.get("framesPerShot") if isinstance(nle, dict) else None
    if (not isinstance(frames, list) or not frames or any(type(n) is not int or n <= 0 for n in frames)
            or nle.get("fps") != 30 or type(nle.get("speed")) not in (int, float) or nle["speed"] != 1
            or type(nle.get("frames")) is not int or nle["frames"] != sum(frames)):
        raise ValueError("需要完整的 30 fps、1.0 倍速帧表。")
    nodes = doc.get("nodes")
    if not isinstance(nodes, list) or any(not isinstance(n, dict) for n in nodes):
        raise ValueError("工作流缺少有效节点。")
    videos = {}
    for node in nodes:
        if node.get("type") != "video":
            continue
        match = re.match(r"04_镜头([0-9]+)_", str(node.get("name")))
        if not match or int(match[1]) in videos:
            raise ValueError("视频镜号缺失或重复。")
        videos[int(match[1])] = node.get("data")
    if set(videos) != set(range(1, len(frames) + 1)):
        raise ValueError("视频镜号与帧表不匹配。")
    selected = _indices(shots, set(videos), "shots")
    low = _indices(flash_480p, selected, "flash_480p") if flash_480p is not None else set()
    rows = []
    for i in sorted(selected):
        data = videos[i]
        if (not isinstance(data, dict) or not isinstance(data.get("params"), dict)
                or not isinstance(data.get("model"), dict) or data.get("count", 1) != 1):
            raise ValueError(f"第 {i} 镜需要有效的单次生成参数。")
        model = data["model"].get("modelCode")
        params = data["params"]
        resolution = str(params.get("resolution")).lower()
        raw_duration = params.get("duration")
        if not re.fullmatch(r"[0-9]{1,2}", str(raw_duration)):
            raise ValueError(f"第 {i} 镜缺少整秒生成时长。")
        duration = int(raw_duration)
        if duration * 30 < frames[i - 1] or duration > 30:
            raise ValueError(f"第 {i} 镜时长不足或超出支持范围。")
        if model == FLASH and resolution in PIXELS and duration >= 4:
            original = _flash_points(duration, resolution, flash_per_million)
            trial = "480p" if i in low else resolution
            points = _flash_points(duration, trial, flash_per_million)
        elif model == WAN and resolution in ("480p", "1080p") and duration >= 2:
            if i in low:
                raise ValueError(f"第 {i} 镜为 Wan，不能用 Flash 费率试算。")
            trial = resolution
            rate = wan_480p_per_second if resolution == "480p" else wan_per_second
            original = points = None if rate is None else duration * rate
        else:
            raise ValueError(f"第 {i} 镜模型、分辨率或时长不受支持，无法可靠估价。")
        rows.append({"shot": i, "model": "flash" if model == FLASH else "wan3",
                     "source_resolution": resolution, "trial_resolution": trial,
                     "request_seconds": duration, "keep_frames": frames[i - 1],
                     "original_points": original, "points": points})
    unknown = [row["shot"] for row in rows if row["points"] is None]
    known_video = sum(row["points"] for row in rows if row["points"] is not None)
    video = None if unknown else known_video
    total = video + image_points if video is not None and image_points is not None else None
    status = "not_set"
    if max_points is not None:
        if known_video + (image_points or 0) > max_points:
            status = "over_budget"
        elif unknown:
            status = "video_cost_unknown"
        else:
            status = "image_cost_unknown" if total is None else "within_estimate"
    notice = "按所选镜头各生成一次试算，未含重试。默认费率仅供参考，尺寸、用量和个人结算可能变化，需另行询价和确认。此结果不会限制线上扣费。"
    if unknown:
        notice += "Wan 3.0 480P 尚未报价，请按每秒积分补充 --wan-480p-per-second 或 MCP 参数 wan_480p_per_second。"
    requested = sum(row["request_seconds"] for row in rows)
    kept_frames = sum(row["keep_frames"] for row in rows)
    return {
        "offline": True, "budget_status": status, "max_points": max_points,
        "total_points": total, "video_points": video, "image_points": image_points,
        "known_video_points": known_video, "unknown_video_shots": unknown,
        "resolution_savings": sum(row["original_points"] - row["points"] for row in rows if row["model"] == "flash"),
        "request_seconds": requested, "keep_seconds": round(kept_frames / 30, 3),
        "unused_seconds": round((requested * 30 - kept_frames) / 30, 3),
        "assumptions": {"flash_per_million": flash_per_million, "wan_per_second": wan_per_second,
                        "wan_480p_per_second": wan_480p_per_second,
                        "flash_fps": 24, "extra_frames_per_flash_clip": 1},
        "notice": notice,
        "shots": rows,
    }
