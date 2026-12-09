import argparse
import os
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Set
import requests

from common import ROOT_DIR, USER_AGENT, ffprobe_dimensions, load_env


DEFAULT_STOP_WORDS = {
    "the", "and", "for", "with", "from", "into", "under", "near", "deep", "dark",
    "ocean", "sea", "water", "underwater", "view", "aerial", "close",
}
GENERIC_OCEAN_WORDS = DEFAULT_STOP_WORDS

BLOCKED_STOCK_TAGS = {
    "christmas", "xmas", "holiday", "holidays", "halloween", "ghost", "ghosts",
    "firework", "fireworks", "glitter", "award", "awards", "confetti", "wedding",
    "party", "fashion", "makeup", "cocktail", "cake", "birthday", "valentine",
    "easter", "santa", "decoration", "trophy", "mermaid", "landrover", "offroad",
    "safari", "caravan", "lantern", "meditation", "surfer", "surfing", "fisherman",
    "fishermen", "resort", "pool", "cartoon", "anime", "brick",
    "green screen", "chroma key", "chroma", "greenscreen", "isolated",
    "white background", "transparent background", "fantasy", "fiction",
    "sci-fi", "scifi", "carousel", "fairground", "amusement", "carnival",
    "goldfish", "carassius", "veiltail", "photomontage", "digital art",
    "salad", "starter", "kitchen", "plate", "restaurant",
    "squirrel", "rodent", "vacation",
}

DEEP_ZONE_EXCLUDE_TAGS = {
    "beach", "summer", "sunshine", "sunlight", "tropical", "coral", "clownfish",
    "aquarium", "tank", "scuba", "diver", "divers", "peaceful", "relax", "relaxing",
    "coast", "shore", "island", "islands", "forest", "trees", "autumn", "mountain",
    "mountains", "desert", "people", "man", "woman", "girl", "boy", "travel",
    "sunset", "sunrise", "surfing", "surfer",
}


def _relevance_score(query: str, text: str, stop_words: Optional[Set[str]] = None) -> tuple[int, int]:
    """Return (specific_keyword_hits, total_keyword_hits) to rank truly on-topic stock."""
    sw = DEFAULT_STOP_WORDS if stop_words is None else stop_words
    q_words = [w.lower() for w in re.findall(r"[a-zA-Z0-9]+", query) if len(w) >= 3]
    if not q_words:
        return (0, 0)
    t_lower = text.lower()
    specific = [w for w in q_words if w not in sw]
    spec_hits = sum(1 for w in specific if w in t_lower)
    tot_hits = sum(1 for w in q_words if w in t_lower)
    return (spec_hits, tot_hits)


@dataclass
class MediaCandidate:
    provider: str
    asset_id: str
    media_type: str  # "video" or "image"
    url: str
    title: str
    license_name: str
    width: int = 0
    height: int = 0
    duration: float = 0.0
    local_path: Optional[Path] = None


def hits_blacklist(text: str, forbid_tags: Optional[Set[str]]) -> List[str]:
    """Return any single-token (with simple plurals) or multi-word forbidden phrase hit in text."""
    if not forbid_tags:
        return []
    t_low = text.lower()
    tokens = set(re.findall(r"[a-zA-Z0-9]+", t_low))
    hits: List[str] = []
    for tag in forbid_tags:
        t = str(tag).strip().lower()
        if not t:
            continue
        if " " in t:
            if t in t_low:
                hits.append(t)
        elif (
            t in tokens
            or (len(t) >= 4 and ((t + "s") in tokens or (t + "es") in tokens))
            or (len(t) >= 5 and t.endswith("s") and t[:-1] in tokens)
        ):
            hits.append(t)
    return sorted(set(hits))


def matches_whitelist(text: str, require_any_tags: Optional[Set[str]]) -> bool:
    """Return True if require_any_tags is empty OR text matches >=1 allowed domain token/phrase."""
    if not require_any_tags:
        return True
    t_low = text.lower()
    tokens = set(re.findall(r"[a-zA-Z0-9]+", t_low))
    for tag in require_any_tags:
        t = str(tag).strip().lower()
        if not t:
            continue
        if " " in t:
            if t in t_low:
                return True
        elif t in tokens:
            return True
    return False


