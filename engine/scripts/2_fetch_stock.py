import argparse
from collections import Counter
import hashlib
import json
import math
from pathlib import Path
from typing import Any, Dict, List, Optional, Set
import requests
from PIL import Image

from common import (
    ROOT_DIR,
    USER_AGENT,
    ensure_dirs,
    ffprobe_dimensions,
    ffprobe_duration,
    is_chroma_green_screen_file,
    load_config,
    load_genre_profile,
    resolve_intro_style,
    resolve_setting_lock,
    run_cmd,
)
from media_providers import MediaCandidate, MediaHub


MAX_DOWNLOAD_BYTES = 280 * 1024 * 1024


def _quality_tier(w: int, h: int) -> str:
    if w >= 3840 or h >= 2160:
        return "4K"
    if w >= 2560 or h >= 1440:
        return "1440p"
    if w >= 1920 or h >= 1080:
        return "1080p"
    if w > 0:
        return f"{w}x{h}"
    return "unknown"


def download_asset(candidate: MediaCandidate, downloads_dir: Path) -> Path:
    if candidate.local_path and candidate.local_path.exists():
        return candidate.local_path
    ext = ".mp4" if candidate.media_type == "video" else ".jpg"
    if candidate.url.lower().endswith(".webm"):
        ext = ".webm"
    elif candidate.url.lower().endswith(".png"):
        ext = ".png"
    key = hashlib.sha256(candidate.asset_id.encode("utf-8")).hexdigest()[:12]
    dest = downloads_dir / f"{candidate.provider}_{key}{ext}"
    if dest.exists() and dest.stat().st_size > 10_000:
        return dest
    tmp_dest = dest.with_suffix(dest.suffix + ".part")
    try:
        with requests.get(candidate.url, headers={"User-Agent": USER_AGENT}, stream=True, timeout=60) as r:
            r.raise_for_status()
            clen = int(r.headers.get("Content-Length") or 0)
            if clen > MAX_DOWNLOAD_BYTES:
                raise RuntimeError(f"Asset too large ({clen / 1048576:.1f} MB > 280 MB): {candidate.url}")
            downloaded = 0
            with open(tmp_dest, "wb") as f:
                for chunk in r.iter_content(chunk_size=65536):
                    if chunk:
                        downloaded += len(chunk)
                        if downloaded > MAX_DOWNLOAD_BYTES:
                            raise RuntimeError(f"Download exceeded 280 MB cap: {candidate.url}")
                        f.write(chunk)
        tmp_dest.replace(dest)
    except Exception:
        tmp_dest.unlink(missing_ok=True)
        raise
    return dest


def _is_bright_specimen(src: Path, title_hint: str = "") -> bool:
    tl = f"{title_hint} {src.name}".lower()
    if any(k in tl for k in ("specimen", "mnhn", "museum", "preserved", "holotype")):
        return True
    try:
        with Image.open(src) as im:
            g = im.convert("L").resize((32, 32))
            px = g.load()
            corners = [px[1, 1], px[30, 1], px[1, 30], px[30, 30]]
            return (sum(corners) / 4.0) > 205.0
    except Exception:
        return False


