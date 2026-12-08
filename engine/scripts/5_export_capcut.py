import argparse
import json
import math
import os
import shutil
import time
import uuid
from pathlib import Path
from typing import Any, Dict, List

import pycapcut as cc
from pycapcut import (
    AudioMaterial,
    AudioSegment,
    ClipSettings,
    DraftFolder,
    FilterType,
    KeyframeProperty,
    SEC,
    TextBorder,
    TextShadow,
    TextStyle,
    Timerange,
    TrackType,
    TransitionType,
    VideoMaterial,
    VideoSegment,
    trange,
)

from common import (
    ROOT_DIR,
    ensure_dirs,
    ffprobe_duration,
    load_config,
    load_genre_profile,
    resolve_capcut_draft_root,
    resolve_intro_style,
    resolve_setting_lock,
    run_cmd,
)

PURE_STOCK_SCENES = {"NaturalStockScene", "MoodyStockScene"}

GRADE_FILTER_PREFS: Dict[str, tuple[tuple[str, ...], float]] = {
    "cold_abyss": (("冷蓝", "Blue_Hour", "Sea_Blue", "Soft_Grain"), 24.0),
    "science_crisp": (("Cool_CCD", "Soft_Grain", "HD_Dark"), 20.0),
    "cinematic_neutral": (("Soft_Grain", "敦刻尔克", "HD_Dark"), 22.0),
    "warm_historic": (("Dark_Gold", "cowboy_retro", "Soft_Grain"), 22.0),
    "noir_mystery": (("Gritty_Noir", "敦刻尔克", "HD_Dark", "Soft_Grain"), 25.0),
    "clean_finance": (("Cool_CCD", "青橙", "Soft_Grain"), 20.0),
}


def pick_transition(tier: str) -> TransitionType:
    preferred = getattr(TransitionType, "叠化", None)
    if preferred and (tier != "free" or not preferred.value.is_vip):
        return preferred
    for t in TransitionType:
        if tier != "free" or not t.value.is_vip:
            return t
    return TransitionType.叠化


def pick_grade_filter(color_grade: str, tier: str) -> tuple[FilterType, float]:
    prefs, default_int = GRADE_FILTER_PREFS.get(color_grade, GRADE_FILTER_PREFS["cinematic_neutral"])
    for name in prefs:
        cand = getattr(FilterType, name, None)
        if cand and (tier != "free" or not cand.value.is_vip):
            return cand, default_int
    for f in FilterType:
        if tier != "free" or not f.value.is_vip:
            return f, 22.0
    return FilterType.Soft_Grain, 22.0


def choose_video_speed(motion_policy: str | None) -> float:
    if motion_policy == "slowmo":
        return 0.85
    if motion_policy == "brisk":
        return 1.10
    return 1.0


def apply_editorial_motion(seg: VideoSegment, dur_us: int, mode: int) -> None:
    end_us = max(100_000, dur_us - 40_000)
    if mode == 0:
        seg.add_keyframe(KeyframeProperty.uniform_scale, 0, 1.00)
        seg.add_keyframe(KeyframeProperty.uniform_scale, end_us, 1.06)
    elif mode == 1:
        seg.add_keyframe(KeyframeProperty.uniform_scale, 0, 1.06)
        seg.add_keyframe(KeyframeProperty.uniform_scale, end_us, 1.00)
    else:
        seg.add_keyframe(KeyframeProperty.uniform_scale, 0, 1.04)
        seg.add_keyframe(KeyframeProperty.uniform_scale, end_us, 1.04)
        seg.add_keyframe(KeyframeProperty.position_x, 0, -0.015)
        seg.add_keyframe(KeyframeProperty.position_x, end_us, 0.015)


