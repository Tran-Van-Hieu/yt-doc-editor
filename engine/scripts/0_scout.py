import argparse
import json
import re
import subprocess
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List

from common import ROOT_DIR, ensure_dirs


STOPWORDS = {
    "the", "a", "an", "and", "or", "of", "in", "on", "to", "for", "with", "that", "this",
    "why", "how", "what", "when", "where", "who", "is", "are", "was", "were", "be", "been",
    "it", "its", "you", "your", "we", "they", "their", "from", "by", "at", "as", "into",
    "not", "no", "but", "about", "after", "before", "under", "over", "than", "more", "most",
    "de", "da", "do", "dos", "das", "em", "na", "no", "para", "por", "com", "que", "o", "os",
    "um", "uma", "el", "la", "los", "las", "en", "un", "una", "del", "al", "se", "su",
}


def ytdlp_fetch(url_or_query: str, limit: int = 20) -> Dict[str, Any]:
    proc = subprocess.run(
        [
            "yt-dlp",
            "--flat-playlist",
            "--playlist-end", str(limit),
            "--dump-single-json",
            "--no-warnings",
            url_or_query,
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=60,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"yt-dlp failed for {url_or_query}: {proc.stderr[:300]}")
    return json.loads(proc.stdout)


def format_duration(sec: float | int | None) -> str:
    s = int(sec or 0)
    return f"{s // 60:02d}:{s % 60:02d}"


def extract_keywords(titles: List[str], top_n: int = 20) -> List[tuple[str, int]]:
    cnt: Counter[str] = Counter()
    for t in titles:
        words = re.findall(r"[a-zA-Z0-9À-ỹ]{3,}", t.lower())
        for w in words:
            if w not in STOPWORDS and not w.isdigit():
                cnt[w] += 1
    return cnt.most_common(top_n)


def scout(channels: List[str], queries: List[str], lang: str, limit: int, out_path: Path) -> None:
    ensure_dirs(out_path.parent)
    all_videos: List[Dict[str, Any]] = []
    channel_summaries: List[str] = []

    for ch in channels:
        target = ch if ch.endswith("/videos") else ch.rstrip("/") + "/videos"
        try:
            data = ytdlp_fetch(target, limit=limit)
            ch_name = data.get("channel") or data.get("title") or ch
            subs = data.get("channel_follower_count") or 0
            entries = data.get("entries") or []
            channel_summaries.append(f"- **{ch_name}** ({subs:,} subs): quét {len(entries)} video gần nhất")
            for e in entries:
                views = int(e.get("view_count") or 0)
                ratio = round(views / subs, 2) if subs and views else 0.0
                all_videos.append({
                    "source": ch_name,
                    "subs": subs,
                    "title": e.get("title") or "",
                    "id": e.get("id") or "",
                    "duration": e.get("duration") or 0,
                    "views": views,
                    "outlier_ratio": ratio,
                    "url": f"https://www.youtube.com/watch?v={e.get('id')}",
                })
        except Exception as exc:
            channel_summaries.append(f"- **{ch}**: lỗi quét ({exc})")

    for q in queries:
        try:
            data = ytdlp_fetch(f"ytsearch{limit}:{q}", limit=limit)
            entries = data.get("entries") or []
            channel_summaries.append(f"- **Từ khóa tìm kiếm `{q}`**: quét {len(entries)} video")
            for e in entries:
                views = int(e.get("view_count") or 0)
                all_videos.append({
                    "source": e.get("channel") or e.get("uploader") or "YouTube Search",
                    "subs": 0,
                    "title": e.get("title") or "",
                    "id": e.get("id") or "",
                    "duration": e.get("duration") or 0,
                    "views": views,
                    "outlier_ratio": 0.0,
                    "url": f"https://www.youtube.com/watch?v={e.get('id')}",
                })
        except Exception as exc:
            channel_summaries.append(f"- **Query `{q}`**: lỗi quét ({exc})")

    by_views = sorted(all_videos, key=lambda x: (x["outlier_ratio"], x["views"]), reverse=True)
    keywords = extract_keywords([v["title"] for v in all_videos], top_n=20)
    durations = [int(v["duration"] or 0) for v in all_videos if v["duration"]]
    avg_min = round((sum(durations) / len(durations)) / 60.0, 1) if durations else 0.0

    lines = [
        f"# Báo cáo Soi Đối thủ & Từ khóa Hot ({lang.upper()})",
        "",
        "## 1. Nguồn đã quét",
        *channel_summaries,
        f"- **Thời lượng trung bình các video thu thập:** ~{avg_min} phút",
        "",
        "## 2. Top Video Đột biến & View cao nhất",
        "| # | Kênh | Thời lượng | Lượt xem | Outlier (View/Sub) | Tiêu đề | Link |",
        "| :--- | :--- | :---: | ---: | :---: | :--- | :--- |",
    ]

    for idx, v in enumerate(by_views[:18], 1):
        ratio_str = f"{v['outlier_ratio']}x" if v["outlier_ratio"] > 0 else "—"
        views_str = f"{v['views']:,}" if v["views"] else "—"
        title_clean = v["title"].replace("|", "-")
        lines.append(
            f"| {idx} | {v['source']} | {format_duration(v['duration'])} | {views_str} | {ratio_str} | {title_clean} | [Watch]({v['url']}) |"
        )

    lines.extend([
        "",
        "## 3. Từ khóa xuất hiện nhiều nhất trong tiêu đề thắng",
        ", ".join([f"`{k}` ({c})" for k, c in keywords]),
        "",
        "## 4. Ghi chú định hướng cho Bước 3 (Đề xuất ý tưởng)",
        "- Ưu tiên các chủ đề có **Outlier ≥ 5x** hoặc video trên 15 phút đang đạt view cao từ kênh nhỏ.",
        "- Giữ cấu trúc tiêu đề dạng: *Con số cụ thể / Nghịch lý địa lý hoặc khoa học + Khoảng trống tò mò*.",
    ])

    out_path.write_text("\n".join(lines), encoding="utf-8")
    print(f"[scout] Wrote {len(all_videos)} videos -> {out_path}")


def main() -> None:
    parser = argparse.ArgumentParser(description="YouTube Competitor & Keyword Scout")
    parser.add_argument("--channels", nargs="*", default=[], help="Reference YouTube channel URLs")
    parser.add_argument("--query", nargs="*", default=[], help="YouTube search queries")
    parser.add_argument("--lang", default="en")
    parser.add_argument("--limit", type=int, default=15)
    parser.add_argument("--out", type=Path, default=ROOT_DIR / "build" / "research.md")
    args = parser.parse_args()
    scout(args.channels, args.query, args.lang, args.limit, args.out)


if __name__ == "__main__":
    main()