def _select_available(
    cached: List[MediaCandidate],
    query: str,
    used_ids: Set[str],
    exclude_tags: Optional[Set[str]],
    limit: int,
    stop_words: Optional[Set[str]] = None,
    require_any_tags: Optional[Set[str]] = None,
    min_width: int = 0,
    min_height: int = 0,
    prefer_4k: bool = False,
) -> List[MediaCandidate]:
    ex = exclude_tags or set()
    sw = DEFAULT_STOP_WORDS if stop_words is None else stop_words
    avail = []
    for c in cached:
        if c.asset_id in used_ids:
            continue
        if min_width and c.width and c.width < min_width:
            continue
        if min_height and c.height and c.height < min_height:
            continue
        t_low = c.title.lower()
        if "black background" in t_low and "black" not in query.lower():
            continue
        if hits_blacklist(t_low, ex):
            continue
        if not matches_whitelist(t_low, require_any_tags):
            continue
        avail.append(c)
    if prefer_4k and avail:
        avail.sort(
            key=lambda c: (
                1 if _relevance_score(query, c.title, stop_words=sw)[0] > 0 else 0,
                1 if (c.width >= 3840 and c.height >= 2160) else 0,
                1 if (c.width >= 2560 and c.height >= 1440) else 0,
                1 if (c.width >= 1920 and c.height >= 1080) else 0,
                _relevance_score(query, c.title, stop_words=sw)[0],
                _relevance_score(query, c.title, stop_words=sw)[1],
                c.width * c.height,
            ),
            reverse=True,
        )
    q_spec = [w.lower() for w in re.findall(r"[a-zA-Z0-9]+", query) if len(w) >= 3 and w.lower() not in sw]
    if q_spec and avail:
        matched = [c for c in avail if _relevance_score(query, c.title, stop_words=sw)[0] > 0]
        if matched:
            return matched[:limit]
    if avail:
        any_hit = [c for c in avail if _relevance_score(query, c.title, stop_words=sw)[1] > 0]
        return any_hit[:limit]
    return []


class BaseProvider:
    name: str = "base"

    def search(
        self,
        query: str,
        used_ids: Set[str],
        limit: int = 8,
        exclude_tags: Optional[Set[str]] = None,
        stop_words: Optional[Set[str]] = None,
        require_any_tags: Optional[Set[str]] = None,
        min_width: int = 0,
        min_height: int = 0,
        prefer_4k: bool = False,
    ) -> List[MediaCandidate]:
        raise NotImplementedError


class LocalCustomProvider(BaseProvider):
    name = "local_custom"

    def __init__(self, custom_dir: Path | List[Path]):
        if isinstance(custom_dir, (list, tuple)):
            self.custom_dirs = [Path(d) for d in custom_dir]
        else:
            self.custom_dirs = [Path(custom_dir)]

    def search(
        self,
        query: str,
        used_ids: Set[str],
        limit: int = 8,
        exclude_tags: Optional[Set[str]] = None,
        stop_words: Optional[Set[str]] = None,
        require_any_tags: Optional[Set[str]] = None,
        min_width: int = 0,
        min_height: int = 0,
        prefer_4k: bool = False,
    ) -> List[MediaCandidate]:
        keywords = [w.lower() for w in re.findall(r"[a-zA-Z0-9]+", query) if len(w) >= 3]
        if not keywords:
            return []
        ex = exclude_tags or set()
        hits: List[tuple[tuple, MediaCandidate]] = []
        seen_names: Set[str] = set()
        for cdir in self.custom_dirs:
            if not cdir.exists():
                continue
            for p in sorted(cdir.iterdir()):
                if not p.is_file():
                    continue
                ext = p.suffix.lower()
                if ext not in {".mp4", ".mov", ".webm", ".mkv", ".jpg", ".jpeg", ".png"}:
                    continue
                uid = f"{self.name}:{p.name}"
                if uid in used_ids or p.name in seen_names:
                    continue
                stem = p.stem.lower()
                if hits_blacklist(stem, ex) or not matches_whitelist(stem, require_any_tags):
                    continue
                score = sum(1 for kw in keywords if kw in stem)
                if score > 0:
                    w, h = ffprobe_dimensions(p)
                    if min_width and w and w < min_width:
                        continue
                    if min_height and h and h < min_height:
                        continue
                    seen_names.add(p.name)
                    mtype = "video" if ext in {".mp4", ".mov", ".webm", ".mkv"} else "image"
                    rank_key = (
                        1 if (prefer_4k and w >= 3840 and h >= 2160) else 0,
                        1 if (w >= 1920 and h >= 1080) else 0,
                        score,
                        w * h,
                    )
                    hits.append((
                        rank_key,
                        MediaCandidate(
                            provider=self.name,
                            asset_id=uid,
                            media_type=mtype,
                            url=str(p),
                            title=p.name,
                            license_name="User Custom Local Asset",
                            width=w,
                            height=h,
                            local_path=p,
                        ),
                    ))
        hits.sort(key=lambda x: x[0], reverse=True)
        return [c for _, c in hits[:limit]]


