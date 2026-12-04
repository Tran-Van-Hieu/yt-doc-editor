import argparse
import json
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List

from common import ROOT_DIR, ensure_dirs, load_config


def fmt_tc(seconds: float) -> str:
    s = max(0.0, float(seconds))
    mins = int(s // 60)
    rem = s - mins * 60
    return f"{mins:02d}:{rem:05.2f}"


def generate_report(
    storyboard_path: Path,
    timeline_path: Path,
    media_manifest_path: Path,
    clips_manifest_path: Path | None,
    out_path: Path,
) -> Path:
    cfg = load_config()
    storyboard = json.loads(storyboard_path.read_text(encoding="utf-8"))
    timeline = json.loads(timeline_path.read_text(encoding="utf-8"))
    media_manifest = json.loads(media_manifest_path.read_text(encoding="utf-8"))
    clips_manifest = (
        json.loads(clips_manifest_path.read_text(encoding="utf-8"))
        if clips_manifest_path and clips_manifest_path.exists()
        else {}
    )

    ep_id = timeline["episode_id"]
    total_dur = float(timeline["total_duration_sec"])
    voice_meta = timeline.get("voice_meta", {})
    cap_cfg = cfg.get("capcut", {})
    cap_draft = Path(cap_cfg.get("draft_root", "")) / ep_id

    provider_counts: Counter[str] = Counter()
    license_rows: List[str] = []
    timeline_rows: List[str] = []

    for b in timeline["beats"]:
        bid = int(b["id"])
        bid_str = str(bid)
        m = media_manifest.get(bid_str, {})
        c = clips_manifest.get(bid_str, {})

        prov = m.get("provider", "remotion_svg")
        lic = m.get("license", "Remotion Procedural Graphics (Original)")
        provider_counts[prov] += 1

        clip_kind = c.get("source_kind", "remotion")
        sfx = b.get("sfx") or "—"
        excerpt = (b.get("text") or "[Silent Title / Chapter Beat]").replace("|", "/")
        if len(excerpt) > 85:
            excerpt = excerpt[:82] + "..."

        timeline_rows.append(
            f"| {bid:02d} | `{fmt_tc(b['start_sec'])}` → `{fmt_tc(b['end_sec'])}` | {b['duration_sec']:.2f}s | `{b['scene']}` ({clip_kind}) | {excerpt} | `{prov}` | `{sfx}` |"
        )
        if m.get("url"):
            license_rows.append(f"- Beat {bid:02d}: `{prov}` — {m.get('title', '')[:60]} ({lic}) — {m['url']}")

    lines = [
        f"# Báo cáo Sản xuất Chi tiết: `{ep_id}`",
        "",
        f"**Tiêu đề:** {timeline.get('title', '')}",
        f"**Tổng thời lượng:** {total_dur:.2f} giây (~{total_dur / 60:.1f} phút) · `{timeline['total_frames']}` frames @ {timeline['fps']}fps",
        f"**Giọng đọc:** `{voice_meta}`",
        f"**Phụ đề SRT:** `{timeline.get('srt_path', '')}`",
        f"**Dự án CapCut PC ({cap_cfg.get('tier', 'free').upper()}):** `{cap_draft}`",
        "",
        "## 1. Bảng Timeline Sản xuất Chi tiết",
        "| Beat | Mốc thời gian | Độ dài | Template / Loại clip | Lời thoại (trích đoạn) | Nguồn hình ảnh | SFX |",
        "| :---: | :---: | :---: | :--- | :--- | :--- | :---: |",
        *timeline_rows,
        "",
        "## 2. Thống kê Nguồn Hình ảnh & Bản quyền AdSense",
    ]
    for prov, cnt in provider_counts.most_common():
        lines.append(f"- `{prov}`: **{cnt}** cảnh")

    if license_rows:
        lines.extend(["", "### Nhật ký đối soát nguồn gốc & giấy phép:", *license_rows])

    ensure_dirs(out_path.parent)
    out_path.write_text("\n".join(lines), encoding="utf-8")
    print(f"[report] Production report written -> {out_path}")
    return out_path


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("storyboard", type=Path)
    parser.add_argument("--timeline", type=Path, default=ROOT_DIR / "build" / "timeline.json")
    parser.add_argument("--manifest", type=Path, default=ROOT_DIR / "build" / "media_manifest.json")
    parser.add_argument("--clips", type=Path, default=ROOT_DIR / "build" / "capcut_clips_manifest.json")
    parser.add_argument("--out", type=Path, default=None)
    args = parser.parse_args()

    out = args.out or (args.storyboard.parent / "production_report.md")
    generate_report(args.storyboard, args.timeline, args.manifest, args.clips, out)


if __name__ == "__main__":
    main()
