import argparse
import json
import re
import shutil
from pathlib import Path
from typing import Any, Dict, List

from common import ROOT_DIR, ensure_dirs, ffprobe_duration, load_config, run_cmd


def build_remotion_props(timeline: Dict[str, Any], media_manifest: Dict[str, Any], cfg: Dict[str, Any]) -> Dict[str, Any]:
    beats_out: List[Dict[str, Any]] = []
    for beat in timeline["beats"]:
        bid_str = str(beat["id"])
        m_info = media_manifest.get(bid_str, {})
        beats_out.append({
            "id": beat["id"],
            "scene": beat["scene"],
            "text": beat["text"],
            "speech_dur": beat["speech_dur"],
            "pause_after": beat["pause_after"],
            "start_sec": beat["start_sec"],
            "end_sec": beat["end_sec"],
            "duration_sec": beat["duration_sec"],
            "start_frame": beat["start_frame"],
            "duration_frames": beat["duration_frames"],
            "sfx": beat.get("sfx"),
            "mediaFile": m_info.get("public_path"),
            "mediaType": m_info.get("media_type"),
            "secondaryMediaFile": m_info.get("secondary_public_path"),
            "secondaryMediaType": m_info.get("secondary_media_type"),
            "props": beat.get("props", {}),
        })

    # Recompute exact totalFrames as sum of beat frames / last end frame
    last = beats_out[-1]
    total_frames = max(int(timeline["total_frames"]), last["start_frame"] + last["duration_frames"])

    return {
        "episodeId": timeline["episode_id"],
        "title": timeline["title"],
        "fps": int(cfg["video"]["fps"]),
        "width": int(cfg["video"]["width"]),
        "height": int(cfg["video"]["height"]),
        "totalFrames": total_frames,
        "beats": beats_out,
    }


def mix_final_audio(timeline: Dict[str, Any], cfg: Dict[str, Any], out_audio: Path) -> None:
    sr = int(cfg["audio"]["sample_rate"])
    bgm_db = float(cfg["audio"].get("bgm_base_db", -19.0))
    narration_wav = ROOT_DIR / "build" / "narration_master.wav"
    bgm_wav = ROOT_DIR / "build" / "bgm_dark_ambient.wav"
    sfx_dir = ROOT_DIR / "build" / "sfx"

    inputs: List[str] = ["-i", str(narration_wav), "-i", str(bgm_wav)]
    filter_parts: List[str] = [
        f"[0:a]aresample={sr},aformat=sample_fmts=fltp:channel_layouts=stereo,asplit=2[narr_mix][narr_sc]",
        f"[1:a]aresample={sr},aformat=sample_fmts=fltp:channel_layouts=stereo,volume={bgm_db}dB[bgm_lvl]",
        "[bgm_lvl][narr_sc]sidechaincompress=threshold=0.015:ratio=6:attack=35:release=320:makeup=1[bgm_ducked]",
    ]

    mix_labels = ["[narr_mix]", "[bgm_ducked]"]
    input_idx = 2

    for beat in timeline["beats"]:
        sfx_name = beat.get("sfx")
        if not sfx_name:
            continue
        sfx_file = sfx_dir / f"{sfx_name}.wav"
        if not sfx_file.exists():
            continue
        delay_ms = max(0, int(round(float(beat["start_sec"]) * 1000)))
        vol_db = -10.0 if sfx_name in ("sub_boom", "bass_drop") else -13.0
        inputs.extend(["-i", str(sfx_file)])
        lbl = f"[sfx_{input_idx}]"
        filter_parts.append(
            f"[{input_idx}:a]aresample={sr},aformat=sample_fmts=fltp:channel_layouts=stereo,"
            f"volume={vol_db}dB,adelay={delay_ms}|{delay_ms}{lbl}"
        )
        mix_labels.append(lbl)
        input_idx += 1

    n_mix = len(mix_labels)
    filter_parts.append(
        f"{''.join(mix_labels)}amix=inputs={n_mix}:duration=first:dropout_transition=2:normalize=0,"
        "alimiter=limit=0.95[aout]"
    )

    cmd = ["ffmpeg", "-y"] + inputs + [
        "-filter_complex", ";".join(filter_parts),
        "-map", "[aout]",
        "-ac", "2", "-ar", str(sr),
        "-c:a", "pcm_s16le",
        str(out_audio),
    ]
    run_cmd(cmd)
    print(f"[render] Mastered audio mixed ({n_mix} tracks with sidechain ducking)")


