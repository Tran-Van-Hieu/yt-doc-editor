import argparse
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Tuple

SCRIPT_DIR = Path(__file__).resolve().parent
ENGINE_ROOT = SCRIPT_DIR.parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from common import detect_capcut_draft_root, ensure_dirs, load_config, load_env


def _copy_tree_filtered(src: Path, dst: Path, ignore_names: set[str]) -> None:
    if not src.exists():
        return
    shutil.copytree(
        src,
        dst,
        ignore=shutil.ignore_patterns(*ignore_names),
        dirs_exist_ok=True,
    )


def init_workspace(workspace: Path, pack_only: bool = False) -> Path:
    """Copy clean portable engine files into workspace without overwriting existing user config/assets."""
    ws = workspace.expanduser().resolve()
    ensure_dirs(ws, ws / "remotion-studio" / "public" / "media")
    if not pack_only:
        ensure_dirs(ws / "episodes", ws / "assets", ws / "build", ws / "output")

    _copy_tree_filtered(ENGINE_ROOT / "scripts", ws / "scripts", {"__pycache__", "*.pyc"})
    _copy_tree_filtered(ENGINE_ROOT / "profiles", ws / "profiles", set())
    _copy_tree_filtered(
        ENGINE_ROOT / "remotion-studio",
        ws / "remotion-studio",
        {"node_modules", ".remotion", "out", "dist", "media"},
    )
    _copy_tree_filtered(
        ENGINE_ROOT / "hyperframes-studio",
        ws / "hyperframes-studio",
        {"node_modules", ".hyperframes", "scenes", "tmp_render", "out"},
    )

    for rel in ("config.template.json", "requirements.txt", ".env.example", "WORKFLOW_SOP.md"):
        src_f = ENGINE_ROOT / rel
        if src_f.exists():
            shutil.copy2(src_f, ws / rel)

    if not pack_only:
        cfg_dst = ws / "config.json"
        if not cfg_dst.exists():
            tpl = ws / "config.template.json"
            src_cfg = tpl if tpl.exists() else (ENGINE_ROOT / "config.json")
            if src_cfg.exists():
                shutil.copy2(src_cfg, cfg_dst)

        env_dst = ws / ".env"
        if not env_dst.exists() and (ws / ".env.example").exists():
            shutil.copy2(ws / ".env.example", env_dst)

    return ws


def save_capcut_dir(workspace: Path, capcut_dir: Path) -> Path:
    resolved = capcut_dir.expanduser().resolve()
    if not resolved.exists():
        raise FileNotFoundError(f"CapCut folder does not exist: {resolved}")
    local_cfg_path = workspace / "config.local.json"
    cur: Dict[str, Any] = {}
    if local_cfg_path.exists():
        try:
            cur = json.loads(local_cfg_path.read_text(encoding="utf-8"))
        except Exception:
            cur = {}
    cur.setdefault("capcut", {})["draft_root"] = str(resolved)
    local_cfg_path.write_text(json.dumps(cur, indent=2, ensure_ascii=False), encoding="utf-8")
    return resolved


