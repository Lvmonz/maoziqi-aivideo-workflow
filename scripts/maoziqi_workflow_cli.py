#!/usr/bin/env python3
"""
猫子柒 AI 视频 RunningHub (rhTV) Workflow 生成与逆向编译引擎 (maoziqi-aivideo-workflow)

支持子命令：
1. preanalyze-video : 对真实原片执行 ffprobe + OpenCV 直方图硬切分镜检测 + 高清故事板拼图 + 声学包络提取
2. compile          : 将四层解耦 Genome JSON 编译为可直接导入/部署至 RunningHub (rhTV) 的完整画布 Workflow JSON，并强制过双重门禁
3. reverse-video    : 调用 Codex CLI (gpt-6.3-astra) 多模态理解真实视频，输出还原级 RH Workflow JSON
4. generate           : 支持 Codex CLI / Antigravity CLI (agy) 双引擎（auto 默认使用 Codex）随机或按选填「动物角色 + 剧情描述」生成宠物 AI 视频 RH 工作流，默认 30 秒
5. anonymize          : 清理来源元数据并按拓扑重编号，生成供五选一盲评的匿名工作流副本
6. judge-odd-one-out  : 按匿名副本独立运行 Codex CLI / Antigravity CLI (agy) / Cross 跨家族双评委五选一盲评
7. review-cut         : 按成片剪辑顺序独立查看画面与原声设计，不读取定妆、母板说明或创作意图
8. import-to-rh       : 调用 Codex CLI + rhTV MCP 将任意 Workflow JSON 一键导入用户 RunningHub 在线画布（默认 0 积分干跑导入返回 Canvas ID）
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import math
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

import cv2
import numpy as np

if __package__:
    from . import director_plan
else:
    import director_plan

SKILL_DIR = Path(__file__).resolve().parent.parent
WORKSPACE_ROOT = SKILL_DIR.parents[1] if len(SKILL_DIR.parents) >= 2 else SKILL_DIR.parent
WORKTREE_ARENA = WORKSPACE_ROOT / ".skill_worktrees" / "aigc-reverse-forge" / "scripts" / "multimodal_blind_arena.py"
GLOBAL_ARENA = Path(os.environ.get("AIGC_REVERSE_FORGE_ARENA", str(Path.home() / ".gemini/config/skills/aigc-reverse-forge/scripts/multimodal_blind_arena.py")))
STANDALONE_VALIDATORS = SKILL_DIR / "scripts" / "pure_zero_validators.py"

CODEX_BIN = os.environ.get("CODEX_BIN") or shutil.which("codex") or str(Path.home() / ".local/bin/codex")
AGY_BIN = os.environ.get("AGY_BIN") or shutil.which("agy") or str(Path.home() / ".local/bin/agy")
CLAUDE_BIN = os.environ.get("CLAUDE_BIN") or shutil.which("claude") or str(Path.home() / ".local/bin/claude")
DEFAULT_AGY_CREATOR_MODEL = os.environ.get("MAOZIQI_AGY_CREATOR_MODEL", "gemini-4-carbon-high")
DEFAULT_AGY_FALLBACK_MODEL = os.environ.get("MAOZIQI_AGY_FALLBACK_MODEL", "claude-opus-5-5-high")
DEFAULT_AGY_JUDGE_MODEL = os.environ.get("MAOZIQI_AGY_JUDGE_MODEL", "gemini-4-carbon-high")
FFMPEG_BIN = os.environ.get("FFMPEG_BIN") or shutil.which("ffmpeg") or "/opt/homebrew/bin/ffmpeg"
FFPROBE_BIN = os.environ.get("FFPROBE_BIN") or shutil.which("ffprobe") or "/opt/homebrew/bin/ffprobe"

DEFAULT_GLOBAL_NEGATIVE = (
    "数码过锐，过度饱和，强制高反差，轮廓振铃，硬质描边，塑料油光，蜡质磨皮，毛丝闪烁，静态纹理沸腾，"
    "背景游动，曝光呼吸，白平衡漂移，高光死白，暗部死黑，漫画风格，宫格残线，白框，黑边，文字，字幕，"
    "标号，水印，品牌字样，二维码，界面元素，意外跳帧，主体溶变，外观漂移，肢体比例失真，"
    "角色互换，多余肢体，接触穿模，器物悬浮，接触阴影缺失，器型漂移，液体逆流，"
    "拟音延迟，夸张综艺音效，电子配乐，人声对白，旁白，声音削波，动态压扁。"
)

VIDEO_AUDIO_SEPARATOR = " 原声："

PANEL_SLOTS = [
    ("row1_col1", "上排左格 row1_col1"),
    ("row1_col2", "上排中格 row1_col2"),
    ("row1_col3", "上排右格 row1_col3"),
    ("row2_col1", "下排左格 row2_col1"),
    ("row2_col2", "下排中格 row2_col2"),
]


def _load_arena():
    import importlib.util

    for candidate in (WORKTREE_ARENA, GLOBAL_ARENA, STANDALONE_VALIDATORS):
        if candidate.is_file():
            spec = importlib.util.spec_from_file_location(candidate.stem, str(candidate))
            if spec and spec.loader:
                mod = importlib.util.module_from_spec(spec)
                if str(candidate.parent) not in sys.path:
                    sys.path.insert(0, str(candidate.parent))
                spec.loader.exec_module(mod)
                return mod
    raise FileNotFoundError(f"未找到本项目的评审与校验程序 {STANDALONE_VALIDATORS}")


def _load_arena_validators():
    mod = _load_arena()
    return mod.validate_genome_dict, mod.validate_canvas_dict


def _det_hex(seed_str: str, length: int = 24) -> str:
    return hashlib.sha256(seed_str.encode("utf-8")).hexdigest()[:length]


# ==============================================================================
# 1. VIDEO PRE-ANALYSIS (SCENE CUTS + STORYBOARD SHEET + AUDIO ENVELOPE)
# ==============================================================================

def preanalyze_video(video_path: Path, out_dir: Path, target_max_shots: int = 18) -> dict[str, Any]:
    out_dir.mkdir(parents=True, exist_ok=True)
    probe_raw = subprocess.check_output(
        [FFPROBE_BIN, "-v", "error", "-print_format", "json", "-show_format", "-show_streams", str(video_path)],
        text=True,
    )
    pj = json.loads(probe_raw)
    vs = next((s for s in pj.get("streams", []) if s.get("codec_type") == "video"), {})
    dur_sec = float(pj.get("format", {}).get("duration") or vs.get("duration") or 60.0)
    total_frames_30 = max(180, int(round(dur_sec * 30.0)))

    cap = cv2.VideoCapture(str(video_path))
    native_fps = float(cap.get(cv2.CAP_PROP_FPS) or 30.0)
    if not math.isfinite(native_fps) or native_fps <= 1.0:
        native_fps = 30.0
    step = max(1, int(round(native_fps / 10.0)))  # sample ~10 Hz for fast accurate cut detection

    prev_hist = None
    prev_gray = None
    diffs: list[tuple[float, float]] = []
    fi = 0
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        if fi % step == 0:
            t = fi / native_fps
            small = cv2.resize(frame, (160, 284), interpolation=cv2.INTER_AREA)
            hsv = cv2.cvtColor(small, cv2.COLOR_BGR2HSV)
            gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
            hist = cv2.calcHist([hsv], [0, 1], None, [24, 24], [0, 180, 0, 256])
            cv2.normalize(hist, hist)
            if prev_hist is not None and prev_gray is not None:
                h_dist = 1.0 - float(cv2.compareHist(prev_hist, hist, cv2.HISTCMP_CORREL))
                l_dist = float(np.mean(np.abs(gray.astype(np.float32) - prev_gray.astype(np.float32)))) / 255.0
                score = h_dist * 0.72 + l_dist * 0.65
                diffs.append((t, score))
            prev_hist = hist
            prev_gray = gray
        fi += 1
    cap.release()

    # Select cuts with spacing based on source duration.
    min_gap = 1.8 if dur_sec <= 75.0 else 2.6
    vals = np.array([s for _, s in diffs], dtype=np.float32) if diffs else np.zeros(1, dtype=np.float32)
    thresh = float(max(0.20, np.percentile(vals, 93) * 0.72)) if len(vals) > 10 else 0.28

    candidates = sorted([(t, s) for t, s in diffs if 1.4 <= t <= dur_sec - 1.4 and s >= thresh], key=lambda x: x[1], reverse=True)
    chosen_cuts: list[float] = []
    for t, _ in candidates:
        if all(abs(t - c) >= min_gap for c in chosen_cuts):
            chosen_cuts.append(t)
        if len(chosen_cuts) >= target_max_shots - 1:
            break
    chosen_cuts.sort()

    # Split any segment > 10.2s at its local peak or midpoint so every shot fits I2V generation cleanly (<= 11s)
    boundaries = [0.0, *chosen_cuts, dur_sec]
    refined = [0.0]
    for i in range(len(boundaries) - 1):
        a, b = boundaries[i], boundaries[i + 1]
        seg_len = b - a
        if seg_len > 10.2 and len(refined) + (len(boundaries) - 1 - i) < 22:
            n_sub = int(math.ceil(seg_len / 8.5))
            for k in range(1, n_sub):
                target_t = a + seg_len * (k / n_sub)
                local = [(t, s) for t, s in diffs if abs(t - target_t) <= 1.2]
                best_t = max(local, key=lambda x: x[1])[0] if local else target_t
                if best_t - refined[-1] >= 1.5 and b - best_t >= 1.5:
                    refined.append(round(best_t, 3))
        refined.append(round(b, 3))

    # Enforce shot count between 9 and 20
    while len(refined) - 1 > 20:
        # merge shortest adjacent pair
        durs = [refined[j + 1] - refined[j] for j in range(len(refined) - 1)]
        min_j = int(np.argmin(durs))
        del_idx = min_j + 1 if min_j < len(durs) - 1 else min_j
        refined.pop(del_idx)
    while len(refined) - 1 < 9 and dur_sec >= 27.0:
        durs = [refined[j + 1] - refined[j] for j in range(len(refined) - 1)]
        max_j = int(np.argmax(durs))
        mid = round((refined[max_j] + refined[max_j + 1]) / 2.0, 3)
        refined.insert(max_j + 1, mid)

    # Convert to exact 30fps frame counts summing to total_frames_30
    raw_frames = [max(36, int(round((refined[j + 1] - refined[j]) * 30.0))) for j in range(len(refined) - 1)]
    diff_f = total_frames_30 - sum(raw_frames)
    if diff_f != 0:
        longest_idx = int(np.argmax(raw_frames))
        raw_frames[longest_idx] = max(36, raw_frames[longest_idx] + diff_f)

    # Extract 16kHz mono wav for audio RMS & Codex audio tool
    wav_path = out_dir / "audio_16k.wav"
    subprocess.run(
        [FFMPEG_BIN, "-y", "-i", str(video_path), "-vn", "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", str(wav_path)],
        check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    audio_samples = np.zeros(16000, dtype=np.float32)
    if wav_path.exists() and wav_path.stat().st_size > 1000:
        import wave
        with wave.open(str(wav_path), "rb") as wf:
            audio_samples = np.frombuffer(wf.readframes(wf.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0

    # Sample Start & Mid frame of every shot and render Storyboard Sheet
    cap = cv2.VideoCapture(str(video_path))
    shots_info: list[dict[str, Any]] = []
    tiles: list[np.ndarray] = []
    acc_f = 0
    for idx, nf in enumerate(raw_frames):
        s_sec = round(acc_f / 30.0, 2)
        e_sec = round((acc_f + nf) / 30.0, 2)
        d_sec = round(nf / 30.0, 2)
        gen_sec = max(4, min(12, int(math.ceil(d_sec + 0.6))))

        a0 = int(s_sec * 16000)
        a1 = max(a0 + 160, int(e_sec * 16000))
        seg_a = audio_samples[min(a0, len(audio_samples) - 1) : min(a1, len(audio_samples))]
        rms_db = round(20.0 * math.log10(max(1e-5, float(np.sqrt(np.mean(seg_a ** 2))))) if len(seg_a) else -60.0, 1)
        peak_db = round(20.0 * math.log10(max(1e-5, float(np.max(np.abs(seg_a))))) if len(seg_a) else -60.0, 1)

        pair_imgs = []
        for tag, sample_t in [("START", s_sec + min(0.18, d_sec * 0.15)), ("MID", (s_sec + e_sec) * 0.5), ("END", max(s_sec, e_sec - min(0.2, d_sec * 0.15)))]:
            cap.set(cv2.CAP_PROP_POS_MSEC, sample_t * 1000.0)
            ok, frm = cap.read()
            if not ok or frm is None:
                frm = np.zeros((320, 180, 3), dtype=np.uint8)
            else:
                frm = cv2.resize(frm, (180, 320), interpolation=cv2.INTER_AREA)
            cv2.rectangle(frm, (0, 0), (180, 24), (16, 16, 16), -1)
            cv2.putText(frm, f"S{idx+1:02d} {tag} {sample_t:.1f}s", (5, 17), cv2.FONT_HERSHEY_SIMPLEX, 0.40, (120, 255, 190), 1, cv2.LINE_AA)
            pair_imgs.append(frm)

        card = np.hstack(pair_imgs)  # 540 x 320
        footer = np.full((24, 540, 3), 24, dtype=np.uint8)
        cv2.putText(
            footer,
            f"Shot {idx+1:02d}: {s_sec:.2f}-{e_sec:.2f}s ({nf}f / gen {gen_sec}s) | Audio RMS {rms_db}dB Peak {peak_db}dB",
            (8, 17), cv2.FONT_HERSHEY_SIMPLEX, 0.40, (220, 220, 220), 1, cv2.LINE_AA,
        )
        tiles.append(np.vstack([card, footer]))

        grid_idx = idx // 5
        grid_letter = chr(ord("A") + grid_idx)
        slot_id, _ = PANEL_SLOTS[idx % 5]
        shots_info.append({
            "shot_id": f"shot_{idx+1:02d}",
            "index": idx + 1,
            "start_sec": s_sec,
            "end_sec": e_sec,
            "duration_sec": d_sec,
            "nle_frames": nf,
            "gen_duration_sec": gen_sec,
            "mother_grid_id": f"grid_{grid_letter}",
            "panel_slot": slot_id,
            "audio_rms_dbfs": rms_db,
            "audio_peak_dbfs": peak_db,
        })
        acc_f += nf
    cap.release()

    # Arrange tiles in 2 columns
    if len(tiles) % 2 == 1:
        tiles.append(np.full_like(tiles[0], 18))
    rows = [np.hstack([tiles[k], tiles[k + 1]]) for k in range(0, len(tiles), 2)]
    storyboard_path = out_dir / "storyboard.jpg"
    cv2.imwrite(str(storyboard_path), np.vstack(rows), [int(cv2.IMWRITE_JPEG_QUALITY), 88])

    num_grids = math.ceil(len(shots_info) / 5)
    grid_ids = [f"grid_{chr(ord('A') + g)}" for g in range(num_grids)]

    forensics = {
        "video_path": str(video_path.resolve()),
        "audio_wav_path": str(wav_path.resolve()),
        "storyboard_path": str(storyboard_path.resolve()),
        "duration_sec": round(total_frames_30 / 30.0, 3),
        "total_nle_frames": total_frames_30,
        "width": int(vs.get("width") or 1080),
        "height": int(vs.get("height") or 1920),
        "shot_count": len(shots_info),
        "mother_grid_ids": grid_ids,
        "shots": shots_info,
    }
    (out_dir / "forensics.json").write_text(json.dumps(forensics, ensure_ascii=False, indent=2), encoding="utf-8")
    return forensics


# ==============================================================================
# 2. PROMPT SANITIZER & DETERMINISTIC RUNNINGHUB (rhTV) WORKFLOW COMPILER
# ==============================================================================

def sanitize_positive_prompt(txt: str, max_len: int | None = None) -> str:
    """Normalize layout without rewriting intent or cutting off the end of an action."""
    s = re.sub(r"\s+", " ", txt if isinstance(txt, str) else "").strip()

    def _collapse_marks(match: re.Match[str]) -> str:
        marks = match.group(0)
        return next((c for c in reversed(marks) if c in "。.!！?？"), marks[-1])

    s = re.sub(r"[，,、；;。.!！?？](?:\s*[，,、；;。.!！?？])+", _collapse_marks, s)
    s = s.strip(" ，,;；")
    if max_len is not None and len(s) > max_len:
        raise ValueError(f"提示词超过 {max_len} 字，请精简后再编译。")
    return s


def _video_route(shot: dict[str, Any]) -> str:
    # Legacy exports carry the full model code instead of a preferred_model.
    model = str(shot.get("preferred_model", shot.get("model_code", "flash"))).lower()
    return {
        "start-video-alibaba-wan-3.0-image-to-video": "wan3",
        "start-video-seedance-2.5-flash-token": "flash",
    }.get(model, model)


def normalize_and_validate_genome(genome: dict[str, Any]) -> tuple[dict[str, Any], list[str]]:
    validate_genome_dict, _ = _load_arena_validators()
    g = copy.deepcopy(genome)
    g["modality"] = "video"
    inv = g.setdefault("hard_invariants", {})
    for key, cap in (("max_visual_chars_per_shot", 140), ("max_audio_chars_per_shot", 55)):
        inv[key] = min(cap, int(inv.get(key, cap)))
    inv["single_anchor_first_frame_only"] = True
    inv["zero_post_code_color_blur_warp_synth"] = True

    genes = g.setdefault("genes", {})
    grids = genes.get("mother_grids")
    shots = genes.get("shots")
    if not isinstance(shots, dict) or not shots or not all(isinstance(v, dict) for v in shots.values()):
        return g, ["缺少有效的分镜表。"]
    if set(shots) != {f"shot_{i+1:02d}" for i in range(len(shots))}:
        return g, ["分镜编号必须按时间顺序从 shot_01 连续排列。"]
    expected_grids = [f"grid_{chr(65+i)}" for i in range(math.ceil(len(shots) / 5))]
    if not isinstance(grids, dict) or set(grids) != set(expected_grids):
        return g, [f"母板与分镜数量不匹配，应为 {expected_grids}。"]

    errs: list[str] = []

    def clean(txt, field):
        value = sanitize_positive_prompt(txt)
        if not re.search(r"\w", value):
            errs.append(f"{field} 缺少有效内容。")
        return value

    genes["cast_bible_prompt"] = clean(genes.get("cast_bible_prompt"), "cast_bible_prompt")
    if not genes.get("global_negative_prompt"):
        genes["global_negative_prompt"] = DEFAULT_GLOBAL_NEGATIVE
    genes["mother_grids"] = {k: clean(grids[k], k) for k in expected_grids}
    total_f = 0
    for i, sk in enumerate(sorted(shots)):
        sv = shots[sk]
        if sv.get("mother_grid_id") != expected_grids[i // 5] or sv.get("panel_slot") != PANEL_SLOTS[i % 5][0]:
            errs.append(f"{sk} 母板或格位与镜序不符。")
        for field in ("panel_extract_prompt", "visual_director_prompt", "native_audio_prompt"):
            sv[field] = clean(sv.get(field), f"{sk}.{field}")
        if len(sv["panel_extract_prompt"]) > 138:
            errs.append(f"{sk}.panel_extract_prompt 超过 138 字。")
        route = _video_route(sv)
        if route not in ("flash", "wan3"):
            errs.append(f"{sk} 未知视频模型。")
        nf = sv.get("nle_frames")
        if type(nf) is not int or nf <= 0:
            errs.append(f"{sk}.nle_frames 必须为正整数。")
            continue
        duration = sv.get("gen_duration_sec")
        lower, upper = (3, 10) if route == "wan3" else (4, 12)
        if type(duration) is not int or not lower <= duration <= upper or duration * 30 < nf:
            errs.append(f"{sk}.gen_duration_sec 必须是覆盖保留帧数的 {lower}–{upper} 秒整数。")
        total_f += nf
    inv["total_nle_frames"] = total_f
    return g, errs + validate_genome_dict(g)


def _quality_settings(quality: str, hq_shots: list[int] | None, count: int) -> set[int]:
    """在调用者选定的镜号范围内保留原画质，所有镜号从 1 开始。"""
    if quality not in ("economy", "original"):
        raise ValueError("画质档位须为 economy 或 original。")
    if hq_shots is None:
        return set(range(1, count + 1)) if quality == "original" else set()
    if quality != "economy":
        raise ValueError("--hq-shots 仅适用于省积分档。")
    if (not isinstance(hq_shots, list) or not hq_shots
            or any(type(i) is not int or not 1 <= i <= count for i in hq_shots)
            or len(hq_shots) != len(set(hq_shots))):
        raise ValueError(f"--hq-shots 需要 1 至 {count} 范围内不重复的镜号。")
    return set(hq_shots)


def compile_rhtv_workflow(
    genome: dict[str, Any],
    workflow_title: str,
    seed_tag: str = "maoziqi",
    custom_pet_image: str | None = None,
    *,
    quality: str = "economy",
    hq_shots: list[int] | None = None,
) -> dict[str, Any]:
    """Compile and check a local RunningHub canvas without running the online service."""
    genome_clean, g_errs = normalize_and_validate_genome(genome)
    if g_errs:
        raise ValueError("Genome failed industrial prompt gate:\n- " + "\n- ".join(g_errs))

    _, validate_canvas_dict = _load_arena_validators()
    genes = genome_clean["genes"]
    shots_dict: dict[str, dict[str, Any]] = genes["shots"]
    shot_keys = sorted(shots_dict.keys())
    k_shots = len(shot_keys)
    high = _quality_settings(quality, hq_shots, k_shots)
    board_res = "4K" if quality == "original" else "2K"
    grid_keys = sorted(genes["mother_grids"].keys())
    m_grids = len(grid_keys)

    total_frames = int(genome_clean["hard_invariants"]["total_nle_frames"])
    total_sec = round(total_frames / 30.0, 2)

    grp_anchors = f"group_{_det_hex(seed_tag + ':grp_anchors')}"
    grp_videos = f"group_{_det_hex(seed_tag + ':grp_videos')}"

    node_guide_id = f"node_{_det_hex(seed_tag + ':00_guide')}"
    node_cast_id = f"node_{_det_hex(seed_tag + ':01_cast')}"
    grid_node_ids = {gk: f"node_{_det_hex(seed_tag + ':02_' + gk)}" for gk in grid_keys}
    kf_node_ids = {sk: f"node_{_det_hex(seed_tag + ':03_' + sk)}" for sk in shot_keys}
    vid_node_ids = {sk: f"node_{_det_hex(seed_tag + ':04_' + sk)}" for sk in shot_keys}

    nodes: list[dict[str, Any]] = []
    edges: list[dict[str, Any]] = []

    def add_edge(src_id: str, dst_id: str, tag: str) -> dict[str, Any]:
        eid = f"edge_{_det_hex(seed_tag + ':edge:' + tag)}"
        e_in = {
            "edgeKey": eid,
            "sourceNodeKey": src_id,
            "targetNodeKey": dst_id,
            "sourceHandle": "output",
            "targetHandle": "input",
        }
        edges.append({
            "id": eid,
            "source": src_id,
            "target": dst_id,
            "sourceHandle": "output",
            "targetHandle": "input",
            "endpointOutsidePage": False,
        })
        return e_in

    # Respect the declared route, including an explicitly all-Flash timeline.
    wan_shots = {sk for sk in shot_keys if _video_route(shots_dict[sk]) == "wan3"}

    # Frame table lines in chunks of 5
    frames_list = [int(shots_dict[sk]["nle_frames"]) for sk in shot_keys]
    frame_lines = []
    for base_i in range(0, k_shots, 5):
        end_i = min(k_shots, base_i + 5)
        chunk_str = " / ".join(str(x) for x in frames_list[base_i:end_i])
        frame_lines.append(f"{base_i+1:02d}–{end_i:02d}　{chunk_str}")
    grid_labels = " / ".join(f"02{chr(ord('A') + i)}" for i in range(m_grids))
    resolutions = {}
    video_groups: dict[str, list[str]] = {}
    for i, sid in enumerate(shot_keys, 1):
        if sid in wan_shots:
            model, res = "Wan 3.0", "1080P" if i in high else "480P"
        else:
            model, res = "Seedance 2.5 Flash", "720p" if i in high else "480p"
        resolutions[sid] = res
        video_groups.setdefault(f"{model} {res}", []).append(f"{i:02d}")
    video_guide = "，".join(f"{'、'.join(ids)} 镜用 {label}" for label, ids in video_groups.items())
    keyframes = "、".join(f"{n} 张 {size}" for n, size in ((k_shots-len(high), "1K"), (len(high), "2K")) if n)

    guide_text = (
        f"猫子柒  /  {total_sec:.2f} 秒  /  {k_shots} 镜\n"
        f"换题 → 视觉组 → 音画组 → 原速总装\n\n"
        f"01　换题\n"
        f"按新题重新推演角色与现场，核对每段可用时间。更新 01 总定妆、{grid_labels} 各板起点、03 首帧构图与 04 动作和原声，检查连线与画面依据。\n\n"
        f"02　先点视觉组运行  /  Stage 1–3\n"
        f"Seedream v5.5 生成 9:16 的 2K 定妆卡。Nano Banana 3 Edit 用同一张卡制作 {m_grids} 张 4:5、3 列 × 2 行的 {board_res} 母板。Seedream 再提炼 {keyframes} 竖屏首帧。跨板首帧用双输入保持可见特征，出图后复核。全程只用画布连线。\n\n"
        f"03　再点音画组运行  /  Stage 4\n"
        f"确认 {k_shots} 张首帧后，以个人积分按组运行。每镜只接同号首帧。{video_guide}。均用原声。生成前先询价，实际运行会计费。\n\n"
        f"04　画布交付 {k_shots} 段，另行硬切成片\n"
        f"先按原时间轴转 30 fps、1080 × 1920，再按镜号依次取帧。音画同切，原速 1.0x。\n"
        + "\n".join(frame_lines)
        + f"\n共 {total_frames:,} 帧。核对剪点前后的动作与听位，重复接触逐次核对起音。仅接缝两侧各 8 ms 微淡化。\n"
        f"全片先测响度 I（LUFS）与真峰值 TP（dBTP），再施加唯一固定增益 min(−18 − I, −1 − TP) dB。导出复测真峰值 ≤ −1 dBTP，近满幅采样为零。"
    )

    # Stage 0: Guide Node
    mid_y = max(1200, (k_shots * 410) // 2)
    nodes.append({
        "nodeKey": node_guide_id,
        "name": "00_使用与一键换题量产指南",
        "type": "text",
        "nativeType": "rh-text",
        "data": {
            "position": {"x": 0, "y": mid_y - 500},
            "size": {"width": 650, "height": 1360},
            "groupNodeKey": None,
            "model": None,
            "status": "idle",
            "params": {},
            "content": [guide_text],
            "outputs": [],
            "inputs": [],
        },
    })

    # Stage 1: Cast & Prop Bible Root Node
    nodes.append({
        "nodeKey": node_cast_id,
        "name": "01_总定妆与核心器物资产卡_2K",
        "type": "image",
        "nativeType": "rh-image",
        "data": {
            "position": {"x": 940, "y": mid_y},
            "size": {"width": 380, "height": 220},
            "groupNodeKey": grp_anchors,
            "model": {
                "modelCode": "text-image-seedream-v5.5",
                "modelType": "OPENAPI",
                "mode": "text-image",
            },
            "status": "idle",
            "params": {
                "height": 2560,
                "optimizePromptMode": "standard",
                "outputFormat": "png",
                "prompt": genes["cast_bible_prompt"],
                "watermark": "false",
                "width": 1440,
            },
            "content": [],
            "outputs": [],
            "inputs": [],
        },
    })

    # 每张 4:5 母板最多放五个首帧，另留一格做参照。
    for g_idx, gk in enumerate(grid_keys):
        letter = chr(ord("A") + g_idx)
        gy = 900 + g_idx * 2050
        g_nid = grid_node_ids[gk]
        in_e = add_edge(node_cast_id, g_nid, f"cast_to_{gk}")
        nodes.append({
            "nodeKey": g_nid,
            "name": f"02{letter}_第{g_idx+1}组六宫格分镜母板_{board_res}",
            "type": "image",
            "nativeType": "rh-image",
            "data": {
                "position": {"x": 1660, "y": gy},
                "size": {"width": 380, "height": 220},
                "groupNodeKey": grp_anchors,
                "model": {
                    "modelCode": "image-image-google-nano-banana-3-edit",
                    "modelType": "OPENAPI",
                    "mode": "image-image",
                },
                "status": "idle",
                "params": {
                    "aspectRatio": "4:5",
                    "outputFormat": "png",
                    "prompt": genes["mother_grids"][gk],
                    "resolution": board_res,
                },
                "content": [],
                "outputs": [],
                "inputs": [in_e],
            },
        })

    # 首帧与视频用同一个镜号判断档位，保留模型、原声和时长。
    for s_idx, sk in enumerate(shot_keys):
        sv = shots_dict[sk]
        s_num = s_idx + 1
        key_res, width, height = ("2K", 1440, 2560) if s_num in high else ("1K", 720, 1280)
        sy = 180 + s_idx * 410
        gk = sv["mother_grid_id"]
        kf_id = kf_node_ids[sk]
        vid_id = vid_node_ids[sk]

        kf_inputs = [add_edge(grid_node_ids[gk], kf_id, f"{gk}_to_{sk}")]
        # Use a second generated anchor at each boundary, independently of the prose.
        g_pos = grid_keys.index(gk)
        if (s_idx % 5 == 4) and (g_pos + 1 < m_grids):
            next_gk = grid_keys[g_pos + 1]
            kf_inputs.append(add_edge(grid_node_ids[next_gk], kf_id, f"cross_{next_gk}_to_{sk}"))
        elif (s_idx % 5 == 0) and s_idx > 0:
            prev_sk = shot_keys[s_idx - 1]
            kf_inputs.append(add_edge(kf_node_ids[prev_sk], kf_id, f"continuity_{prev_sk}_to_{sk}"))

        nodes.append({
            "nodeKey": kf_id,
            "name": f"03_镜头{s_num:02d}_首帧_{key_res}",
            "type": "image",
            "nativeType": "rh-image",
            "data": {
                "position": {"x": 2990, "y": sy},
                "size": {"width": 380, "height": 220},
                "groupNodeKey": grp_anchors,
                "model": {
                    "modelCode": "image-image-seedream-v5.5",
                    "modelType": "OPENAPI",
                    "mode": "image-image",
                },
                "status": "idle",
                "params": {
                    "background": "auto",
                    "height": height,
                    "optimizePromptMode": "standard",
                    "outputFormat": "png",
                    "prompt": sv["panel_extract_prompt"],
                    "watermark": "false",
                    "width": width,
                },
                "content": [],
                "outputs": [],
                "inputs": kf_inputs,
            },
        })

        v_in = add_edge(kf_id, vid_id, f"kf_to_vid_{sk}")
        combined_prompt = sv["visual_director_prompt"] + VIDEO_AUDIO_SEPARATOR + sv["native_audio_prompt"]
        dur_str = str(int(sv["gen_duration_sec"]))

        if sk in wan_shots:
            v_node = {
                "nodeKey": vid_id,
                "name": f"04_镜头{s_num:02d}_视频_Wan3",
                "type": "video",
                "nativeType": "rh-video",
                "data": {
                    "position": {"x": 3850, "y": sy},
                    "size": {"width": 380, "height": 220},
                    "groupNodeKey": grp_videos,
                    "model": {
                        "modelCode": "start-video-alibaba-wan-3.0-image-to-video",
                        "modelType": "OPENAPI",
                        "mode": "start-video",
                    },
                    "status": "idle",
                    "params": {
                        "aspectRatio": "9:16",
                        "audio": True,
                        "duration": dur_str,
                        "prompt": combined_prompt,
                        "resolution": resolutions[sk],
                    },
                    "content": [],
                    "outputs": [],
                    "inputs": [v_in],
                },
            }
        else:
            v_node = {
                "nodeKey": vid_id,
                "name": f"04_镜头{s_num:02d}_视频_Flash{resolutions[sk]}",
                "type": "video",
                "nativeType": "rh-video",
                "data": {
                    "position": {"x": 3850, "y": sy},
                    "size": {"width": 380, "height": 220},
                    "groupNodeKey": grp_videos,
                    "model": {
                        "modelCode": "start-video-seedance-2.5-flash-token",
                        "modelType": "OPENAPI",
                        "mode": "start-video",
                    },
                    "status": "idle",
                    "params": {
                        "bitrateMode": None,
                        "conversionSlots": ["all"],
                        "duration": dur_str,
                        "generateAudio": True,
                        "outputFormat": None,
                        "prompt": combined_prompt,
                        "ratio": "adaptive",
                        "realPersonMode": True,
                        "resolution": resolutions[sk],
                        "returnLastFrame": False,
                        "watermark": False,
                    },
                    "content": [],
                    "outputs": [],
                    "inputs": [v_in],
                },
            }
        nodes.append(v_node)

    anchor_members = [node_cast_id, *[grid_node_ids[gk] for gk in grid_keys], *[kf_node_ids[sk] for sk in shot_keys]]
    video_members = [vid_node_ids[sk] for sk in shot_keys]

    workflow_doc: dict[str, Any] = {
        "name": workflow_title,
        "render_settings": {"quality": quality, "hq_shots": sorted(high) if hq_shots else None},
        "counts": {
            "nodes": len(nodes),
            "edges": len(edges),
            "groups": 2,
        },
        "groups": [
            {
                "groupNodeKey": grp_anchors,
                "name": "🚀 Stage1-3_一键运行全片纯内生视觉锚点组",
                "member_count": len(anchor_members),
                "childNodeIds": anchor_members,
            },
            {
                "groupNodeKey": grp_videos,
                "name": f"🎬 Stage4_全片{k_shots}镜异构原生音画视频组",
                "member_count": len(video_members),
                "childNodeIds": video_members,
            },
        ],
        "nle": {
            "fps": 30,
            "frames": total_frames,
            "seconds": round(total_frames / 30.0, 3),
            "framesPerShot": frames_list,
            "speed": 1.0,
            "audioGainFormula": "min(-18.0 - integrated_lufs, -1.0 - true_peak_dbtp)",
        },
        "custom_pet_binding": {
            "enabled": bool(custom_pet_image),
            "pet_image_local_path": str(Path(custom_pet_image).resolve()) if custom_pet_image else None,
        },
        "nodes": nodes,
        "edges": edges,
        "genome": genome_clean,
    }

    c_errs = validate_canvas_dict(workflow_doc)
    if c_errs:
        raise ValueError("Compiled workflow failed pure 0->1 canvas gate:\n- " + "\n- ".join(c_errs))
    return workflow_doc


# ==============================================================================
# 3. CUT REVIEW AND CANONICAL WORKFLOW COPY FOR ANONYMOUS REVIEW
# ==============================================================================

def review_cut(workflow: dict[str, Any], view: str = "both", *, through: int | None = None) -> list[dict[str, Any]]:
    """Validate the edit and show only the requested prefix, without planning notes or later outcomes."""
    if view not in ("picture", "sound", "both"):
        raise ValueError("未知预演方式。")
    nle = workflow.get("nle") if isinstance(workflow, dict) else None
    frames = nle.get("framesPerShot") if isinstance(nle, dict) else None
    if (not isinstance(frames, list) or not frames or nle.get("fps") != 30
            or any(type(n) is not int or n < 1 for n in frames)
            or type(nle.get("frames")) is not int or nle["frames"] != sum(frames)
            or type(nle.get("speed")) not in (int, float) or nle["speed"] != 1):
        raise ValueError("预演需要完整的原速 30 帧剪辑表。")
    if through is not None and (type(through) is not int or not 1 <= through <= len(frames)):
        raise ValueError(f"预演截止镜号应在 1 至 {len(frames)} 之间。")
    nodes, edges = workflow.get("nodes"), workflow.get("edges")
    if (not isinstance(nodes, list) or not isinstance(edges, list)
            or not all(isinstance(n, dict) and isinstance(n.get("nodeKey"), str) and n["nodeKey"]
                       and isinstance(n.get("name"), str) for n in nodes)):
        raise ValueError("请提供含节点及连线的本地编译结果。")
    by_id = {n["nodeKey"]: n for n in nodes}
    videos = sorted((n for n in nodes if n.get("type") == "video"), key=lambda n: n["name"])
    if len(videos) != len(frames) or len(by_id) != len(nodes):
        raise ValueError("视频段数与剪辑表不符，或节点标识不唯一。")
    parents = {}
    for edge in edges:
        if not isinstance(edge, dict) or not isinstance(edge.get("target"), str):
            raise ValueError("连线缺少目标节点。")
        parents.setdefault(edge["target"], []).append((edge.get("source"), edge.get("id")))

    result, cursor = [], 0
    for i, (node, count) in enumerate(zip(videos, frames), 1):
        data = node.get("data")
        inputs = data.get("inputs") if isinstance(data, dict) else None
        link = inputs[0] if isinstance(inputs, list) and len(inputs) == 1 else None
        if not isinstance(link, dict) or not isinstance(link.get("sourceNodeKey"), str):
            raise ValueError(f"第 {i} 段需要一个首帧输入。")
        frame = by_id.get(link["sourceNodeKey"])
        if (not node["name"].startswith(f"04_镜头{i:02d}_") or link.get("targetNodeKey") != node["nodeKey"]
                or parents.get(node["nodeKey"]) != [(link["sourceNodeKey"], link.get("edgeKey"))]
                or not frame or frame.get("type") != "image" or not frame["name"].startswith(f"03_镜头{i:02d}_")):
            raise ValueError(f"第 {i} 段的同号首帧与实际连线不符。")
        params = data.get("params")
        duration = params.get("duration") if isinstance(params, dict) else None
        if not str(duration).isdecimal() or int(duration) * 30 < count:
            raise ValueError(f"第 {i} 段请求时间不足以覆盖保留帧。")
        if view != "picture" and params.get("generateAudio", params.get("audio")) is not True:
            raise ValueError(f"第 {i} 段未开启原声。")
        image_data = frame.get("data")
        image_params = image_data.get("params") if isinstance(image_data, dict) else None
        start = image_params.get("prompt") if isinstance(image_params, dict) else None
        prompt = params.get("prompt")
        fields = prompt.split(VIDEO_AUDIO_SEPARATOR) if isinstance(prompt, str) else []
        if len(fields) != 2 or not all(isinstance(t, str) and t.strip() for t in (start, *fields)):
            raise ValueError(f"第 {i} 段缺少首帧或无法唯一分离画面与原声。")
        row = {"shot": i, "start_frame": cursor, "keep_frames": count, "seconds": round(count / 30, 3)}
        if view != "sound":
            row.update(first_frame=start, action=fields[0])
        if view != "picture":
            row["sound"] = fields[1]
        result.append(row)
        cursor += count
    return result if through is None else result[:through]


def review_span(workflow: dict[str, Any], first: int, last: int, view: str = "both") -> dict[str, Any]:
    """Show the retained interval in viewing order. The gap excludes both endpoint shots."""
    rows = review_cut(workflow, view)
    if type(first) is not int or type(last) is not int or not 1 <= first < last <= len(rows):
        raise ValueError(f"请选择两个递增的镜号，范围为 1 至 {len(rows)}。")
    left, right = rows[first - 1], rows[last - 1]
    gap = right["start_frame"] - left["start_frame"] - left["keep_frames"]
    return {
        "first": left,
        "between_frames": gap, "between_seconds": round(gap / workflow["nle"]["fps"], 3),
        "between": rows[first:last - 1],
        "last": right,
    }


def write_review_html(review: list[dict] | dict, out: Path) -> None:
    """Export only the requested cut range and channels, with no linked resources."""
    rows = [review["first"], *review["between"], review["last"]] if isinstance(review, dict) else review
    page = (SKILL_DIR / "templates" / "review-cut.html").read_text(encoding="utf-8")
    data = json.dumps(rows, ensure_ascii=False).replace("<", r"\u003c")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(page.replace("__CUT_JSON__", data), encoding="utf-8")


def anonymize_workflow_for_arena(workflow_data: dict[str, Any]) -> dict[str, Any]:
    """Recompile available design data and normalize node and edge identifiers for blind review."""
    if "genome" in workflow_data and isinstance(workflow_data["genome"], dict):
        settings = workflow_data.get("render_settings") or {}
        rebuilt = compile_rhtv_workflow(
            workflow_data["genome"],
            workflow_title="猫子柒风格田园宠物AI视频_RH一站式异构工作流",
            seed_tag="CANONICAL_BLIND_SPECIMEN",
            quality=settings.get("quality", "original"),
            hq_shots=settings.get("hq_shots"),
        )
        # 旧版盲评材料中的母板枚举用小写，保持其归档格式。
        if not settings:
            for node in rebuilt["nodes"]:
                if node["name"].startswith("02"):
                    node["data"]["params"]["resolution"] = "4k"
    else:
        rebuilt = copy.deepcopy(workflow_data)

    # Sort nodes deterministically by stage & name and remap nodeKeys/edgeKeys sequentially
    nodes = sorted(rebuilt["nodes"], key=lambda n: n.get("name", ""))
    id_map: dict[str, str] = {}
    for idx, n in enumerate(nodes):
        id_map[n["nodeKey"]] = f"node_{idx:03d}"

    clean_edges = []
    edge_map: dict[str, str] = {}
    raw_edges = rebuilt.get("edges") or (rebuilt.get("canvas_get", {}).get("graph", {}).get("edges") or [])
    sorted_edges = sorted(raw_edges, key=lambda e: (id_map.get(e["source"], ""), id_map.get(e["target"], "")))
    for e_idx, e in enumerate(sorted_edges):
        new_eid = f"edge_{e_idx+1:03d}"
        edge_map[e["id"]] = new_eid
        clean_edges.append({
            "id": new_eid,
            "source": id_map[e["source"]],
            "target": id_map[e["target"]],
            "sourceHandle": "output",
            "targetHandle": "input",
        })

    clean_nodes = []
    for n in nodes:
        d = copy.deepcopy(n["data"])
        d["groupNodeKey"] = "group_anchors" if n["type"] == "image" else ("group_videos" if n["type"] == "video" else None)
        d["content"] = d.get("content", [])
        d["outputs"] = []
        new_ins = []
        for inp in sorted(d.get("inputs", []), key=lambda x: id_map.get(x["sourceNodeKey"], "")):
            new_ins.append({
                "edgeKey": edge_map.get(inp["edgeKey"], "edge_000"),
                "sourceNodeKey": id_map[inp["sourceNodeKey"]],
                "targetNodeKey": id_map[inp["targetNodeKey"]],
                "sourceHandle": "output",
                "targetHandle": "input",
            })
        d["inputs"] = new_ins
        clean_nodes.append({
            "nodeKey": id_map[n["nodeKey"]],
            "name": n["name"],
            "type": n["type"],
            "nativeType": n["nativeType"],
            "data": d,
        })

    return {
        "workflow_schema": "rhTV_oneclick_v4_3",
        "counts": {"nodes": len(clean_nodes), "edges": len(clean_edges), "groups": 2},
        "nle": rebuilt["nle"],
        "nodes": clean_nodes,
        "edges": clean_edges,
    }


# ==============================================================================
# 4. CODEX GPT-6.3-ASTRA GENOME SYNTHESIZERS (REVERSE-VIDEO & GENERATE)
# ==============================================================================

def _build_genome_json_schema(shot_ids: list[str] | None, grid_ids: list[str] | None) -> dict[str, Any]:
    shot_item_schema = {
        "type": "object",
        "additionalProperties": False,
        "required": [
            "mother_grid_id",
            "panel_slot",
            "panel_extract_prompt",
            "gen_duration_sec",
            "nle_frames",
            "preferred_model",
            "visual_director_prompt",
            "native_audio_prompt",
        ],
        "properties": {
            "mother_grid_id": {"type": "string"},
            "panel_slot": {"type": "string", "enum": ["row1_col1", "row1_col2", "row1_col3", "row2_col1", "row2_col2"]},
            "panel_extract_prompt": {"type": "string"},
            "gen_duration_sec": {"type": "integer"},
            "nle_frames": {"type": "integer"},
            "preferred_model": {"type": "string", "enum": ["flash", "wan3"]},
            "visual_director_prompt": {"type": "string"},
            "native_audio_prompt": {"type": "string"},
        },
    }

    if shot_ids and grid_ids:
        mg_schema = {
            "type": "object",
            "additionalProperties": False,
            "required": grid_ids,
            "properties": {gid: {"type": "string"} for gid in grid_ids},
        }
        shots_schema = {
            "type": "object",
            "additionalProperties": False,
            "required": shot_ids,
            "properties": {sid: shot_item_schema for sid in shot_ids},
        }
    else:
        # Flexible shot count represented as an ordered array then converted to a dict
        mg_schema = {
            "type": "array",
            "minItems": 2,
            "maxItems": 4,
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["grid_id", "prompt"],
                "properties": {"grid_id": {"type": "string"}, "prompt": {"type": "string"}},
            },
        }
        shots_schema = {
            "type": "array",
            "minItems": 9,
            "maxItems": 18,
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["shot_id", *shot_item_schema["required"]],
                "properties": {"shot_id": {"type": "string"}, **shot_item_schema["properties"]},
            },
        }

    return {
        "type": "object",
        "additionalProperties": False,
        "required": ["title", "cast_bible_prompt", "mother_grids", "shots"],
        "properties": {
            "title": {"type": "string"},
            "cast_bible_prompt": {"type": "string"},
            "mother_grids": mg_schema,
            "shots": shots_schema,
        },
    }


def _raw_codex_to_genome(raw: dict[str, Any]) -> dict[str, Any]:
    mgs = raw["mother_grids"]
    if isinstance(mgs, list):
        mg_dict = {item["grid_id"]: item["prompt"] for item in mgs}
    else:
        mg_dict = dict(mgs)

    shs = raw["shots"]
    if isinstance(shs, list):
        sh_dict = {}
        for idx, item in enumerate(shs):
            sid = f"shot_{idx+1:02d}"
            cp = {k: v for k, v in item.items() if k != "shot_id"}
            sh_dict[sid] = cp
    else:
        sh_dict = dict(shs)

    return {
        "modality": "video",
        "generation": "maoziqi_v1",
        "backbone_video_model": "start-video-seedance-2.5-flash-token",
        "hard_invariants": {
            "max_visual_chars_per_shot": 140,
            "max_audio_chars_per_shot": 55,
            "single_anchor_first_frame_only": True,
            "zero_post_code_color_blur_warp_synth": True,
            "total_nle_frames": sum(int(v["nle_frames"]) for v in sh_dict.values()),
        },
        "genes": {
            "cast_bible_prompt": raw["cast_bible_prompt"],
            "mother_grids": mg_dict,
            "global_negative_prompt": DEFAULT_GLOBAL_NEGATIVE,
            "shots": sh_dict,
        },
    }


def _run_codex_structured(prompt: str, schema: dict[str, Any], images: list[Path], workdir: Path) -> dict[str, Any]:
    with tempfile.TemporaryDirectory(prefix="maoziqi_codex_") as td:
        td_p = Path(td)
        schema_p = td_p / "schema.json"
        schema_p.write_text(json.dumps(schema, ensure_ascii=False, indent=2), encoding="utf-8")

        model = "gpt-6.3-astra"
        cmd = [
            CODEX_BIN, "exec", "-m", model,
            "-c", 'model_reasoning_effort="high"',
            "--enable", "file_backed_tool_audio",
            "-c", 'approval_policy="never"',
            "-c", "mcp_servers.rhTV.enabled=false",
            "-c", "mcp_servers.runninghub.enabled=false",
            "-c", "mcp_servers.Knowledge.enabled=false",
            "-c", "mcp_servers.Dcode.enabled=false",
            "-c", "mcp_servers.zentao_delivery.enabled=false",
            "--ephemeral", "--skip-git-repo-check", "-s", "read-only",
            "-C", str(workdir),
        ]
        for img in images:
            cmd += ["-i", str(img)]
        cmd += ["--output-schema", str(schema_p)]
        last_err = None
        for attempt in range(3):
            out_p = td_p / f"out_{attempt}.json"
            res = subprocess.run([*cmd, "-o", str(out_p), prompt], capture_output=True, text=True)
            if res.returncode:
                last_err = (res.stderr or res.stdout or f"returncode={res.returncode}")[-600:]
                continue
            try:
                result = json.loads(out_p.read_text(encoding="utf-8"))
            except (OSError, ValueError) as exc:
                last_err = str(exc)
                continue
            if isinstance(result, dict) and result:
                print(f"[maoziqi-writer] structured reply via Codex {model}", file=sys.stderr)
                return result
            last_err = "Expected a nonempty JSON object."
        raise RuntimeError(f"Codex structured exec failed after 3 attempts: {last_err}")


def _extract_agy_structured_payload(stdout_txt: str) -> dict[str, Any] | None:
    txt = (stdout_txt or "").strip()
    if not txt:
        return None
    candidates = [txt] + [ln.strip() for ln in reversed(txt.splitlines()) if ln.strip().startswith("{")]
    for cand in candidates:
        try:
            env = json.loads(cand)
        except Exception:
            continue
        if isinstance(env, dict):
            if isinstance(env.get("structured_output"), dict) and env["structured_output"]:
                return env["structured_output"]
            resp_str = env.get("response")
            if isinstance(resp_str, str) and "{" in resp_str:
                m_json = re.search(r"\{[\s\S]*\}", resp_str)
                if m_json:
                    try:
                        parsed = json.loads(m_json.group(0))
                        if isinstance(parsed, dict) and parsed:
                            return parsed
                    except Exception:
                        pass
            if "status" not in env and env:
                return env
    return None


def _run_agy_structured(
    prompt: str,
    schema: dict[str, Any],
    images: list[Path],
    workdir: Path,
    model: str = DEFAULT_AGY_CREATOR_MODEL,
    allow_codex_fallback: bool = True,
    trace: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Invoke Antigravity CLI (`agy`) in non-interactive sandboxed JSON-schema mode, with multi-model fallback."""
    trace = trace if trace is not None else {}
    if not Path(AGY_BIN).exists():
        if allow_codex_fallback:
            trace["engine"] = "codex (fallback: agy missing)"
            return _run_codex_structured(prompt, schema, images, workdir)
        raise FileNotFoundError(f"Antigravity CLI binary not found at {AGY_BIN}")

    with tempfile.TemporaryDirectory(prefix="maoziqi_agy_") as td:
        td_p = Path(td)
        schema_p = td_p / "schema.json"
        schema_p.write_text(json.dumps(schema, ensure_ascii=False, indent=2), encoding="utf-8")

        full_prompt = prompt
        add_dirs = [workdir]
        if images:
            staged_refs = []
            for idx, img in enumerate(images):
                dst_img = td_p / f"ref_image_{idx+1}{img.suffix or '.jpg'}"
                shutil.copy2(img, dst_img)
                staged_refs.append(str(dst_img))
            add_dirs.append(td_p)
            full_prompt = (
                f"【附带参考图像文件（请先用 read_file 查看图像特征）】：{', '.join(staged_refs)}\n\n"
                + prompt
            )

        models_to_try = [model]
        if DEFAULT_AGY_FALLBACK_MODEL not in models_to_try:
            models_to_try.append(DEFAULT_AGY_FALLBACK_MODEL)

        last_err = ""
        for try_m in models_to_try:
            cmd = [
                AGY_BIN,
                "-p",
                full_prompt,
                "--model",
                try_m,
                "--effort",
                "high",
                "--json-schema",
                str(schema_p),
                "--output-format",
                "json",
                "--disable-slash-commands",
                "--sandbox",
                "--dangerously-skip-permissions",
            ]
            for d in add_dirs:
                cmd += ["--add-dir", str(d)]
            for _attempt in range(2):
                res = subprocess.run(cmd, cwd=str(workdir), capture_output=True, text=True)
                if res.returncode == 0:
                    payload = _extract_agy_structured_payload(res.stdout)
                    if payload is not None:
                        print(f"[maoziqi-writer] structured reply via Antigravity {try_m}", file=sys.stderr)
                        trace["engine"] = f"antigravity {try_m}"
                        return payload
                last_err = f"[{try_m} rc={res.returncode}] {(res.stderr or res.stdout or '')[-500:]}"

        if allow_codex_fallback:
            print(f"[WARN] Antigravity CLI failed ({last_err}), falling back to Codex CLI...", file=sys.stderr, flush=True)
            trace["engine"] = "codex (fallback: agy failed)"
            return _run_codex_structured(prompt, schema, images, workdir)
        raise RuntimeError(f"Antigravity CLI structured exec failed: {last_err}")