class PixabayVideoProvider(BaseProvider):
    name = "pixabay_video"

    def __init__(self, api_key: str):
        self.api_key = api_key
        self._cache: Dict[str, List[MediaCandidate]] = {}

    def search(
        self,
        query: str,
        used_ids: Set[str],
        limit: int = 8,
        exclude_tags: Optional[Set[str]] = None,
        stop_words: Optional[Set[str]] = None,
        require_any_tags: Optional[Set[str]] = None,
        min_width: int = 0,
        min_height: int = 0,
        prefer_4k: bool = False,
    ) -> List[MediaCandidate]:
        if not self.api_key:
            return []
        qkey = query.strip().lower()
        if qkey not in self._cache:
            try:
                r = requests.get(
                    "https://pixabay.com/api/videos/",
                    params={"key": self.api_key, "q": query, "per_page": 50, "safesearch": "true"},
                    headers={"User-Agent": USER_AGENT},
                    timeout=15,
                )
                if r.status_code != 200:
                    return []
                parsed: List[MediaCandidate] = []
                for hit in r.json().get("hits", []):
                    tags_lower = str(hit.get("tags", "")).lower()
                    tag_tokens = set(re.findall(r"[a-zA-Z0-9]+", tags_lower))
                    if tag_tokens & BLOCKED_STOCK_TAGS:
                        continue
                    uid = f"{self.name}:{hit.get('id')}"
                    videos = hit.get("videos", {})
                    chosen = None
                    # Highest quality first: 4K / Full HD (1920+) under 280MB, then 720p+
                    for size_key in ("large", "medium"):
                        cand = videos.get(size_key)
                        fsize = int(cand.get("size", 0) or 0) if cand else 0
                        if (
                            cand
                            and cand.get("url")
                            and cand.get("width", 0) >= cand.get("height", 0)
                            and cand.get("width", 0) >= 1280
                            and cand.get("height", 0) >= 720
                            and (fsize == 0 or fsize <= 280_000_000)
                        ):
                            chosen = cand
                            break
                    if not chosen:
                        for size_key in ("medium", "large"):
                            cand = videos.get(size_key)
                            fsize = int(cand.get("size", 0) or 0) if cand else 0
                            if (
                                cand
                                and cand.get("url")
                                and cand.get("width", 0) >= cand.get("height", 0)
                                and cand.get("width", 0) >= 960
                                and (fsize == 0 or fsize <= 280_000_000)
                            ):
                                chosen = cand
                                break
                    if not chosen:
                        continue
                    parsed.append(MediaCandidate(
                        provider=self.name,
                        asset_id=uid,
                        media_type="video",
                        url=chosen["url"],
                        title=hit.get("tags", query),
                        license_name="Pixabay Content License (Commercial OK)",
                        width=int(chosen.get("width", 0)),
                        height=int(chosen.get("height", 0)),
                        duration=float(hit.get("duration", 0)),
                    ))
                parsed.sort(
                    key=lambda c: (
                        _relevance_score(query, c.title)[0],
                        1 if c.width >= 3840 else 0,
                        1 if c.width >= 1920 else 0,
                        _relevance_score(query, c.title)[1],
                        c.width * c.height,
                    ),
                    reverse=True,
                )
                self._cache[qkey] = parsed
            except Exception:
                return []
        return _select_available(
            self._cache.get(qkey, []), query, used_ids, exclude_tags, limit,
            stop_words=stop_words, require_any_tags=require_any_tags,
            min_width=min_width, min_height=min_height, prefer_4k=prefer_4k,
        )