def normalize_media(
    src: Path,
    media_type: str,
    out_stem: str,
    out_dir: Path,
    target_dur: float,
    preserve_aspect: bool = False,
    prev_sig: str | None = None,
    source_sig: str | None = None,
    title_hint: str = "",
) -> Path:
    req_len = max(target_dur * 1.35 + 2.0, 10.0)
    sig_ok = (prev_sig is not None and source_sig is not None and prev_sig == source_sig) or (prev_sig is None and source_sig is None)

    if media_type == "video":
        out_path = out_dir / f"{out_stem}.mp4"
        if sig_ok and out_path.exists() and out_path.stat().st_size > 20_000:
            existing_dur = ffprobe_duration(out_path)
            if existing_dur >= req_len - 0.5:
                return out_path
        src_dur = ffprobe_duration(src)
        clip_len = req_len
        vf = (
            "scale=1920:1080:force_original_aspect_ratio=increase:flags=lanczos,"
            "crop=1920:1080,eq=contrast=1.03:saturation=1.02:gamma=0.98,fps=30,format=yuv420p"
        )
        base_args = [
            "ffmpeg", "-y",
            "-stream_loop", "-1" if src_dur < clip_len else "0",
            "-i", str(src),
            "-t", f"{clip_len:.2f}",
            "-vf", vf,
            "-an",
        ]
        try:
            run_cmd(base_args + ["-c:v", "h264_nvenc", "-preset", "p4", "-cq", "18", "-movflags", "+faststart", str(out_path)])
        except Exception:
            run_cmd(base_args + ["-c:v", "libx264", "-preset", "fast", "-crf", "18", "-movflags", "+faststart", str(out_path)])
        return out_path

    # Images stay native 1920x1080 high-quality JPGs for silky CapCut GPU keyframes (zero zoompan jitter!)
    out_path = out_dir / f"{out_stem}.jpg"
    stale_mp4 = out_dir / f"{out_stem}.mp4"
    stale_mp4.unlink(missing_ok=True)
    if sig_ok and out_path.exists() and out_path.stat().st_size > 10_000:
        return out_path
    if preserve_aspect:
        run_cmd(["ffmpeg", "-y", "-i", str(src), "-q:v", "1", str(out_path)])
    else:
        vf = "scale=1920:1080:force_original_aspect_ratio=increase:flags=lanczos,crop=1920:1080,eq=contrast=1.03:saturation=1.02:gamma=0.98"
        if _is_bright_specimen(src, title_hint):
            vf += ",vignette=PI/4.2,eq=brightness=-0.06:contrast=1.06"
        run_cmd(["ffmpeg", "-y", "-i", str(src), "-vf", vf, "-q:v", "1", str(out_path)])
    return out_path


def resolve_hero_shot(
    hero_rel: str,
    out_stem: str,
    media_out_dir: Path,
    target_dur: float,
    media_index: Dict[str, Any],
) -> Dict[str, Any]:
    hero_path = Path(hero_rel) if Path(hero_rel).is_absolute() else (ROOT_DIR / hero_rel)
    if not hero_path.exists():
        raise FileNotFoundError(f"Missing hero asset for {out_stem}: {hero_path}")
    is_video = hero_path.suffix.lower() in {".mp4", ".mov", ".webm", ".mkv"}
    src_mtype = "video" if is_video else "image"
    st = hero_path.stat()
    src_sig = hashlib.sha256(f"v2:hero:{src_mtype}:{hero_path.as_posix()}:{st.st_size}:{int(st.st_mtime)}".encode("utf-8")).hexdigest()[:16]
    prev_sig = media_index.get(out_stem, {}).get("source_sig")
    norm_file = normalize_media(
        hero_path, src_mtype, out_stem, media_out_dir, target_dur,
        prev_sig=prev_sig, source_sig=src_sig, title_hint=hero_path.name,
    )
    raw_w, raw_h = ffprobe_dimensions(hero_path)
    out_mtype = "video" if norm_file.suffix.lower() == ".mp4" else "image"
    return {
        "provider": "ai_hero_video" if out_mtype == "video" else "ai_hero_image",
        "asset_id": f"ai_hero:{hero_path.name}",
        "source_sig": src_sig,
        "source_width": raw_w,
        "source_height": raw_h,
        "source_quality_tier": _quality_tier(raw_w, raw_h),
        "media_type": out_mtype,
        "url": str(hero_path),
        "title": hero_path.stem.replace("_", " "),
        "license": "Generated AI Hero Asset (Commercial OK)",
        "public_path": f"media/{norm_file.name}",
    }


def _load_blocked_ids(path: Path) -> Set[str]:
    if not path.exists():
        return set()
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(data, list):
            return {str(x).strip() for x in data if str(x).strip()}
    except Exception:
        pass
    return set()


def _save_blocked_id(path: Path, asset_id: str) -> None:
    cur = _load_blocked_ids(path)
    if asset_id not in cur:
        cur.add(asset_id)
        ensure_dirs(path.parent)
        path.write_text(json.dumps(sorted(cur), indent=2, ensure_ascii=False), encoding="utf-8")