def run_auto_install(workspace: Path) -> Dict[str, Any]:
    results: Dict[str, Any] = {"pip": "skipped", "npm": "skipped", "notes": []}
    req_file = workspace / "requirements.txt"
    if req_file.exists():
        proc = subprocess.run(
            [sys.executable, "-m", "pip", "install", "-r", str(req_file)],
            capture_output=True, text=True, check=False,
        )
        if proc.returncode == 0:
            results["pip"] = "installed"
        else:
            core_proc = subprocess.run(
                [sys.executable, "-m", "pip", "install", "pycapcut>=0.0.4", "Pillow>=10.0.0", "numpy>=1.26.0", "requests>=2.31.0"],
                capture_output=True, text=True, check=False,
            )
            results["pip"] = "core_only" if core_proc.returncode == 0 else "failed"
            results["notes"].append(
                "faster-whisper optional install failed (falling back to silencedetect); "
                f"tail={(proc.stderr or proc.stdout)[-300:]}"
            )

    rem_dir = workspace / "remotion-studio"
    node_mods = rem_dir / "node_modules"
    if (rem_dir / "package.json").exists() and not node_mods.exists() and shutil.which("npm"):
        npm_bin = shutil.which("npm")
        assert npm_bin is not None
        nproc = subprocess.run(
            [npm_bin, "install"],
            cwd=str(rem_dir),
            capture_output=True, text=True, check=False,
        )
        results["npm"] = "installed" if nproc.returncode == 0 else "failed"
        if nproc.returncode != 0:
            results["notes"].append(f"npm install failed: {(nproc.stderr or nproc.stdout)[-300:]}")
    elif node_mods.exists():
        results["npm"] = "already_present"

    hf_dir = workspace / "hyperframes-studio"
    hf_nm = hf_dir / "node_modules"
    node_ver = _node_version_tuple()
    if (hf_dir / "package.json").exists() and shutil.which("npm"):
        if node_ver < (22, 19, 0):
            results["hyperframes_npm"] = f"skipped_node_v{node_ver[0]}.{node_ver[1]}"
        elif not hf_nm.exists():
            npm_bin = shutil.which("npm")
            npx_bin = shutil.which("npx.cmd") or shutil.which("npx")
            assert npm_bin is not None
            hproc = subprocess.run([npm_bin, "install"], cwd=str(hf_dir), capture_output=True, text=True, check=False)
            results["hyperframes_npm"] = "installed" if hproc.returncode == 0 else "failed"
            if hproc.returncode == 0 and npx_bin:
                subprocess.run([npx_bin, "hyperframes", "config", "set", "telemetry", "false"], cwd=str(hf_dir), capture_output=True, check=False)
                subprocess.run([npx_bin, "hyperframes", "browser", "ensure"], cwd=str(hf_dir), capture_output=True, check=False)
        else:
            results["hyperframes_npm"] = "already_present"
    return results


def _node_version_tuple() -> Tuple[int, int, int]:
    nb = shutil.which("node")
    if not nb:
        return (0, 0, 0)
    try:
        r = subprocess.run([nb, "-v"], capture_output=True, text=True, timeout=5, check=False)
        m = re.match(r"v?(\d+)\.(\d+)\.(\d+)", (r.stdout or "").strip())
        if m:
            return (int(m.group(1)), int(m.group(2)), int(m.group(3)))
    except Exception:
        pass
    return (0, 0, 0)