class PixabayPhotoProvider(BaseProvider):
    name = "pixabay_photo"

    def __init__(self, api_key: str):
        self.api_key = api_key
        self._cache: Dict[str, List[MediaCandidate]] = {}

    def search(
        self,
        query: str,
        used_ids: Set[str],
        limit: int = 8,
        exclude_tags: Optional[Set[str]] = None,
        stop_words: Optional[Set[str]] = None,
        require_any_tags: Optional[Set[str]] = None,
        min_width: int = 0,
        min_height: int = 0,
        prefer_4k: bool = False,
    ) -> List[MediaCandidate]:
        if not self.api_key:
            return []
        qkey = query.strip().lower()
        if qkey not in self._cache:
            try:
                r = requests.get(
                    "https://pixabay.com/api/",
                    params={
                        "key": self.api_key,
                        "q": query,
                        "image_type": "photo",
                        "orientation": "horizontal",
                        "min_width": 1280,
                        "per_page": 50,
                        "safesearch": "true",
                    },
                    headers={"User-Agent": USER_AGENT},
                    timeout=15,
                )
                if r.status_code != 200:
                    return []
                parsed: List[MediaCandidate] = []
                for hit in r.json().get("hits", []):
                    tags_lower = str(hit.get("tags", "")).lower()
                    tag_tokens = set(re.findall(r"[a-zA-Z0-9]+", tags_lower))
                    if tag_tokens & BLOCKED_STOCK_TAGS:
                        continue
                    uid = f"{self.name}:{hit.get('id')}"
                    url = hit.get("largeImageURL") or hit.get("webformatURL")
                    w = int(hit.get("imageWidth", 0))
                    h = int(hit.get("imageHeight", 0))
                    if not url or (w and h and w < h):
                        continue
                    parsed.append(MediaCandidate(
                        provider=self.name,
                        asset_id=uid,
                        media_type="image",
                        url=url,
                        title=hit.get("tags", query),
                        license_name="Pixabay Content License (Commercial OK)",
                        width=w,
                        height=h,
                    ))
                parsed.sort(
                    key=lambda c: (
                        _relevance_score(query, c.title)[0],
                        1 if c.width >= 3840 else 0,
                        1 if c.width >= 1920 else 0,
                        _relevance_score(query, c.title)[1],
                        c.width * c.height,
                    ),
                    reverse=True,
                )
                self._cache[qkey] = parsed
            except Exception:
                return []
        return _select_available(
            self._cache.get(qkey, []), query, used_ids, exclude_tags, limit,
            stop_words=stop_words, require_any_tags=require_any_tags,
            min_width=min_width, min_height=min_height, prefer_4k=prefer_4k,
        )


class PexelsProvider(BaseProvider):
    name = "pexels"

    def __init__(self, api_key: str):
        self.api_key = api_key

    def search(
        self,
        query: str,
        used_ids: Set[str],
        limit: int = 8,
        exclude_tags: Optional[Set[str]] = None,
        stop_words: Optional[Set[str]] = None,
        require_any_tags: Optional[Set[str]] = None,
        min_width: int = 0,
        min_height: int = 0,
        prefer_4k: bool = False,
    ) -> List[MediaCandidate]:
        if not self.api_key:
            return []
        headers = {"Authorization": self.api_key, "User-Agent": USER_AGENT}
        results: List[MediaCandidate] = []
        eff_min_w = max(1280, min_width)
        eff_min_h = max(720, min_height)
        try:
            rv = requests.get(
                "https://api.pexels.com/videos/search",
                params={"query": query, "orientation": "landscape", "per_page": max(limit, 12)},
                headers=headers,
                timeout=12,
            )
            if rv.status_code == 200:
                for vid in rv.json().get("videos", []):
                    uid = f"pexels_video:{vid.get('id')}"
                    if uid in used_ids:
                        continue
                    files = [
                        f for f in vid.get("video_files", [])
                        if int(f.get("width") or 0) >= eff_min_w
                        and int(f.get("height") or 0) >= eff_min_h
                        and int(f.get("width") or 0) >= int(f.get("height") or 0)
                    ]
                    if prefer_4k:
                        files.sort(
                            key=lambda x: (
                                1 if 3840 <= int(x.get("width") or 0) <= 4096 else 0,
                                1 if int(x.get("width") or 0) >= 2560 else 0,
                                1 if int(x.get("width") or 0) >= 1920 else 0,
                                -abs(int(x.get("width") or 0) - 3840),
                            ),
                            reverse=True,
                        )
                    else:
                        files.sort(
                            key=lambda x: (
                                1 if int(x.get("width") or 0) >= 1920 else 0,
                                -abs(int(x.get("width") or 0) - 1920),
                            ),
                            reverse=True,
                        )
                    if files:
                        f = files[0]
                        results.append(MediaCandidate(
                            provider="pexels_video",
                            asset_id=uid,
                            media_type="video",
                            url=f["link"],
                            title=vid.get("url", query),
                            license_name="Pexels Free License (Commercial OK)",
                            width=int(f.get("width", 0)),
                            height=int(f.get("height", 0)),
                            duration=float(vid.get("duration", 0)),
                        ))
        except Exception:
            pass
        return _select_available(
            results, query, used_ids, exclude_tags, limit,
            stop_words=stop_words, require_any_tags=require_any_tags,
            min_width=min_width, min_height=min_height, prefer_4k=prefer_4k,
        )


