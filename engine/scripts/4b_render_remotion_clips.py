import argparse
import hashlib
from importlib import import_module
import json
import shutil
import sys
from pathlib import Path
from typing import Any, Dict

from common import ROOT_DIR, ensure_dirs, load_config, run_cmd

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

_hf_mod = import_module("4c_render_hyperframes_clips")
HYPERFRAMES_SCENES = set(_hf_mod.HYPERFRAMES_SCENE_MAP.keys())
hyperframes_available = _hf_mod.hyperframes_available
render_hyperframes_beat = _hf_mod.render_hyperframes_beat
resolve_hf_template = _hf_mod.resolve_hf_template

PURE_STOCK_SCENES = {"NaturalStockScene", "MoodyStockScene"}


def build_props(timeline: Dict[str, Any], media_manifest: Dict[str, Any], cfg: Dict[str, Any]) -> Dict[str, Any]:
    beats_out = []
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

    last = beats_out[-1]
    total_frames = max(int(timeline["total_frames"]), last["start_frame"] + last["duration_frames"])
    return {
        "episodeId": timeline["episode_id"],
        "genre": timeline.get("genre", "science_nature"),
        "title": timeline["title"],
        "fps": int(cfg["video"]["fps"]),
        "width": int(cfg["video"]["width"]),
        "height": int(cfg["video"]["height"]),
        "totalFrames": total_frames,
        "beats": beats_out,
    }


def needs_remotion(beat: Dict[str, Any], m_info: Dict[str, Any]) -> bool:
    scene = beat["scene"]
    if scene not in PURE_STOCK_SCENES:
        return True
    # Pure stock video OR native CapCut photo without HUD corner/bottom overlay goes straight to CapCut!
    props = beat.get("props") or {}
    if props.get("cornerTag") or props.get("bottomLabel"):
        return True
    return m_info.get("media_type") not in ("video", "image")


