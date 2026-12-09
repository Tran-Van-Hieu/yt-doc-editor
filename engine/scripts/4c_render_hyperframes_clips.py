import argparse
import hashlib
import json
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

from common import ROOT_DIR, ensure_dirs, ffprobe_duration, load_config, run_cmd

HF_DIR = ROOT_DIR / "hyperframes-studio"
CLIPS_DIR = ROOT_DIR / "build" / "hyperframes_clips"

HYPERFRAMES_SCENE_MAP: Dict[str, str] = {
    "HyperOrbitalScene": "orbital_trajectory",
    "HyperMetricScene": "hero_metric",
    "HyperComparisonScene": "clean_comparison",
    "HyperCurveScene": "signal_curve",
    "HyperArchivalScene": "archival_callout",
    "HyperQuoteScene": "minimal_thesis_quote",
}

LEGACY_TO_HF_MAP: Dict[str, str] = {
    "BigStatScene": "hero_metric",
    "DataChartScene": "clean_comparison",
    "ChapterCardScene": "minimal_thesis_quote",
    "QuoteOverlayScene": "minimal_thesis_quote",
    "MapLocationScene": "orbital_trajectory",
    "ArchivalPhotoScene": "archival_callout",
    "TimelineScene": "signal_curve",
    "LineChartScene": "signal_curve",
}


def parse_node_version() -> Tuple[int, int, int]:
    node_bin = shutil.which("node")
    if not node_bin:
        return (0, 0, 0)
    try:
        res = subprocess.run([node_bin, "-v"], capture_output=True, text=True, timeout=5, check=False)
        m = re.match(r"v?(\d+)\.(\d+)\.(\d+)", (res.stdout or "").strip())
        if m:
            return (int(m.group(1)), int(m.group(2)), int(m.group(3)))
    except Exception:
        pass
    return (0, 0, 0)


def hyperframes_available() -> Tuple[bool, str]:
    ver = parse_node_version()
    if ver < (22, 19, 0):
        return False, f"Node v{ver[0]}.{ver[1]}.{ver[2]} < 22.19.0 required by HyperFrames"
    if not (HF_DIR / "build_scene.mjs").exists():
        return False, f"Missing {HF_DIR / 'build_scene.mjs'}"
    if not (HF_DIR / "node_modules" / "hyperframes").exists():
        return False, f"Missing {HF_DIR / 'node_modules' / 'hyperframes'} (run 0_preflight_setup.py --auto-install)"
    if not (HF_DIR / "node_modules" / "gsap" / "dist" / "gsap.min.js").exists():
        return False, "Missing gsap in hyperframes-studio/node_modules"
    return True, f"HyperFrames ready (Node v{ver[0]}.{ver[1]}.{ver[2]})"


def resolve_hf_template(scene_name: str, hf_template: Optional[str] = None, render_engine: Optional[str] = None) -> Optional[str]:
    if hf_template:
        return hf_template
    if scene_name in HYPERFRAMES_SCENE_MAP:
        return HYPERFRAMES_SCENE_MAP[scene_name]
    if render_engine == "hyperframes" and scene_name in LEGACY_TO_HF_MAP:
        return LEGACY_TO_HF_MAP[scene_name]
    return None