class NasaMediaProvider(BaseProvider):
    name = "nasa_media"

    def search(
        self,
        query: str,
        used_ids: Set[str],
        limit: int = 6,
        exclude_tags: Optional[Set[str]] = None,
        stop_words: Optional[Set[str]] = None,
        require_any_tags: Optional[Set[str]] = None,
        min_width: int = 0,
        min_height: int = 0,
        prefer_4k: bool = False,
    ) -> List[MediaCandidate]:
        try:
            r = requests.get(
                "https://images-api.nasa.gov/search",
                params={"q": query, "media_type": "video,image", "page_size": 12},
                headers={"User-Agent": USER_AGENT},
                timeout=12,
            )
            if r.status_code != 200:
                return []
            results: List[MediaCandidate] = []
            for item in r.json().get("collection", {}).get("items", []):
                data = (item.get("data") or [{}])[0]
                nasa_id = data.get("nasa_id")
                mtype = data.get("media_type", "image")
                title_lower = str(data.get("title", "")).lower()
                if any(
                    bad in title_lower
                    for bad in (
                        "live", "interview", "briefing", "q&a", "panel", "podcast",
                        "town hall", "this week", "axiom", "crew return",
                        "artist concept", "artist's concept", "illustration", "diagram",
                        "location of", "infographic", "chart", "poster",
                    )
                ):
                    continue
                if hits_blacklist(title_lower, exclude_tags) or not matches_whitelist(title_lower, require_any_tags):
                    continue
                if not nasa_id:
                    continue
                uid = f"{self.name}:{nasa_id}"
                if uid in used_ids:
                    continue
                if mtype == "video":
                    asset_href = item.get("href")
                    if not asset_href:
                        continue
                    ar = requests.get(asset_href, headers={"User-Agent": USER_AGENT}, timeout=8)
                    if ar.status_code != 200:
                        continue
                    mp4s = [u for u in ar.json() if isinstance(u, str) and u.lower().endswith(".mp4")]
                    uhd_urls = [u for u in mp4s if "~4k" in u.lower() or "2160" in u.lower()]
                    fhd_urls = [u for u in mp4s if "~1080.mp4" in u.lower() or "1080p" in u.lower()]
                    orig_urls = [u for u in mp4s if "~orig.mp4" in u.lower()]
                    if min_width >= 1920:
                        preferred = uhd_urls or fhd_urls or orig_urls
                        if not preferred:
                            continue
                    else:
                        preferred = (
                            (uhd_urls + fhd_urls) if prefer_4k else (fhd_urls + uhd_urls)
                        ) or [u for u in mp4s if "~medium.mp4" in u.lower() or "medium" in u.lower()] \
                          or [u for u in mp4s if "~small.mp4" in u.lower() or "~mobile.mp4" in u.lower()] \
                          or [u for u in mp4s if "orig" not in u.lower()] \
                          or mp4s
                    if not preferred:
                        continue
                    chosen_url = preferred[0]
                    est_w, est_h = (3840, 2160) if ("~4k" in chosen_url.lower() or "2160" in chosen_url.lower()) else ((1920, 1080) if "1080" in chosen_url.lower() else (0, 0))
                    results.append(MediaCandidate(
                        provider=self.name,
                        asset_id=uid,
                        media_type="video",
                        url=chosen_url,
                        title=data.get("title", query),
                        license_name="NASA Public Domain (No Copyright)",
                        width=est_w,
                        height=est_h,
                    ))
                else:
                    img_url = None
                    if prefer_4k or min_width >= 1920:
                        asset_href = item.get("href")
                        if asset_href:
                            try:
                                ar = requests.get(asset_href, headers={"User-Agent": USER_AGENT}, timeout=8)
                                if ar.status_code == 200:
                                    imgs = [u for u in ar.json() if isinstance(u, str) and u.lower().endswith((".jpg", ".jpeg", ".png"))]
                                    big = [u for u in imgs if "~large." in u.lower()] or [u for u in imgs if "~orig." in u.lower()]
                                    if big:
                                        img_url = big[0]
                            except Exception:
                                pass
                    if not img_url and min_width < 1920:
                        links = item.get("links") or []
                        img_links = [l.get("href") for l in links if l.get("render") == "image" and l.get("href")]
                        if img_links:
                            img_url = img_links[0]
                    if img_url:
                        results.append(MediaCandidate(
                            provider=self.name,
                            asset_id=uid,
                            media_type="image",
                            url=img_url,
                            title=data.get("title", query),
                            license_name="NASA Public Domain (No Copyright)",
                        ))
                if len(results) >= limit:
                    break
            return results
        except Exception:
            return []


