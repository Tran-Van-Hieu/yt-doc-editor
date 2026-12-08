import argparse
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from PIL import Image, ImageDraw, ImageFont

from common import ROOT_DIR, ensure_dirs, is_chroma_green_screen_image, load_config, load_genre_profile, resolve_capcut_draft_root, resolve_intro_style, resolve_setting_lock
from media_providers import BLOCKED_STOCK_TAGS, hits_blacklist, matches_whitelist


def measure_ebur128(wav_path: Path) -> Tuple[float, float]:
    """Return (integrated_lufs, true_peak_dbtp) using FFmpeg ebur128 filter."""
    proc = subprocess.run(
        [
            "ffmpeg", "-nostats", "-i", str(wav_path),
            "-af", "ebur128=peak=true", "-f", "null", "-",
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    stderr = proc.stderr or ""
    # Parse final Summary block
    summary_idx = stderr.rfind("Summary:")
    tail = stderr[summary_idx:] if summary_idx != -1 else stderr
    i_match = re.search(r"\bI:\s*(-?\d+(?:\.\d+)?)\s*LUFS", tail)
    tp_match = re.search(r"\bPeak:\s*(-?\d+(?:\.\d+)?)\s*dBFS", tail)
    if not i_match or not tp_match:
        raise RuntimeError(f"Could not parse ebur128 summary for {wav_path}:\n{tail[-500:]}")
    return float(i_match.group(1)), float(tp_match.group(1))


def load_font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for cand in (
        r"C:\Windows\Fonts\arialbd.ttf",
        r"C:\Windows\Fonts\segoeuib.ttf",
        r"C:\Windows\Fonts\arial.ttf",
    ):
        p = Path(cand)
        if p.exists():
            return ImageFont.truetype(str(p), size=size)
    return ImageFont.load_default()


def extract_video_frame(video_path: Path, offset_sec: float, out_png: Path) -> bool:
    if video_path.suffix.lower() in (".jpg", ".jpeg", ".png"):
        try:
            with Image.open(video_path) as im:
                im.convert("RGB").resize((640, 360), Image.Resampling.LANCZOS).save(out_png)
            return out_png.exists()
        except Exception:
            return False
    proc = subprocess.run(
        [
            "ffmpeg", "-y", "-ss", f"{max(0.0, offset_sec):.3f}",
            "-i", str(video_path),
            "-frames:v", "1", "-vf", "scale=640:360",
            str(out_png),
        ],
        capture_output=True,
    )
    return proc.returncode == 0 and out_png.exists()


def find_segment_at_time(segments: List[Dict[str, Any]], t_sec: float) -> Optional[Dict[str, Any]]:
    t_us = int(round(t_sec * 1_000_000))
    for seg in segments:
        st = seg["target_timerange"]["start"]
        en = st + seg["target_timerange"]["duration"]
        if st <= t_us < en:
            return seg
    return segments[-1] if segments else None


def find_subtitle_at_time(
    sub_segs: List[Dict[str, Any]], text_mats: Dict[str, Dict[str, Any]], t_sec: float
) -> str:
    t_us = int(round(t_sec * 1_000_000))
    for seg in sub_segs:
        st = seg["target_timerange"]["start"]
        en = st + seg["target_timerange"]["duration"]
        if st <= t_us <= en:
            raw = text_mats.get(seg["material_id"], {}).get("content", "")
            try:
                return json.loads(raw).get("text", "")
            except Exception:
                return raw
    return ""


def render_contact_sheet(
    timestamps: List[float],
    cols: int,
    rows: int,
    title: str,
    vsegs: List[Dict[str, Any]],
    vmats: Dict[str, Dict[str, Any]],
    sub_segs: List[Dict[str, Any]],
    text_mats: Dict[str, Dict[str, Any]],
    out_path: Path,
    tmp_dir: Path,
) -> float:
    """Render visual QC contact sheet with real subtitle & speed overlays; return min frame brightness."""
    cell_w, cell_h = 640, 360
    header_h = 44
    canvas = Image.new("RGB", (cols * cell_w, header_h + rows * cell_h), (14, 17, 22))
    draw = ImageDraw.Draw(canvas)
    title_font = load_font(22)
    badge_font = load_font(16)
    sub_font = load_font(20)
    draw.text((16, 10), title, fill=(242, 239, 233), font=title_font)

    min_luma = 255.0
    for idx, t_sec in enumerate(timestamps[: cols * rows]):
        r_i, c_i = divmod(idx, cols)
        x0, y0 = c_i * cell_w, header_h + r_i * cell_h
        seg = find_segment_at_time(vsegs, t_sec)
        if not seg:
            continue
        mat = vmats.get(seg["material_id"], {})
        clip_path = Path(mat.get("path", ""))
        seg_start = seg["target_timerange"]["start"] / 1e6
        src_start = seg.get("source_timerange", {}).get("start", 0) / 1e6
        spd = float(seg.get("speed", 1.0) or 1.0)
        offset = src_start + max(0.0, t_sec - seg_start) * spd
        tmp_png = tmp_dir / f"qc_frame_{idx}.png"

        if clip_path.exists() and extract_video_frame(clip_path, offset, tmp_png):
            thumb = Image.open(tmp_png).convert("RGB")
            # Sample mean brightness to catch unexpected black frames
            gray = thumb.convert("L")
            pixels = list(gray.get_flattened_data()) if hasattr(gray, "get_flattened_data") else list(gray.getdata())
            mean_val = sum(pixels) / max(1, len(pixels))
            min_luma = min(min_luma, mean_val)
            canvas.paste(thumb, (x0, y0))

        # Timestamp & speed badge
        badge = f"t={t_sec:.1f}s | {spd:.2f}x | {clip_path.name[:24]}"
        draw.rectangle([x0 + 8, y0 + 8, x0 + 390, y0 + 34], fill=(12, 16, 24))
        draw.text((x0 + 14, y0 + 12), badge, fill=(229, 169, 59), font=badge_font)

        # Render subtitle at CapCut transform_y = -0.72 (~y = 86% of frame)
        sub_txt = find_subtitle_at_time(sub_segs, text_mats, t_sec)
        if sub_txt:
            lines = sub_txt.splitlines()[:2]
            cy = y0 + int(cell_h * 0.84)
            for li, line in enumerate(lines):
                bbox = draw.textbbox((0, 0), line, font=sub_font)
                tw = bbox[2] - bbox[0]
                tx = x0 + (cell_w - tw) // 2
                ty = cy + li * 24 - (len(lines) - 1) * 12
                for dx, dy in ((-2, 0), (2, 0), (0, -2), (0, 2), (2, 2)):
                    draw.text((tx + dx, ty + dy), line, fill=(0, 0, 0), font=sub_font)
                draw.text((tx, ty), line, fill=(255, 255, 255), font=sub_font)

        draw.rectangle([x0, y0, x0 + cell_w - 1, y0 + cell_h - 1], outline=(40, 48, 60), width=1)

    canvas.save(out_path)
    return min_luma


def render_all_shots_audit_sheets(
    video_segs: List[Dict[str, Any]],
    video_mats: Dict[str, Dict[str, Any]],
    out_dir: Path,
    ep_id: str,
    tmp_dir: Path,
) -> Tuple[List[Path], List[str]]:
    """Render 6x6 paginated contact sheets covering the midpoint frame of 100% of timeline shots and scan chroma green screens."""
    for old in out_dir.glob(f"qc_all_shots_{ep_id}_p*.png"):
        old.unlink(missing_ok=True)
    cols, rows = 6, 6
    per_page = cols * rows
    cell_w, cell_h, hdr_h = 320, 180, 44
    badge_font = load_font(12)
    title_font = load_font(20)
    pages: List[Path] = []
    chroma_hits: List[str] = []
    total = len(video_segs)

    for p_idx in range(0, total, per_page):
        page_num = (p_idx // per_page) + 1
        batch = video_segs[p_idx : p_idx + per_page]
        canvas = Image.new("RGB", (cols * cell_w, hdr_h + rows * cell_h), (12, 16, 22))
        draw = ImageDraw.Draw(canvas)
        draw.text(
            (14, 12),
            f"QC 100% SHOTS AUDIT - {ep_id} (Page {page_num}, Shots #{p_idx + 1}..#{p_idx + len(batch)} of {total})",
            fill=(242, 239, 233),
            font=title_font,
        )
        for local_i, seg in enumerate(batch):
            global_i = p_idx + local_i
            c, r = local_i % cols, local_i // cols
            x0, y0 = c * cell_w, hdr_h + r * cell_h
            mat = video_mats.get(seg["material_id"], {})
            clip_path = Path(mat.get("path", ""))
            st_sec = seg["target_timerange"]["start"] / 1e6
            dur_sec = seg["target_timerange"]["duration"] / 1e6
            src_start = (seg.get("source_timerange") or {}).get("start", 0) / 1e6
            spd = float(seg.get("speed", 1.0) or 1.0)
            offset = src_start + (dur_sec * 0.5) * spd
            tmp_png = tmp_dir / f"all_shot_{global_i}.png"
            if clip_path.exists() and extract_video_frame(clip_path, offset, tmp_png):
                with Image.open(tmp_png) as raw_im:
                    if is_chroma_green_screen_image(raw_im):
                        chroma_hits.append(f"#{global_i:03d} ({clip_path.name})")
                    thumb = raw_im.convert("RGB").resize((cell_w, cell_h), Image.Resampling.LANCZOS)
                canvas.paste(thumb, (x0, y0))
            badge = f"#{global_i:03d} t={st_sec:.0f}s ({dur_sec:.1f}s) {clip_path.name[-14:]}"
            draw.rectangle([x0 + 2, y0 + 2, x0 + cell_w - 4, y0 + 20], fill=(10, 14, 20))
            draw.text((x0 + 6, y0 + 4), badge, fill=(229, 169, 59), font=badge_font)
            draw.rectangle([x0, y0, x0 + cell_w - 1, y0 + cell_h - 1], outline=(38, 46, 58), width=1)
        out_p = out_dir / f"qc_all_shots_{ep_id}_p{page_num}.png"
        canvas.save(out_p)
        pages.append(out_p)
    return pages, chroma_hits


def render_remotion_showcase_sheet(
    video_segs: List[Dict[str, Any]],
    video_mats: Dict[str, Dict[str, Any]],
    remotion_dir: str,
    hyperframes_dir: str,
    out_dir: Path,
    ep_id: str,
    tmp_dir: Path,
) -> Path | None:
    """Render showcase contact sheet covering all Remotion and HyperFrames graphic segments on the timeline."""
    gfx_segs = []
    for i, s in enumerate(video_segs):
        mat = video_mats.get(s["material_id"], {})
        mp = str(mat.get("path", "")).lower()
        if hyperframes_dir in mp:
            gfx_segs.append((i, s, Path(mat.get("path", "")), "HF"))
        elif remotion_dir in mp:
            gfx_segs.append((i, s, Path(mat.get("path", "")), "REM"))
    if not gfx_segs:
        return None
    cols = 3
    rows = max(1, (len(gfx_segs) + cols - 1) // cols)
    cell_w, cell_h, hdr_h = 640, 360, 44
    canvas = Image.new("RGB", (cols * cell_w, hdr_h + rows * cell_h), (12, 16, 22))
    draw = ImageDraw.Draw(canvas)
    title_font = load_font(20)
    badge_font = load_font(12)
    draw.text((16, 12), f"QC GRAPHICS SHOWCASE (Remotion + HyperFrames, {len(gfx_segs)} scenes) - {ep_id}", fill=(242, 239, 233), font=title_font)
    for k, (idx, seg, clip_path, engine_tag) in enumerate(gfx_segs):
        c, r = k % cols, k // cols
        x0, y0 = c * cell_w, hdr_h + r * cell_h
        dur_sec = seg["target_timerange"]["duration"] / 1e6
        src_st = (seg.get("source_timerange") or {}).get("start", 0) / 1e6
        tmp_png = tmp_dir / f"rem_show_{k}.png"
        if clip_path.exists() and extract_video_frame(clip_path, src_st + dur_sec * 0.5, tmp_png):
            thumb = Image.open(tmp_png).convert("RGB").resize((cell_w, cell_h), Image.Resampling.LANCZOS)
            canvas.paste(thumb, (x0, y0))
        badge = f"[{engine_tag}] #{idx:03d} ({dur_sec:.1f}s) {clip_path.name[:28]}"
        draw.rectangle([x0 + 4, y0 + 2, x0 + 430, y0 + 20], fill=(10, 14, 22))
        draw.text((x0 + 8, y0 + 4), badge, fill=(103, 200, 255) if engine_tag == "HF" else (229, 169, 59), font=badge_font)
        draw.rectangle([x0, y0, x0 + cell_w - 1, y0 + cell_h - 1], outline=(42, 50, 64), width=1)
    out_p = out_dir / f"qc_remotion_showcase_{ep_id}.png"
    canvas.save(out_p)
    return out_p


def run_editor_qc(draft_path: Path, timeline_path: Path, clips_path: Path) -> bool:
    """Validate Zero-Drift Sync, Pacing, ebur128 Audio Peaks, Safe-Area Subtitles, and Visual Integrity."""
    tl = json.loads(timeline_path.read_text(encoding="utf-8"))
    ep_id = tl["episode_id"]
    profile = load_genre_profile(tl.get("genre"))
    intro_style_name, intro_cfg = resolve_intro_style(tl, profile)
    draft = json.loads(draft_path.read_text(encoding="utf-8"))
    clips_manifest = json.loads(clips_path.read_text(encoding="utf-8")) if clips_path.exists() else {}

    tracks = {t.get("name") or t.get("type"): t for t in draft.get("tracks", [])}
    vtrack = tracks.get("main_video") or [t for t in draft["tracks"] if t["type"] == "video"][0]
    atracks = [t for t in draft["tracks"] if t["type"] == "audio"]
    narr_track = next((t for t in atracks if t.get("name") == "narration"), atracks[0])
    ttracks = [t for t in draft["tracks"] if t["type"] == "text"]
    ttrack = next((t for t in ttracks if t.get("name") == "subtitles"), None)
    hud_track = tracks.get("hud_callouts")
    hud_segs = hud_track.get("segments", []) if hud_track else []
    amb_track = tracks.get("ambience")
    filter_track = tracks.get("color_filter")
    grade_seg_count = len(filter_track.get("segments", [])) if filter_track else 0

    vsegs = vtrack.get("segments", [])
    vmats = {m["id"]: m for m in draft["materials"].get("videos", [])}
    sub_segs = ttrack.get("segments", []) if ttrack else []
    tmats = {m["id"]: m for m in draft["materials"].get("texts", [])}
    transitions = draft["materials"].get("transitions", [])

    # Build set of rendered graphic paths (Remotion & HyperFrames) vs direct stock paths
    remotion_dir = str((ROOT_DIR / "build" / "remotion_clips").resolve()).lower()
    hyperframes_dir = str((ROOT_DIR / "build" / "hyperframes_clips").resolve()).lower()

    failures: List[str] = []

    # 1. Zero-Drift Sync & Content Breathing Gate
    cfg = load_config()
    split_narr_cfg = bool(cfg.get("capcut", {}).get("split_narration_clips", True))
    expected_end = float(tl["total_duration_sec"])
    main_end = max((s["target_timerange"]["start"] + s["target_timerange"]["duration"]) / 1e6 for s in vsegs)
    narr_segs = narr_track.get("segments", [])
    narr_end = max((s["target_timerange"]["start"] + s["target_timerange"]["duration"]) / 1e6 for s in narr_segs)
    speech_dur_sum = sum(s["target_timerange"]["duration"] / 1e6 for s in narr_segs)
    breathing_sec = max(0.0, main_end - speech_dur_sum)
    breathing_pct = 100.0 * breathing_sec / max(1e-6, main_end)

    drift = abs(main_end - expected_end)
    narr_overflow = narr_end - main_end
    gaps = [
        abs(vsegs[i]["target_timerange"]["start"] - (vsegs[i - 1]["target_timerange"]["start"] + vsegs[i - 1]["target_timerange"]["duration"])) / 1e6
        for i in range(1, len(vsegs))
    ]
    max_gap = max(gaps) if gaps else 0.0
    if drift > 0.30:
        failures.append(f"Gate 1 SYNC: drift {drift:.3f}s > 0.30s (video={main_end:.2f}s, timeline={expected_end:.2f}s)")
    if narr_overflow > 0.15 or (main_end - narr_end) > 3.0:
        failures.append(f"Gate 1 SYNC: narration end mismatch (video={main_end:.2f}s, narr={narr_end:.2f}s)")
    if max_gap > 0.05:
        failures.append(f"Gate 1 SYNC: timeline gap {max_gap:.3f}s > 0.05s")
    if split_narr_cfg and len(narr_segs) <= 1:
        failures.append("Gate 1 BREATHING: split_narration_clips=true but narration is still 1 monolithic file")
    if split_narr_cfg and breathing_pct < 6.0:
        failures.append(f"Gate 1 BREATHING: narration breathing gaps too tight ({breathing_pct:.1f}% < 6.0%)")

    # 2. Pacing, Hook Cadence, Natural Video Motion & Hard-Cut Ratio Gate
    slow_cnt = norm_cnt = fast_cnt = 0
    long_stock: List[Tuple[int, float]] = []
    slow_hook: List[Tuple[int, float]] = []
    mp4_bad_kf: List[int] = []
    tl_beats = tl.get("beats", [])
    prof_max_shot = float(profile.get("max_shot_sec", 7.60))
    skip_rapid_hook = bool(profile.get("skip_rapid_hook_qc", False)) or (not bool(intro_cfg.get("enforce_rapid_hook", True)))
    min_hard_cut_pct = min(float(profile.get("min_hard_cut_pct", 65.0)), float(intro_cfg.get("min_hard_cut_pct", 65.0)))

    def _beat_for_time(t_s: float) -> Dict[str, Any]:
        for b in tl_beats:
            if float(b["start_sec"]) - 0.05 <= t_s <= float(b["end_sec"]) + 0.05:
                return b
        return {}

    for idx, s in enumerate(vsegs):
        dur = s["target_timerange"]["duration"] / 1e6
        st = s["target_timerange"]["start"] / 1e6
        mat_path = str(vmats.get(s["material_id"], {}).get("path", "")).lower()
        is_stock = (remotion_dir not in mat_path) and (hyperframes_dir not in mat_path)
        is_photo = mat_path.endswith((".jpg", ".jpeg", ".png"))
        b_meta = _beat_for_time(st)
        allow_long = bool(b_meta.get("allow_long_shot", False))
        eff_prof_max = max(prof_max_shot, float(intro_cfg.get("hook_max_shot_sec", prof_max_shot)) if st < 30.0 else 0.0)
        max_allow = max(eff_prof_max, 10.50 if allow_long else eff_prof_max)

        spd = float(s.get("speed", 1.0) or 1.0)
        if spd < 0.97:
            slow_cnt += 1
        elif spd > 1.03:
            fast_cnt += 1
        else:
            norm_cnt += 1
        if is_stock and dur > max_allow:
            long_stock.append((idx, round(dur, 2)))
        if is_stock and not skip_rapid_hook and st < 30.0 and dur > 4.60:
            slow_hook.append((idx, round(dur, 2)))
        if is_stock and not is_photo and b_meta.get("motion_policy") != "force_zoom":
            kfs = s.get("common_keyframes") or []
            if any(kf.get("keyframe_list") for kf in kfs):
                mp4_bad_kf.append(idx)

    total_cuts = max(1, len(vsegs) - 1)
    hard_cut_pct = 100.0 * (total_cuts - len(transitions)) / total_cuts
    if long_stock:
        failures.append(f"Gate 2 PACING: {len(long_stock)} stock shots > max duration (sample: {long_stock[:5]})")
    if slow_hook:
        failures.append(f"Gate 2 HOOK: {len(slow_hook)} Hook (<30s) stock shots > 4.6s ({slow_hook})")
    if hard_cut_pct < min_hard_cut_pct:
        failures.append(f"Gate 2 TRANSITIONS: hard-cut ratio {hard_cut_pct:.1f}% < {min_hard_cut_pct:.0f}% (transitions={len(transitions)})")
    if mp4_bad_kf:
        failures.append(f"Gate 2 NATURAL MOTION: {len(mp4_bad_kf)} real .mp4 stock shots have artificial zoom/pan keyframes ({mp4_bad_kf[:5]})")

    # 3. Audio True Peak & Loudness Gate (ebur128)
    narr_wav = Path(tl["narration_wav"])
    bgm_wav = ROOT_DIR / "build" / "bgm_dark_ambient.wav"
    amb_wav = ROOT_DIR / "build" / "ambience_bed.wav"
    narr_i, narr_tp = measure_ebur128(narr_wav)
    bgm_i, bgm_tp = measure_ebur128(bgm_wav)
    amb_status = "none"
    if amb_wav.exists():
        amb_i, amb_tp = measure_ebur128(amb_wav)
        amb_status = f"({amb_i:.1f} LUFS, {amb_tp:.1f} dBTP)"
        if amb_tp > -1.8:
            failures.append(f"Gate 3 AUDIO: Ambience True Peak {amb_tp:.2f} dBTP > -1.8 dBTP")
        if amb_i <= -48.0:
            failures.append(f"Gate 3 AUDIO: Ambience silent/too quiet ({amb_i:.2f} LUFS)")
    if narr_tp > -1.8:
        failures.append(f"Gate 3 AUDIO: narration True Peak {narr_tp:.2f} dBTP > -1.8 dBTP (clipping risk)")
    if narr_i <= -35.0:
        failures.append(f"Gate 3 AUDIO: narration too quiet ({narr_i:.2f} LUFS)")
    if bgm_tp > -1.8:
        failures.append(f"Gate 3 AUDIO: BGM True Peak {bgm_tp:.2f} dBTP > -1.8 dBTP")
    if bgm_i <= -38.0:
        failures.append(f"Gate 3 AUDIO: BGM silent/too quiet ({bgm_i:.2f} LUFS)")

    # 4. Subtitle Safe-Area Gate (validate CapCut subtitle track if enabled, else validate standalone clean .srt)
    max_sub_chars = 0
    max_sub_lines = 0
    min_y = -0.72
    max_font = 5.0
    bad_subs: List[str] = []
    if sub_segs:
        min_y = 1.0
        max_font = 0.0
        for s in sub_segs:
            ty = float((s.get("clip") or {}).get("transform", {}).get("y", -0.8))
            min_y = min(min_y, ty)
            raw = tmats.get(s["material_id"], {}).get("content", "")
            try:
                parsed = json.loads(raw)
                txt = parsed.get("text", "")
                styles = parsed.get("styles") or [{}]
                fsize = float(styles[0].get("size", 5.0))
            except Exception:
                txt = raw
                fsize = 5.0
            max_font = max(max_font, fsize)
            clean_len = len(re.sub(r"\s+", " ", txt.strip()))
            n_lines = len([ln for ln in txt.splitlines() if ln.strip()])
            max_sub_chars = max(max_sub_chars, clean_len)
            max_sub_lines = max(max_sub_lines, n_lines)
            if clean_len > 60 or n_lines > 2:
                bad_subs.append(f"[{clean_len}c/{n_lines}L] {txt!r}")
    else:
        srt_file = Path(str(tl.get("srt_path", "")))
        if not srt_file.exists():
            failures.append(f"Gate 4 SUBTITLES: standalone clean SRT missing ({srt_file})")
        else:
            blocks = [b.strip() for b in re.split(r"\r?\n\s*\r?\n", srt_file.read_text(encoding="utf-8")) if b.strip()]
            if not blocks:
                failures.append(f"Gate 4 SUBTITLES: standalone clean SRT is empty ({srt_file})")
            for blk in blocks:
                lines = [ln.strip() for ln in blk.splitlines() if ln.strip()]
                if len(lines) < 3 or "-->" not in lines[1]:
                    continue
                cue_lines = lines[2:]
                txt = "\n".join(cue_lines)
                clean_len = len(re.sub(r"\s+", " ", txt.strip()))
                n_lines = len(cue_lines)
                max_sub_chars = max(max_sub_chars, clean_len)
                max_sub_lines = max(max_sub_lines, n_lines)
                if clean_len > 60 or n_lines > 2:
                    bad_subs.append(f"[{clean_len}c/{n_lines}L] {txt!r}")

    if bad_subs:
        failures.append(f"Gate 4 SUBTITLES: {len(bad_subs)} cues exceed 60 chars or 2 lines (e.g. {bad_subs[0]})")
    if sub_segs and min_y < -0.75:
        failures.append(f"Gate 4 SUBTITLES: transform_y={min_y:.2f} < -0.75 (unsafe bottom edge)")
    if sub_segs and max_font > 5.5:
        failures.append(f"Gate 4 SUBTITLES: font size {max_font:.1f} > 5.5")

    # 5. Visual Integrity & Contact Sheets
    bad_res = [
        (m.get("material_name"), m.get("width"), m.get("height"))
        for m in vmats.values()
        if int(m.get("width", 0)) != 1920 or int(m.get("height", 0)) != 1080
    ]
    if bad_res:
        failures.append(f"Gate 5 VISUAL: non-1920x1080 assets: {bad_res[:5]}")

    out_dir = ROOT_DIR / "output"
    tmp_dir = ROOT_DIR / "build" / "qc_tmp"
    ensure_dirs(out_dir, tmp_dir)

    hook_sheet = out_dir / f"qc_hook_30s_{ep_id}.png"
    hook_times = [1.5, 4.5, 8.0, 11.5, 15.0, 18.5, 22.0, 25.5, 29.0]
    min_hook_luma = render_contact_sheet(
        hook_times, 3, 3,
        f"QC INTRO 30s [{intro_style_name}] - {ep_id}",
        vsegs, vmats, sub_segs, tmats, hook_sheet, tmp_dir,
    )

    ch_t = next((b["start_sec"] + 1.2 for b in tl["beats"] if b.get("scene") == "ChapterCardScene"), 60.0)
    gfx_t = next((b["start_sec"] + 1.5 for b in tl["beats"] if b.get("scene") not in ("NaturalStockScene", "MoodyStockScene", "ChapterCardScene")), 140.0)
    audit_sheet = out_dir / f"qc_full_audit_{ep_id}.png"
    audit_times = [10.0, ch_t, gfx_t, main_end * 0.50, main_end * 0.78, max(35.0, main_end - 18.0)]
    min_audit_luma = render_contact_sheet(
        audit_times, 3, 2,
        f"QC FULL AUDIT (Head / Graphic / Mid / Outro) - {ep_id}",
        vsegs, vmats, sub_segs, tmats, audit_sheet, tmp_dir,
    )

    # Semantic 9-panel check evenly distributed across episode (prioritizing HUD/Real-Archive/Hero beats)
    mm_pre = json.loads((ROOT_DIR / "build" / "media_manifest.json").read_text(encoding="utf-8")) if (ROOT_DIR / "build" / "media_manifest.json").exists() else {}
    stock_bs = [b for b in tl["beats"] if b.get("scene") in ("NaturalStockScene", "MoodyStockScene")]
    sem_times: List[float] = []
    if stock_bs:
        n_bins = min(9, len(stock_bs))
        bin_sz = max(1, len(stock_bs) // n_bins)
        for i in range(n_bins):
            chunk = stock_bs[i * bin_sz : (i + 1) * bin_sz if i < n_bins - 1 else len(stock_bs)]
            def _prio(b: Dict[str, Any]) -> tuple[int, int]:
                prov = str(mm_pre.get(str(b["id"]), {}).get("provider", ""))
                return (1 if b.get("hud_callout") else 0, 1 if prov in ("wikimedia_commons", "nasa_media", "ai_hero_image") else 0)
            chosen = max(chunk, key=_prio)
            sem_times.append(float(chosen["start_sec"]) + min(1.5, float(chosen["duration_sec"]) * 0.4))
    sem_sheet = out_dir / f"qc_semantic_{ep_id}.png"
    min_sem_luma = render_contact_sheet(
        sem_times, 3, 3,
        f"QC SEMANTIC RELEVANCE (Audio <-> Visual Match) - {ep_id}",
        vsegs, vmats, sub_segs, tmats, sem_sheet, tmp_dir,
    )

    min_luma_all = min(min_hook_luma, min_audit_luma, min_sem_luma)
    if min_luma_all < 6.0:
        failures.append(f"Gate 5 VISUAL: near-black frame detected (min luma={min_luma_all:.1f})")
    all_shot_pages, chroma_hits = render_all_shots_audit_sheets(vsegs, vmats, out_dir, ep_id, tmp_dir)
    rem_showcase_sheet = render_remotion_showcase_sheet(vsegs, vmats, remotion_dir, hyperframes_dir, out_dir, ep_id, tmp_dir)
    if chroma_hits:
        failures.append(f"Gate 5 CHROMA: {len(chroma_hits)} green-screen frames detected ({chroma_hits[:5]})")

    # 6. Universal Setting-Lock Whitelist/Blacklist, Native Photo (Zero-Jitter) & Reuse Audit
    sb_path = ROOT_DIR / "episodes" / ep_id / "storyboard.json"
    mm_path = ROOT_DIR / "build" / "media_manifest.json"
    mi_path = ROOT_DIR / "cache" / "media_index.json"
    total_audited_shots = 0
    blocked_hits: List[str] = []
    setting_lock_hits: List[str] = []
    whitelist_misses: List[str] = []
    jitter_mp4_imgs: List[str] = []
    over_reused: List[str] = []
    photo_seg_count = 0
    fhd_video_count = 0
    top3_checked = 0
    top3_ok = 0
    top3_4k = 0
    top3_fhd = 0
    top3_bad: List[str] = []
    global_ban = set(BLOCKED_STOCK_TAGS) | {str(w).lower() for w in profile.get("global_forbid_tags", [])}

    if sb_path.exists() and mm_path.exists() and mi_path.exists():
        from collections import Counter
        sb_beats = {int(b["id"]): b for b in json.loads(sb_path.read_text(encoding="utf-8")).get("beats", [])}
        mm = json.loads(mm_path.read_text(encoding="utf-8"))
        mi = json.loads(mi_path.read_text(encoding="utf-8"))
        asset_use = Counter()

        for bid_str, m_entry in sorted(mm.items(), key=lambda kv: int(kv[0])):
            bid = int(bid_str)
            b_meta = sb_beats.get(bid, {})
            if b_meta.get("scene") not in ("NaturalStockScene", "MoodyStockScene") and not b_meta.get("bg_query"):
                continue
            lock_cfg = resolve_setting_lock(profile, b_meta.get("setting_lock") or m_entry.get("setting_lock"), b_meta.get("zone"))
            lock_ban = lock_cfg["lock_only_tags"]
            req_wl = lock_cfg["require_any_tags"]
            for rel in m_entry.get("split_clips", [m_entry.get("public_path")]):
                total_audited_shots += 1
                stem = Path(rel).stem
                info = mi.get(stem, {})
                prov = info.get("provider", "")
                title = str(info.get("title", ""))
                url = str(info.get("url", ""))
                aid = str(info.get("asset_id", stem))
                if not b_meta.get("allow_reuse"):
                    asset_use[aid] += 1

                if b_meta.get("scene") in ("NaturalStockScene", "MoodyStockScene") and prov not in ("ai_hero_image", "ai_hero_video") and top3_checked < 3:
                    top3_checked += 1
                    sw = int(info.get("source_width") or 0)
                    sh = int(info.get("source_height") or 0)
                    if sw > 0 and (sw < 1920 or sh < 1080):
                        top3_bad.append(f"#{top3_checked} {stem}={sw}x{sh}")
                    elif sw >= 1920 and sh >= 1080:
                        top3_ok += 1
                        if sw >= 3840 or sh >= 2160:
                            top3_4k += 1
                        else:
                            top3_fhd += 1

                bad_b = hits_blacklist(title, global_ban)
                if bad_b:
                    blocked_hits.append(f"beat {bid}: {bad_b} ({title[:40]})")
                if prov in ("pixabay_video", "pixabay_photo", "pexels", "pexels_video", "local_custom"):
                    if lock_ban:
                        bad_d = hits_blacklist(title, lock_ban)
                        if bad_d:
                            setting_lock_hits.append(f"beat {bid} [{lock_cfg['name']}]: {bad_d} ({title[:40]})")
                    if req_wl and not matches_whitelist(title, req_wl):
                        whitelist_misses.append(f"beat {bid} [{lock_cfg['name']}]: ({title[:40]})")

                is_img_src = prov in ("ai_hero_image", "pixabay_photo", "openverse") or url.lower().endswith((".jpg", ".jpeg", ".png"))
                if is_img_src and not str(rel).lower().endswith((".jpg", ".jpeg", ".png")):
                    jitter_mp4_imgs.append(f"beat {bid}: {rel}")

        for aid, cnt in asset_use.items():
            if cnt > 2:
                over_reused.append(f"{cnt}x {aid}")

    for m in vmats.values():
        if str(m.get("type", "")).lower() == "photo" or str(m.get("path", "")).lower().endswith((".jpg", ".jpeg", ".png")):
            photo_seg_count += 1
        elif int(m.get("width", 0)) >= 1920:
            fhd_video_count += 1

    if blocked_hits:
        failures.append(f"Gate 6 RELEVANCE: {len(blocked_hits)} off-topic blocked hits ({blocked_hits[:3]})")
    if setting_lock_hits:
        failures.append(f"Gate 6 SETTING-LOCK: {len(setting_lock_hits)} world-lock violations ({setting_lock_hits[:3]})")
    if whitelist_misses:
        failures.append(f"Gate 6 WHITELIST: {len(whitelist_misses)} shots failed domain whitelist ({whitelist_misses[:3]})")
    if jitter_mp4_imgs:
        failures.append(f"Gate 6 ZERO-JITTER: {len(jitter_mp4_imgs)} image assets still baked as zoompan mp4 ({jitter_mp4_imgs[:3]})")
    if over_reused:
        failures.append(f"Gate 6 REUSE CAP: {len(over_reused)} assets used >2x ({over_reused[:3]})")
    if top3_bad:
        failures.append(f"Gate 6 INTRO WOW: intro top-3 stock below 1920x1080 ({top3_bad})")

    print("\n" + "=" * 68)
    print(f"EDITOR QC REPORT: {ep_id} [genre={profile.get('genre', 'default')} | intro={intro_style_name}]")
    print("=" * 68)
    print(f"Gate 1 [SYNC/BREATH]: video={main_end:.2f}s | narr_end={narr_end:.2f}s | drift={drift:.3f}s | voice_clips={len(narr_segs)} | breathing={breathing_sec:.1f}s ({breathing_pct:.1f}%)")
    print(f"Gate 2 [PACING/MOTN]: shots={len(vsegs)} | hard_cuts={hard_cut_pct:.1f}% ({total_cuts - len(transitions)}/{total_cuts}) | trans={len(transitions)} | mp4_kf_err={len(mp4_bad_kf)}")
    print(f"                      speeds: slow={slow_cnt}, normal={norm_cnt}, fast={fast_cnt} | long_stock={len(long_stock)}")
    print(f"Gate 3 [AUDIO]      : narr=({narr_i:.2f} LUFS, {narr_tp:.2f} dBTP) | bgm=({bgm_i:.2f} LUFS, {bgm_tp:.2f} dBTP) | amb={amb_status}")
    print(f"Gate 4 [SUBS/HUD]   : cues={len(sub_segs)} (max={max_sub_chars}c/{max_sub_lines}L, y={min_y:.2f}) | hud_callouts={len(hud_segs)} | grades={grade_seg_count}")
    print(f"Gate 5 [VISUAL QC]  : bad_res={len(bad_res)} | chroma_err={len(chroma_hits)} | min_luma={min_luma_all:.1f} | all_shot_pages={len(all_shot_pages)}")
    print(f"Gate 6 [LOCK/JITTER]: audited={total_audited_shots} | blocked={len(blocked_hits)} | lock_err={len(setting_lock_hits)} | wl_err={len(whitelist_misses)} | native_photos={photo_seg_count} | zoompan_err={len(jitter_mp4_imgs)} | reuse>2x={len(over_reused)}")
    print(f"Gate 6 [INTRO WOW]  : intro_style={intro_style_name} | top3_stock={top3_ok}/{top3_checked} >=1080p ({top3_4k}x 4K, {top3_fhd}x 1080p)")
    print(f"  -> Hook sheet     : {hook_sheet}")
    print(f"  -> Semantic sheet : {sem_sheet}")
    print(f"  -> Full audit     : {audit_sheet}")
    if all_shot_pages:
        print(f"  -> 100% shots     : {all_shot_pages[0]} .. {all_shot_pages[-1].name} ({len(all_shot_pages)} pages)")
    if rem_showcase_sheet:
        print(f"  -> Remotion sheet : {rem_showcase_sheet}")
    print("=" * 68)

    if failures:
        print("QC STATUS: FAILED")
        for f in failures:
            print("  [X]", f)
        return False

    print("QC STATUS: ALL 6 GATES PASSED")
    return True


def main() -> None:
    cfg = load_config()
    tl_default = ROOT_DIR / "build" / "timeline.json"
    parser = argparse.ArgumentParser(description="5-Gate Senior Editor QC verification")
    parser.add_argument("--timeline", type=Path, default=tl_default)
    parser.add_argument("--clips", type=Path, default=ROOT_DIR / "build" / "capcut_clips_manifest.json")
    parser.add_argument("--draft", type=Path, default=None)
    args = parser.parse_args()

    tl = json.loads(args.timeline.read_text(encoding="utf-8"))
    ep_id = tl["episode_id"]
    draft_root = resolve_capcut_draft_root(cfg)
    draft_path = args.draft or (draft_root / ep_id / "draft_content.json")
    if draft_path.is_dir():
        draft_path = draft_path / "draft_content.json"
    if not draft_path.exists():
        raise FileNotFoundError(f"Draft not found: {draft_path}")

    ok = run_editor_qc(draft_path, args.timeline, args.clips)
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