def render_hyperframes_beat(
    beat: Dict[str, Any],
    episode_id: str,
    genre: str,
    fps: int = 30,
    template_override: Optional[str] = None,
    bg_image_path: Optional[Path] = None,
) -> Path:
    ok, reason = hyperframes_available()
    if not ok:
        raise RuntimeError(reason)

    bid = int(beat["id"])
    tpl_name = resolve_hf_template(beat.get("scene", ""), hf_template=template_override, render_engine="hyperframes")
    if not tpl_name:
        raise RuntimeError(f"No HyperFrames template mapping for scene={beat.get('scene')!r}")

    dur_sec = max(3.5, float(beat.get("duration_sec", 8.0)))
    props = dict(beat.get("props") or {})
    if "title" not in props and beat.get("title"):
        props["title"] = beat["title"]

    bg_abs = str(bg_image_path.resolve()) if (bg_image_path and bg_image_path.exists()) else None
    spec: Dict[str, Any] = {
        "template": tpl_name,
        "genre": genre,
        "durationSec": round(dur_sec, 3),
        "seed": bid * 97 + 42,
        "props": props,
        "bgImage": bg_abs,
    }

    tpl_file = HF_DIR / "templates" / f"{tpl_name}.mjs"
    tpl_stat = [tpl_file.stat().st_size, int(tpl_file.stat().st_mtime)] if tpl_file.exists() else []
    cache_payload: Dict[str, Any] = {
        "design_version": "v4_hf_minimal",
        "episode_id": episode_id,
        "beat_id": bid,
        "fps": fps,
        "tpl_stat": tpl_stat,
        "spec": spec,
    }
    if bg_image_path and bg_image_path.exists():
        st = bg_image_path.stat()
        cache_payload["bg_stat"] = [st.st_size, int(st.st_mtime)]

    sig = hashlib.sha256(json.dumps(cache_payload, sort_keys=True).encode("utf-8")).hexdigest()[:10]
    ensure_dirs(CLIPS_DIR)
    out_clip = CLIPS_DIR / f"{episode_id}_beat_{bid:02d}_hf_{sig}.mp4"
    if out_clip.exists() and out_clip.stat().st_size > 10_000:
        return out_clip

    tmp_scene = HF_DIR / "tmp_render" / f"{episode_id}_beat_{bid:02d}"
    if tmp_scene.exists():
        shutil.rmtree(tmp_scene, ignore_errors=True)
    ensure_dirs(tmp_scene)
    spec_file = tmp_scene / "spec.json"
    spec_file.write_text(json.dumps(spec, indent=2, ensure_ascii=False), encoding="utf-8")

    node_bin = shutil.which("node") or "node"
    npx_bin = shutil.which("npx.cmd") or shutil.which("npx") or "npx"

    build_res = run_cmd([node_bin, str(HF_DIR / "build_scene.mjs"), "--spec", str(spec_file), "--out-dir", str(tmp_scene)], cwd=HF_DIR, check=False)
    if build_res.returncode != 0:
        raise RuntimeError(f"HyperFrames scene build failed for beat {bid}:\n{build_res.stderr or build_res.stdout}")

    chk = run_cmd([npx_bin, "hyperframes", "check"], cwd=tmp_scene, check=False)
    if chk.returncode != 0:
        raise RuntimeError(f"HyperFrames check failed for beat {bid} ({tpl_name}):\n{chk.stdout}\n{chk.stderr}")

    rnd = run_cmd(
        [npx_bin, "hyperframes", "render", "--output", str(out_clip), "--quality", "high", "--fps", str(fps)],
        cwd=tmp_scene,
        check=False,
    )
    if rnd.returncode != 0 or not out_clip.exists():
        raise RuntimeError(f"HyperFrames render failed for beat {bid} ({tpl_name}):\n{rnd.stdout}\n{rnd.stderr}")

    rendered_dur = ffprobe_duration(out_clip)
    if abs(rendered_dur - dur_sec) > 0.35:
        print(f"[hf] WARN beat {bid:02d}: duration diff target={dur_sec:.2f}s vs rendered={rendered_dur:.2f}s")
    return out_clip


def main() -> None:
    parser = argparse.ArgumentParser(description="Render minimalist HyperFrames scene from JSON spec or timeline beat")
    parser.add_argument("--spec", type=Path, required=True, help="Path to scene spec JSON")
    parser.add_argument("--out", type=Path, required=True, help="Output .mp4 path")
    parser.add_argument("--fps", type=int, default=30)
    args = parser.parse_args()

    spec_data = json.loads(args.spec.read_text(encoding="utf-8"))
    beat_stub = {
        "id": int(spec_data.get("beatId", 1)),
        "scene": "HyperQuoteScene",
        "duration_sec": float(spec_data.get("durationSec", 8.0)),
        "props": spec_data.get("props", {}),
    }
    bg_p = Path(spec_data["bgImage"]) if spec_data.get("bgImage") else None
    out = render_hyperframes_beat(
        beat_stub,
        episode_id=str(spec_data.get("episodeId", "preview")),
        genre=str(spec_data.get("genre", "space_cosmos")),
        fps=args.fps,
        template_override=str(spec_data.get("template", "minimal_thesis_quote")),
        bg_image_path=bg_p,
    )
    ensure_dirs(args.out.parent)
    if out.resolve() != args.out.resolve():
        shutil.copy2(out, args.out)
    print(f"[hf] Rendered minimalist clip: {args.out}")


if __name__ == "__main__":
    main()