class InternetArchiveProvider(BaseProvider):
    name = "internet_archive"

    def search(
        self,
        query: str,
        used_ids: Set[str],
        limit: int = 5,
        exclude_tags: Optional[Set[str]] = None,
        stop_words: Optional[Set[str]] = None,
        require_any_tags: Optional[Set[str]] = None,
        min_width: int = 0,
        min_height: int = 0,
        prefer_4k: bool = False,
    ) -> List[MediaCandidate]:
        try:
            r = requests.get(
                "https://archive.org/advancedsearch.php",
                params={
                    "q": f"({query}) AND mediatype:(movies) AND licenseurl:(*publicdomain* OR *zero*)",
                    "fl[]": ["identifier", "title", "licenseurl"],
                    "rows": 8,
                    "output": "json",
                },
                headers={"User-Agent": USER_AGENT},
                timeout=12,
            )
            if r.status_code != 200:
                return []
            results: List[MediaCandidate] = []
            for doc in r.json().get("response", {}).get("docs", []):
                ident = doc.get("identifier")
                if not ident:
                    continue
                uid = f"{self.name}:{ident}"
                if uid in used_ids:
                    continue
                title = str(doc.get("title", ident))
                if hits_blacklist(title.lower(), exclude_tags) or not matches_whitelist(title.lower(), require_any_tags):
                    continue
                mr = requests.get(f"https://archive.org/metadata/{ident}/files", headers={"User-Agent": USER_AGENT}, timeout=10)
                if mr.status_code != 200:
                    continue
                files = mr.json().get("result", [])
                mp4s = [f for f in files if str(f.get("name", "")).lower().endswith(".mp4") and int(f.get("size", 0) or 0) < 200_000_000]
                if min_width >= 1920:
                    mp4s = [f for f in mp4s if int(f.get("width") or 0) >= min_width and int(f.get("height") or 0) >= min_height]
                if not mp4s:
                    continue
                fname = mp4s[0]["name"]
                results.append(MediaCandidate(
                    provider=self.name,
                    asset_id=uid,
                    media_type="video",
                    url=f"https://archive.org/download/{ident}/{fname}",
                    title=title,
                    license_name=str(doc.get("licenseurl", "Internet Archive Public Domain")),
                    width=int(mp4s[0].get("width") or 0),
                    height=int(mp4s[0].get("height") or 0),
                ))
                if len(results) >= limit:
                    break
            return results
        except Exception:
            return []


class OpenverseProvider(BaseProvider):
    name = "openverse"

    def search(
        self,
        query: str,
        used_ids: Set[str],
        limit: int = 8,
        exclude_tags: Optional[Set[str]] = None,
        stop_words: Optional[Set[str]] = None,
        require_any_tags: Optional[Set[str]] = None,
        min_width: int = 0,
        min_height: int = 0,
        prefer_4k: bool = False,
    ) -> List[MediaCandidate]:
        try:
            r = requests.get(
                "https://api.openverse.org/v1/images/",
                params={"q": query, "aspect_ratio": "wide", "license_type": "commercial", "page_size": 12},
                headers={"User-Agent": USER_AGENT},
                timeout=12,
            )
            if r.status_code != 200:
                return []
            results: List[MediaCandidate] = []
            for item in r.json().get("results", []):
                oid = item.get("id")
                url = item.get("url")
                w = int(item.get("width") or 0)
                h = int(item.get("height") or 0)
                if not oid or not url or (w and w < max(1280, min_width)) or (min_height and h and h < min_height) or (w and h and w < h):
                    continue
                uid = f"{self.name}:{oid}"
                if uid in used_ids:
                    continue
                title = item.get("title") or query
                if hits_blacklist(title, exclude_tags) or not matches_whitelist(title, require_any_tags):
                    continue
                results.append(MediaCandidate(
                    provider=self.name,
                    asset_id=uid,
                    media_type="image",
                    url=url,
                    title=title,
                    license_name=f"Openverse {item.get('license', 'CC')} ({item.get('license_version', '')})".strip(),
                    width=w,
                    height=h,
                ))
            results.sort(
                key=lambda c: (
                    *_relevance_score(query, c.title, stop_words=stop_words),
                    0 if any(s in c.title.lower() for s in ("specimen", "mnhn", "museum", "preserved", "holotype")) else 1,
                    1 if c.width >= 3840 else 0,
                    1 if c.width >= 1920 else 0,
                    c.width * c.height,
                ),
                reverse=True,
            )
            return _select_available(
                results, query, used_ids, exclude_tags, limit,
                stop_words=stop_words, require_any_tags=require_any_tags,
                min_width=min_width, min_height=min_height, prefer_4k=prefer_4k,
            )
        except Exception:
            return []