def compute_shot_durations(
    total_us: int,
    n_sub: int,
    raw_weights: Any,
    allow_rapid: bool = False,
    allow_long: bool = False,
    max_shot_sec: float = 7.4,
) -> List[int]:
    if n_sub <= 1:
        return [total_us]
    if isinstance(raw_weights, (list, tuple)) and len(raw_weights) == n_sub:
        weights = [max(0.1, float(w)) for w in raw_weights]
    elif n_sub == 2:
        weights = [0.58, 0.42]
    else:
        weights = [1.0] * n_sub

    w_sum = sum(weights)
    durs: List[int] = []
    floor_us = 900_000 if allow_rapid else 1_200_000
    min_us = floor_us if total_us >= n_sub * floor_us else max(150_000, total_us // (n_sub * 2))
    rem = total_us
    for i in range(n_sub - 1):
        share = int(round(total_us * (weights[i] / w_sum)))
        max_allow = rem - (n_sub - 1 - i) * min_us
        d = max(min_us, min(share, max_allow))
        durs.append(d)
        rem -= d
    durs.append(max(100_000, rem))

    cap_us = int(round(max_shot_sec * SEC))
    if not allow_long and total_us <= n_sub * cap_us:
        overflow = 0
        for i in range(n_sub):
            if durs[i] > cap_us:
                overflow += durs[i] - cap_us
                durs[i] = cap_us
        while overflow > 0:
            progressed = False
            for i in range(n_sub):
                room = cap_us - durs[i]
                if room > 0 and overflow > 0:
                    add = min(room, overflow)
                    durs[i] += add
                    overflow -= add
                    progressed = True
            if not progressed:
                break
    return durs


def ensure_cover_image(ep_id: str, first_clip: Path, dest_cover: Path) -> None:
    preview_dir = ROOT_DIR / "output" / f"preview_frames_{ep_id}"
    if preview_dir.exists():
        pngs = sorted(preview_dir.glob("*.png"))
        if pngs:
            run_cmd(["ffmpeg", "-y", "-i", str(pngs[0]), "-q:v", "3", str(dest_cover)])
            return
    if first_clip.exists():
        run_cmd(["ffmpeg", "-y", "-ss", "1.0", "-i", str(first_clip), "-frames:v", "1", "-q:v", "3", str(dest_cover)])


def register_in_root_meta(draft_root: Path, draft_folder: Path, draft_name: str, draft_id: str, duration_us: int) -> None:
    root_meta_path = draft_root / "root_meta_info.json"
    if root_meta_path.exists():
        shutil.copy2(root_meta_path, draft_root / "root_meta_info.json.bak")
        rm = json.loads(root_meta_path.read_text(encoding="utf-8"))
    else:
        rm = {
            "all_draft_store": [],
            "draft_ids": 0,
            "root_path": draft_root.as_posix(),
        }

    now_us = int(time.time() * 1_000_000)
    fold_fwd = draft_folder.as_posix()
    cover_str = f"{fold_fwd}\\draft_cover.jpg"
    json_str = f"{fold_fwd}\\draft_content.json"

    total_bytes = sum(f.stat().st_size for f in draft_folder.rglob("*") if f.is_file())

    entry = {
        "cloud_draft_cover": False,
        "cloud_draft_sync": False,
        "draft_cloud_last_action_download": False,
        "draft_cloud_purchase_info": "",
        "draft_cloud_template_id": "",
        "draft_cloud_tutorial_info": "",
        "draft_cloud_videocut_purchase_info": "",
        "draft_cover": cover_str,
        "draft_fold_path": fold_fwd,
        "draft_id": draft_id,
        "draft_is_ai_shorts": False,
        "draft_is_cloud_temp_draft": False,
        "draft_is_invisible": False,
        "draft_is_pippit_draft": False,
        "draft_is_web_article_video": False,
        "draft_json_file": json_str,
        "draft_name": draft_name,
        "draft_new_version": "",
        "draft_root_path": str(draft_root),
        "draft_timeline_materials_size": total_bytes,
        "draft_type": "",
        "draft_web_article_video_enter_from": "",
        "pippit_avatar_url": "",
        "pippit_extra_info": "",
        "pippit_id": "",
        "pippit_user_name": "",
        "streaming_edit_draft_ready": True,
        "tm_draft_cloud_completed": "",
        "tm_draft_cloud_entry_id": -1,
        "tm_draft_cloud_modified": 0,
        "tm_draft_cloud_parent_entry_id": -1,
        "tm_draft_cloud_space_id": -1,
        "tm_draft_cloud_user_id": -1,
        "tm_draft_create": now_us,
        "tm_draft_modified": now_us,
        "tm_draft_removed": 0,
        "tm_duration": duration_us,
    }

    store = [d for d in rm.get("all_draft_store", []) if d.get("draft_name") != draft_name]
    store.insert(0, entry)
    rm["all_draft_store"] = store
    rm["draft_ids"] = max(int(rm.get("draft_ids", 0)), len(store))
    root_meta_path.write_text(json.dumps(rm, indent=2, ensure_ascii=False), encoding="utf-8")


def export_capcut_project(
    timeline_path: Path,
    clips_manifest_path: Path,
    portable_backup_dir: Path | None = None,
    draft_name: str | None = None,
    include_subtitles: bool = False,
) -> Path:
    cfg = load_config()
    cap_cfg = cfg.get("capcut", {})
    draft_root = resolve_capcut_draft_root(cfg)
    ensure_dirs(draft_root)

    timeline = json.loads(timeline_path.read_text(encoding="utf-8"))
    clips_manifest = json.loads(clips_manifest_path.read_text(encoding="utf-8"))
    ep_id = timeline["episode_id"]
    profile = load_genre_profile(timeline.get("genre"))
    intro_style_name, intro_cfg = resolve_intro_style(timeline, profile)
    print(f"[capcut] Genre={profile.get('genre', 'default')} | Intro style={intro_style_name}")

    width = int(cfg["video"]["width"])
    height = int(cfg["video"]["height"])
    fps = int(cfg["video"]["fps"])

    df = DraftFolder(str(draft_root))
    base_name = draft_name or ep_id
    target_name = base_name
    script = None
    for idx_try in range(1, 10):
        try:
            script = df.create_draft(target_name, width, height, fps=fps, allow_replace=True)
            break
        except PermissionError:
            target_name = f"{base_name}_v{idx_try + 1}"
            print(f"[capcut] Target draft locked by CapCut; exporting side-by-side draft: {target_name}")
    if script is None:
        raise PermissionError(f"Unable to create CapCut draft (all targets locked starting from {base_name})")

    # Create explicit multi-layer documentary tracks
    script.add_track(TrackType.video, "main_video")
    if cap_cfg.get("add_filter", True):
        script.add_track(TrackType.filter, "color_filter")
    script.add_track(TrackType.text, "hud_callouts")
    script.add_track(TrackType.audio, "narration")
    script.add_track(TrackType.audio, "bgm")
    script.add_track(TrackType.audio, "ambience")
    script.add_track(TrackType.audio, "sfx")

    add_transitions = bool(cap_cfg.get("add_transitions", True))
    add_zoom = bool(cap_cfg.get("add_zoom_keyframes", True))
    add_speed = bool(cap_cfg.get("add_speed_control", True))
    tier = str(cap_cfg.get("tier", "pro")).lower()
    sel_trans = pick_transition(tier)
    if tier == "free" and sel_trans.value.is_vip:
        add_transitions = False

    first_clip_path: Path | None = None
    beats = timeline["beats"]
    total_dur_sec = float(timeline["total_duration_sec"])
    total_us = int(round(total_dur_sec * SEC))

    shot_counter = 0
    photo_kf_count = 0
    natural_video_count = 0
    hard_cut_count = 0
    trans_count = 0
    video_end_us = 0
    beat_spans_for_grade: List[tuple[int, int, str]] = []
    hud_queue: List[tuple[int, int, str]] = []

    for idx, beat in enumerate(beats):
        bid_str = str(beat["id"])
        cinfo = clips_manifest.get(bid_str)
        if not cinfo:
            continue

        beat_start_us = video_end_us
        if idx + 1 < len(beats):
            beat_end_us = max(beat_start_us + 200_000, int(round(float(beats[idx + 1]["start_sec"]) * SEC)))
        else:
            beat_end_us = max(beat_start_us + 200_000, total_us)
        beat_dur_us = beat_end_us - beat_start_us

        lock_cfg = resolve_setting_lock(profile, cinfo.get("setting_lock") or beat.get("setting_lock"))
        beat_grade = str(cinfo.get("color_grade") or beat.get("color_grade") or lock_cfg["color_grade"])
        motion_policy = cinfo.get("motion_policy") or beat.get("motion_policy")

        is_direct_stock = cinfo.get("source_kind") == "direct_stock" and beat["scene"] in PURE_STOCK_SCENES
        raw_split_paths = [Path(p) for p in cinfo.get("split_clips", [cinfo["clip_path"]]) if Path(p).exists()]
        if not raw_split_paths:
            clip_path = Path(cinfo["clip_path"])
            if not clip_path.exists():
                raise FileNotFoundError(f"Missing clip for beat {bid_str}: {clip_path}")
            raw_split_paths = [clip_path]

        if is_direct_stock and len(raw_split_paths) > 1:
            sub_paths = raw_split_paths
        else:
            sub_paths = [Path(cinfo["clip_path"])]

        n_sub = len(sub_paths)
        is_rapid = bool(cinfo.get("hook_montage") or beat.get("hook_montage")) and bool(intro_cfg.get("enforce_rapid_hook", True))
        allow_long = bool(cinfo.get("allow_long_shot") or beat.get("allow_long_shot"))
        beat_start_sec = beat_start_us / SEC
        eff_max_shot = max(
            float(profile.get("max_shot_sec", 7.4)),
            float(intro_cfg["hook_max_shot_sec"]) if beat_start_sec < 30.0 else 0.0,
        )
        sub_durations = compute_shot_durations(
            beat_dur_us,
            n_sub,
            cinfo.get("shot_weights") or beat.get("shot_weights"),
            allow_rapid=is_rapid,
            allow_long=allow_long or (beat_start_sec < 30.0 and not intro_cfg.get("enforce_rapid_hook", True)),
            max_shot_sec=eff_max_shot,
        )
        next_scene = beats[idx + 1]["scene"] if idx + 1 < len(beats) else beat["scene"]
        cur_end_cursor = beat_start_us

        for s_idx, sub_path in enumerate(sub_paths):
            if first_clip_path is None:
                first_clip_path = sub_path
            sub_dur_us = (beat_end_us - cur_end_cursor) if s_idx == n_sub - 1 else sub_durations[s_idx]
            if sub_dur_us < 100_000:
                continue

            mat = VideoMaterial(str(sub_path))
            mat_dur = int(mat.duration)
            is_photo = sub_path.suffix.lower() in (".jpg", ".jpeg", ".png")

            if is_photo or not is_direct_stock:
                # Native CapCut photo (1920x1080 JPG) or pre-rendered Remotion clip: speed=1.0
                clamped_us = min(sub_dur_us, mat_dur)
                seg = VideoSegment(
                    mat,
                    target_timerange=Timerange(cur_end_cursor, clamped_us),
                    source_timerange=Timerange(0, clamped_us),
                    volume=0.0,
                )
                actual_dur_us = clamped_us
            else:
                desired_speed = choose_video_speed(motion_policy) if add_speed else 1.0
                max_safe_speed = max(0.25, (mat_dur - 120_000) / sub_dur_us)
                safe_speed = round(min(desired_speed, max_safe_speed), 3)
                while round(sub_dur_us * safe_speed) > mat_dur and safe_speed > 0.25:
                    safe_speed = round(safe_speed - 0.01, 3)

                if abs(safe_speed - 1.0) <= 0.01:
                    clamped_us = min(sub_dur_us, mat_dur)
                    seg = VideoSegment(
                        mat,
                        target_timerange=Timerange(cur_end_cursor, clamped_us),
                        source_timerange=Timerange(0, clamped_us),
                        volume=0.0,
                    )
                    actual_dur_us = clamped_us
                else:
                    seg = VideoSegment(
                        mat,
                        target_timerange=Timerange(cur_end_cursor, sub_dur_us),
                        source_timerange=None,
                        speed=safe_speed,
                        volume=0.0,
                    )
                    actual_dur_us = sub_dur_us

            # Apply GPU zoom/pan motion ONLY on still photos unless motion_policy=="force_zoom"
            if add_zoom and is_direct_stock and (is_photo or motion_policy == "force_zoom"):
                apply_editorial_motion(seg, actual_dur_us, photo_kf_count % 3)
                photo_kf_count += 1
            elif is_direct_stock:
                natural_video_count += 1

            # Selective Transitions: Dissolve at Chapter/Remotion boundaries, or soft dissolve throughout calm/sleep mode
            is_last_sub = s_idx == n_sub - 1
            pacing_mode = str(profile.get("pacing_mode", "standard"))
            in_calm_intro = (beat_start_us / SEC) < 30.0 and bool(intro_cfg.get("intro_dissolve", False))
            at_editorial_boundary = (
                is_last_sub
                and idx < len(beats) - 1
                and (
                    pacing_mode in ("sleep", "reflective")
                    or in_calm_intro
                    or beat["scene"] not in PURE_STOCK_SCENES
                    or next_scene not in PURE_STOCK_SCENES
                )
            )
            trans_dur = (
                "0.7s"
                if (pacing_mode == "sleep" or intro_style_name == "sleep_drift")
                else ("0.5s" if in_calm_intro else "0.4s")
            )
            if add_transitions and at_editorial_boundary and (actual_dur_us / SEC) >= 1.5:
                seg.add_transition(sel_trans, duration=trans_dur)
                trans_count += 1
            elif is_last_sub and idx < len(beats) - 1:
                hard_cut_count += 1
            elif not is_last_sub:
                hard_cut_count += 1

            script.add_segment(seg, "main_video")
            cur_end_cursor += actual_dur_us
            shot_counter += 1

        video_end_us = cur_end_cursor
        if beat_spans_for_grade and beat_spans_for_grade[-1][2] == beat_grade:
            beat_spans_for_grade[-1] = (beat_spans_for_grade[-1][0], video_end_us, beat_grade)
        else:
            beat_spans_for_grade.append((beat_start_us, video_end_us, beat_grade))

        hud_txt = str(cinfo.get("hud_callout") or beat.get("hud_callout") or "").strip()
        if hud_txt and beat_dur_us >= 1_800_000:
            hud_st = beat_start_us + 350_000
            hud_dur = min(4_500_000, beat_dur_us - 700_000)
            if hud_dur >= 1_100_000:
                hud_queue.append((hud_st, hud_dur, hud_txt.upper()))

    total_us = max(video_end_us, total_us)
    print(f"[capcut] Video cuts: {shot_counter} shots | Hard Cuts={hard_cut_count} | Transitions={trans_count} | motion(photo_kf={photo_kf_count}, natural_vid={natural_video_count})")

    # Sequence-aware cinematic color grading across main timeline (merge <6s runs)
    grade_runs: List[tuple[int, int, str]] = []
    for seg_g in beat_spans_for_grade:
        if grade_runs and (seg_g[1] - seg_g[0]) < 6 * SEC:
            grade_runs[-1] = (grade_runs[-1][0], seg_g[1], grade_runs[-1][2])
        elif grade_runs and (grade_runs[-1][1] - grade_runs[-1][0]) < 6 * SEC:
            grade_runs[-1] = (grade_runs[-1][0], seg_g[1], seg_g[2])
        else:
            grade_runs.append(seg_g)
    if grade_runs and grade_runs[-1][1] < total_us:
        grade_runs[-1] = (grade_runs[-1][0], total_us, grade_runs[-1][2])

    if cap_cfg.get("add_filter", True):
        for g_st, g_end, g_name in grade_runs:
            if g_end - g_st < 200_000:
                continue
            filt, g_int = pick_grade_filter(g_name, tier)
            if not (tier == "free" and filt.value.is_vip):
                script.add_filter(filt, Timerange(g_st, g_end - g_st), track_name="color_filter", intensity=g_int)
        print(f"[capcut] Color grades: {len(grade_runs)} sequence segments")

    # HUD Callouts track (non-intrusive top-left telemetry labels replacing word-by-word cutaways)
    hud_style = TextStyle(size=4.2, bold=True, color=(0.95, 0.72, 0.25), align=0)
    hud_border = TextBorder(alpha=0.88, color=(0.0, 0.0, 0.0), width=14.0)
    hud_shadow = TextShadow(alpha=0.75, color=(0.0, 0.0, 0.0), diffuse=14.0, distance=3.0)
    hud_clip = ClipSettings(transform_x=-0.50, transform_y=0.76)
    for hud_st, hud_dur, hud_txt in hud_queue:
        if hud_st + hud_dur <= total_us:
            script.add_segment(
                cc.TextSegment(
                    hud_txt,
                    Timerange(hud_st, hud_dur),
                    style=hud_style,
                    border=hud_border,
                    shadow=hud_shadow,
                    clip_settings=hud_clip,
                ),
                "hud_callouts",
            )
    print(f"[capcut] HUD callouts: {len(hud_queue)} labels on 'hud_callouts' track")

    # Audio Track 1: Split per-beat mastered narration clips on CapCut (visible breathing gaps, easy timing control)
    split_narr = bool(cap_cfg.get("split_narration_clips", True))
    beat_clips = [b for b in beats if b.get("audio_clip") and Path(str(b["audio_clip"])).exists()]
    if split_narr and beat_clips:
        last_narr_end_us = 0
        speech_sum_us = 0
        for beat in beat_clips:
            clip_mat = AudioMaterial(str(beat["audio_clip"]))
            st_us = int(round(float(beat["start_sec"]) * SEC))
            if st_us < last_narr_end_us:
                st_us = last_narr_end_us
            dur_us = min(int(round(float(beat["speech_dur"]) * SEC)), int(clip_mat.duration))
            if dur_us < 50_000 or st_us >= total_us:
                continue
            if st_us + dur_us > total_us:
                dur_us = total_us - st_us
            script.add_segment(
                AudioSegment(clip_mat, Timerange(st_us, dur_us), volume=1.0),
                "narration",
            )
            last_narr_end_us = st_us + dur_us
            speech_sum_us += dur_us
        breathing_sec = max(0.0, (total_us - speech_sum_us) / SEC)
        breathing_pct = 100.0 * breathing_sec / max(1e-6, total_us / SEC)
        print(f"[capcut] Narration track: {len(beat_clips)} split clips | breathing gaps={breathing_sec:.1f}s ({breathing_pct:.1f}%)")
    else:
        narr_wav = Path(timeline["narration_wav"])
        if narr_wav.exists():
            narr_mat = AudioMaterial(str(narr_wav))
            narr_dur_us = min(total_us, int(narr_mat.duration))
            script.add_segment(
                AudioSegment(narr_mat, Timerange(0, narr_dur_us), volume=1.0),
                "narration",
            )

    # Audio Track 2: Multi-Act Pre-Ducked Background Music
    bgm_wav = ROOT_DIR / "build" / "bgm_dark_ambient.wav"
    if bgm_wav.exists():
        bgm_mat = AudioMaterial(str(bgm_wav))
        bgm_dur_us = min(total_us, int(bgm_mat.duration))
        bgm_seg = AudioSegment(bgm_mat, Timerange(0, bgm_dur_us), volume=0.18)
        bgm_seg.add_fade("1.2s", "2.5s")
        script.add_segment(bgm_seg, "bgm")

    # Audio Track 3: Sequence-Matched Environmental Ambience
    amb_wav = ROOT_DIR / "build" / "ambience_bed.wav"
    if amb_wav.exists():
        amb_mat = AudioMaterial(str(amb_wav))
        amb_dur_us = min(total_us, int(amb_mat.duration))
        amb_seg = AudioSegment(amb_mat, Timerange(0, amb_dur_us), volume=0.30)
        amb_seg.add_fade("1.5s", "2.5s")
        script.add_segment(amb_seg, "ambience")
        print(f"[capcut] Ambience track attached ({amb_dur_us / SEC:.1f}s)")

    # Audio Track 4: Beat-aligned + Multi-Cue Hook SFX (placed chronologically without overlap)
    sfx_dir = ROOT_DIR / "build" / "sfx"
    sfx_events: List[tuple[int, str, float]] = []
    for beat in beats:
        b_st = float(beat.get("start_sec", 0.0))
        if beat.get("sfx"):
            sn = str(beat["sfx"])
            vol = 0.36 if sn in ("sub_boom", "bass_drop", "impact_hit") else 0.28
            sfx_events.append((int(round(b_st * SEC)), sn, vol))
        for cue in (beat.get("sfx_cues") or []):
            sn = str(cue.get("sfx", ""))
            if sn:
                off = float(cue.get("offset_sec", 0.0))
                vol = float(cue.get("vol", 0.26))
                sfx_events.append((int(round((b_st + off) * SEC)), sn, vol))

    sfx_events.sort(key=lambda x: x[0])
    last_sfx_end_us = 0
    for start_us, sfx_name, vol in sfx_events:
        sfx_file = sfx_dir / f"{sfx_name}.wav"
        if not sfx_file.exists():
            continue
        sfx_mat = AudioMaterial(str(sfx_file))
        if start_us < last_sfx_end_us:
            start_us = last_sfx_end_us + 20_000
        sfx_dur_us = int(sfx_mat.duration)
        if start_us + sfx_dur_us > total_us:
            continue
        script.add_segment(
            AudioSegment(sfx_mat, Timerange(start_us, sfx_dur_us), volume=vol),
            "sfx",
        )
        last_sfx_end_us = start_us + sfx_dur_us

    # Clean toggleable .srt delivery by default (import into CapCut track ONLY when explicitly requested)
    srt_path = Path(timeline["srt_path"])
    add_sub_track = bool(cap_cfg.get("add_subtitle_track", False)) or include_subtitles
    if add_sub_track and srt_path.exists():
        safe_clip_settings = ClipSettings(transform_y=-0.72)
        sub_style_ref = cc.TextSegment(
            "ref",
            trange(0, SEC),
            style=TextStyle(
                size=5.0,
                bold=True,
                color=(1.0, 1.0, 1.0),
                align=1,
                auto_wrapping=True,
                max_line_width=0.78,
            ),
            border=TextBorder(alpha=0.88, color=(0.0, 0.0, 0.0), width=18.0),
            shadow=TextShadow(alpha=0.75, color=(0.0, 0.0, 0.0), diffuse=18.0, distance=4.0),
            clip_settings=safe_clip_settings,
        )
        script.import_srt(
            str(srt_path),
            track_name="subtitles",
            style_reference=sub_style_ref,
            clip_settings=safe_clip_settings,
        )
    elif srt_path.exists():
        print(f"[capcut] Subtitle track skipped on canvas; clean toggleable SRT ready: {srt_path}")

    script.save()

    draft_folder = draft_root / target_name
    draft_id = str(uuid.uuid4()).upper()
    cover_path = draft_folder / "draft_cover.jpg"
    if first_clip_path:
        ensure_cover_image(ep_id, first_clip_path, cover_path)

    # Update draft_meta_info.json cleanly for CapCut 9.2 Home Screen
    meta_path = draft_folder / "draft_meta_info.json"
    if meta_path.exists():
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        meta["draft_id"] = draft_id
        meta["draft_name"] = target_name
        meta["draft_fold_path"] = draft_folder.as_posix()
        meta["draft_root_path"] = str(draft_root)
        meta["draft_cover"] = f"{draft_folder.as_posix()}\\draft_cover.jpg"
        meta["tm_duration"] = total_us
        meta_path.write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")

    register_in_root_meta(draft_root, draft_folder, target_name, draft_id, total_us)

    if srt_path.exists():
        shutil.copy2(srt_path, draft_folder / f"{ep_id}.srt")

    if portable_backup_dir:
        if portable_backup_dir.exists():
            shutil.rmtree(portable_backup_dir)
        shutil.copytree(draft_folder, portable_backup_dir)
        if srt_path.exists():
            shutil.copy2(srt_path, portable_backup_dir.parent / f"{ep_id}.srt")

    print(f"[capcut] Draft exported: {draft_folder}")
    print(f"[capcut] Registered on CapCut Home Screen (draft_id={draft_id}, tier={tier})")
    return draft_folder


def main() -> None:
    parser = argparse.ArgumentParser(description="Export episode timeline into native CapCut PC project")
    parser.add_argument("--timeline", type=Path, default=ROOT_DIR / "build" / "timeline.json")
    parser.add_argument("--clips", type=Path, default=ROOT_DIR / "build" / "capcut_clips_manifest.json")
    parser.add_argument("--backup-dir", type=Path, default=None)
    parser.add_argument("--draft-name", type=str, default=None)
    parser.add_argument("--with-subtitles", action="store_true", help="Import SRT onto CapCut subtitle track")
    args = parser.parse_args()
    export_capcut_project(
        args.timeline,
        args.clips,
        portable_backup_dir=args.backup_dir,
        draft_name=args.draft_name,
        include_subtitles=args.with_subtitles,
    )


if __name__ == "__main__":
    main()