def fetch_single(
    hub: MediaHub,
    queries: List[str],
    used_ids: Set[str],
    preferred_provider: Optional[str],
    out_stem: str,
    downloads_dir: Path,
    media_out_dir: Path,
    target_dur: float,
    preserve_aspect: bool = False,
    allow_reuse: bool = False,
    media_index: Optional[Dict[str, Any]] = None,
    exclude_tags: Optional[Set[str]] = None,
    fallback_query: Optional[str] = None,
    use_counts: Optional[Counter[str]] = None,
    require_any_tags: Optional[Set[str]] = None,
    blocked_ids: Optional[Set[str]] = None,
    blocked_path: Optional[Path] = None,
    min_width: int = 0,
    min_height: int = 0,
    prefer_4k: bool = False,
    is_intro_wow: bool = False,
) -> Dict[str, Any]:
    counts = use_counts if use_counts is not None else Counter()
    exhausted = {aid for aid, cnt in counts.items() if cnt >= 2}
    hard_blocked = set(blocked_ids or ())
    search_used = (set(exhausted) if allow_reuse else (set(used_ids) | exhausted)) | hard_blocked
    safe_queries = list(queries)
    if fallback_query:
        safe_queries.append(fallback_query)
    raw_file = None
    candidate = None
    raw_w, raw_h = 0, 0
    failed_ids: Set[str] = set(hard_blocked)
    for attempt in range(16):
        if is_intro_wow:
            stages = [
                (preferred_provider, {preferred_provider} if preferred_provider else {"local_custom", "pixabay_video", "pexels"}, search_used | failed_ids),
                (None, {"local_custom", "pixabay_video", "pexels"}, search_used | failed_ids),
                (None, {"nasa_media"}, search_used | failed_ids),
                (None, {"pixabay_photo", "wikimedia_commons", "openverse"}, search_used | failed_ids),
                (None, None, search_used | failed_ids),
                (None, None, exhausted | failed_ids),
            ]
        elif preferred_provider:
            stages = [
                (preferred_provider, {preferred_provider}, search_used | failed_ids),
                (preferred_provider, {preferred_provider}, exhausted | failed_ids),
                (None, {"local_custom", "pixabay_video", "pexels", "pixabay_photo"}, search_used | failed_ids),
                (None, {"local_custom", "pixabay_video", "pexels", "pixabay_photo"}, exhausted | failed_ids),
                (None, None, exhausted | failed_ids),
            ]
        else:
            stages = [
                (None, {"local_custom", "pixabay_video", "pexels"}, search_used | failed_ids),
                (None, {"pixabay_photo"}, search_used | failed_ids),
                (None, {"local_custom", "pixabay_video", "pexels", "pixabay_photo"}, exhausted | failed_ids),
                (None, None, exhausted | failed_ids),
            ]
        candidate = None
        for st_pref, st_allowed, st_used in stages:
            candidate = hub.find_best(
                safe_queries,
                used_ids=st_used,
                preferred_provider=st_pref,
                exclude_tags=exclude_tags,
                require_any_tags=require_any_tags,
                allowed_providers=st_allowed,
                min_width=min_width,
                min_height=min_height,
                prefer_4k=prefer_4k,
            )
            if candidate:
                break
        if not candidate:
            break
        try:
            raw_file = download_asset(candidate, downloads_dir)
            if is_chroma_green_screen_file(raw_file, candidate.media_type):
                print(f"[stock] REJECT chroma green screen: {candidate.asset_id} ({candidate.title[:50]})")
                failed_ids.add(candidate.asset_id)
                search_used.add(candidate.asset_id)
                used_ids.add(candidate.asset_id)
                if blocked_ids is not None:
                    blocked_ids.add(candidate.asset_id)
                if blocked_path is not None:
                    _save_blocked_id(blocked_path, candidate.asset_id)
                candidate = None
                raw_file = None
                continue
            raw_w, raw_h = ffprobe_dimensions(raw_file)
            if (min_width and raw_w and raw_w < min_width) or (min_height and raw_h and raw_h < min_height) or (is_intro_wow and (raw_w < 1920 or raw_h < 1080)):
                print(f"[stock] REJECT intro shot <{min_width}x{min_height} ({raw_w}x{raw_h}): {candidate.asset_id}")
                failed_ids.add(candidate.asset_id)
                search_used.add(candidate.asset_id)
                used_ids.add(candidate.asset_id)
                candidate = None
                raw_file = None
                continue
            break
        except Exception as exc:
            print(f"[stock] WARN: candidate {candidate.asset_id} failed ({exc}); trying next...")
            failed_ids.add(candidate.asset_id)
            search_used.add(candidate.asset_id)
            used_ids.add(candidate.asset_id)
            candidate = None
    if not candidate or not raw_file:
        raise RuntimeError(f"No media found for {out_stem} queries={queries} (min_res={min_width}x{min_height})")
    if not allow_reuse:
        used_ids.add(candidate.asset_id)
    counts[candidate.asset_id] += 1
    eff_w = raw_w or int(candidate.width or 0)
    eff_h = raw_h or int(candidate.height or 0)
    src_sig = hashlib.sha256(f"v2:{candidate.asset_id}:{candidate.media_type}".encode("utf-8")).hexdigest()[:16]
    prev_sig = (media_index or {}).get(out_stem, {}).get("source_sig")
    norm_file = normalize_media(
        raw_file, candidate.media_type, out_stem, media_out_dir, target_dur,
        preserve_aspect=preserve_aspect, prev_sig=prev_sig, source_sig=src_sig, title_hint=candidate.title,
    )
    out_mtype = "video" if norm_file.suffix.lower() == ".mp4" else "image"
    return {
        "provider": candidate.provider,
        "asset_id": candidate.asset_id,
        "source_sig": src_sig,
        "source_width": eff_w,
        "source_height": eff_h,
        "source_quality_tier": _quality_tier(eff_w, eff_h),
        "is_intro_wow": is_intro_wow,
        "media_type": out_mtype,
        "url": candidate.url,
        "title": candidate.title,
        "license": candidate.license_name,
        "public_path": f"media/{norm_file.name}",
    }