class WikimediaCommonsProvider(BaseProvider):
    name = "wikimedia_commons"

    def search(
        self,
        query: str,
        used_ids: Set[str],
        limit: int = 8,
        exclude_tags: Optional[Set[str]] = None,
        stop_words: Optional[Set[str]] = None,
        require_any_tags: Optional[Set[str]] = None,
        min_width: int = 0,
        min_height: int = 0,
        prefer_4k: bool = False,
    ) -> List[MediaCandidate]:
        try:
            r = requests.get(
                "https://commons.wikimedia.org/w/api.php",
                params={
                    "action": "query",
                    "generator": "search",
                    "gsrsearch": query,
                    "gsrnamespace": 6,
                    "gsrlimit": 15,
                    "prop": "imageinfo",
                    "iiprop": "url|size|mime|extmetadata",
                    "format": "json",
                },
                headers={"User-Agent": USER_AGENT},
                timeout=12,
            )
            if r.status_code != 200:
                return []
            pages = r.json().get("query", {}).get("pages", {})
            results: List[MediaCandidate] = []
            q_lower = query.lower()
            allow_diagrams = any(k in q_lower for k in ("map", "bathymetry", "marble", "chart", "diagram"))
            ex = exclude_tags or set()
            sw = DEFAULT_STOP_WORDS if stop_words is None else stop_words
            for page_id, page in pages.items():
                raw_title = str(page.get("title", ""))
                page_title = raw_title.lower()
                if not allow_diagrams and any(
                    b in page_title
                    for b in (
                        "distmap", "distribution", "diagram", "logo", "icon", "stamp",
                        "_map", "map_", "drawing", "sketch", "illustration", "engraving",
                        "lithograph", "murrayi", "forms.png", "food web", "nitrogen cycle",
                        "menez gwen",
                        "natural history museum", "museum of", "ypm iz", "mnhn",
                        "ford.jpg", "kiwa 2024", "holotype", "paratype", "syntype",
                        "preserved", "exhibit", "collection",
                        "california fish and game", "biodiversity heritage",
                        "water-soaked", "dried", "cooked", "usnm",
                    )
                ):
                    continue
                if hits_blacklist(page_title, ex):
                    continue
                if not matches_whitelist(page_title, require_any_tags):
                    continue
                if _relevance_score(query, raw_title, stop_words=sw)[1] == 0:
                    continue
                infos = page.get("imageinfo") or []
                if not infos:
                    continue
                info = infos[0]
                mime = info.get("mime", "")
                w = int(info.get("width") or 0)
                h = int(info.get("height") or 0)
                url = info.get("url")
                if not url or w < max(1280, min_width) or (min_height and h < min_height) or w < h:
                    continue
                if mime in {"image/jpeg", "image/png"}:
                    mtype = "image"
                elif mime in {"video/webm", "video/mp4"}:
                    mtype = "video"
                else:
                    continue
                uid = f"{self.name}:{page_id}"
                if uid in used_ids:
                    continue
                meta = info.get("extmetadata") or {}
                lic = (meta.get("LicenseShortName") or {}).get("value", "Wikimedia Commons License")
                if "non-commercial" in lic.lower() or "nc" in lic.lower():
                    continue
                results.append(MediaCandidate(
                    provider=self.name,
                    asset_id=uid,
                    media_type=mtype,
                    url=url,
                    title=raw_title or query,
                    license_name=lic,
                    width=w,
                    height=h,
                ))
            results.sort(
                key=lambda c: (
                    *_relevance_score(query, c.title, stop_words=sw),
                    0 if any(s in c.title.lower() for s in ("specimen", "mnhn", "museum", "preserved", "holotype")) else 1,
                    1 if c.width >= 3840 else 0,
                    1 if c.width >= 1920 else 0,
                    c.width * c.height,
                ),
                reverse=True,
            )
            return _select_available(
                results, query, used_ids, exclude_tags, limit,
                stop_words=stop_words, require_any_tags=require_any_tags,
                min_width=min_width, min_height=min_height, prefer_4k=prefer_4k,
            )
        except Exception:
            return []


