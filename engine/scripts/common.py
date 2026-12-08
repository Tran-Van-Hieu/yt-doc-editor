import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Tuple

import numpy as np
from PIL import Image

ROOT_DIR = Path(__file__).resolve().parent.parent
USER_AGENT = "YTDocFactory/1.0 (https://localhost; local documentary pipeline)"


def load_env(env_path: Path | None = None) -> Dict[str, str]:
    path = env_path or (ROOT_DIR / ".env")
    env_vars: Dict[str, str] = {}
    if path.exists():
        for raw_line in path.read_text(encoding="utf-8").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            env_vars[k.strip()] = v.strip().strip('"').strip("'")
            os.environ.setdefault(k.strip(), env_vars[k.strip()])
    return env_vars


def _deep_merge(base: Dict[str, Any], override: Dict[str, Any]) -> Dict[str, Any]:
    out = dict(base)
    for k, v in override.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _deep_merge(out[k], v)
        else:
            out[k] = v
    return out


def detect_capcut_draft_root() -> Path | None:
    """Auto-discover CapCut / Jianying draft root across Windows, macOS, and relocated drives."""
    env_dir = os.environ.get("CAPCUT_DRAFT_ROOT", "").strip()
    if env_dir:
        p = Path(env_dir).expanduser()
        if p.exists():
            return p

    home = Path.home()
    candidates: List[Path] = []
    if sys.platform.startswith("win"):
        local_app = Path(os.environ.get("LOCALAPPDATA") or (home / "AppData" / "Local"))
        roaming_app = Path(os.environ.get("APPDATA") or (home / "AppData" / "Roaming"))
        candidates.extend([
            local_app / "CapCut" / "User Data" / "Projects" / "com.lveditor.draft",
            home / "AppData" / "Local" / "CapCut" / "User Data" / "Projects" / "com.lveditor.draft",
            local_app / "JianyingPro" / "User Data" / "Projects" / "com.lveditor.draft",
            roaming_app / "CapCut" / "User Data" / "Projects" / "com.lveditor.draft",
        ])
        for drv in ("C:", "D:", "E:", "F:"):
            candidates.extend([
                Path(f"{drv}/CapCut/User Data/Projects/com.lveditor.draft"),
                Path(f"{drv}/CapCut Drafts"),
                Path(f"{drv}/CapCutDrafts"),
                Path(f"{drv}/CapCut/Projects/com.lveditor.draft"),
            ])
    elif sys.platform == "darwin":
        candidates.extend([
            home / "Movies" / "CapCut" / "User Data" / "Projects" / "com.lveditor.draft",
            home / "Movies" / "JianyingPro" / "User Data" / "Projects" / "com.lveditor.draft",
            home / "Movies" / "CapCut" / "Projects" / "com.lveditor.draft",
        ])
    else:
        candidates.extend([
            home / "CapCut" / "User Data" / "Projects" / "com.lveditor.draft",
        ])

    seen: set[str] = set()
    for cand in candidates:
        key = str(cand).lower()
        if key in seen:
            continue
        seen.add(key)
        if cand.exists() and cand.is_dir():
            return cand
    return None


def resolve_capcut_draft_root(cfg: Dict[str, Any] | None = None) -> Path:
    """Resolve effective CapCut draft root from local override, config.json, or auto-discovery."""
    active_cfg = cfg if cfg is not None else load_config()
    raw = str((active_cfg.get("capcut") or {}).get("draft_root", "")).strip()
    if raw and raw.upper() != "AUTO":
        p = Path(raw).expanduser()
        if p.exists() or p.parent.exists():
            return p

    detected = detect_capcut_draft_root()
    if detected:
        return detected

    raise FileNotFoundError(
        "CapCut draft folder not auto-detected on this machine. "
        "Run scripts/0_preflight_setup.py --set-capcut-dir <path> or ask the user for their "
        "CapCut Drafts path (CapCut -> Menu -> Settings -> Save to)."
    )


def load_config(config_path: Path | None = None) -> Dict[str, Any]:
    path = config_path or (ROOT_DIR / "config.json")
    if not path.exists():
        tpl = ROOT_DIR / "config.template.json"
        if tpl.exists():
            path = tpl
    cfg = json.loads(path.read_text(encoding="utf-8"))
    local_override = path.parent / "config.local.json"
    if local_override.exists():
        try:
            cfg = _deep_merge(cfg, json.loads(local_override.read_text(encoding="utf-8")))
        except Exception:
            pass
    return cfg