def extract_preview_frames(video_path: Path, timeline: Dict[str, Any], preview_dir: Path) -> None:
    ensure_dirs(preview_dir)
    # Dynamically select up to 8 diverse scenes from this episode's timeline
    seen_scenes = set()
    selected: List[tuple[str, Dict[str, Any]]] = []
    for b in timeline["beats"]:
        sc = b["scene"]
        if sc not in seen_scenes:
            seen_scenes.add(sc)
            selected.append((f"beat{int(b['id']):02d}_{sc}", b))
    # Ensure we also include at least 2 distinct ArchivalPhotoScene beats if present
    for b in timeline["beats"]:
        tag = f"beat{int(b['id']):02d}_{b['scene']}"
        if b["scene"] == "ArchivalPhotoScene" and all(t != tag for t, _ in selected) and len(selected) < 8:
            selected.append((tag, b))
    selected = selected[:8]

    for label, b in selected:
        ts = float(b["start_sec"]) + float(b["duration_sec"]) * 0.72
        out_png = preview_dir / f"{label}.png"
        run_cmd([
            "ffmpeg", "-y", "-ss", f"{ts:.2f}",
            "-i", str(video_path),
            "-frames:v", "1",
            "-q:v", "2",
            str(out_png),
        ])
    print(f"[render] Extracted {len(selected)} verification keyframes to {preview_dir}")


def render_episode(timeline_path: Path, manifest_path: Path) -> Path:
    cfg = load_config()
    timeline = json.loads(timeline_path.read_text(encoding="utf-8"))
    media_manifest = json.loads(manifest_path.read_text(encoding="utf-8"))

    remotion_dir = ROOT_DIR / "remotion-studio"
    props_path = remotion_dir / "src" / "props.json"
    props = build_remotion_props(timeline, media_manifest, cfg)
    props_path.write_text(json.dumps(props, indent=2, ensure_ascii=False), encoding="utf-8")

    build_dir = ROOT_DIR / "build"
    output_dir = ROOT_DIR / "output"
    ensure_dirs(build_dir, output_dir)

    silent_mp4 = build_dir / "video_silent.mp4"
    npx_bin = shutil.which("npx.cmd") or shutil.which("npx") or "npx"
    print(f"[render] Starting Remotion render ({props['totalFrames']} frames @ {props['fps']}fps)...")
    res = run_cmd(
        [
            npx_bin, "remotion", "render",
            "src/index.ts", "DocumentaryVideo",
            str(silent_mp4),
            "--codec", "h264",
            "--crf", str(cfg["video"]["crf"]),
        ],
        cwd=remotion_dir,
        check=False,
    )
    if res.returncode != 0:
        print(res.stdout)
        print(res.stderr)
        raise RuntimeError(f"Remotion render failed with exit code {res.returncode}")

    master_audio = build_dir / "audio_master.wav"
    mix_final_audio(timeline, cfg, master_audio)

    final_mp4 = output_dir / f"{timeline['episode_id']}.mp4"
    run_cmd([
        "ffmpeg", "-y",
        "-i", str(silent_mp4),
        "-i", str(master_audio),
        "-map", "0:v:0",
        "-map", "1:a:0",
        "-c:v", "copy",
        "-c:a", "aac", "-b:a", "192k", "-ar", str(cfg["audio"]["sample_rate"]),
        "-shortest",
        "-movflags", "+faststart",
        str(final_mp4),
    ])

    # Mandatory audio verification: never allow silent muxing
    vdet = run_cmd(["ffmpeg", "-hide_banner", "-i", str(final_mp4), "-af", "volumedetect", "-f", "null", "NUL"], check=False)
    vout = (vdet.stderr or "") + (vdet.stdout or "")
    m = re.search(r"mean_volume:\s*([-\d.]+)\s*dB", vout)
    if not m:
        raise RuntimeError(f"Could not detect audio volume on {final_mp4}: {vout[-400:]}")
    mean_db = float(m.group(1))
    print(f"[render] Verified output audio mean_volume: {mean_db:.1f} dB")
    if mean_db < -45.0:
        raise RuntimeError(f"Final video audio is unexpectedly silent ({mean_db:.1f} dB)!")

    dur = ffprobe_duration(final_mp4)
    print(f"[render] FINAL VIDEO READY: {final_mp4} ({dur:.2f}s)")
    extract_preview_frames(final_mp4, timeline, output_dir / f"preview_frames_{timeline['episode_id']}")
    return final_mp4


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--timeline", type=Path, default=ROOT_DIR / "build" / "timeline.json")
    parser.add_argument("--manifest", type=Path, default=ROOT_DIR / "build" / "media_manifest.json")
    args = parser.parse_args()
    render_episode(args.timeline, args.manifest)


if __name__ == "__main__":
    main()