class MediaHub:
    def __init__(
        self,
        custom_dir: Path | List[Path] | None = None,
        provider_priority: Optional[List[str]] = None,
        stop_words: Optional[Set[str]] = None,
        global_forbid_tags: Optional[Set[str]] = None,
        custom_dirs: Optional[List[Path]] = None,
    ):
        load_env()
        pixabay_key = os.environ.get("PIXABAY_API_KEY", "")
        pexels_key = os.environ.get("PEXELS_API_KEY", "")
        self.stop_words: Set[str] = DEFAULT_STOP_WORDS if stop_words is None else set(stop_words)
        self.global_forbid_tags: Set[str] = set(BLOCKED_STOCK_TAGS) | (set(global_forbid_tags) if global_forbid_tags else set())

        effective_custom = custom_dirs if custom_dirs is not None else (custom_dir or (ROOT_DIR / "assets" / "stock_custom"))
        all_providers: List[BaseProvider] = [
            LocalCustomProvider(effective_custom),
            PixabayVideoProvider(pixabay_key),
            PexelsProvider(pexels_key),
            NasaMediaProvider(),
            InternetArchiveProvider(),
            PixabayPhotoProvider(pixabay_key),
            OpenverseProvider(),
            WikimediaCommonsProvider(),
        ]
        if provider_priority:
            aliases = {"pexels_video": "pexels"}
            rank = {aliases.get(name, name): idx for idx, name in enumerate(provider_priority)}
            all_providers.sort(key=lambda p: rank.get(p.name, 999))
        self.providers = all_providers

    def find_best(
        self,
        queries: List[str],
        used_ids: Set[str],
        preferred_provider: Optional[str] = None,
        exclude_tags: Optional[Set[str]] = None,
        require_any_tags: Optional[Set[str]] = None,
        allowed_providers: Optional[Set[str]] = None,
        min_width: int = 0,
        min_height: int = 0,
        prefer_4k: bool = False,
    ) -> Optional[MediaCandidate]:
        eff_exclude = (set(exclude_tags) if exclude_tags else set()) | self.global_forbid_tags
        ordered = list(self.providers)
        if allowed_providers is not None:
            norm_allowed = {"pexels" if a == "pexels_video" else a for a in allowed_providers}
            ordered = [p for p in ordered if p.name in norm_allowed]
        if preferred_provider:
            pref_norm = "pexels" if preferred_provider == "pexels_video" else preferred_provider
            preferred = [p for p in ordered if p.name == pref_norm]
            others = [p for p in ordered if p.name != pref_norm]
            ordered = preferred + others
        for provider in ordered:
            for q in queries:
                if not q:
                    continue
                try:
                    eff_req = None if provider.name in ("wikimedia_commons", "nasa_media") else require_any_tags
                    hits = provider.search(
                        q, used_ids=used_ids, limit=5,
                        exclude_tags=eff_exclude, stop_words=self.stop_words,
                        require_any_tags=eff_req,
                        min_width=min_width, min_height=min_height, prefer_4k=prefer_4k,
                    )
                except TypeError:
                    try:
                        hits = provider.search(q, used_ids=used_ids, limit=5, exclude_tags=eff_exclude, stop_words=self.stop_words)
                    except TypeError:
                        try:
                            hits = provider.search(q, used_ids=used_ids, limit=5, exclude_tags=eff_exclude)
                        except TypeError:
                            hits = provider.search(q, used_ids=used_ids, limit=5)
                if hits:
                    return hits[0]
        return None


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--test-providers", action="store_true", help="Smoke-test all media providers")
    args = parser.parse_args()
    if args.test_providers:
        hub = MediaHub()
        test_queries: Dict[str, str] = {
            "local_custom": "night",
            "pixabay_video": "night city dark",
            "pexels": "night city dark",
            "nasa_media": "earth night",
            "internet_archive": "city night",
            "pixabay_photo": "lonely person dark",
            "openverse": "dark city night",
            "wikimedia_commons": "dark night city",
        }
        for p in hub.providers:
            q = test_queries.get(p.name, "night dark")
            hits = p.search(q, used_ids=set(), limit=3)
            sample = hits[0].url[:75] if hits else "-"
            print(f"[{p.name:18}] query={q!r:22} hits={len(hits)} sample={sample}")


if __name__ == "__main__":
    main()
