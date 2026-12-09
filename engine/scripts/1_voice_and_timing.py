import argparse
import array
import hashlib
import json
import math
import os
import re
import subprocess
import textwrap
import time
import wave
from pathlib import Path
from typing import Any, Dict, List, Optional
import requests

from common import ROOT_DIR, ensure_dirs, ffprobe_duration, load_config, load_env, load_genre_profile, resolve_intro_style, run_cmd


def format_srt_ts(seconds: float) -> str:
    ms_total = max(0, int(round(seconds * 1000)))
    hrs = ms_total // 3_600_000
    mins = (ms_total % 3_600_000) // 60_000
    secs = (ms_total % 60_000) // 1000
    ms = ms_total % 1000
    return f"{hrs:02d}:{mins:02d}:{secs:02d},{ms:03d}"


def wrap_caption(text: str, width: int = 29) -> str:
    cleaned = re.sub(r"\s+", " ", text.strip())
    lines = textwrap.wrap(cleaned, width=width)
    if len(lines) <= 2:
        return "\n".join(lines)
    words = cleaned.split()
    best_idx = max(1, len(words) // 2)
    best_diff = 10_000
    for idx in range(1, len(words)):
        l1 = len(" ".join(words[:idx]))
        l2 = len(" ".join(words[idx:]))
        diff = abs(l1 - l2)
        if diff < best_diff:
            best_diff = diff
            best_idx = idx
    return " ".join(words[:best_idx]) + "\n" + " ".join(words[best_idx:])


def split_subtitle_segment(start: float, end: float, text: str, max_chars: int = 56) -> List[tuple[float, float, str]]:
    """Split long Whisper/beat captions into safe <=56-char, <=2-line timed cues."""
    cleaned = re.sub(r"\s+", " ", text.strip())
    if not cleaned:
        return []
    if end <= start:
        end = start + 1.0
    if len(cleaned) <= max_chars:
        return [(start, end, wrap_caption(cleaned, width=29))]

    chunks = split_text_smart(cleaned, max_chars=max_chars)
    # Rebalance tiny trailing orphan chunk (<14 chars) with preceding chunk at balanced midpoint
    if len(chunks) >= 2 and len(chunks[-1]) < 14:
        combined_words = (chunks[-2] + " " + chunks[-1]).split()
        if len(" ".join(combined_words)) <= max_chars * 2 and len(combined_words) >= 4:
            best_i = len(combined_words) // 2
            best_d = 10_000
            for i in range(1, len(combined_words)):
                a = " ".join(combined_words[:i])
                b = " ".join(combined_words[i:])
                if len(a) <= max_chars and len(b) <= max_chars:
                    d = abs(len(a) - len(b))
                    if d < best_d:
                        best_d = d
                        best_i = i
            a = " ".join(combined_words[:best_i])
            b = " ".join(combined_words[best_i:])
            if len(a) <= max_chars and len(b) <= max_chars:
                chunks[-2], chunks[-1] = a, b

    weights = [max(6, len(c)) for c in chunks]
    total_w = float(sum(weights))
    total_dur = max(0.6 * len(chunks), end - start)

    cues: List[tuple[float, float, str]] = []
    cur = start
    for idx, (chunk, w) in enumerate(zip(chunks, weights)):
        if idx == len(chunks) - 1:
            nxt = max(cur + 0.45, end)
        else:
            nxt = cur + total_dur * (w / total_w)
        cues.append((cur, nxt, wrap_caption(chunk, width=29)))
        cur = nxt
    return cues


def make_silence_wav(out_path: Path, duration_sec: float, sample_rate: int = 48000) -> None:
    dur = max(0.05, duration_sec)
    run_cmd([
        "ffmpeg", "-y",
        "-f", "lavfi",
        "-i", f"anullsrc=channel_layout=stereo:sample_rate={sample_rate}",
        "-t", f"{dur:.3f}",
        "-c:a", "pcm_s16le",
        str(out_path),
    ])


def split_text_smart(text: str, max_chars: int = 100) -> List[str]:
    """Split text into natural <= max_chars chunks along sentence/clause boundaries."""
    cleaned = re.sub(r"\s+", " ", text.strip())
    if not cleaned:
        return []
    if len(cleaned) <= max_chars:
        return [cleaned]

    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", cleaned) if s.strip()]

    fragments: List[str] = []
    for sent in sentences:
        if len(sent) <= max_chars:
            fragments.append(sent)
            continue
        clauses = [c.strip() for c in re.split(r"(?<=[—;:,])\s*|(?<=—)", sent) if c.strip()]
        for cl in clauses:
            if len(cl) <= max_chars:
                fragments.append(cl)
            else:
                wrapped = textwrap.wrap(cl, width=max_chars, break_long_words=False, break_on_hyphens=False)
                fragments.extend([w.strip() for w in wrapped if w.strip()])

    merged: List[str] = []
    for frag in fragments:
        if merged and len(merged[-1]) + 1 + len(frag) <= max_chars:
            merged[-1] = f"{merged[-1]} {frag}"
        else:
            merged.append(frag)

    assert all(len(c) <= max_chars for c in merged), f"Chunk exceeded {max_chars} chars: {merged}"
    return merged


def synthesize_chunk(
    text: str,
    cache_dir: Path,
    vs_url: str,
    vs_cfg: Dict[str, Any],
    sample_rate: int,
    max_chars: int = 100,
) -> Path:
    assert len(text) <= max_chars, f"TTS input length {len(text)} > {max_chars}: {text!r}"
    sig_payload = json.dumps({
        "model": vs_cfg.get("model", "omnivoice"),
        "voice": vs_cfg.get("voice", "default"),
        "language": vs_cfg.get("language", "en"),
        "seed": vs_cfg.get("seed", 42),
        "speed": vs_cfg.get("speed", 1.0),
        "denoise": vs_cfg.get("denoise", True),
        "num_step": vs_cfg.get("num_step", 16),
        "text": text,
    }, sort_keys=True)
    digest = hashlib.sha256(sig_payload.encode("utf-8")).hexdigest()[:16]
    clean_wav = cache_dir / f"{digest}.wav"
    if clean_wav.exists() and clean_wav.stat().st_size > 2000:
        return clean_wav

    raw_wav = cache_dir / f"{digest}_raw.wav"
    payload = {
        "model": vs_cfg.get("model", "omnivoice"),
        "voice": vs_cfg.get("voice", "default"),
        "language": vs_cfg.get("language", "en"),
        "input": text,
        "response_format": "wav",
        "seed": vs_cfg.get("seed", 42),
        "denoise": vs_cfg.get("denoise", True),
        "speed": vs_cfg.get("speed", 1.0),
    }
    if vs_cfg.get("num_step"):
        payload["num_step"] = vs_cfg["num_step"]

    resp = None
    for attempt in range(1, 4):
        try:
            resp = requests.post(f"{vs_url}/v1/audio/speech", json=payload, timeout=120)
            resp.raise_for_status()
            break
        except Exception as exc:
            if attempt == 3:
                raise
            print(f"[voice] Retry {attempt}/3 after transient error: {exc}")
            time.sleep(3)
    raw_wav.write_bytes(resp.content)

    run_cmd([
        "ffmpeg", "-y", "-i", str(raw_wav),
        "-af", (
            "silenceremove=start_periods=1:start_duration=0.05:start_threshold=-45dB,"
            "areverse,"
            "silenceremove=start_periods=1:start_duration=0.08:start_threshold=-45dB,"
            "areverse,"
            "apad=pad_dur=0.06,"
            f"aresample={sample_rate}"
        ),
        "-ac", "2", "-c:a", "pcm_s16le",
        str(clean_wav),
    ])
    raw_wav.unlink(missing_ok=True)
    return clean_wav


def write_srt_from_segments(segments: List[Dict[str, Any]], srt_path: Path) -> None:
    blocks: List[str] = []
    idx = 1
    for seg in segments:
        txt = re.sub(r"\s+", " ", str(seg.get("text", "")).strip())
        if not txt:
            continue
        start = float(seg["start"])
        end = float(seg["end"])
        for cue_start, cue_end, wrapped in split_subtitle_segment(start, end, txt, max_chars=56):
            blocks.append(f"{idx}\n{format_srt_ts(cue_start)} --> {format_srt_ts(cue_end)}\n{wrapped}\n")
            idx += 1
    srt_path.write_text("\n".join(blocks), encoding="utf-8")


def transcribe_and_srt(
    audio_path: Path,
    srt_path: Path,
    vs_url: str,
    language: str,
    build_dir: Path,
    fallback_beats: List[Dict[str, Any]] | None = None,
    fallback_segments: List[Dict[str, Any]] | None = None,
    skip_whisper: bool = False,
) -> List[Dict[str, Any]]:
    if not skip_whisper:
        try:
            # Transcode to lightweight 16kHz mono MP3 so 20-min audio uploads fast (~9 MB vs ~230 MB WAV)
            mp3_upload = build_dir / "narration_for_whisper.mp3"
            run_cmd([
                "ffmpeg", "-y", "-i", str(audio_path),
                "-ac", "1", "-ar", "16000", "-b:a", "64k",
                str(mp3_upload),
            ])
            with open(mp3_upload, "rb") as af:
                tr = requests.post(
                    f"{vs_url}/transcribe",
                    files={"audio": (mp3_upload.name, af, "audio/mpeg")},
                    data={"language": language, "mode": "accurate"},
                    timeout=600,
                )
            if tr.status_code == 200:
                tdata = tr.json()
                (build_dir / "transcript.json").write_text(json.dumps(tdata, indent=2, ensure_ascii=False), encoding="utf-8")
                segs = tdata.get("segments") or []
                if segs:
                    write_srt_from_segments(segs, srt_path)
                    print(f"[voice] Whisper /transcribe SRT generated ({len(segs)} segments)")
                    return segs
        except Exception as exc:
            print(f"[voice] /transcribe fallback triggered: {exc}")

    if fallback_segments:
        write_srt_from_segments(fallback_segments, srt_path)
        print(f"[voice] Subchunk-aligned offline SRT generated ({len(fallback_segments)} segments)")
        return fallback_segments

    if fallback_beats:
        fallback_segs = [
            {"start": b["start_sec"], "end": b["start_sec"] + max(0.5, b["speech_dur"]), "text": b["text"]}
            for b in fallback_beats if b.get("text")
        ]
        write_srt_from_segments(fallback_segs, srt_path)
        print(f"[voice] Beat-aligned SRT generated ({len(fallback_segs)} segments)")
        return fallback_segs
    return []


def _beat_sequence_fields(beat: Dict[str, Any]) -> Dict[str, Any]:
    """Extract optional Sequence-First directing metadata from storyboard beat."""
    out: Dict[str, Any] = {}
    lock = beat.get("setting_lock") or ("deep_ocean" if beat.get("zone") == "deep" else None)
    if lock:
        out["setting_lock"] = lock
    for key in (
        "sequence_id",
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
    ):
        if beat.get(key) is not None:
            out[key] = beat[key]
    return out


def align_beats_to_external_voice(
    storyboard: Dict[str, Any],
    ext_dur: float,
    segments: List[Dict[str, Any]],
    fps: int,
) -> List[Dict[str, Any]]:
    beats = storyboard["beats"]
    # Estimate speech time share per beat by word count + silent beat fixed durations
    fixed_silent = sum(float(b.get("silent_duration", 4.0)) for b in beats if not (b.get("text") or "").strip())
    avail_speech = max(5.0, ext_dur - fixed_silent)
    word_counts = [max(1, len((b.get("text") or "").split())) if (b.get("text") or "").strip() else 0 for b in beats]
    total_words = max(1, sum(word_counts))

    timeline_beats: List[Dict[str, Any]] = []
    cursor_sec = 0.0
    for b, wc in zip(beats, word_counts):
        bid = int(b["id"])
        text = (b.get("text") or "").strip()
        if text:
            dur = avail_speech * (wc / total_words)
            speech_dur = max(1.0, dur - 0.15)
            pause_after = 0.15
        else:
            dur = float(b.get("silent_duration", 4.0))
            speech_dur = 0.0
            pause_after = 0.0

        start_frame = int(round(cursor_sec * fps))
        end_sec = cursor_sec + dur
        end_frame = int(round(end_sec * fps))
        duration_frames = max(15, end_frame - start_frame)
        timeline_beats.append({
            "id": bid,
            "scene": b["scene"],
            "text": text,
            "speech_dur": round(speech_dur, 4),
            "pause_after": round(pause_after, 4),
            "start_sec": round(cursor_sec, 4),
            "end_sec": round(end_sec, 4),
            "duration_sec": round(dur, 4),
            "start_frame": start_frame,
            "duration_frames": duration_frames,
            "sfx": b.get("sfx"),
            "props": b.get("props", {}),
            **_beat_sequence_fields(b),
        })
        cursor_sec = end_sec
    return timeline_beats


def list_voicestudio_voices(vs_url: str) -> None:
    health = requests.get(f"{vs_url}/health", timeout=10).json()
    print("VoiceStudio:", health)
    models = requests.get(f"{vs_url}/models", timeout=10).json()
    print("\nInstalled TTS Models:")
    for m in models.get("models", []):
        if m.get("installed") and m.get("role") == "TTS":
            print(f"  - {m['repo_id']} | engines={m.get('engines')}")
    voices = requests.get(f"{vs_url}/v1/audio/voices", timeout=10).json()
    print("\nCustom Profiles:")
    for v in voices.get("voices", []):
        if v.get("type") != "openai_alias":
            print(f"  - id={v['voice_id']} | name={v['name']} | lang={v.get('language')}")


def compute_editorial_pause(
    beat: Dict[str, Any],
    next_beat: Optional[Dict[str, Any]],
    idx_b: int,
    total_beats: int,
    pacing_mode: str = "standard",
) -> float:
    """Compute content-driven human breathing pause after a beat so narration avoids monotonous AI pacing."""
    text = (beat.get("text") or "").strip()
    bid = int(beat["id"])
    base = float(beat.get("pause_after", 0.35))

    if pacing_mode == "sleep":
        if idx_b == total_beats - 1:
            return max(base, 1.80)
        if next_beat and next_beat.get("scene") in ("ChapterCardScene", "DocumentaryTitleCard"):
            return max(base, 1.55)
        if text.endswith(("?", "—", "...")):
            return max(base, 1.15)
        return max(base, 0.85 + (bid % 4) * 0.10)

    if pacing_mode == "reflective":
        if idx_b == total_beats - 1:
            return max(base, 1.50)
        if next_beat and next_beat.get("scene") in ("ChapterCardScene", "DocumentaryTitleCard"):
            return max(base, 1.30)
        if text.endswith(("?", "—")):
            return max(base, 1.05)
        return max(base, 0.72 + (bid % 4) * 0.08)

    if idx_b == total_beats - 1:
        return max(base, 1.20)
    if next_beat and next_beat.get("silence_drop"):
        return max(base, 0.65)
    if beat.get("hook_montage"):
        return min(base, 0.22)
    if next_beat and next_beat.get("scene") in ("ChapterCardScene", "DocumentaryTitleCard"):
        return max(base, 1.05)
    if next_beat and (
        next_beat.get("scene") not in ("NaturalStockScene", "MoodyStockScene")
        or beat.get("sfx") in ("bass_drop", "sub_boom")
    ):
        return max(base, 0.80)
    if text.endswith("?") or text.endswith("—"):
        return max(base, 0.85)
    if idx_b < 4:
        return max(base, 0.38 + (bid % 2) * 0.06)
    if idx_b % 6 == 5:
        return max(base, 0.95 + (bid % 3) * 0.08)
    # Organic variation 0.48s - 0.68s between standard narrative beats
    return max(base, 0.48 + (bid % 5) * 0.05)


def slice_master_to_beat_clips(
    master_wav: Path,
    timeline_beats: List[Dict[str, Any]],
    out_dir: Path,
) -> int:
    """Slice mastered narration WAV into individual clean per-beat clips with 12ms micro-fades for CapCut."""
    import time
    ensure_dirs(out_dir)
    valid_names = {f"beat_{int(b['id']):03d}.wav" for b in timeline_beats if float(b.get("speech_dur", 0.0)) > 0.1 and (b.get("text") or "").strip()}
    for old in out_dir.glob("beat_*.wav"):
        if old.name not in valid_names:
            try:
                old.unlink(missing_ok=True)
            except PermissionError:
                pass

    with wave.open(str(master_wav), "rb") as wf:
        n_ch = wf.getnchannels()
        sampwidth = wf.getsampwidth()
        sr = wf.getframerate()
        n_frames = wf.getnframes()
        raw_bytes = wf.readframes(n_frames)

    if sampwidth != 2:
        raise RuntimeError(f"Expected 16-bit PCM WAV, got {sampwidth * 8}-bit")

    samples = array.array("h")
    samples.frombytes(raw_bytes)

    fade_in_n = int(0.012 * sr)
    fade_out_n = int(0.015 * sr)
    count = 0

    for beat in timeline_beats:
        speech_dur = float(beat.get("speech_dur", 0.0))
        if speech_dur <= 0.1 or not (beat.get("text") or "").strip():
            beat["audio_clip"] = None
            continue

        start_f = max(0, min(n_frames - 1, int(round(float(beat["start_sec"]) * sr))))
        end_f = max(start_f + 1, min(n_frames, int(round((float(beat["start_sec"]) + speech_dur) * sr))))
        slice_arr = array.array("h", samples[start_f * n_ch : end_f * n_ch])
        slice_frames = len(slice_arr) // n_ch

        fi = min(fade_in_n, slice_frames // 4)
        fo = min(fade_out_n, slice_frames // 4)
        for i in range(fi):
            gain = i / float(max(1, fi))
            for ch in range(n_ch):
                idx = i * n_ch + ch
                slice_arr[idx] = int(slice_arr[idx] * gain)
        for i in range(fo):
            gain = i / float(max(1, fo))
            frame_i = slice_frames - 1 - i
            for ch in range(n_ch):
                idx = frame_i * n_ch + ch
                slice_arr[idx] = int(slice_arr[idx] * gain)

        out_wav = out_dir / f"beat_{int(beat['id']):03d}.wav"
        wrote = False
        for _ in range(3):
            try:
                with wave.open(str(out_wav), "wb") as owf:
                    owf.setnchannels(n_ch)
                    owf.setsampwidth(sampwidth)
                    owf.setframerate(sr)
                    owf.writeframes(slice_arr.tobytes())
                wrote = True
                break
            except PermissionError:
                time.sleep(0.35)
        if not wrote and not out_wav.exists():
            raise PermissionError(f"Unable to write {out_wav} (locked by another process)")

        beat["audio_clip"] = str(out_wav.resolve())
        count += 1
    return count


def _natural_sort_key(path: Path) -> List[Any]:
    return [int(tok) if tok.isdigit() else tok.lower() for tok in re.split(r"(\d+)", path.name)]


def _check_vs_online(vs_url: str) -> bool:
    try:
        requests.get(f"{vs_url}/health", timeout=3).json()
        return True
    except Exception:
        return False


def _normalize_audio_wav(src_path: Path, out_wav: Path, sr: int) -> float:
    run_cmd([
        "ffmpeg", "-y", "-i", str(src_path),
        "-af", f"loudnorm=I=-15:TP=-3.0:LRA=9,aresample=192000,alimiter=limit=0.74:attack=5:release=50:level=disabled,aresample={sr}",
        "-ac", "2", "-c:a", "pcm_s16le",
        str(out_wav),
    ])
    return ffprobe_duration(out_wav)


def _concat_and_normalize_parts(part_files: List[Path], out_wav: Path, sr: int) -> float:
    inputs: List[str] = []
    chains: List[str] = []
    concat_refs: List[str] = []
    for idx, pf in enumerate(part_files):
        inputs.extend(["-i", str(pf)])
        chains.append(f"[{idx}:a]aresample={sr},aformat=sample_fmts=s16:channel_layouts=stereo[p{idx}]")
        concat_refs.append(f"[p{idx}]")
    chains.append(
        f"{''.join(concat_refs)}concat=n={len(part_files)}:v=0:a=1,"
        f"loudnorm=I=-15:TP=-3.0:LRA=9,aresample=192000,alimiter=limit=0.74:attack=5:release=50:level=disabled,aresample={sr}[out]"
    )
    run_cmd([
        "ffmpeg", "-y", *inputs,
        "-filter_complex", ";".join(chains),
        "-map", "[out]",
        "-ac", "2", "-c:a", "pcm_s16le",
        str(out_wav),
    ])
    return ffprobe_duration(out_wav)


def _detect_silences(wav_path: Path, noise_db: str = "-34dB", min_silence: float = 0.18) -> List[float]:
    proc = subprocess.run(
        ["ffmpeg", "-i", str(wav_path), "-af", f"silencedetect=noise={noise_db}:d={min_silence}", "-f", "null", "-"],
        capture_output=True, text=True, check=False,
    )
    mids: List[float] = []
    for m in re.finditer(r"silence_end:\s*([0-9.]+)\s*\|\s*silence_duration:\s*([0-9.]+)", proc.stderr or ""):
        end_t = float(m.group(1))
        dur_t = float(m.group(2))
        mids.append(max(0.0, end_t - dur_t * 0.5))
    return mids


def _compute_external_cut_points(
    raw_master: Path,
    raw_dur: float,
    spoken_beats: List[Dict[str, Any]],
    segs: List[Dict[str, Any]],
) -> List[tuple[float, float]]:
    n_spoken = len(spoken_beats)
    if n_spoken == 0:
        return []
    if n_spoken == 1:
        return [(0.0, raw_dur)]

    word_counts = [max(1, len((b.get("text") or "").split())) for b in spoken_beats]
    total_words = max(1, sum(word_counts))

    # Build cumulative word-fraction -> time mapping from Whisper segments if valid
    seg_anchors: List[tuple[float, float]] = [(0.0, 0.0)]
    if segs:
        seg_wcs = [max(1, len((s.get("text") or "").split())) for s in segs]
        seg_total = max(1, sum(seg_wcs))
        acc_w = 0
        for s, swc in zip(segs, seg_wcs):
            acc_w += swc
            t_end = min(raw_dur, max(0.0, float(s.get("end", 0.0))))
            if t_end > seg_anchors[-1][1]:
                seg_anchors.append((acc_w / seg_total, t_end))
    if seg_anchors[-1][0] < 1.0:
        seg_anchors.append((1.0, raw_dur))

    def interp_time(frac: float) -> float:
        for i in range(1, len(seg_anchors)):
            f0, t0 = seg_anchors[i - 1]
            f1, t1 = seg_anchors[i]
            if frac <= f1:
                span = max(1e-6, f1 - f0)
                return t0 + (frac - f0) / span * (t1 - t0)
        return raw_dur

    silences = _detect_silences(raw_master)
    targets: List[float] = []
    cum_w = 0
    for idx in range(n_spoken - 1):
        cum_w += word_counts[idx]
        targets.append(interp_time(cum_w / total_words))

    cuts: List[float] = [0.0]
    min_seg = 0.25
    for idx, t_target in enumerate(targets):
        remaining = n_spoken - 1 - idx
        lo = cuts[-1] + min_seg
        hi = raw_dur - remaining * min_seg
        t_clamped = min(hi, max(lo, t_target))
        est_dur = raw_dur * (word_counts[idx] / total_words)
        snap_tol = max(1.4, est_dur * 0.35)
        cands = [s for s in silences if lo <= s <= hi and abs(s - t_clamped) <= snap_tol]
        chosen = min(cands, key=lambda s: abs(s - t_clamped)) if cands else t_clamped
        cuts.append(chosen)
    cuts.append(raw_dur)
    return [(cuts[i], cuts[i + 1]) for i in range(n_spoken)]


def _transcribe_local_faster_whisper(wav_path: Path, language: str = "en", model_name: str = "base") -> List[Dict[str, Any]]:
    """Run offline faster-whisper ASR if installed; gracefully return [] if absent."""
    try:
        from faster_whisper import WhisperModel  # type: ignore
    except ImportError:
        return []
    try:
        model = WhisperModel(model_name, device="cpu", compute_type="int8")
        segments_iter, _ = model.transcribe(str(wav_path), language=language or None, vad_filter=True)
        segs: List[Dict[str, Any]] = []
        for seg in segments_iter:
            txt = (getattr(seg, "text", "") or "").strip()
            if txt:
                segs.append({
                    "start": round(float(seg.start), 4),
                    "end": round(float(seg.end), 4),
                    "text": txt,
                })
        return segs
    except Exception as exc:
        print(f"[voice] faster-whisper offline skipped: {exc}")
        return []


def _ingest_external_voice(
    storyboard: Dict[str, Any],
    external_voice: Optional[Path],
    external_voice_dir: Optional[Path],
    build_dir: Path,
    chunks_dir: Path,
    master_narration: Path,
    srt_path: Path,
    vs_url: str,
    language: str,
    sr: int,
    fps: int,
    use_whisper: bool = True,
    whisper_model: str = "base",
    pacing_mode: str = "standard",
) -> tuple[List[Dict[str, Any]], float, int, Dict[str, Any]]:
    audio_exts = {".wav", ".mp3", ".flac", ".m4a", ".aac", ".ogg"}
    beats_list = storyboard["beats"]
    beats_dir = build_dir / "voice_beats"
    ensure_dirs(beats_dir, chunks_dir)

    voice_dir = external_voice_dir if (external_voice_dir and external_voice_dir.is_dir()) else (
        external_voice if (external_voice and external_voice.is_dir()) else None
    )
    voice_file = external_voice if (external_voice and external_voice.is_file()) else None

    spoken_indices = [idx for idx, b in enumerate(beats_list) if (b.get("text") or "").strip()]
    spoken_beats = [beats_list[i] for i in spoken_indices]
    use_local_fw = bool(use_whisper)

    part_files: List[Path] = []
    if voice_dir:
        part_files = sorted(
            [p for p in voice_dir.iterdir() if p.is_file() and p.suffix.lower() in audio_exts],
            key=_natural_sort_key,
        )
        if not part_files:
            raise FileNotFoundError(f"No audio files found in external voice folder: {voice_dir}")

    beat_wav_map: Dict[int, Path] = {}
    ingest_mode = "external_single_split"
    source_desc = str(voice_file or voice_dir)

    if part_files and len(part_files) in (len(spoken_indices), len(beats_list)):
        ingest_mode = "external_parts_1to1"
        if len(part_files) == len(beats_list):
            pairs = [(idx, part_files[idx]) for idx in spoken_indices]
        else:
            pairs = list(zip(spoken_indices, part_files))
        for idx_b, src_part in pairs:
            bid = int(beats_list[idx_b]["id"])
            out_wav = beats_dir / f"beat_{bid:03d}.wav"
            _normalize_audio_wav(src_part, out_wav, sr)
            beat_wav_map[idx_b] = out_wav
        print(f"[voice] External 1-to-1 voice parts normalized ({len(beat_wav_map)} beat clips) from {voice_dir}")
    else:
        raw_ext_master = chunks_dir / "ext_raw_master.wav"
        if part_files:
            ingest_mode = "external_multipart_resplit"
            raw_dur = _concat_and_normalize_parts(part_files, raw_ext_master, sr)
            print(f"[voice] Concatenated {len(part_files)} external voice parts ({raw_dur:.2f}s) from {voice_dir}")
        elif voice_file:
            raw_dur = _normalize_audio_wav(voice_file, raw_ext_master, sr)
            print(f"[voice] Normalized continuous external voice ({raw_dur:.2f}s): {voice_file}")
        else:
            raise FileNotFoundError("External voice path does not exist")

        segs: List[Dict[str, Any]] = []
        if use_local_fw:
            segs = _transcribe_local_faster_whisper(raw_ext_master, language=language, model_name=whisper_model)
            if segs:
                print(f"[voice] Offline faster-whisper aligned {len(segs)} speech segments")
        ranges = _compute_external_cut_points(raw_ext_master, raw_dur, spoken_beats, segs)
        for idx_b, (cut_s, cut_e) in zip(spoken_indices, ranges):
            bid = int(beats_list[idx_b]["id"])
            out_wav = beats_dir / f"beat_{bid:03d}.wav"
            seg_dur = max(0.10, cut_e - cut_s)
            fade_out_st = max(0.0, seg_dur - 0.015)
            run_cmd([
                "ffmpeg", "-y", "-ss", f"{cut_s:.4f}", "-t", f"{seg_dur:.4f}",
                "-i", str(raw_ext_master),
                "-af", f"afade=t=in:st=0:d=0.015,afade=t=out:st={fade_out_st:.4f}:d=0.015",
                "-ac", "2", "-ar", str(sr), "-c:a", "pcm_s16le",
                str(out_wav),
            ])
            beat_wav_map[idx_b] = out_wav
        raw_ext_master.unlink(missing_ok=True)
        print(f"[voice] Silence-snapped continuous voice into {len(beat_wav_map)} beat clips")

    # Assemble master_narration.wav with human editorial breathing pauses
    timeline_beats: List[Dict[str, Any]] = []
    concat_files: List[Path] = []
    cursor_sec = 0.0

    for idx_b, beat in enumerate(beats_list):
        bid = int(beat["id"])
        text = (beat.get("text") or "").strip()
        next_beat = beats_list[idx_b + 1] if idx_b + 1 < len(beats_list) else None
        pause_after = compute_editorial_pause(beat, next_beat, idx_b, len(beats_list), pacing_mode=pacing_mode)
        beat_wav = beat_wav_map.get(idx_b)

        if beat_wav and beat_wav.exists():
            speech_dur = ffprobe_duration(beat_wav)
            if pacing_mode not in ("sleep", "reflective") and not beat.get("hook_montage") and speech_dur > 8.0:
                pause_after = max(pause_after, round(min(1.45, speech_dur * 0.082), 2))
            concat_files.append(beat_wav)
            total_beat_dur = speech_dur + pause_after
            if pause_after > 0.02:
                sil_path = chunks_dir / f"ext_sil_{bid:03d}.wav"
                make_silence_wav(sil_path, pause_after, sr)
                concat_files.append(sil_path)
            audio_clip_str: Optional[str] = str(beat_wav.resolve())
        else:
            speech_dur = 0.0
            pause_after = 0.0
            total_beat_dur = float(beat.get("silent_duration", 4.0))
            sil_path = chunks_dir / f"ext_sil_{bid:03d}.wav"
            make_silence_wav(sil_path, total_beat_dur, sr)
            concat_files.append(sil_path)
            audio_clip_str = None

        start_frame = int(round(cursor_sec * fps))
        end_sec = cursor_sec + total_beat_dur
        end_frame = int(round(end_sec * fps))
        duration_frames = max(15, end_frame - start_frame)

        timeline_beats.append({
            "id": bid,
            "scene": beat["scene"],
            "text": text,
            "speech_dur": round(speech_dur, 4),
            "pause_after": round(pause_after, 4),
            "start_sec": round(cursor_sec, 4),
            "end_sec": round(end_sec, 4),
            "duration_sec": round(total_beat_dur, 4),
            "start_frame": start_frame,
            "duration_frames": duration_frames,
            "audio_clip": audio_clip_str,
            "sfx": beat.get("sfx"),
            "props": beat.get("props", {}),
            **_beat_sequence_fields(beat),
        })
        cursor_sec = end_sec

    concat_list_file = build_dir / "voice_concat.txt"
    concat_list_file.write_text("\n".join(f"file '{p.resolve().as_posix()}'" for p in concat_files), encoding="utf-8")
    run_cmd([
        "ffmpeg", "-y", "-f", "concat", "-safe", "0",
        "-i", str(concat_list_file),
        "-c:a", "pcm_s16le", str(master_narration),
    ])

    master_dur = ffprobe_duration(master_narration)
    total_frames = int(math.ceil(master_dur * fps))
    final_segs: List[Dict[str, Any]] = []
    if use_local_fw:
        final_segs = _transcribe_local_faster_whisper(master_narration, language=language, model_name=whisper_model)
        if final_segs:
            write_srt_from_segments(final_segs, srt_path)
            print(f"[voice] Offline faster-whisper SRT generated ({len(final_segs)} segments)")
    if not final_segs:
        transcribe_and_srt(
            master_narration, srt_path, vs_url, language, build_dir,
            fallback_beats=timeline_beats, skip_whisper=True,
        )
    voice_meta = {
        "mode": ingest_mode,
        "source": source_desc,
        "parts_count": len(part_files) if part_files else 1,
        "split_clips": len(beat_wav_map),
    }
    return timeline_beats, master_dur, total_frames, voice_meta


def run_voice_and_timing(
    storyboard_path: Path,
    external_voice: Optional[Path] = None,
    external_voice_dir: Optional[Path] = None,
    voice_override: Optional[str] = None,
    model_override: Optional[str] = None,
    speed_override: Optional[float] = None,
    seed_override: Optional[int] = None,
    out_build_dir: Optional[Path] = None,
    out_output_dir: Optional[Path] = None,
    use_whisper: bool = True,
) -> Dict[str, Any]:
    load_env()
    config = load_config()
    vs_cfg = dict(config.get("voicestudio", {}))
    audio_cfg = dict(config.get("audio", {}))
    vs_url = os.environ.get("VOICESTUDIO_URL") or vs_cfg.get("url", "http://localhost:3900")
    whisper_model = str(audio_cfg.get("whisper_model", "base"))
    fps = int(config["video"]["fps"])
    sr = int(audio_cfg["sample_rate"])

    storyboard = json.loads(storyboard_path.read_text(encoding="utf-8"))
    episode_id = storyboard["episode_id"]
    profile = load_genre_profile(storyboard.get("genre"))
    pacing_mode = str(profile.get("pacing_mode", "standard"))
    intro_style_name, _ = resolve_intro_style(storyboard, profile)

    cache_voice = ROOT_DIR / "cache" / "voice"
    build_dir = out_build_dir.resolve() if out_build_dir else (ROOT_DIR / "build")
    chunks_dir = build_dir / "voice_chunks"
    output_dir = out_output_dir.resolve() if out_output_dir else (ROOT_DIR / "output")
    ensure_dirs(cache_voice, build_dir, chunks_dir, output_dir)

    master_narration = build_dir / "narration_master.wav"
    srt_path = output_dir / f"{episode_id}.srt"

    has_ext_file = bool(external_voice and external_voice.exists())
    has_ext_dir = bool(external_voice_dir and external_voice_dir.exists())
    if has_ext_file or has_ext_dir:
        timeline_beats, master_dur, total_frames, voice_meta = _ingest_external_voice(
            storyboard=storyboard,
            external_voice=external_voice,
            external_voice_dir=external_voice_dir,
            build_dir=build_dir,
            chunks_dir=chunks_dir,
            master_narration=master_narration,
            srt_path=srt_path,
            vs_url=vs_url,
            language=vs_cfg.get("language", "en"),
            sr=sr,
            fps=fps,
            use_whisper=use_whisper,
            whisper_model=whisper_model,
            pacing_mode=pacing_mode,
        )
    else:
        raise FileNotFoundError(
            "Voiceover input is required: pass --external-voice <audio_file_or_dir> or --external-voice-dir <dir>. "
            "Local VoiceStudio TTS is disabled in pure-editing mode."
        )

    timeline = {
        "episode_id": episode_id,
        "genre": storyboard.get("genre", "science_nature"),
        "intro_style": intro_style_name,
        "title": storyboard["title"],
        "fps": fps,
        "total_duration_sec": round(master_dur, 4),
        "total_frames": total_frames,
        "narration_wav": str(master_narration),
        "srt_path": str(srt_path),
        "voice_meta": voice_meta,
        "beats": timeline_beats,
    }
    timeline_path = build_dir / "timeline.json"
    timeline_path.write_text(json.dumps(timeline, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[voice] Timeline saved: {master_dur:.2f}s ({total_frames} frames)")
    return timeline


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("storyboard", type=Path)
    parser.add_argument("--external-voice", type=Path, default=None, help="Continuous voice file or folder of voice parts")
    parser.add_argument("--external-voice-dir", type=Path, default=None, help="Folder of voice parts (1-to-1 beats or chapter chunks)")
    parser.add_argument("--no-whisper", action="store_true", help="Disable offline faster-whisper ASR alignment and use word-ratio/silencedetect only")
    parser.add_argument("--out-build-dir", type=Path, default=None, help="Override output build dir (for isolated runs)")
    parser.add_argument("--out-output-dir", type=Path, default=None, help="Override output SRT dir (for isolated runs)")
    args = parser.parse_args()

    run_voice_and_timing(
        args.storyboard,
        external_voice=args.external_voice,
        external_voice_dir=args.external_voice_dir,
        out_build_dir=args.out_build_dir,
        out_output_dir=args.out_output_dir,
        use_whisper=not args.no_whisper,
    )


if __name__ == "__main__":
    main()