def render_selective_clips(timeline_path: Path, manifest_path: Path) -> Dict[str, Any]:
    cfg = load_config()
    timeline = json.loads(timeline_path.read_text(encoding="utf-8"))
    media_manifest = json.loads(manifest_path.read_text(encoding="utf-8"))

    remotion_dir = ROOT_DIR / "remotion-studio"
    props_path = remotion_dir / "src" / "props.json"
    props = build_props(timeline, media_manifest, cfg)
    props_path.write_text(json.dumps(props, indent=2, ensure_ascii=False), encoding="utf-8")

    clips_dir = ROOT_DIR / "build" / "remotion_clips"
    ensure_dirs(clips_dir)
    npx_bin = shutil.which("npx.cmd") or shutil.which("npx") or "npx"
    ep_id = timeline["episode_id"]

    capcut_clips: Dict[str, Any] = {}
    rendered_remotion = 0
    rendered_hf = 0
    direct_count = 0
    tl_by_id = {int(b["id"]): b for b in timeline.get("beats", [])}
    hf_ok, hf_msg = hyperframes_available()
    default_gfx_engine = str(cfg.get("graphics", {}).get("default_engine", "hyperframes")).lower()
    print(f"[clips] Graphics engine status: {hf_msg} (default={default_gfx_engine})")

    for beat in props["beats"]:
        bid = int(beat["id"])
        bid_str = str(bid)
        m_info = media_manifest.get(bid_str, {})
        tl_b = tl_by_id.get(bid, {})
        seq_meta = {
            k: tl_b[k]
            for k in (
                "sequence_id",
                "setting_lock",
                "mood",
                "ambience",
                "color_grade",
                "hud_callout",
                "shot_weights",
                "motion_policy",
                "allow_long_shot",
                "silence_drop",
                "hook_montage",
                "sfx_cues",
                "render_engine",
                "hf_template",
            )
            if k in tl_b
        }
        use_remotion = needs_remotion(beat, m_info)

        if not use_remotion and beat.get("mediaFile"):
            src_clip = remotion_dir / "public" / beat["mediaFile"]
            split_rel = m_info.get("split_clips") or [beat["mediaFile"]]
            split_abs = [str((remotion_dir / "public" / rel).resolve()) for rel in split_rel]
            capcut_clips[bid_str] = {
                "beat_id": bid,
                "scene": beat["scene"],
                "source_kind": "direct_stock",
                "clip_path": str(src_clip.resolve()),
                "split_clips": split_abs,
                "start_sec": beat["start_sec"],
                "duration_sec": beat["duration_sec"],
                "apply_zoom": True,
                **seq_meta,
            }
            direct_count += 1
            print(f"[clips] beat {bid:02d} ({beat['scene']:24}) -> DIRECT STOCK ({src_clip.name})")
            continue

        req_engine = str(tl_b.get("render_engine") or "").lower()
        hf_tpl = resolve_hf_template(
            beat["scene"],
            hf_template=tl_b.get("hf_template"),
            render_engine=(req_engine or (default_gfx_engine if beat["scene"] in HYPERFRAMES_SCENES else None)),
        )
        if hf_tpl and (req_engine == "hyperframes" or beat["scene"] in HYPERFRAMES_SCENES):
            if hf_ok:
                bg_img = (
                    (remotion_dir / "public" / beat["mediaFile"])
                    if (beat.get("mediaFile") and beat.get("mediaType") == "image")
                    else None
                )
                out_hf = render_hyperframes_beat(
                    {**beat, "id": bid, "duration_sec": beat["duration_sec"]},
                    episode_id=ep_id,
                    genre=str(timeline.get("genre", "science_nature")),
                    fps=int(cfg["video"]["fps"]),
                    template_override=hf_tpl,
                    bg_image_path=bg_img,
                )
                rendered_hf += 1
                capcut_clips[bid_str] = {
                    "beat_id": bid,
                    "scene": beat["scene"],
                    "source_kind": "hyperframes_graphic",
                    "hf_template": hf_tpl,
                    "clip_path": str(out_hf.resolve()),
                    "start_sec": beat["start_sec"],
                    "duration_sec": beat["duration_sec"],
                    "apply_zoom": False,
                    **seq_meta,
                }
                print(f"[clips] beat {bid:02d} ({beat['scene']:24}) -> HYPERFRAMES [{hf_tpl}] ({out_hf.name})")
                continue
            else:
                print(f"[clips] WARN beat {bid:02d}: {hf_msg}; falling back to Remotion")

        # Hash beat definition + background media identity so replacing bg stock forces a fresh render
        cache_payload: Dict[str, Any] = {
            "design_version": "v2_broadcast",
            "beat": beat,
            "asset_id": m_info.get("asset_id"),
            "source_sig": m_info.get("source_sig"),
            "secondary_asset_id": m_info.get("secondary_asset_id"),
        }
        for rel_key in ("mediaFile", "secondaryMediaFile"):
            rel_val = beat.get(rel_key)
            if rel_val:
                fp = remotion_dir / "public" / rel_val
                if fp.exists():
                    st = fp.stat()
                    cache_payload[f"{rel_key}_stat"] = [st.st_size, int(st.st_mtime)]
        sig = hashlib.sha256(json.dumps(cache_payload, sort_keys=True).encode("utf-8")).hexdigest()[:10]
        out_clip = clips_dir / f"{ep_id}_beat_{bid:02d}_{sig}.mp4"
        if not (out_clip.exists() and out_clip.stat().st_size > 10_000):
            start_f = int(beat["start_frame"])
            end_f = start_f + int(beat["duration_frames"]) - 1
            res = run_cmd(
                [
                    npx_bin, "remotion", "render",
                    "src/index.ts", "DocumentaryVideo",
                    str(out_clip),
                    f"--frames={start_f}-{end_f}",
                    "--codec", "h264",
                    "--crf", str(cfg["video"]["crf"]),
                    "--log", "error",
                ],
                cwd=remotion_dir,
                check=False,
            )
            if res.returncode != 0:
                print(res.stdout)
                print(res.stderr)
                raise RuntimeError(f"Remotion beat render failed for beat {bid}")
            print(f"[clips] beat {bid:02d} ({beat['scene']:24}) -> RENDERED REMOTION ({beat['duration_frames']}f)")
        else:
            print(f"[clips] beat {bid:02d} ({beat['scene']:24}) -> CACHED REMOTION ({out_clip.name})")

        rendered_remotion += 1
        capcut_clips[bid_str] = {
            "beat_id": bid,
            "scene": beat["scene"],
            "source_kind": "remotion_graphic",
            "clip_path": str(out_clip.resolve()),
            "start_sec": beat["start_sec"],
            "duration_sec": beat["duration_sec"],
            "apply_zoom": False,
            **seq_meta,
        }

    out_manifest = ROOT_DIR / "build" / "capcut_clips_manifest.json"
    out_manifest.write_text(json.dumps(capcut_clips, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[clips] Summary: {direct_count} direct stock + {rendered_hf} HyperFrames + {rendered_remotion} Remotion graphic clips")
    return capcut_clips


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--timeline", type=Path, default=ROOT_DIR / "build" / "timeline.json")
    parser.add_argument("--manifest", type=Path, default=ROOT_DIR / "build" / "media_manifest.json")
    args = parser.parse_args()
    render_selective_clips(args.timeline, args.manifest)


if __name__ == "__main__":
    main()