def fetch_stock_for_episode(storyboard_path: Path, timeline_path: Path | None = None) -> Dict[str, Any]:
    load_config()
    storyboard = json.loads(storyboard_path.read_text(encoding="utf-8"))
    episode_id = storyboard["episode_id"]
    profile = load_genre_profile(storyboard.get("genre"))
    intro_style_name, intro_cfg = resolve_intro_style(storyboard, profile)
    print(f"[stock] Intro style={intro_style_name} (rapid_hook={intro_cfg['enforce_rapid_hook']}) | First-3 intro stock gate: min 1080p, 4K preferred")
    timeline_info: Dict[int, Dict[str, float]] = {}
    if timeline_path and timeline_path.exists():
        tl = json.loads(timeline_path.read_text(encoding="utf-8"))
        for b in tl.get("beats", []):
            timeline_info[int(b["id"])] = {
                "start_sec": float(b.get("start_sec", 0.0)),
                "duration_sec": float(b["duration_sec"]),
            }

    downloads_dir = ROOT_DIR / "cache" / "downloads"
    media_out_dir = ROOT_DIR / "remotion-studio" / "public" / "media"
    ensure_dirs(downloads_dir, media_out_dir)

    index_path = ROOT_DIR / "cache" / "media_index.json"
    media_index: Dict[str, Any] = json.loads(index_path.read_text(encoding="utf-8")) if index_path.exists() else {}
    blocked_path = ROOT_DIR / "cache" / "blocked_asset_ids.json"
    blocked_ids = _load_blocked_ids(blocked_path)
    if blocked_ids:
        print(f"[stock] Loaded {len(blocked_ids)} visually blocked asset IDs from {blocked_path.name}")

    hub = MediaHub(
        custom_dirs=[storyboard_path.parent / "assets", ROOT_DIR / "assets" / "stock_custom"],
        provider_priority=profile.get("provider_priority"),
        stop_words={str(w).lower() for w in profile.get("stop_words", [])},
        global_forbid_tags={str(w).lower() for w in profile.get("global_forbid_tags", [])},
    )
    used_ids: Set[str] = set()
    use_counts: Counter[str] = Counter()
    beat_media: Dict[str, Any] = {}
    intro_stock_shots_fetched = 0

    for beat in storyboard["beats"]:
        bid = int(beat["id"])
        directed_shots: List[Dict[str, Any]] = list(beat.get("shots") or [])
        primary_q = beat.get("stock_query") or beat.get("bg_query")
        if not directed_shots and not primary_q:
            continue

        fb_queries = list(beat.get("fallback_queries", []))
        t_meta = timeline_info.get(bid, {})
        beat_start = t_meta.get("start_sec", 999.0)
        target_dur = t_meta.get("duration_sec", 5.0)
        preserve_aspect = bool(beat.get("preserve_aspect", False))
        allow_reuse = bool(beat.get("allow_reuse", False))
        allow_long_shot = bool(beat.get("allow_long_shot", False))
        is_pure_stock = beat.get("scene") in ("NaturalStockScene", "MoodyStockScene") and not beat.get("secondary_query")
        lock_cfg = resolve_setting_lock(profile, beat.get("setting_lock"), beat.get("zone"))
        exclude_tags = lock_cfg["forbid_tags"] or None
        require_any_tags = lock_cfg["require_any_tags"] or None
        lock_fb = lock_cfg["fallback_query"]

        # Minimum pacing shots required (respect profile & intro_style pacing vs rapid cold-open cuts)
        max_shot_sec = float(profile.get("max_shot_sec", 7.5))
        skip_rapid_hook = bool(profile.get("skip_rapid_hook_qc", False))
        min_shots = 1
        if is_pure_stock and not allow_long_shot:
            if intro_cfg["enforce_rapid_hook"] and not skip_rapid_hook and beat_start < 30.0 and target_dur > 4.0:
                min_shots = min(3, max(2, int(math.ceil(target_dur / 3.5))))
            elif beat_start < 30.0 and target_dur > float(intro_cfg["hook_max_shot_sec"]):
                step_sec = max(2.0, float(intro_cfg["intro_split_step"]))
                min_shots = min(3, max(2, int(math.ceil(target_dur / step_sec))))
            elif target_dur > max_shot_sec:
                step_sec = max(1.0, max_shot_sec - 1.0)
                min_shots = min(3, max(2, int(math.ceil(target_dur / step_sec))))
        if beat.get("hook_montage") and directed_shots and intro_cfg["enforce_rapid_hook"]:
            min_shots = max(min_shots, len(directed_shots))

        if directed_shots:
            shot_specs = list(directed_shots)
            while len(shot_specs) < min_shots:
                last_spec = dict(shot_specs[-1])
                if "hero_image" in last_spec or "hero_video" in last_spec:
                    q_fb = [q for q in ([primary_q] + fb_queries) if q and not str(q).startswith("hero_")]
                    if not q_fb:
                        q_fb = [lock_fb]
                    last_spec = {"query": q_fb[0], "fallback": q_fb[1:] + [lock_fb], "provider": None}
                elif last_spec.get("fallback"):
                    fb = list(last_spec["fallback"])
                    last_spec = {"query": fb[0], "fallback": fb[1:] + [last_spec.get("query", "")], "provider": last_spec.get("provider")}
                shot_specs.append(last_spec)
        else:
            shot_specs = [{"query": primary_q, "fallback": fb_queries, "provider": beat.get("preferred_provider")}]
            for k in range(1, min_shots):
                rotated = (fb_queries[k - 1:] + fb_queries[:k - 1] + [primary_q]) if fb_queries else [primary_q]
                shot_specs.append({"query": rotated[0], "fallback": rotated[1:], "provider": beat.get("preferred_provider")})

        num_shots = len(shot_specs)
        sub_dur = target_dur / num_shots
        split_clips: List[str] = []
        primary_info: Optional[Dict[str, Any]] = None

        for k, spec in enumerate(shot_specs):
            shot_stem = f"{episode_id}_beat_{bid:02d}" if k == 0 else f"{episode_id}_beat_{bid:02d}_s{k}"
            hero_asset = spec.get("hero_video") or spec.get("hero_image")
            if hero_asset:
                info = resolve_hero_shot(hero_asset, shot_stem, media_out_dir, sub_dur, media_index)
            else:
                is_intro_wow = intro_stock_shots_fetched < 3
                q_list = [spec["query"]] + list(spec.get("fallback", []))
                info = fetch_single(
                    hub, q_list, used_ids, spec.get("provider"), shot_stem,
                    downloads_dir, media_out_dir, sub_dur,
                    preserve_aspect=preserve_aspect, allow_reuse=allow_reuse,
                    media_index=media_index, exclude_tags=exclude_tags,
                    fallback_query=lock_fb,
                    use_counts=use_counts,
                    require_any_tags=require_any_tags,
                    blocked_ids=blocked_ids,
                    blocked_path=blocked_path,
                    min_width=1920 if is_intro_wow else 0,
                    min_height=1080 if is_intro_wow else 0,
                    prefer_4k=is_intro_wow,
                    is_intro_wow=is_intro_wow,
                )
                if is_intro_wow:
                    intro_stock_shots_fetched += 1
            media_index[shot_stem] = info
            split_clips.append(info["public_path"])
            qt = info.get("source_quality_tier", "")
            wow_tag = f" [INTRO WOW | {qt}]" if info.get("is_intro_wow") else (f" [{qt}]" if qt and qt != "unknown" else "")
            if k == 0:
                primary_info = info
                print(f"[stock] beat {bid:02d}{wow_tag} <- {info['provider']} ({info['media_type']}): {info['public_path']}")
            else:
                print(f"[stock] beat {bid:02d} [shot {k + 1}/{num_shots}]{wow_tag} <- {info['provider']} ({info['media_type']}): {info['public_path']}")

        assert primary_info is not None
        entry: Dict[str, Any] = {
            "beat_id": bid,
            "setting_lock": lock_cfg["name"],
            **primary_info,
            "split_clips": split_clips,
        }

        sec_q = beat.get("secondary_query")
        if sec_q:
            sec_queries = [sec_q] + list(beat.get("secondary_fallback_queries", []))
            sec_pref = beat.get("secondary_preferred_provider")
            sec_stem = f"{episode_id}_beat_{bid:02d}_right"
            sec_info = fetch_single(
                hub, sec_queries, used_ids, sec_pref, sec_stem, downloads_dir, media_out_dir, target_dur,
                media_index=media_index, exclude_tags=exclude_tags, fallback_query=lock_fb,
                use_counts=use_counts,
                require_any_tags=require_any_tags,
                blocked_ids=blocked_ids,
                blocked_path=blocked_path,
            )
            entry["secondary_public_path"] = sec_info["public_path"]
            entry["secondary_media_type"] = sec_info["media_type"]
            entry["secondary_provider"] = sec_info["provider"]
            entry["secondary_license"] = sec_info["license"]
            media_index[sec_stem] = sec_info
            print(f"[stock] beat {bid:02d} [R] <- {sec_info['provider']} ({sec_info['media_type']}): {sec_info['public_path']}")

        beat_media[str(bid)] = entry
        index_path.write_text(json.dumps(media_index, indent=2, ensure_ascii=False), encoding="utf-8")

    index_path.write_text(json.dumps(media_index, indent=2, ensure_ascii=False), encoding="utf-8")
    out_manifest = ROOT_DIR / "build" / "media_manifest.json"
    ensure_dirs(out_manifest.parent)
    out_manifest.write_text(json.dumps(beat_media, indent=2, ensure_ascii=False), encoding="utf-8")
    return beat_media


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("storyboard", type=Path)
    parser.add_argument("--timeline", type=Path, default=ROOT_DIR / "build" / "timeline.json")
    args = parser.parse_args()
    fetch_stock_for_episode(args.storyboard, args.timeline)


if __name__ == "__main__":
    main()