def _compute_empirical_gen_duration(nle_frames: int) -> int:
    """Reserve at least 18 frames of editing headroom at 30 fps."""
    if type(nle_frames) is not int or not 1 <= nle_frames <= 342:
        raise ValueError("新创保留帧数须为正整数，且连同剪辑余量不能超过 12 秒。")
    return max(4, (nle_frames + 18 + 29) // 30)


def _creative_profiles(doc: dict[str, Any] | None) -> list[tuple[list[int], int]]:
    """Only measured lengths and model counts enter the creative prior."""
    rows = doc.get("real_top20_profiles") if isinstance(doc, dict) else None
    profiles = []
    for row in rows if isinstance(rows, list) else []:
        if not isinstance(row, dict):
            continue
        frames, count = row.get("frames_per_shot"), row.get("wan3_count")
        if (isinstance(frames, list) and 9 <= len(frames) <= 24
                and all(type(n) is int and 0 < n <= 342 for n in frames)
                and type(count) is int and 0 <= count <= len(frames)):
            profiles.append((frames, count))
    return profiles


def _timeline_distance(a: list[int], b: list[int]) -> tuple[float | None, float, float]:
    """Pearson r, mean absolute frame error, max normalized internal cut displacement."""
    if len(a) != len(b) or len(a) < 2:
        raise ValueError("需要同镜数且至少两镜的帧表")
    x, y = np.asarray(a, dtype=float), np.asarray(b, dtype=float)
    r = float(np.corrcoef(x, y)[0, 1]) if np.ptp(x) and np.ptp(y) else None
    delta = x.cumsum()[:-1] / x.sum() - y.cumsum()[:-1] / y.sum()
    return r, float(np.mean(abs(x - y))), float(max(abs(delta)))


def _check_timeline(frames: list[int], profiles: list[tuple[list[int], int]]) -> None:
    for ref, _ in profiles:
        if len(ref) != len(frames):
            continue
        r, mae, gap = _timeline_distance(frames, ref)
        if frames == ref or (r is not None and ((r > .95 and mae < 10) or (r > .98 and gap < .01))):
            raise ValueError(f"时间轴近重复 (r={r}, MAE={mae:.2f}帧, D={gap:.3%})，"
                             "请重新安排事件和停顿，不能微调帧数。")


def _sample_empirical_rhythm_blueprint(
    rng: random.Random, profiles: list[tuple[list[int], int]], target: list[int],
    windows: list[tuple[int, int]],
) -> list[int]:
    """Select within author-supplied action windows. Never pass reference order to the writer."""
    if len(windows) != len(target) or any(not 0 < lo <= hi <= 342 for lo, hi in windows):
        raise ValueError("请按镜数重排动作，每镜需在生成余量内完成。")
    k = len(target)
    # A copied action plan must be rejected even if discretionary holds could hide it.
    _check_timeline([(lo + hi) // 2 for lo, hi in windows], profiles)
    if sum(lo for lo, _ in windows) > 2640 or sum(hi for _, hi in windows) < 1260:
        raise ValueError("动作总时长超出 42–88 秒，请重排工序与省略处。")
    # Group by observed precision, never quantize the terminal remainder.
    step = 3 if all(n % 3 == 0 for n in target[:-1]) else 1
    peers = [a for a, _ in profiles if all(n % 3 == 0 for n in a[:-1]) == (step == 3)]
    # Each film starts with equal mass per position class. A long work should
    # not dominate the middle just because it has more nodes. Give more mass
    # to films with similar time per node (one second apart = half weight).
    mean_frames = sum(target) / k
    pools = []
    for part in (slice(0, 1), slice(1, -1), slice(-1, None)):
        values, mass = [], []
        for a in peers:
            segment = a[part]
            affinity = 1 / (1 + ((sum(a) / len(a) - mean_frames) / 30) ** 2)
            values.extend(segment)
            mass.extend([affinity / len(segment)] * len(segment))
        pools.append((np.asarray(values), np.asarray(mass) / np.mean(mass)))
    # A grid applies to the whole work. One off-grid cut shifts every later
    # boundary, even when all remaining lengths are valid multiples of step.
    supports = [np.arange(lo + (-lo % step), hi + 1, step) for lo, hi in windows[:-1]]
    supports.append(np.arange(windows[-1][0], windows[-1][1] + 1))
    blocked = [str(i + 1) for i, support in enumerate(supports) if not support.size]
    if blocked:
        raise ValueError(f"第{'、'.join(blocked)}段的可剪区间没有符合本片步长的切点。"
                         "复核动作衔接和真实可留余势，必要时拆并动作，不能插帧或提前截断。")

    def draw(i, support, size):
        pool, mass = pools[0 if i == 0 else 2 if i == k - 1 else 1]
        # Smooth every window. Three distinct values can still be dominated
        # by one common duration. Keep some mass on nearby legal cuts.
        distances = support[:, None] - pool
        counts = (distances == 0) @ mass
        density = (1 / (1 + (distances / 12) ** 2)) @ mass
        weights = counts + max(2, counts.sum() / 4) * density / density.sum()
        return rng.choices(support.tolist(), weights=weights.tolist(), k=size)

    choices = [draw(i, support, 256) for i, support in enumerate(supports)]

    # Compare viewing time and changes of pace, never the spelling of a frame count.
    def features(rows):
        x = np.atleast_2d(np.asarray(rows, dtype=float))
        jumps = np.abs(np.diff(x, axis=1))
        return np.column_stack((x.mean(axis=1), x.std(axis=1), np.median(x, axis=1),
                                jumps.mean(axis=1), np.median(jumps, axis=1)))

    candidates = np.array(list(zip(*choices)))
    total = candidates.sum(axis=1)
    candidates = candidates[(total >= 1260) & (total <= 2640)]
    if not len(candidates):
        # Condition on the *quantized* bounds of the remaining shots. The
        # last support is contiguous and can end on any frame within its hold.
        remaining_min = sum(int(a[0]) for a in supports)
        remaining_max = sum(int(a[-1]) for a in supports)
        row, used = [], 0
        for i, support in enumerate(supports):
            remaining_min -= int(support[0])
            remaining_max -= int(support[-1])
            lo, hi = 1260 - used - remaining_max, 2640 - used - remaining_min
            feasible = (support >= lo) & (support <= hi)
            if not feasible.any():
                raise ValueError("按本片精度取切点后总长无法落入 42–88 秒，请重排动作与停留。")
            # Refit on the feasible support, even for cuts missed in the first batch.
            row.append(draw(i, support[feasible], 1)[0])
            used += row[-1]
        candidates = np.array([row])
    # Keep the joint count, duration and rhythm of the draw. Only use
    # aggregate features, never distances to corresponding shot positions.
    comparable = [a for a in peers if abs(len(a) - k) <= 2 and 1260 <= sum(a) <= 2640]
    expected = np.vstack([features(a) for a in (comparable if len(comparable) >= 3 else peers)])
    # A nearly constant feature in a small pool must not dominate the draw.
    scale = np.maximum(expected.std(axis=0), mean_frames / 10)
    unique = np.unique(candidates, axis=0)
    scores = np.sum(((features(unique) - features(target)) / scale) ** 2, axis=1)
    selected = unique[rng.choice(np.argsort(scores)[:4].tolist())].tolist()
    _check_timeline(selected, profiles)
    return selected


def _sample_creative_timeline(
    rng: random.Random,
    profiles: list[tuple[list[int], int]],
) -> tuple[list[int], int]:
    """Choose a fresh edit budget. Individual cuts follow measured sampling precision."""
    targets = [(a, w) for a, w in profiles if 9 <= len(a) <= 16 and 1260 <= sum(a) <= 2640]
    if not targets:
        raise ValueError("没有符合剪辑预算的数值先验，请核对 templates/corpus_statistical_priors.json。")
    # Use only population ranges here. The writer never receives reference order or titles.
    bounds = []
    for part in (slice(0, 1), slice(1, -1), slice(-1, None)):
        pool = [n for a, _ in targets for n in a[part]]
        bounds.append((min(pool), max(pool)))
    for _ in range(96):
        target, wan_target = rng.choice(targets)
        windows = [bounds[0], *([bounds[1]] * (len(target) - 2)), bounds[2]]
        try:
            frames = _sample_empirical_rhythm_blueprint(rng, profiles, target, windows)
        except ValueError:
            continue
        if sum(_compute_empirical_gen_duration(n) <= 10 for n in frames) >= wan_target:
            return frames, wan_target
    raise ValueError("无法在先验范围内生成满足总时长、模型预算与去重要求的剪辑表。")


def _validate_corpus_prose_parity(
    raw: dict[str, Any],
    shots_skeleton: list[dict[str, Any]],
    wan_target: int,
    use_cn_ratio: bool,
    slot_names: list[str],
    *,
    pair_shots: set[str] | None = None,
) -> list[str]:
    """Compatibility entry point for creative structure, timing and media contracts.

    The production table owns timing and routing coordinates. Wording, cast dynamics,
    scene changes and sound design require a director's review.
    """
    if not isinstance(raw, dict) or not shots_skeleton:
        return ["需要完整分镜及非空剪辑表。"]
    if len(slot_names) != 6 or len(set(slot_names)) != 6 or not all(slot_names):
        return ["六宫格需要六个互不重复的格位名。"]
    grid_ids = [f"grid_{chr(65+i)}" for i in range(math.ceil(len(shots_skeleton) / 5))]
    shot_ids = [s["shot_id"] for s in shots_skeleton]
    grids, shots = raw.get("mother_grids"), raw.get("shots")
    if not isinstance(grids, dict) or set(grids) != set(grid_ids):
        return [f"按锁定表交齐母板 {grid_ids}。"]
    if not isinstance(shots, dict) or set(shots) != set(shot_ids) or any(not isinstance(s, dict) for s in shots.values()):
        return [f"按锁定表交齐镜头 {shot_ids}。"]

    errs: list[str] = []
    if not isinstance(raw.get("title"), str) or not raw["title"].strip():
        errs.append("缺少片名。")
    portrait = re.compile(r"九比十六|(?<!\d)9\s*[:：比]\s*16(?!\d)")
    board = re.compile(r"四比五|(?<!\d)4\s*[:：比]\s*5(?!\d)")
    layout = re.compile(r"(?:三|3)\s*列\s*[×xX*、,，]?\s*(?:两|二|2)\s*行|3\s*[×xX*]\s*2")
    internal = re.compile(r"row[12]_col[123]|grid_[A-Z]\b|shot_\d+|nle_frames|gen_duration_sec", re.I)

    def text_field(value, label):
        value = sanitize_positive_prompt(value)
        if internal.search(value):
            errs.append(f"{label} 含内部字段名，请将工程信息留在结构化字段。")
        return value

    raw["cast_bible_prompt"] = text_field(raw.get("cast_bible_prompt"), "cast_bible_prompt")
    for gid in grid_ids:
        text = grids[gid] = text_field(grids[gid], gid)
        if not board.search(text) or not layout.search(text):
            errs.append(f"{gid} 需明确 4:5 母板和三列两行布局。")
        positions = [text.find(slot) for slot in slot_names]
        if -1 in positions or positions != sorted(positions):
            errs.append(f"{gid} 按顺序标明六个格位 {'、'.join(slot_names)}。")
        else:
            ends = positions[1:] + [len(text)]
            for name, start, end in zip(slot_names, positions, ends):
                if not re.search(r"\w", text[start + len(name):end]):
                    errs.append(f"{gid} 的 {name} 缺少画面内容。")

    wan_count = 0
    for i, row in enumerate(shots_skeleton):
        sid = row["shot_id"]
        sv = shots[sid]
        for key in ("nle_frames", "gen_duration_sec", "mother_grid_id", "panel_slot"):
            sv[key] = row[key]
        for key in ("panel_extract_prompt", "visual_director_prompt", "native_audio_prompt"):
            sv[key] = text_field(sv.get(key), f"{sid}.{key}")
        panel = sv["panel_extract_prompt"]
        if not portrait.search(panel) or slot_names[i % 5] not in panel:
            errs.append(f"{sid} 首帧须指定 {slot_names[i % 5]} 和 9:16 画幅。")
        if sv.get("preferred_model") not in ("flash", "wan3"):
            errs.append(f"{sid} 请选择 flash 或 wan3。")
        wan_count += sv.get("preferred_model") == "wan3"
    if wan_count != wan_target:
        errs.append(f"本次工程的 wan3 预算为 {wan_target} 段，当前为 {wan_count} 段。请在合格镜头内按动作需要分配。")
    _, gate_errors = normalize_and_validate_genome(_raw_codex_to_genome(raw))
    return errs + gate_errors


def reverse_video_to_workflow(
    video_path: Path, out_workflow_path: Path, desc_hint: str = "", *,
    quality: str = "economy", hq_shots: list[int] | None = None,
) -> dict[str, Any]:
    work_sub = out_workflow_path.parent / f"_forensics_{out_workflow_path.stem}"
    forensics = preanalyze_video(video_path, work_sub)
    shot_ids = [s["shot_id"] for s in forensics["shots"]]
    grid_ids = forensics["mother_grid_ids"]
    schema = _build_genome_json_schema(shot_ids, grid_ids)

    style_bible = (SKILL_DIR / "references" / "maoziqi-style-bible.md").read_text(encoding="utf-8")
    rhtv_spec = (SKILL_DIR / "references" / "rhtv-oneclick-workflow-spec.md").read_text(encoding="utf-8")

    prompt = (
        f"你是猫子柒 AI 视频逆向总导演。请严格按以下规范对真实猫子柒原片进行完整多模态理解并输出还原级四层解耦 Genome：\n\n"
        f"【原片与预分析证据（位于当前目录）】\n"
        f"1. 原视频文件：`{forensics['video_path']}`（可按需调用 `video_understanding` 核查关键动作细节）\n"
        f"2. 全片逐镜首/中/尾高清故事板图已作为图片附件传入（`{forensics['storyboard_path']}`）\n"
        f"3. 提取音轨：`{forensics['audio_wav_path']}`\n"
        f"4. 原片标题线索：{desc_hint or video_path.stem}\n"
        f"5. 精确切镜帧表（必须 100% 严格沿用每个 shot_id 的 mother_grid_id、panel_slot、nle_frames 与 gen_duration_sec）：\n"
        f"{json.dumps(forensics['shots'], ensure_ascii=False, indent=2)}\n\n"
        f"【猫子柒风格圣经】\n{style_bible}\n\n"
        f"【画布拓扑与剪辑预算】\n{rhtv_spec}\n"
        "只还原本片有依据的角色、现场关系、动作、物态、剪辑和可闻声源。题名和后续结果不能证明早先的动机。"
        "按原片保留安静、留白和省略。缺少证据时不引入新事件或默认角色。\n"
        "还原物体的用途、形态和材质，去除品牌、字幕与水印信息。"
        "画面和原声用正向的感知描述，具体时间、像素与电平只放在工程字段。\n"
        "按实际动作难度与可用时长选择 preferred_model。精细局部优先 wan3，其余用 flash。"
    )

    raw = _run_codex_structured(prompt, schema, [Path(forensics["storyboard_path"])], work_sub)
    # Lock exact nle_frames, gen_duration_sec, mother_grid_id, panel_slot from forensics
    for s_meta in forensics["shots"]:
        sid = s_meta["shot_id"]
        if sid in raw["shots"]:
            raw["shots"][sid]["nle_frames"] = s_meta["nle_frames"]
            raw["shots"][sid]["gen_duration_sec"] = s_meta["gen_duration_sec"]
            raw["shots"][sid]["mother_grid_id"] = s_meta["mother_grid_id"]
            raw["shots"][sid]["panel_slot"] = s_meta["panel_slot"]

    genome = _raw_codex_to_genome(raw)
    wf = compile_rhtv_workflow(
        genome,
        workflow_title=f"猫子柒原片还原RH工作流_{raw['title']}",
        seed_tag=video_path.stem, quality=quality, hq_shots=hq_shots,
    )
    out_workflow_path.parent.mkdir(parents=True, exist_ok=True)
    out_workflow_path.write_text(json.dumps(wf, ensure_ascii=False, indent=2), encoding="utf-8")
    return wf


def director_draft(plan: dict[str, Any], seconds: int | None = None) -> dict[str, Any]:
    """Validate the very same draft that will be compiled. Never resample a directed cut."""
    raw = director_plan.build_draft(plan, seconds, PANEL_SLOTS, _compute_empirical_gen_duration)
    rows = [dict(shot_id=sid, **shot) for sid, shot in raw["shots"].items()]
    wan_count = sum(row["preferred_model"] == "wan3" for row in rows)
    errors = _validate_corpus_prose_parity(raw, rows, wan_count, True, director_plan.SLOTS)
    for sid, shot in raw["shots"].items():
        if any(VIDEO_AUDIO_SEPARATOR in shot[key] for key in ("visual_director_prompt", "native_audio_prompt")):
            errors.append(f"{sid} 的 action 和 sound 请直接写内容，去掉原声分隔标记。")
    if errors:
        raise ValueError("\n".join(errors))
    return raw


def generate_creative_workflow(
    out_workflow_path: Path,
    pet_image: Path | None = None,
    pet_desc: str | None = None,
    plot_desc: str | None = None,
    seed: int | None = None,
    engine: str = "auto",
    agy_model: str = DEFAULT_AGY_CREATOR_MODEL,
    seconds: int | None = None,
    quality: str = "economy",
    hq_shots: list[int] | None = None,
) -> dict[str, Any]:
    """Use a story-led plan for a requested runtime, otherwise preserve the legacy sampler."""
    if seconds is not None and (type(seconds) is not int or not 30 <= seconds <= 60):
        raise ValueError("--seconds 需为 30–60 的整数。")
    rng = random.Random(seed)
    style_bible = (SKILL_DIR / "references" / "maoziqi-style-bible.md").read_text(encoding="utf-8")
    rhtv_spec = (SKILL_DIR / "references" / "rhtv-oneclick-workflow-spec.md").read_text(encoding="utf-8")
    craft_dir = SKILL_DIR / "skills" / "maoziqi-director-writer" / "references"
    craft = (craft_dir / "story.md").read_text(encoding="utf-8")
    if seconds is None:
        bp = _sample_blueprint(rng, plot_desc, pet_desc, seed)
        shots_skeleton, slot_names = bp["shots_skeleton"], bp["slot_names_cn"]
        count, total_sec = bp["shot_count"], bp["total_duration_sec"]
        num_grids, wan_target = len(bp["mother_grid_ids"]), bp["wan3_target_count"]
        schema = bp["raw_draft_json_schema"]
        ratio_916, ratio_45 = "九比十六", "四比五"
        timing = f"{count} shots ({total_sec:.2f}s)"
    else:
        schema = director_plan.plan_schema()
        timing = f"director ({seconds}s)"
    imgs = [pet_image.resolve()] if pet_image and pet_image.is_file() else []
    if pet_image and not imgs:
        raise FileNotFoundError(f"未找到指定的角色图 {pet_image}")
    roles: list[str] = []
    if imgs:
        roles.append("按所附角色图确认可见的物种、体态和外观。")
    if pet_desc and pet_desc.strip():
        roles.append(pet_desc.strip())
    if not roles:
        roles.append(
            "仅在题意未另定角色时采用默认双猫。主理人是修长纯白短毛猫，肩颈分明，腿细尾长，浅粉鼻，白须，正对镜头时画面左眼冰蓝、右眼琥珀金。"
            "搭档是矮胖浅暖橘细虎斑，宽圆厚腮、浅白口鼻、圆琥珀眼、短腰圆腹、粗环尾。"
            "前者专注利落，后者贪嘴好奇、爱帮倒忙。角色的性格用当下的取舍表现。"
        )
    topic = (plot_desc or "").strip()
    if not topic:
        season = rng.choice(("春", "夏", "秋", "冬"))
        topic = f"从{season}季的乡村生活自拟一个新题材。按角色能力和现场条件选择日常活动。"

    prompt = (
        "为猫子柒风格的田园宠物短片编写原创四层分镜 JSON。只使用本次输入与下列规范，"
        "不查找其他作品、示例、历史提示词、评审记录或文件。题意中指定的角色、数量、关系、情节与结局优先。\n"
        f"【角色】{''.join(roles)}\n【题意】{topic}\n\n"
        f"【导演手册】\n{style_bible}\n"
        f"【导演与编剧】\n{craft}\n【编译规范】\n{rhtv_spec}\n"
    )
    if seconds is not None:
        plan_format = (craft_dir / "plan.md").read_text(encoding="utf-8")
        prompt += (
            f"【导演稿格式】\n{plan_format}\n本片恰好 {seconds} 秒，共 {seconds*30} 帧。"
            "先推演不同的戏，再按最贴题的一种安排镜头和帧数。只交所选导演稿 JSON。"
        )
    else:
        prompt += (
            f"【工程表】{count} 段，剪辑后 {total_sec:.2f} 秒，{num_grids} 张母板。"
            "原样使用每个 shot_id 对应的 mother_grid_id、panel_slot、nle_frames、gen_duration_sec。"
            "duration_sec 是保留时长的近似秒数，按 nle_frames 排演。动作排定后再对照板号和模型预算。\n"
            f"{json.dumps(shots_skeleton, ensure_ascii=False)}\n"
            "【输出】直接交付 title、cast_bible_prompt、mother_grids、shots，不加解释。"
            f"母板为{ratio_45}三列两行，按{'、'.join(slot_names)}的顺序分别写出静态画面。"
            f"每镜 panel_extract_prompt 指明表中的中文格名和{ratio_916}竖幅，跨板交界双输入帧自然标明主母板取景格与副输入校准的共享特征。"
            "visual_director_prompt 写单一时间流速下机位与保留时间内能完成的动作，打算和判断由动作显出。"
            "native_audio_prompt 保持同短场内环境声连贯且符合天气，随户外、院落、近灶与时段转换自然调整环境声底远近疏密"
            "（避免全片逾一分钟通铺单一高频虫鸣），写当镜同步动作声、动物声或画外人声短话，禁用零星综艺乐器提示音。\n"
            "正向描述现场，工程代号与精确时间、像素、电平只填工程字段。"
            f"在 gen_duration_sec 不超过 10 的镜头中按画面难点选 {wan_target} 段 preferred_model 为 wan3"
            "（优先给微距材质相变、纯延时或高密度近景手艺，不给两秒级静态反应短镜），"
            "其余为 flash。模型分配不能改变事件或新增展示镜头。"
        )

    req_engine = os.environ.get("MAOZIQI_CREATOR_ENGINE", "").strip().lower() or engine.strip().lower() or "auto"
    has_codex = Path(CODEX_BIN).exists()
    has_agy = Path(AGY_BIN).exists()
    has_claude = Path(CLAUDE_BIN).exists()
    if req_engine == "agy":
        selected_engine = "agy" if has_agy else ("codex" if has_codex else "claude")
    elif req_engine == "claude":
        selected_engine = "claude" if has_claude else ("codex" if has_codex else "agy")
    elif req_engine == "codex":
        selected_engine = "codex"
    else:
        selected_engine = "codex" if has_codex else ("agy" if has_agy else ("claude" if has_claude else "codex"))
    use_agy = (selected_engine == "agy") and has_agy
    use_claude = (selected_engine == "claude") and has_claude
    engine_label = (
        f"Antigravity {agy_model}" if use_agy else ("Claude Code CLI" if use_claude else "Codex gpt-6.3-astra")
    )
    print(
        f"[maoziqi-creator] Engine={engine_label} | "
        f"Timeline={timing} | Requested={req_engine} | "
        f"SHA256 prefixes style={_det_hex(style_bible, 12)} spec={_det_hex(rhtv_spec, 12)}",
        flush=True,
    )

    base_prompt = prompt
    raw: dict[str, Any] = {}
    last_errs: list[str] = []
    engines: list[str] = []
    plan = None
    for attempt in range(4):
        # No archived works, prior drafts or judge files in the creative working directory.
        with tempfile.TemporaryDirectory(prefix="maoziqi_write_") as td:
            room = Path(td)
            if use_agy:
                trace: dict[str, Any] = {}
                raw = _run_agy_structured(prompt, schema, imgs, room, model=agy_model, allow_codex_fallback=has_codex,
                                          trace=trace)
                engines.append(trace.get("engine", f"antigravity {agy_model} (unconfirmed)"))
            elif use_claude:
                raw = _run_claude_structured(prompt, schema, imgs, room)
                engines.append("claude")
            else:
                raw = _run_codex_structured(prompt, schema, imgs, room)
                engines.append("codex")

        if seconds is None:
            parity_errs = _validate_corpus_prose_parity(raw, shots_skeleton, wan_target, True, slot_names)
        else:
            try:
                plan = raw
                raw = director_draft(plan, seconds)
                parity_errs = []
            except ValueError as exc:
                parity_errs = str(exc).splitlines()
        if not parity_errs:
            last_errs = []
            break
        last_errs = parity_errs
        print(f"[maoziqi-creator] Attempt {attempt+1}/4 workflow contract caught {len(parity_errs)} item(s); repairing...", flush=True)
        if attempt < 3:
            err_bullets = "\n".join(f"- {e}" for e in parity_errs[:18])
            prompt = (
                base_prompt
                + f"\n\n【第 {attempt+1} 稿工程检查】保持目标总时长与无关内容，已有锁定表时沿用原表。沿输入同步修复受影响的参照和状态。"
                "按上面的顺序复看改动前后，缩写时保留判断和行动所依据的声画。重交完整 JSON。\n"
                + err_bullets
                + "\n\n【本次待修稿】\n"
                + json.dumps(raw, ensure_ascii=False)
            )

    if last_errs:
        raise ValueError("Creative workflow failed workflow contract after 4 attempts:\n- " + "\n- ".join(last_errs))

    genome = _raw_codex_to_genome(raw)
    wf = compile_rhtv_workflow(
        genome,
        workflow_title=f"猫子柒AI视频一键生成工作流_{raw['title']}",
        seed_tag=f"gen_{raw['title']}_{seed or 0}",
        custom_pet_image=str(pet_image) if pet_image else None,
        quality=quality, hq_shots=hq_shots,
    )
    out_workflow_path.parent.mkdir(parents=True, exist_ok=True)
    out_workflow_path.write_text(json.dumps(wf, ensure_ascii=False, indent=2), encoding="utf-8")
    if plan is not None:
        out_workflow_path.with_suffix(".director.json").write_text(
            json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8")
    # Run record for postmortems. It stays beside the draft and never enters an anonymous copy.
    out_workflow_path.with_name(out_workflow_path.stem + ".creator_run.json").write_text(json.dumps({
        "requested_engine": req_engine, "engines_per_attempt": engines, "seed": seed,
        "style_sha256_prefix": _det_hex(style_bible, 12), "spec_sha256_prefix": _det_hex(rhtv_spec, 12),
        "story_sha256_prefix": _det_hex(craft, 12), "requested_seconds": seconds,
        "render_settings": wf["render_settings"],
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    return wf


def run_odd_one_out_blind_judge(
    sandbox_dir: Path,
    out_verdict_path: Path,
    judge_engine: str = "codex",
    agy_model: str = DEFAULT_AGY_JUDGE_MODEL,
) -> dict[str, Any]:
    """Keep the five-item CLI result format, sharing the isolated RSI director rubric."""
    files = {p.name for p in sandbox_dir.glob("Specimen_*") if p.is_file() and not p.is_symlink()}
    if files != {f"Specimen_{i}.json" for i in range(1, 6)}:
        raise ValueError("五选一需要五份连续编号的匿名工作流。")
    arena = _load_arena()
    votes: dict[str, Any] = {}
    with tempfile.TemporaryDirectory(prefix="maoziqi_judge_") as td:
        result = arena.run_director_odd_one_out_judge(
            sandbox_dir, Path(td) / "review.json", style_brief="田园宠物短片",
            judge_cli=judge_engine, judge_agy_model=agy_model, panel_votes=votes,
        )
    verdict = {
        "comparative_forensic_analysis": result["director_previsualization_review"],
        "suspicion_ranking_most_to_least_synthetic": result["suspicion_ranking_most_to_least_synthetic"],
        "predicted_synthetic_specimen": result["predicted_synthetic_specimen"],
        "confidence_0_to_1": result["confidence_0_to_1"],
        "detection_tells_of_predicted_specimen": result["core_directorial_gaps"],
        "skill_evolution_prescriptions": result["generalizable_principle_prescriptions"],
    }
    if votes:
        verdict["panel_votes"] = votes
    out_verdict_path.parent.mkdir(parents=True, exist_ok=True)
    out_verdict_path.write_text(json.dumps(verdict, ensure_ascii=False, indent=2), encoding="utf-8")
    return verdict


def _run_claude_structured(prompt: str, schema: dict[str, Any], images: list[Path], workdir: Path) -> dict[str, Any]:
    """Invoke Claude Code CLI (`claude -p`) in structured JSON schema mode for cross-platform Agent portability."""
    if not Path(CLAUDE_BIN).exists():
        raise FileNotFoundError(f"Claude Code CLI not found at {CLAUDE_BIN}")
    full_prompt = prompt
    if images:
        full_prompt = f"【附带角色参考图像路径】：{', '.join(str(p) for p in images)}\n\n" + prompt
    cmd = [
        CLAUDE_BIN,
        "-p",
        full_prompt,
        "--output-format",
        "json",
        "--json-schema",
        json.dumps(schema, ensure_ascii=False),
    ]
    res = subprocess.run(cmd, cwd=str(workdir), capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError(f"Claude Code structured exec failed: {(res.stderr or res.stdout or '')[-600:]}")
    payload = _extract_agy_structured_payload(res.stdout)
    if isinstance(payload, dict) and payload:
        return payload
    raise RuntimeError(f"Claude Code did not return structured JSON: {(res.stdout or '')[-600:]}")


def sample_host_agent_blueprint(plot_desc: str | None = None, pet_desc: str | None = None, seed: int | None = None) -> dict[str, Any]:
    """Generate a locked rhythm & slot blueprint so ANY host AI Agent (Cursor/Claude/Windsurf/etc.)
    can author a compliant raw draft or Genome JSON directly without requiring a nested CLI binary."""
    return _sample_blueprint(random.Random(seed), plot_desc, pet_desc, seed)


def _sample_blueprint(rng, plot_desc, pet_desc, seed):
    try:
        priors_doc = json.loads((SKILL_DIR / "templates/corpus_statistical_priors.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        priors_doc = None
    profiles = _creative_profiles(priors_doc)
    frames, wan_target = _sample_creative_timeline(rng, profiles)
    slot_names = rng.choice([
        ["上排左格", "上排中格", "上排右格", "下排左格", "下排中格", "下排右格"],
        ["左上格", "上中格", "右上格", "左下格", "下中格", "右下格"],
    ])
    shots_skeleton = []
    acc_f = 0
    for idx, nf in enumerate(frames):
        shots_skeleton.append({
            "shot_id": f"shot_{idx+1:02d}",
            "index": idx + 1,
            "start_sec": round(acc_f / 30.0, 2),
            "end_sec": round((acc_f + nf) / 30.0, 2),
            "duration_sec": round(nf / 30.0, 2),
            "nle_frames": nf,
            "gen_duration_sec": _compute_empirical_gen_duration(nf),
            "mother_grid_id": f"grid_{chr(ord('A') + idx // 5)}",
            "panel_slot": PANEL_SLOTS[idx % 5][0],
            "panel_slot_cn": slot_names[idx % 5],
        })
        acc_f += nf
    grid_ids = [f"grid_{chr(ord('A') + g)}" for g in range(math.ceil(len(frames) / 5))]
    shot_ids = [s["shot_id"] for s in shots_skeleton]
    return {
        "plot": plot_desc or "",
        "pet_desc": pet_desc or "",
        "seed": seed,
        "shot_count": len(frames),
        "total_nle_frames": sum(frames),
        "total_duration_sec": round(sum(frames) / 30.0, 3),
        "wan3_target_count": wan_target,
        "slot_names_cn": slot_names,
        "mother_grid_ids": grid_ids,
        "shots_skeleton": shots_skeleton,
        "raw_draft_json_schema": _build_genome_json_schema(shot_ids, grid_ids),
    }


def import_workflow_to_rhtv(workflow_path: Path, out_meta_path: Path | None = None) -> dict[str, Any]:
    """Delegate RunningHub canvas creation to the decoupled `tools/runninghub/rh_tool.py` adapter when present,
    falling back to Codex MCP execution if OAuth token is only stored inside Codex CLI."""
    meta_out = out_meta_path or workflow_path.with_suffix(".rhtv_import_result.json")
    rh_tool_script = SKILL_DIR / "tools" / "runninghub" / "rh_tool.py"
    if rh_tool_script.is_file():
        proc = subprocess.run(
            [
                sys.executable,
                str(rh_tool_script),
                "workflow",
                "create",
                "--file",
                str(workflow_path.resolve()),
                "--estimate",
                "--out-binding",
                str(meta_out.resolve()),
            ],
            capture_output=True,
            text=True,
        )
        if proc.returncode == 0 and meta_out.exists():
            return json.loads(meta_out.read_text(encoding="utf-8"))
        if not Path(CODEX_BIN).exists():
            raise RuntimeError(
                f"RunningHub 画布导入失败（请先运行 `python3 tools/runninghub/rh_tool.py auth login` 完成鉴权）：\n"
                f"{(proc.stderr or proc.stdout or '').strip()}"
            )

    wf = json.loads(workflow_path.read_text(encoding="utf-8"))
    prompt = (
        f"请读取本地编译好的 RunningHub (rhTV) Workflow 文件 `{workflow_path.resolve()}`，"
        f"调用 `mcp__rhTV__canvas_create` 在用户个人空间新建画布 `{wf.get('name', '猫子柒AI视频一键工作流')}`，"
        f"按 `nodes`、`edges` 和 `groups` 完整创建全部节点、连线与两大一键运行分组（若 `custom_pet_binding.enabled == true` 且提供了用户本地宠物实拍图，仅将该用户宠物图作为 Stage 1 角色锚点上传连入；否则 100% 严禁调用 `canvas_media_upload`！）。\n"
        f"注意：**严禁调用 `canvas_node_run`**（保持 0 积分零扣费纯导入！），创建完成后调用 `canvas_node_estimate` 做连通性预检，并将新创建的 `canvasId`、节点数、边数、预估单轮积分及当前账户 `remainPoint / remainMoney` 写入 `{meta_out.resolve()}`。"
    )
    cmd = [
        CODEX_BIN, "exec", "-m", "gpt-6.3-astra",
        "-c", 'approval_policy="never"',
        "--ephemeral", "--skip-git-repo-check",
        "-s", "workspace-write",
        "-C", str(workflow_path.resolve().parent),
        prompt,
    ]
    subprocess.run(cmd, check=True)
    if meta_out.exists():
        return json.loads(meta_out.read_text(encoding="utf-8"))
    return {"imported": True, "workflow": str(workflow_path)}


# ==============================================================================
# 5. CLI ENTRYPOINT
# ==============================================================================

def main() -> None:
    parser = argparse.ArgumentParser(description="猫子柒 AI 视频 RunningHub (rhTV) Workflow 生成与逆向引擎")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_pre = sub.add_parser("preanalyze-video", help="Pre-analyze video cuts, storyboard sheet & audio profile")
    p_pre.add_argument("--video", type=Path, required=True)
    p_pre.add_argument("--out-dir", type=Path, required=True)

    p_cmp = sub.add_parser("compile", help="Compile Genome JSON into validated rhTV Workflow JSON")
    source = p_cmp.add_mutually_exclusive_group(required=True)
    source.add_argument("--genome", type=Path)
    source.add_argument("--director-plan", type=Path, help="Compile a local 30–60 second director JSON without a writer call")
    p_cmp.add_argument("--out", type=Path, required=True)
    p_cmp.add_argument("--title")
    p_cmp.add_argument("--seconds", type=int, help="Require the director plan to match this exact duration")
    p_cmp.add_argument("--pet-image", type=Path, default=None)

    p_rev = sub.add_parser("reverse-video", help="Understand a real video with Codex 6.3 Astra and output RH Workflow")
    p_rev.add_argument("--video", type=Path, required=True)
    p_rev.add_argument("--out", type=Path, required=True)
    p_rev.add_argument("--desc", default="")

    p_gen = sub.add_parser("generate", help="按故事生成工作流，默认 30 秒省积分档")
    p_gen.add_argument("--out", type=Path, required=True)
    p_gen.add_argument("--pet-image", type=Path, default=None, help="Optional animal character reference image")
    p_gen.add_argument("--pet-desc", type=str, default=None, help="Optional animal character text description")
    p_gen.add_argument("--plot", type=str, default=None, help="Optional plot description")
    p_gen.add_argument("--seed", type=int, default=None)
    timing = p_gen.add_mutually_exclusive_group()
    timing.add_argument("--seconds", type=int, default=30, help="按故事安排 30–60 整秒，默认 30 秒")
    timing.add_argument("--sample-rhythm", action="store_true", help="沿用旧版随机帧表，可能超过一分钟")
    for cmd in (p_cmp, p_rev, p_gen):
        cmd.add_argument("--quality", choices=("economy", "original"), default="economy",
                         help="默认 480p，original 恢复原档画质")
        cmd.add_argument("--hq-shots", type=int, nargs="+", metavar="N", help="只将指定镜号的首帧和视频恢复原档")

    p_gen.add_argument("--engine", choices=["auto", "agy", "codex", "claude"], default="auto", help="Creator CLI engine (auto detects codex/agy/claude)")
    p_gen.add_argument("--agy-model", default=DEFAULT_AGY_CREATOR_MODEL, help="Antigravity CLI model when using agy")

    p_bp = sub.add_parser("sample-blueprint", help="Sample a locked rhythm & slot blueprint so any host Agent can author a draft directly")
    p_bp.add_argument("--plot", type=str, default=None)
    p_bp.add_argument("--pet-desc", type=str, default=None)
    p_bp.add_argument("--seed", type=int, default=None)
    p_bp.add_argument("--out", type=Path, default=None)

    p_review = sub.add_parser("review-cut", help="Read the retained picture and sound design in cut order")
    p_review.add_argument("--workflow", type=Path, required=True)
    p_review.add_argument("--html", type=Path, help="Also export a standalone timed text rehearsal")
    p_review.add_argument("--view", choices=["picture", "sound", "both"], default="both")
    selection = p_review.add_mutually_exclusive_group()
    selection.add_argument("--through", type=int, metavar="LAST",
                           help="Show only the beginning through this 1-based shot, inclusive")
    selection.add_argument("--span", type=int, nargs=2, metavar=("FIRST", "LAST"),
                           help="Inspect two 1-based shots and the interval between them in viewing order")

    p_ano = sub.add_parser("anonymize", help="Create a canonical workflow copy for anonymous review")
    p_ano.add_argument("--workflow", type=Path, required=True)
    p_ano.add_argument("--out", type=Path, required=True)

    p_jud = sub.add_parser("judge-odd-one-out", help="Run 5-way Odd-One-Out Blind Judge (codex / agy / cross)")
    p_jud.add_argument("--sandbox-dir", type=Path, required=True, help="Directory containing Specimen_1.json .. Specimen_5.json")
    p_jud.add_argument("--out", type=Path, required=True)
    p_jud.add_argument("--judge-engine", choices=["codex", "agy", "cross"], default="cross")
    p_jud.add_argument("--agy-model", default=DEFAULT_AGY_JUDGE_MODEL)

    p_imp = sub.add_parser("import-to-rh", help="One-click import compiled workflow JSON onto live RunningHub (rhTV) canvas")
    p_imp.add_argument("--workflow", type=Path, required=True)
    p_imp.add_argument("--out-meta", type=Path, default=None)

    args = parser.parse_args()
    if args.cmd in ("compile", "reverse-video", "generate"):
        if args.hq_shots:
            try:
                _quality_settings(args.quality, args.hq_shots, 99)
            except ValueError as exc:
                parser.error(str(exc))
    if args.cmd == "preanalyze-video":
        res = preanalyze_video(args.video.resolve(), args.out_dir.resolve())
        print(json.dumps({"shot_count": res["shot_count"], "duration_sec": res["duration_sec"], "storyboard": res["storyboard_path"]}, ensure_ascii=False))
    elif args.cmd == "compile":
        if args.out.resolve() == (args.director_plan or args.genome).resolve():
            p_cmp.error("工作流输出路径应与编译输入文件不同。")
        if args.seconds is not None and not args.director_plan:
            p_cmp.error("--seconds 仅用于 --director-plan。")
        g = json.loads((args.director_plan or args.genome).read_text(encoding="utf-8"))
        title = args.title or "猫子柒AI视频一键生成工作流"
        if args.director_plan:
            try:
                g = director_draft(g, args.seconds)
            except ValueError as exc:
                parser.error(str(exc))
            title = args.title or g["title"]
        if "genes" not in g and "shots" in g and "mother_grids" in g:
            g = _raw_codex_to_genome(g)
        try:
            wf = compile_rhtv_workflow(
                g, title, seed_tag=args.out.stem, custom_pet_image=str(args.pet_image) if args.pet_image else None,
                quality=args.quality, hq_shots=args.hq_shots,
            )
        except ValueError as exc:
            p_cmp.error(str(exc))
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(wf, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"[MAOZIQI WORKFLOW COMPILED & DUAL-GATE VALIDATED] {args.out} (nodes={wf['counts']['nodes']}, edges={wf['counts']['edges']})")
    elif args.cmd == "sample-blueprint":
        bp = sample_host_agent_blueprint(plot_desc=args.plot, pet_desc=args.pet_desc, seed=args.seed)
        if args.out:
            args.out.parent.mkdir(parents=True, exist_ok=True)
            args.out.write_text(json.dumps(bp, ensure_ascii=False, indent=2), encoding="utf-8")
        print(json.dumps(bp, ensure_ascii=False, indent=2))
    elif args.cmd == "reverse-video":
        wf = reverse_video_to_workflow(args.video.resolve(), args.out.resolve(), desc_hint=args.desc,
                                       quality=args.quality, hq_shots=args.hq_shots)
        print(f"[MAOZIQI VIDEO REVERSED -> RH WORKFLOW] {args.out} (nodes={wf['counts']['nodes']}, duration={wf['nle']['seconds']}s)")
    elif args.cmd == "generate":
        if args.seconds is not None and not 30 <= args.seconds <= 60:
            p_gen.error("--seconds 须为 30–60 的整数。")
        wf = generate_creative_workflow(
            args.out.resolve(),
            pet_image=args.pet_image,
            pet_desc=args.pet_desc,
            plot_desc=args.plot,
            seed=args.seed,
            engine=args.engine,
            agy_model=args.agy_model,
            seconds=None if args.sample_rhythm else args.seconds,
            quality=args.quality, hq_shots=args.hq_shots,
        )
        print(f"[MAOZIQI CREATIVE RH WORKFLOW GENERATED] {args.out} (nodes={wf['counts']['nodes']}, duration={wf['nle']['seconds']}s)")
    elif args.cmd == "review-cut":
        wf = json.loads(args.workflow.read_text(encoding="utf-8"))
        try:
            if args.span:
                review = review_span(wf, *args.span, view=args.view)
            else:
                review = review_cut(wf, args.view, through=args.through)
        except ValueError as exc:
            p_review.error(str(exc))
        if args.html:
            if args.html.resolve() == args.workflow.resolve():
                p_review.error("预演页面与工作流必须保存到不同文件。")
            write_review_html(review, args.html)
        print(json.dumps(review, ensure_ascii=False, indent=2))
    elif args.cmd == "anonymize":
        wf = json.loads(args.workflow.read_text(encoding="utf-8"))
        anon = anonymize_workflow_for_arena(wf)
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(anon, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"[WORKFLOW ANONYMIZED] {args.out}")
    elif args.cmd == "judge-odd-one-out":
        v = run_odd_one_out_blind_judge(
            args.sandbox_dir.resolve(),
            args.out.resolve(),
            judge_engine=args.judge_engine,
            agy_model=args.agy_model,
        )
        print(json.dumps(v, ensure_ascii=False, indent=2))
    elif args.cmd == "import-to-rh":
        res = import_workflow_to_rhtv(args.workflow.resolve(), args.out_meta.resolve() if args.out_meta else None)
        print(json.dumps(res, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
