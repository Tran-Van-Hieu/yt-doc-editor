import argparse
import subprocess
import sys
import time
from pathlib import Path

from common import ROOT_DIR, load_config, resolve_capcut_draft_root


def run_step(title: str, cmd: list[str]) -> None:
    print(f"\n{'='*60}\n>>> {title}\n{'='*60}")
    t0 = time.time()
    proc = subprocess.run(cmd, cwd=str(ROOT_DIR))
    if proc.returncode != 0:
        raise SystemExit(f"Step failed ({title}) with code {proc.returncode}")
    print(f"--- Done in {time.time() - t0:.1f}s ---")


def main() -> None:
    parser = argparse.ArgumentParser(description="End-to-end YouTube Documentary Pure Video Editor (CapCut PC)")
    parser.add_argument("storyboard", type=Path, help="Path to episode storyboard.json")
    parser.add_argument("--external-voice", type=Path, default=None, help="Continuous voice file or folder of split parts")
    parser.add_argument("--external-voice-dir", type=Path, default=None, help="Folder of pre-split voice audio parts")
    parser.add_argument("--bgm", type=Path, default=None, help="User BGM file or folder of tracks (or Gemini Web tracks)")
    parser.add_argument("--sfx-dir", type=Path, default=None, help="Folder of Epidemic Sound / custom SFX audio files")
    parser.add_argument("--draft-name", type=str, default=None, help="CapCut draft folder name override (e.g. ep05_v1)")
    parser.add_argument("--mood", type=str, default=None, help="Music mood subfolder (hook/mystery/science/calm)")
    parser.add_argument("--with-subtitles", action="store_true", help="Also import SRT onto CapCut subtitle track (default: clean .srt only)")
    parser.add_argument("--no-whisper", action="store_true", help="Skip offline faster-whisper ASR and align via word-ratio/silencedetect")
    args = parser.parse_args()

    if not args.external_voice and not args.external_voice_dir:
        parser.error("Provide --external-voice <file_or_dir> or --external-voice-dir <dir> (VoiceStudio is disabled)")

    sb = args.storyboard.resolve()
    py = sys.executable
    t_start = time.time()

    voice_cmd = [py, str(ROOT_DIR / "scripts" / "1_voice_and_timing.py"), str(sb)]
    if args.external_voice:
        voice_cmd.extend(["--external-voice", str(args.external_voice.resolve())])
    if args.external_voice_dir:
        voice_cmd.extend(["--external-voice-dir", str(args.external_voice_dir.resolve())])
    if args.no_whisper:
        voice_cmd.append("--no-whisper")

    run_step("1/6 Voice Ingest, Beat Splitting & Clean SRT", voice_cmd)
    run_step("2/6 Multi-Source Free Stock, Archival & Hero Media", [py, str(ROOT_DIR / "scripts" / "2_fetch_stock.py"), str(sb)])

    audio_cmd = [py, str(ROOT_DIR / "scripts" / "3_generate_audio_bed.py")]
    if args.mood:
        audio_cmd.extend(["--mood", args.mood])
    if args.bgm:
        audio_cmd.extend(["--bgm", str(args.bgm.resolve())])
    if args.sfx_dir:
        audio_cmd.extend(["--sfx-dir", str(args.sfx_dir.resolve())])
    run_step("3/6 Audio Bed (User/Gemini-Web BGM, Ambience & Epidemic SFX)", audio_cmd)

    run_step("4/6 Broadcast Remotion Graphic Clips", [py, str(ROOT_DIR / "scripts" / "4b_render_remotion_clips.py")])

    export_cmd = [
        py, str(ROOT_DIR / "scripts" / "5_export_capcut.py"),
        "--backup-dir", str(sb.parent / "capcut_draft"),
    ]
    if args.draft_name:
        export_cmd.extend(["--draft-name", args.draft_name])
    if args.with_subtitles:
        export_cmd.append("--with-subtitles")
    run_step("5/6 Export Native CapCut PC Project + Clean SRT", export_cmd)

    qc_cmd = [py, str(ROOT_DIR / "scripts" / "5b_editor_qc.py")]
    if args.draft_name:
        cap_root = resolve_capcut_draft_root(load_config())
        qc_cmd.extend(["--draft", str(cap_root / args.draft_name)])
    run_step("5b/6 Senior Editor 6-Gate QC", qc_cmd)

    run_step("6/6 Production Timeline Report", [py, str(ROOT_DIR / "scripts" / "6_generate_report.py"), str(sb)])
    print(f"\nALL STEPS COMPLETED in {time.time() - t_start:.1f}s!")


if __name__ == "__main__":
    main()