def run_cmd(cmd: List[str], cwd: Path | None = None, check: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(
        cmd,
        cwd=str(cwd) if cwd else None,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=check,
    )


def ffprobe_duration(media_path: Path) -> float:
    res = run_cmd([
        "ffprobe",
        "-v", "error",
        "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1",
        str(media_path),
    ])
    return float(res.stdout.strip())


def ffprobe_dimensions(media_path: Path) -> Tuple[int, int]:
    """Return native (width, height) pixels for an image or video file; (0, 0) on failure."""
    if not media_path.exists():
        return (0, 0)
    if media_path.suffix.lower() in (".jpg", ".jpeg", ".png", ".webp"):
        try:
            with Image.open(media_path) as im:
                return (int(im.width), int(im.height))
        except Exception:
            return (0, 0)
    try:
        res = run_cmd([
            "ffprobe",
            "-v", "error",
            "-select_streams", "v:0",
            "-show_entries", "stream=width,height",
            "-of", "csv=s=x:p=0",
            str(media_path),
        ], check=False)
        line = (res.stdout or "").strip().splitlines()[0]
        parts = line.lower().split("x")
        if len(parts) >= 2:
            return (int(parts[0].strip()), int(parts[1].strip()))
    except Exception:
        pass
    return (0, 0)


INTRO_STYLES: Dict[str, Dict[str, Any]] = {
    "cold_open_montage": {
        "enforce_rapid_hook": True,
        "hook_max_shot_sec": 4.6,
        "intro_split_step": 3.5,
        "intro_dissolve": False,
        "min_hard_cut_pct": 65.0,
        "description": "0-5s shock + 5-22s rapid montage + 22-32s silence drop -> sub_boom",
    },
    "in_medias_res": {
        "enforce_rapid_hook": False,
        "hook_max_shot_sec": 9.0,
        "intro_split_step": 6.5,
        "intro_dissolve": False,
        "min_hard_cut_pct": 60.0,
        "description": "Drop straight into a dramatic turning-point scene with steady holds",
    },
    "mystery_question": {
        "enforce_rapid_hook": False,
        "hook_max_shot_sec": 7.8,
        "intro_split_step": 6.0,
        "intro_dissolve": True,
        "min_hard_cut_pct": 55.0,
        "description": "Atmospheric opening + minimalist thesis question graphic + visual reveal",
    },
    "archival_dossier": {
        "enforce_rapid_hook": False,
        "hook_max_shot_sec": 8.5,
        "intro_split_step": 6.5,
        "intro_dissolve": True,
        "min_hard_cut_pct": 55.0,
        "description": "Historical/biography archival plates, dossier callout, deliberate pacing",
    },
    "cinematic_breath": {
        "enforce_rapid_hook": False,
        "hook_max_shot_sec": 10.0,
        "intro_split_step": 7.5,
        "intro_dissolve": True,
        "min_hard_cut_pct": 50.0,
        "description": "NatGeo/Nova sweeping 4K/1080p slow-burn opening letting voice & music breathe",
    },
    "philosophical_quote": {
        "enforce_rapid_hook": False,
        "hook_max_shot_sec": 12.0,
        "intro_split_step": 9.0,
        "intro_dissolve": True,
        "min_hard_cut_pct": 40.0,
        "description": "Minimalist timeless quote + austere classical/nature reflective holds",
    },
    "sleep_drift": {
        "enforce_rapid_hook": False,
        "hook_max_shot_sec": 18.0,
        "intro_split_step": 14.0,
        "intro_dissolve": True,
        "min_hard_cut_pct": 25.0,
        "description": "Calm sleep drift (8-18s/shot, 0.7s soft dissolves, zero shock SFX)",
    },
}


def resolve_intro_style(
    meta: Dict[str, Any] | None = None,
    profile: Dict[str, Any] | None = None,
) -> Tuple[str, Dict[str, Any]]:
    """Resolve effective intro_style name and config dict from storyboard/timeline + profile."""
    raw = str((meta or {}).get("intro_style") or "").strip().lower()
    if raw in INTRO_STYLES:
        return raw, dict(INTRO_STYLES[raw])
    prof = profile or {}
    prof_default = str(prof.get("default_intro_style") or "").strip().lower()
    if prof_default in INTRO_STYLES:
        return prof_default, dict(INTRO_STYLES[prof_default])
    pm = str(prof.get("pacing_mode") or "standard").strip().lower()
    if pm == "sleep":
        return "sleep_drift", dict(INTRO_STYLES["sleep_drift"])
    if pm == "reflective":
        return "philosophical_quote", dict(INTRO_STYLES["philosophical_quote"])
    return "cold_open_montage", dict(INTRO_STYLES["cold_open_montage"])


def ensure_dirs(*dirs: Path) -> None:
    for d in dirs:
        d.mkdir(parents=True, exist_ok=True)


def load_genre_profile(genre: str | None = None) -> Dict[str, Any]:
    """Load genre profile from profiles/<genre>.json with safe science_nature fallback."""
    prof_dir = ROOT_DIR / "profiles"
    target_name = (genre or "science_nature").strip().lower()
    cand = prof_dir / f"{target_name}.json"
    if not cand.exists():
        cand = prof_dir / "science_nature.json"
    if cand.exists():
        return json.loads(cand.read_text(encoding="utf-8"))
    return {
        "genre": target_name,
        "provider_priority": ["local_custom", "pixabay_video", "pexels", "wikimedia_commons", "nasa_media", "openverse", "pixabay_photo"],
        "default_color_grade": "cinematic_neutral",
        "default_mood": "mystery",
        "default_ambience": "deep_underwater",
        "fallback_query": "cinematic documentary footage",
        "stop_words": [],
        "global_forbid_tags": [],
        "setting_locks": {},
    }


def resolve_setting_lock(
    profile: Dict[str, Any],
    lock_name: str | None = None,
    legacy_zone: str | None = None,
) -> Dict[str, Any]:
    """Resolve effective forbid tags, color grade, ambience & fallback query for a beat/sequence."""
    locks = profile.get("setting_locks") or {}
    eff_name = (lock_name or "").strip()
    if not eff_name and legacy_zone == "deep" and "deep_ocean" in locks:
        eff_name = "deep_ocean"
    lock_cfg = locks.get(eff_name, {}) if eff_name else {}
    global_ban = {str(w).lower() for w in profile.get("global_forbid_tags", [])}
    lock_ban = {str(w).lower() for w in lock_cfg.get("forbid_tags", [])}
    req_any = {str(w).lower() for w in lock_cfg.get("require_any_tags", [])}
    return {
        "name": eff_name or "default",
        "forbid_tags": global_ban | lock_ban,
        "lock_only_tags": lock_ban,
        "require_any_tags": req_any,
        "color_grade": lock_cfg.get("color_grade") or profile.get("default_color_grade", "cinematic_neutral"),
        "ambience": lock_cfg.get("ambience") or profile.get("default_ambience", "deep_underwater"),
        "fallback_query": lock_cfg.get("fallback_query") or profile.get("fallback_query", "cinematic documentary footage"),
    }


def is_chroma_green_screen_image(im: Image.Image) -> bool:
    """Detect synthetic #00FF00 chroma-key green screen frames without flagging natural green foliage."""
    try:
        arr = np.asarray(im.convert("RGB").resize((160, 90), Image.Resampling.BILINEAR), dtype=np.float32)
    except Exception:
        return False
    r, g, b = arr[:, :, 0], arr[:, :, 1], arr[:, :, 2]
    chroma = (g > 130.0) & ((g - np.maximum(r, b)) > 55.0)
    border = np.zeros(chroma.shape, dtype=bool)
    border[:14, :] = True
    border[-14:, :] = True
    border[:, :24] = True
    border[:, -24:] = True
    return float(chroma.mean()) >= 0.20 and float(chroma[border].mean()) >= 0.30


def is_chroma_green_screen_file(media_path: Path, media_type: str = "video") -> bool:
    """Extract/open a representative frame and return True if it has a chroma-key green screen."""
    if not media_path.exists():
        return False
    if media_type == "image" or media_path.suffix.lower() in (".jpg", ".jpeg", ".png", ".webp"):
        try:
            with Image.open(media_path) as im:
                return is_chroma_green_screen_image(im)
        except Exception:
            return False
    with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tf:
        tmp_png = Path(tf.name)
    try:
        for t_s in ("1.0", "0.1"):
            subprocess.run(
                [
                    "ffmpeg", "-y", "-ss", t_s, "-i", str(media_path),
                    "-vframes", "1", "-vf", "scale=160:90", str(tmp_png),
                ],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            if tmp_png.exists() and tmp_png.stat().st_size > 200:
                with Image.open(tmp_png) as im:
                    return is_chroma_green_screen_image(im)
    except Exception:
        return False
    finally:
        tmp_png.unlink(missing_ok=True)
    return False