def check_environment(workspace: Path) -> Dict[str, Any]:
    cfg_file = workspace / "config.json"
    cfg = load_config(cfg_file) if cfg_file.exists() else {}
    env_vars = load_env(workspace / ".env")
    for k, v in env_vars.items():
        os.environ[k] = v

    py_ok = sys.version_info >= (3, 10)
    pkgs = {
        pkg: bool(importlib.util.find_spec(pkg))
        for pkg in ("pycapcut", "PIL", "numpy", "requests", "faster_whisper")
    }
    required_pkgs_ok = all(pkgs[p] for p in ("pycapcut", "PIL", "numpy", "requests"))

    ffmpeg_path = shutil.which("ffmpeg")
    ffprobe_path = shutil.which("ffprobe")
    node_path = shutil.which("node")
    npm_path = shutil.which("npm")
    node_ver = _node_version_tuple()
    remotion_nm = (workspace / "remotion-studio" / "node_modules").exists()
    hf_nm = (workspace / "hyperframes-studio" / "node_modules" / "hyperframes").exists()
    hf_ready = (node_ver >= (22, 19, 0)) and hf_nm

    raw_cfg_draft = str((cfg.get("capcut") or {}).get("draft_root", "")).strip()
    local_override_path = workspace / "config.local.json"
    capcut_root: Path | None = None
    capcut_source = "missing"
    if raw_cfg_draft and raw_cfg_draft.upper() != "AUTO":
        cand = Path(raw_cfg_draft).expanduser()
        if cand.exists() and cand.is_dir():
            capcut_root = cand
            capcut_source = "config"
    if capcut_root is None:
        detected = detect_capcut_draft_root()
        if detected:
            capcut_root = detected
            capcut_source = "auto_detected"
            if cfg_file.exists() and not local_override_path.exists():
                save_capcut_dir(workspace, detected)
                capcut_source = "auto_detected_saved"

    missing_to_ask: List[Dict[str, str]] = []
    optional_recs: List[Dict[str, str]] = []

    if not py_ok or not required_pkgs_ok:
        missing_pkgs = [p for p in ("pycapcut", "PIL", "numpy", "requests") if not pkgs[p]]
        missing_to_ask.append({
            "key": "python_packages",
            "reason": f"Missing Python packages: {missing_pkgs} (python={sys.executable})",
            "action": "Run `0_preflight_setup.py --auto-install` or `pip install -r requirements.txt`",
        })
    if not ffmpeg_path or not ffprobe_path:
        hint = "winget install Gyan.FFmpeg" if sys.platform.startswith("win") else "brew install ffmpeg"
        missing_to_ask.append({
            "key": "ffmpeg",
            "reason": "FFmpeg / FFprobe not found on PATH.",
            "action": f"Ask user permission to install (`{hint}`) or ask where ffmpeg.exe is located.",
        })
    if not node_path or not npm_path:
        hint = "winget install OpenJS.NodeJS.LTS" if sys.platform.startswith("win") else "brew install node"
        missing_to_ask.append({
            "key": "nodejs",
            "reason": "Node.js / npm not found on PATH (needed for Remotion graphics).",
            "action": f"Ask user permission to install Node.js LTS (`{hint}`).",
        })
    elif not remotion_nm:
        missing_to_ask.append({
            "key": "remotion_node_modules",
            "reason": "remotion-studio/node_modules not installed yet.",
            "action": "Run `0_preflight_setup.py --auto-install` or `npm install` inside remotion-studio/.",
        })
    if capcut_root is None:
        missing_to_ask.append({
            "key": "capcut_draft_root",
            "reason": "Could not auto-detect CapCut PC Drafts folder on this machine.",
            "action": "Ask user to open CapCut PC -> Settings -> 'Save to' path and supply it via `--set-capcut-dir <path>`.",
        })

    if not pkgs["faster_whisper"]:
        optional_recs.append({
            "key": "faster_whisper",
            "reason": "faster-whisper not installed; long continuous voice (>10m) falls back to silencedetect word-ratio alignment instead of exact offline ASR timing.",
            "action": "Optional: install with `pip install faster-whisper` for exact alignment & .srt timing.",
        })
    missing_keys = [k for k in ("PIXABAY_API_KEY", "PEXELS_API_KEY") if not os.environ.get(k, "").strip()]
    if missing_keys:
        optional_recs.append({
            "key": "stock_api_keys",
            "reason": f"Optional free stock API keys missing in .env: {missing_keys}. NASA/Wikimedia/Internet Archive/Openverse still work without keys, but Pixabay/Pexels HD videos need free keys.",
            "action": "Ask user if they want to paste free PIXABAY_API_KEY / PEXELS_API_KEY into .env.",
        })
    optional_recs.append({
        "key": "epidemic_sound_mcp",
        "reason": "Verify Epidemic Sound MCP tools are available in the active session for SFX sourcing (--sfx-dir).",
        "action": "If Epidemic Sound MCP is not connected, remind user to connect it in Antigravity MCP Manager or provide an SFX folder.",
    })
    if not hf_ready:
        optional_recs.append({
            "key": "hyperframes",
            "reason": f"HyperFrames engine inactive (node=v{node_ver[0]}.{node_ver[1]}, hf_node_modules={hf_nm}); falling back cleanly to Remotion.",
            "action": "Upgrade Node.js to >=22.19 and run `0_preflight_setup.py --auto-install` to unlock HyperFrames GSAP/Canvas templates.",
        })

    ready = py_ok and required_pkgs_ok and bool(ffmpeg_path) and bool(ffprobe_path) and bool(node_path) and remotion_nm and (capcut_root is not None)
    return {
        "ready": ready,
        "platform": sys.platform,
        "workspace": str(workspace),
        "python": {
            "executable": sys.executable,
            "version": sys.version.split()[0],
            "ok": py_ok,
            "packages": pkgs,
        },
        "binaries": {
            "ffmpeg": ffmpeg_path,
            "ffprobe": ffprobe_path,
            "node": node_path,
            "node_version": f"v{node_ver[0]}.{node_ver[1]}.{node_ver[2]}",
            "npm": npm_path,
            "remotion_node_modules": remotion_nm,
            "hyperframes_ready": hf_ready,
            "hyperframes_node_modules": hf_nm,
        },
        "capcut": {
            "detected": capcut_root is not None,
            "draft_root": str(capcut_root) if capcut_root else None,
            "source": capcut_source,
        },
        "env_keys": {
            "PIXABAY_API_KEY": bool(os.environ.get("PIXABAY_API_KEY", "").strip()),
            "PEXELS_API_KEY": bool(os.environ.get("PEXELS_API_KEY", "").strip()),
        },
        "missing_to_ask_user": missing_to_ask,
        "optional_recommendations": optional_recs,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Cross-machine portability bootstrap, CapCut auto-discovery & preflight checks")
    parser.add_argument("--workspace", type=Path, default=ENGINE_ROOT, help="Target yt-doc-factory workspace path")
    parser.add_argument("--init-workspace", type=Path, default=None, help="Copy clean portable engine files into a fresh workspace")
    parser.add_argument("--pack-only", action="store_true", help="Copy portable engine template files only (for plugin packaging)")
    parser.add_argument("--set-capcut-dir", type=Path, default=None, help="Persist custom CapCut Drafts path to config.local.json")
    parser.add_argument("--auto-install", action="store_true", help="Install missing Python requirements and remotion-studio node_modules")
    parser.add_argument("--json", action="store_true", help="Output structured JSON report")
    args = parser.parse_args()

    ws = args.init_workspace.expanduser().resolve() if args.init_workspace else args.workspace.expanduser().resolve()
    if args.init_workspace:
        ws = init_workspace(ws, pack_only=args.pack_only)
        if args.pack_only:
            print(json.dumps({"packed": True, "engine": str(ws)}))
            return
    if args.set_capcut_dir:
        save_capcut_dir(ws, args.set_capcut_dir)

    install_report = run_auto_install(ws) if args.auto_install else None
    report = check_environment(ws)
    if install_report is not None:
        report["auto_install"] = install_report

    if args.json:
        print(json.dumps(report, indent=2, ensure_ascii=False))
    else:
        print(f"Workspace : {report['workspace']}")
        print(f"Ready     : {report['ready']}")
        print(f"CapCut    : {report['capcut']['draft_root']} ({report['capcut']['source']})")
        print(f"FFmpeg    : {report['binaries']['ffmpeg']}")
        print(f"Node.js   : {report['binaries']['node']} | node_modules={report['binaries']['remotion_node_modules']}")
        print(f"Packages  : {report['python']['packages']}")
        if report["missing_to_ask_user"]:
            print("\nMissing (Ask user):")
            for m in report["missing_to_ask_user"]:
                print(f"  - [{m['key']}] {m['reason']} -> {m['action']}")
        if report["optional_recommendations"]:
            print("\nOptional recommendations:")
            for r in report["optional_recommendations"]:
                print(f"  - [{r['key']}] {r['reason']}")


if __name__ == "__main__":
    main()
