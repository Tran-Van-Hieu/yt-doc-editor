import argparse
import base64
import hashlib
import json
import math
import os
import random
import struct
import wave
from pathlib import Path
from typing import Any, Dict, List

from common import (
    ROOT_DIR,
    ensure_dirs,
    ffprobe_duration,
    load_config,
    load_env,
    load_genre_profile,
    resolve_setting_lock,
    run_cmd,
)


def write_wav_stereo(path: Path, samples_l: List[float], samples_r: List[float], sr: int = 48000) -> None:
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        frames = bytearray()
        for l, r in zip(samples_l, samples_r):
            il = max(-32767, min(32767, int(l * 32767.0)))
            ir = max(-32767, min(32767, int(r * 32767.0)))
            frames.extend(struct.pack("<hh", il, ir))
        wf.writeframes(bytes(frames))


def try_gemini_lyria_music(sr: int) -> Path | None:
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        return None
    try:
        from google import genai  # type: ignore
    except ImportError:
        print("[audio] google-genai SDK not installed; skipping Gemini Lyria and using local score.")
        return None

    prompt = (
        "Minimalist dark investigative documentary background score, subtle felt piano low notes, "
        "warm muted cello sustain in D minor, spacious ambient tension, slow 72 BPM, no drums, "
        "no vocals, clean cinema mix."
    )
    cache_dir = ROOT_DIR / "cache" / "music"
    ensure_dirs(cache_dir)
    key_hash = hashlib.sha256(prompt.encode("utf-8")).hexdigest()[:12]
    cached_mp3 = cache_dir / f"gemini_{key_hash}.mp3"

    if not (cached_mp3.exists() and cached_mp3.stat().st_size > 10_000):
        client = genai.Client(api_key=api_key)
        audio_bytes = None
        for model_id in ("lyria-3.5", "lyria-3-clip-preview"):
            try:
                interaction = client.interactions.create(model=model_id, input=prompt)
                gen_audio = getattr(interaction, "output_audio", None)
                if gen_audio and getattr(gen_audio, "data", None):
                    raw_data = gen_audio.data
                    audio_bytes = base64.b64decode(raw_data) if isinstance(raw_data, str) else raw_data
                    print(f"[audio] Gemini Lyria track generated via {model_id}")
                    break
            except Exception as exc:
                print(f"[audio] Gemini model {model_id} failed: {exc}")
        if not audio_bytes:
            return None
        cached_mp3.write_bytes(audio_bytes)

    return cached_mp3


def find_custom_music(mood: str | None = None, genre: str | None = None, strict: bool = False) -> Path | None:
    music_root = ROOT_DIR / "assets" / "music"
    if not music_root.exists():
        return None
    exts = {".mp3", ".wav", ".flac", ".m4a"}
    if strict and mood:
        cands = [music_root / genre / mood] if genre else []
        cands.append(music_root / mood)
        for d in cands:
            if d.exists():
                files = sorted([p for p in d.iterdir() if p.is_file() and p.suffix.lower() in exts])
                if files:
                    return files[0]
        return None

    search_dirs: List[Path] = []
    if genre and mood:
        search_dirs.append(music_root / genre / mood)
    if genre:
        search_dirs.append(music_root / genre)
    if mood:
        search_dirs.append(music_root / mood)
    search_dirs.append(music_root)
    for m in ("science", "mystery", "hook", "calm"):
        if m != mood:
            search_dirs.append(music_root / m)

    for d in search_dirs:
        if not d.exists():
            continue
        files = sorted([p for p in d.iterdir() if p.is_file() and p.suffix.lower() in exts])
        if files:
            return files[0]
    return None


def fit_track_to_duration(src: Path, out_path: Path, duration_sec: float, sr: int) -> None:
    """Loop shorter tracks seamlessly with 2.5s acrossfade so 30s Gemini Web clips work across 20+ mins."""
    src_dur = ffprobe_duration(src)
    fade_out_st = max(0.0, duration_sec - 2.5)
    if src_dur >= duration_sec:
        run_cmd([
            "ffmpeg", "-y", "-i", str(src),
            "-t", f"{duration_sec:.2f}",
            "-af", f"aresample={sr},loudnorm=I=-20:TP=-2:LRA=9,afade=t=in:st=0:d=1.2,afade=t=out:st={fade_out_st:.2f}:d=2.5",
            "-ac", "2", "-c:a", "pcm_s16le",
            str(out_path),
        ])
        return

    xfade = min(2.5, max(0.5, src_dur * 0.15))
    step = max(2.0, src_dur - xfade)
    repeats = max(2, int(math.ceil(duration_sec / step)) + 1)

    if repeats > 10:
        # Build a 4-copy crossfaded seamless tile first, then loop cleanly to 20+ mins
        tile_path = out_path.with_name("bgm_tile_tmp.wav")
        parts = [f"[0:a][1:a]acrossfade=d={xfade:.2f}:c1=tri:c2=tri[c1]",
                 f"[c1][2:a]acrossfade=d={xfade:.2f}:c1=tri:c2=tri[c2]",
                 f"[c2][3:a]acrossfade=d={xfade:.2f}:c1=tri:c2=tri[tile]"]
        run_cmd([
            "ffmpeg", "-y", "-i", str(src), "-i", str(src), "-i", str(src), "-i", str(src),
            "-filter_complex", ";".join(parts),
            "-map", "[tile]", "-ac", "2", "-ar", str(sr), "-c:a", "pcm_s16le", str(tile_path),
        ])
        run_cmd([
            "ffmpeg", "-y", "-stream_loop", "-1", "-i", str(tile_path),
            "-t", f"{duration_sec:.2f}",
            "-af", f"aresample={sr},loudnorm=I=-20:TP=-2:LRA=9,afade=t=in:st=0:d=1.2,afade=t=out:st={fade_out_st:.2f}:d=2.5",
            "-ac", "2", "-c:a", "pcm_s16le", str(out_path),
        ])
        tile_path.unlink(missing_ok=True)
        return

    inputs = []
    for _ in range(repeats):
        inputs.extend(["-i", str(src)])

    if repeats == 2:
        fc = f"[0:a][1:a]acrossfade=d={xfade:.2f}:c1=tri:c2=tri,aresample={sr},loudnorm=I=-20:TP=-2:LRA=9,afade=t=in:st=0:d=1.2,afade=t=out:st={fade_out_st:.2f}:d=2.5[aout]"
    else:
        parts = [f"[0:a][1:a]acrossfade=d={xfade:.2f}:c1=tri:c2=tri[cf1]"]
        for i in range(2, repeats):
            prev = f"cf{i-1}"
            nxt = "cf_end" if i == repeats - 1 else f"cf{i}"
            parts.append(f"[{prev}][{i}:a]acrossfade=d={xfade:.2f}:c1=tri:c2=tri[{nxt}]")
        parts.append(
            f"[cf_end]aresample={sr},loudnorm=I=-20:TP=-2:LRA=9,afade=t=in:st=0:d=1.2,afade=t=out:st={fade_out_st:.2f}:d=2.5[aout]"
        )
        fc = ";".join(parts)

    run_cmd([
        "ffmpeg", "-y", *inputs,
        "-filter_complex", fc,
        "-map", "[aout]",
        "-t", f"{duration_sec:.2f}",
        "-ac", "2", "-c:a", "pcm_s16le",
        str(out_path),
    ])


def synthesize_mood_loop(mood: str, out_wav: Path, sr: int = 48000) -> Path:
    """Synthesize distinct 16-second musical loop tailored to each documentary mood."""
    loop_sec = 16.0
    n_samples = int(loop_sec * sr)
    rng = random.Random({"hook": 11, "mystery": 42, "science": 73, "calm": 99}.get(mood, 42))
    two_pi = 2.0 * math.pi

    if mood == "hook":
        # Urgent E-minor low sub-pulse + tight rhythmic plucked motif (88 BPM aesthetic)
        chords = [
            (41.20, [164.81, 196.00, 246.94, 329.63]),  # Em
            (32.70, [130.81, 164.81, 196.00, 246.94]),  # Cmaj7
            (36.71, [146.83, 174.61, 220.00, 293.66]),  # Dm
            (30.87, [123.47, 146.83, 185.00, 246.94]),  # B7sus
        ]
        pulse_hz = 2.0
        step_sec = 0.5
        decay = 2.6
        lp_f = 1350
    elif mood == "science":
        # Curious investigative A-minor / C-major marimba pulse + warm fifth pad
        chords = [
            (55.00, [220.00, 261.63, 329.63, 440.00]),  # Am
            (43.65, [174.61, 220.00, 261.63, 349.23]),  # F
            (65.41, [196.00, 261.63, 329.63, 392.00]),  # C
            (49.00, [196.00, 246.94, 293.66, 392.00]),  # G
        ]
        pulse_hz = 1.0
        step_sec = 0.5
        decay = 3.4
        lp_f = 1450
    elif mood == "calm":
        # Expansive emotional reflection (Fmaj7 - C - G - Am) slow sparse high bell piano
        chords = [
            (43.65, [174.61, 220.00, 261.63, 329.63]),  # Fmaj7
            (65.41, [196.00, 261.63, 329.63, 523.25]),  # C
            (49.00, [196.00, 246.94, 293.66, 392.00]),  # G
            (55.00, [220.00, 261.63, 329.63, 440.00]),  # Am
        ]
        pulse_hz = 0.25
        step_sec = 1.3333
        decay = 1.15
        lp_f = 1150
    else:
        # mystery (default): Deep ocean D-minor felt piano + warm bowed cello sustain
        chords = [
            (73.42, [146.83, 220.00, 261.63, 329.63]),
            (58.27, [116.54, 174.61, 220.00, 293.66]),
            (49.00, [146.83, 174.61, 233.08, 293.66]),
            (55.00, [110.00, 164.81, 220.00, 293.66]),
        ]
        pulse_hz = 0.25
        step_sec = 1.0
        decay = 1.45
        lp_f = 950

    bar_sec = 4.0
    samples_l = [0.0] * n_samples
    samples_r = [0.0] * n_samples
    lp_l = 0.0
    lp_r = 0.0

    for i in range(n_samples):
        t = i / sr
        bar_idx = int(t // bar_sec) % len(chords)
        bar_t = t % bar_sec
        bass_f, notes = chords[bar_idx]

        pad_env = (math.sin(math.pi * min(1.0, bar_t / bar_sec)) ** 0.45) * (
            0.78 + 0.22 * math.sin(two_pi * pulse_hz * t)
        )
        cello_l = (
            math.sin(two_pi * bass_f * t) * 0.28
            + math.sin(two_pi * (bass_f * 2.0) * t + 0.3) * 0.14
            + math.sin(two_pi * (bass_f * 1.498) * t) * 0.10
        ) * pad_env
        cello_r = (
            math.sin(two_pi * (bass_f * 1.002) * t + 0.4) * 0.28
            + math.sin(two_pi * (bass_f * 2.0) * t + 0.8) * 0.14
            + math.sin(two_pi * (bass_f * 1.502) * t) * 0.10
        ) * pad_env

        keys_l = 0.0
        keys_r = 0.0
        n_steps = int(bar_sec / step_sec)
        for step in range(n_steps):
            note_start = step * step_sec
            dt = bar_t - note_start
            if 0.0 <= dt < 2.4:
                nf = notes[step % len(notes)]
                n_env = min(1.0, dt / 0.022) * math.exp(-dt * decay)
                overtone = 0.14 if mood == "science" else 0.22
                tone = (
                    math.sin(two_pi * nf * t) * 0.72
                    + math.sin(two_pi * nf * 2.0 * t) * overtone * math.exp(-dt * 3.0)
                    + math.sin(two_pi * nf * 3.0 * t) * 0.06 * math.exp(-dt * 5.0)
                ) * n_env * 0.23
                pan = -0.35 + 0.70 * (step / max(1, n_steps - 1))
                keys_l += tone * (0.5 * (1.0 - pan))
                keys_r += tone * (0.5 * (1.0 + pan))

        air = (rng.random() * 2.0 - 1.0) * 0.007
        raw_l = cello_l + keys_l + air
        raw_r = cello_r + keys_r + air
        lp_l = lp_l * 0.85 + raw_l * 0.15
        lp_r = lp_r * 0.85 + raw_r * 0.15
        samples_l[i] = lp_l * 1.75
        samples_r[i] = lp_r * 1.75

    raw_loop = out_wav.with_name(f"bgm_loop_{mood}_tmp.wav")
    write_wav_stereo(raw_loop, samples_l, samples_r, sr)
    run_cmd([
        "ffmpeg", "-y", "-i", str(raw_loop),
        "-af", f"lowpass=f={lp_f},aecho=0.8:0.76:75|115:0.30|0.22,loudnorm=I=-20:TP=-2.5:LRA=8",
        "-ac", "2", "-ar", str(sr), "-c:a", "pcm_s16le",
        str(out_wav),
    ])
    raw_loop.unlink(missing_ok=True)
    return out_wav


def derive_act_schedule(tl: Dict[str, Any], total_dur: float, default_mood: str = "mystery") -> List[tuple[float, float, str]]:
    """Map documentary acts from explicit beat moods (if present) or ChapterCardScene boundaries."""
    beats = tl.get("beats", [])
    explicit = [b for b in beats if b.get("mood")]
    if explicit:
        raw_acts: List[tuple[float, float, str]] = []
        for idx, b in enumerate(beats):
            s_t = float(b.get("start_sec", 0.0))
            e_t = float(beats[idx + 1]["start_sec"]) if idx + 1 < len(beats) else total_dur
            m = str(b.get("mood") or (raw_acts[-1][2] if raw_acts else default_mood))
            if raw_acts and raw_acts[-1][2] == m:
                raw_acts[-1] = (raw_acts[-1][0], e_t, m)
            else:
                raw_acts.append((s_t, e_t, m))
        # Merge very brief islands (< 8s) so crossfades remain musical
        merged: List[tuple[float, float, str]] = []
        for seg in raw_acts:
            if merged and (seg[1] - seg[0]) < 8.0:
                merged[-1] = (merged[-1][0], seg[1], merged[-1][2])
            elif merged and (merged[-1][1] - merged[-1][0]) < 8.0:
                merged[-1] = (merged[-1][0], seg[1], seg[2])
            else:
                merged.append(seg)
        return merged or [(0.0, total_dur, default_mood)]

    chapters = [float(b["start_sec"]) for b in beats if b.get("scene") == "ChapterCardScene"]
    if not chapters or total_dur < 180.0:
        return [(0.0, total_dur, default_mood)]

    boundaries = [0.0] + chapters
    calm_start = max(chapters[-1] + 20.0, total_dur - 85.0)
    if calm_start < total_dur - 15.0:
        boundaries.append(calm_start)
    boundaries.append(total_dur)

    palette = ["hook", default_mood, default_mood, "science", "science", default_mood]
    acts: List[tuple[float, float, str]] = []
    for idx in range(len(boundaries) - 1):
        s_t = boundaries[idx]
        e_t = boundaries[idx + 1]
        if e_t - s_t < 4.0 and acts:
            prev_s, _, prev_m = acts[-1]
            acts[-1] = (prev_s, e_t, prev_m)
            continue
        is_last = idx == len(boundaries) - 2
        mood = "calm" if is_last and len(boundaries) > len(chapters) + 1 else palette[min(idx, len(palette) - 1)]
        acts.append((s_t, e_t, mood))
    return acts


def _stitch_crossfade_wavs(wav_files: List[Path], out_wav: Path, xfade: float, sr: int) -> None:
    if len(wav_files) == 1:
        run_cmd(["ffmpeg", "-y", "-i", str(wav_files[0]), "-ac", "2", "-ar", str(sr), "-c:a", "pcm_s16le", str(out_wav)])
        return
    inputs: List[str] = []
    for af in wav_files:
        inputs.extend(["-i", str(af)])
    parts = [f"[0:a][1:a]acrossfade=d={xfade:.2f}:c1=tri:c2=tri[m1]"]
    for idx in range(2, len(wav_files)):
        prev = f"m{idx - 1}"
        nxt = "mend" if idx == len(wav_files) - 1 else f"m{idx}"
        parts.append(f"[{prev}][{idx}:a]acrossfade=d={xfade:.2f}:c1=tri:c2=tri[{nxt}]")
    last_label = "m1" if len(wav_files) == 2 else "mend"
    run_cmd([
        "ffmpeg", "-y", *inputs,
        "-filter_complex", ";".join(parts),
        "-map", f"[{last_label}]",
        "-ac", "2", "-ar", str(sr), "-c:a", "pcm_s16le",
        str(out_wav),
    ])


def _extract_silence_drops(tl: Dict[str, Any]) -> List[tuple[float, float]]:
    drops: List[tuple[float, float]] = []
    for b in tl.get("beats", []):
        if b.get("silence_drop"):
            st = float(b.get("start_sec", 0.0))
            ds = max(0.0, st - 0.65)
            de = st + 0.10
            if de > ds + 0.05:
                drops.append((ds, de))
    return drops


def apply_narration_ducking(
    bgm_raw: Path,
    narration_wav: Path | None,
    out_path: Path,
    duration_sec: float,
    sr: int,
    norm_lufs: float = -20.0,
    ratio: float = 2.8,
    silence_drops: List[tuple[float, float]] | None = None,
) -> None:
    fade_out_st = max(0.0, duration_sec - 2.5)
    drop_filters = "".join(
        f"volume=enable='between(t,{ds:.3f},{de:.3f})':volume=0.015,"
        for ds, de in (silence_drops or [])
    )
    if narration_wav and narration_wav.exists():
        fc = (
            f"[0:a]aresample={sr},loudnorm=I={norm_lufs:.1f}:TP=-2.5:LRA=8[bgm_norm];"
            f"[1:a]aresample={sr}[narr];"
            f"[bgm_norm][narr]sidechaincompress=threshold=0.025:ratio={ratio:.1f}:attack=80:release=650:makeup=1.0,"
            f"{drop_filters}alimiter=limit=0.78,afade=t=in:st=0:d=1.2,afade=t=out:st={fade_out_st:.2f}:d=2.5[aout]"
        )
        run_cmd([
            "ffmpeg", "-y", "-i", str(bgm_raw), "-i", str(narration_wav),
            "-filter_complex", fc, "-map", "[aout]",
            "-t", f"{duration_sec:.2f}",
            "-ac", "2", "-c:a", "pcm_s16le", str(out_path),
        ])
    else:
        run_cmd([
            "ffmpeg", "-y", "-i", str(bgm_raw),
            "-af", f"aresample={sr},loudnorm=I={norm_lufs:.1f}:TP=-2.5:LRA=8,{drop_filters}alimiter=limit=0.78,afade=t=in:st=0:d=1.2,afade=t=out:st={fade_out_st:.2f}:d=2.5",
            "-t", f"{duration_sec:.2f}",
            "-ac", "2", "-c:a", "pcm_s16le", str(out_path),
        ])


def _resolve_user_bgm(bgm_path: Path | None, mood: str | None = None, act_idx: int = 0) -> Path | None:
    if not bgm_path or not bgm_path.exists():
        return None
    exts = {".mp3", ".wav", ".flac", ".m4a", ".aac", ".ogg"}
    if bgm_path.is_file():
        return bgm_path
    files = sorted([p for p in bgm_path.iterdir() if p.is_file() and p.suffix.lower() in exts and p.stat().st_size > 1024])
    if not files:
        return None
    if mood:
        mood_l = mood.lower()
        matched = [p for p in files if mood_l in p.stem.lower()]
        if matched:
            return matched[act_idx % len(matched)]
    return files[act_idx % len(files)]


def synthesize_dark_ambient(
    out_path: Path,
    duration_sec: float,
    sr: int = 48000,
    mood: str | None = None,
    timeline: Dict[str, Any] | None = None,
    bgm_path: Path | None = None,
) -> None:
    load_env()
    tl = timeline or {}
    profile = load_genre_profile(tl.get("genre"))
    genre = profile.get("genre", "science_nature")
    default_mood = profile.get("default_mood", "mystery")
    narr_wav = Path(tl["narration_wav"]) if tl.get("narration_wav") else None
    drops = _extract_silence_drops(tl)

    if mood:
        user_track = _resolve_user_bgm(bgm_path, mood=mood, act_idx=0)
        custom = user_track or find_custom_music(mood=mood, genre=genre, strict=False)
        raw_bgm = out_path.with_name("bgm_raw_single.wav")
        if custom:
            fit_track_to_duration(custom, raw_bgm, duration_sec, sr)
            label = "User BGM" if user_track else "Custom music"
            print(f"[audio] {label} ({mood}) prepared from {custom}")
        else:
            loop_wav = out_path.with_name(f"bgm_loop_{mood}.wav")
            synthesize_mood_loop(mood, loop_wav, sr)
            fit_track_to_duration(loop_wav, raw_bgm, duration_sec, sr)
            loop_wav.unlink(missing_ok=True)
        apply_narration_ducking(raw_bgm, narr_wav, out_path, duration_sec, sr, silence_drops=drops)
        raw_bgm.unlink(missing_ok=True)
        return

    acts = derive_act_schedule(tl, duration_sec, default_mood=default_mood)
    if len(acts) == 1:
        user_track = _resolve_user_bgm(bgm_path, mood=acts[0][2], act_idx=0)
        custom = user_track or find_custom_music(mood=acts[0][2], genre=genre, strict=False)
        raw_bgm = out_path.with_name("bgm_raw_single.wav")
        if custom:
            fit_track_to_duration(custom, raw_bgm, duration_sec, sr)
            if user_track:
                print(f"[audio] User BGM prepared from {user_track}")
        else:
            loop_wav = out_path.with_name(f"bgm_loop_{acts[0][2]}.wav")
            synthesize_mood_loop(acts[0][2], loop_wav, sr)
            fit_track_to_duration(loop_wav, raw_bgm, duration_sec, sr)
            loop_wav.unlink(missing_ok=True)
        apply_narration_ducking(raw_bgm, narr_wav, out_path, duration_sec, sr, silence_drops=drops)
        raw_bgm.unlink(missing_ok=True)
        return

    # Multi-Act Score: build each act cleanly and crossfade 3.0s at transitions
    xfade = 3.0
    act_files: List[Path] = []
    temp_loops: Dict[str, Path] = {}
    for idx, (s_t, e_t, act_mood) in enumerate(acts):
        seg_dur = (e_t - s_t) + (xfade if idx < len(acts) - 1 else 0.0)
        act_wav = out_path.with_name(f"bgm_act_{idx:02d}_{act_mood}.wav")
        user_track = _resolve_user_bgm(bgm_path, mood=act_mood, act_idx=idx)
        custom = user_track or find_custom_music(mood=act_mood, genre=genre, strict=True)
        src_src = custom
        src_label = f"{'user' if user_track else 'custom'}:{custom.name}" if custom else f"synth:{act_mood}"
        if not src_src:
            if act_mood not in temp_loops:
                lw = out_path.with_name(f"bgm_loop_{act_mood}.wav")
                synthesize_mood_loop(act_mood, lw, sr)
                temp_loops[act_mood] = lw
            src_src = temp_loops[act_mood]
        fit_track_to_duration(src_src, act_wav, seg_dur, sr)
        act_files.append(act_wav)
        print(f"[audio] Act {idx + 1}/{len(acts)} [{act_mood:7}] {s_t:6.1f}s -> {e_t:6.1f}s ({src_label})")

    multi_raw = out_path.with_name("bgm_multi_raw.wav")
    _stitch_crossfade_wavs(act_files, multi_raw, xfade, sr)
    apply_narration_ducking(multi_raw, narr_wav, out_path, duration_sec, sr, silence_drops=drops)
    for p in act_files + list(temp_loops.values()) + [multi_raw]:
        p.unlink(missing_ok=True)
    print(f"[audio] Multi-Act pre-ducked BGM ready ({len(acts)} acts, {duration_sec:.1f}s)")


def synthesize_ambience_loop(amb_name: str, out_wav: Path, sr: int = 48000) -> Path:
    """Synthesize subtle stereo environmental ambience texture matched to sequence setting."""
    custom_dir = ROOT_DIR / "assets" / "ambience"
    if custom_dir.exists():
        for ext in (".wav", ".mp3", ".flac", ".m4a"):
            cand = custom_dir / f"{amb_name}{ext}"
            if cand.exists() and cand.stat().st_size > 10_000:
                run_cmd(["ffmpeg", "-y", "-i", str(cand), "-ac", "2", "-ar", str(sr), "-c:a", "pcm_s16le", str(out_wav)])
                return out_wav

    loop_sec = 12.0
    n_samples = int(loop_sec * sr)
    rng = random.Random(hash(amb_name) & 0xFFFF)
    two_pi = 2.0 * math.pi
    specs = {
        "deep_underwater": (38.0, 260, 0.16, 0.35),
        "ocean_surface": (65.0, 720, 0.28, 0.25),
        "space_drone": (46.0, 340, 0.10, 0.42),
        "lab_hum": (60.0, 420, 0.08, 0.22),
        "historical_room": (55.0, 520, 0.05, 0.18),
        "urban_finance": (72.0, 620, 0.12, 0.20),
    }
    drone_hz, lp_hz, swell_hz, tone_mix = specs.get(amb_name, (48.0, 360, 0.12, 0.30))
    samples_l = [0.0] * n_samples
    samples_r = [0.0] * n_samples
    lp_l = lp_r = 0.0
    for i in range(n_samples):
        t = i / sr
        swell = 0.72 + 0.28 * math.sin(two_pi * swell_hz * t)
        nz_l = (rng.random() * 2.0 - 1.0) * 0.45 * swell
        nz_r = (rng.random() * 2.0 - 1.0) * 0.45 * swell
        lp_l = lp_l * 0.94 + nz_l * 0.06
        lp_r = lp_r * 0.94 + nz_r * 0.06
        hum_l = (math.sin(two_pi * drone_hz * t) * 0.55 + math.sin(two_pi * drone_hz * 1.5 * t) * 0.25) * tone_mix * swell
        hum_r = (math.sin(two_pi * (drone_hz * 1.003) * t) * 0.55 + math.sin(two_pi * drone_hz * 1.503 * t) * 0.25) * tone_mix * swell
        samples_l[i] = lp_l + hum_l
        samples_r[i] = lp_r + hum_r

    raw = out_wav.with_name(f"amb_{amb_name}_raw.wav")
    write_wav_stereo(raw, samples_l, samples_r, sr)
    run_cmd([
        "ffmpeg", "-y", "-i", str(raw),
        "-af", f"highpass=f=28,lowpass=f={lp_hz},aecho=0.8:0.7:55|85:0.25|0.18,loudnorm=I=-32:TP=-8.0:LRA=6",
        "-ac", "2", "-ar", str(sr), "-c:a", "pcm_s16le",
        str(out_wav),
    ])
    raw.unlink(missing_ok=True)
    return out_wav


def synthesize_ambience_bed(out_path: Path, duration_sec: float, sr: int = 48000, timeline: Dict[str, Any] | None = None) -> None:
    """Build sequence-matched stereo ambience track ducked subtly beneath narration."""
    tl = timeline or {}
    profile = load_genre_profile(tl.get("genre"))
    narr_wav = Path(tl["narration_wav"]) if tl.get("narration_wav") else None
    beats = tl.get("beats", [])

    raw_runs: List[tuple[float, float, str]] = []
    for idx, b in enumerate(beats):
        s_t = float(b.get("start_sec", 0.0))
        e_t = float(beats[idx + 1]["start_sec"]) if idx + 1 < len(beats) else duration_sec
        lock = resolve_setting_lock(profile, b.get("setting_lock"))
        amb = str(b.get("ambience") or lock["ambience"])
        if raw_runs and raw_runs[-1][2] == amb:
            raw_runs[-1] = (raw_runs[-1][0], e_t, amb)
        else:
            raw_runs.append((s_t, e_t, amb))

    runs: List[tuple[float, float, str]] = []
    for seg in raw_runs:
        if runs and (seg[1] - seg[0]) < 8.0:
            runs[-1] = (runs[-1][0], seg[1], runs[-1][2])
        elif runs and (runs[-1][1] - runs[-1][0]) < 8.0:
            runs[-1] = (runs[-1][0], seg[1], seg[2])
        else:
            runs.append(seg)
    if not runs:
        runs = [(0.0, duration_sec, profile.get("default_ambience", "deep_underwater"))]

    xfade = 2.5
    seg_files: List[Path] = []
    loop_cache: Dict[str, Path] = {}
    for idx, (s_t, e_t, amb_name) in enumerate(runs):
        seg_dur = max(3.0, (e_t - s_t) + (xfade if idx < len(runs) - 1 else 0.0))
        if amb_name not in loop_cache:
            lp = out_path.with_name(f"amb_loop_{amb_name}.wav")
            synthesize_ambience_loop(amb_name, lp, sr)
            loop_cache[amb_name] = lp
        seg_wav = out_path.with_name(f"amb_seg_{idx:02d}_{amb_name}.wav")
        fit_track_to_duration(loop_cache[amb_name], seg_wav, seg_dur, sr)
        seg_files.append(seg_wav)
        print(f"[audio] Ambience {idx + 1}/{len(runs)} [{amb_name:15}] {s_t:6.1f}s -> {e_t:6.1f}s")

    amb_raw = out_path.with_name("amb_multi_raw.wav")
    _stitch_crossfade_wavs(seg_files, amb_raw, xfade, sr)
    apply_narration_ducking(
        amb_raw, narr_wav, out_path, duration_sec, sr,
        norm_lufs=-31.0, ratio=2.0, silence_drops=_extract_silence_drops(tl),
    )
    for p in seg_files + list(loop_cache.values()) + [amb_raw]:
        p.unlink(missing_ok=True)
    print(f"[audio] Ambience bed ready ({len(runs)} environments, {duration_sec:.1f}s)")


def synthesize_sfx_pack(sfx_dir: Path, sr: int = 48000, custom_sfx_dir: Path | None = None) -> None:
    ensure_dirs(sfx_dir)
    two_pi = 2.0 * math.pi
    rng = random.Random(77)

    # 1. ui_tick.wav
    n = int(0.16 * sr)
    l = []
    for i in range(n):
        t = i / sr
        env = math.exp(-t * 46.0)
        sig = (math.sin(two_pi * 620 * t) * 0.4 + math.sin(two_pi * 240 * t) * 0.6) * env
        l.append(sig * 0.55)
    write_wav_stereo(sfx_dir / "ui_tick.wav", l, l, sr)

    # 2. marker_swipe.wav
    n = int(0.45 * sr)
    raw_swipe = sfx_dir / "marker_swipe_raw.wav"
    lp = 0.0
    l = []
    for i in range(n):
        t = i / sr
        env = math.sin(math.pi * (t / 0.45)) ** 1.4
        nz = (rng.random() * 2.0 - 1.0)
        lp = lp * 0.78 + nz * 0.22
        l.append(lp * env * 0.55)
    write_wav_stereo(raw_swipe, l, l, sr)
    run_cmd([
        "ffmpeg", "-y", "-i", str(raw_swipe),
        "-af", "bandpass=f=1250:width_type=h:w=800,volume=1.2",
        "-ac", "2", "-c:a", "pcm_s16le", str(sfx_dir / "marker_swipe.wav"),
    ])
    raw_swipe.unlink(missing_ok=True)

    # 3. bass_drop.wav
    n = int(1.5 * sr)
    l = []
    phase = 0.0
    for i in range(n):
        t = i / sr
        freq = 36.0 + 74.0 * math.exp(-t * 4.5)
        phase += two_pi * freq / sr
        env = min(1.0, t / 0.015) * math.exp(-t * 2.2)
        l.append(math.sin(phase) * env * 0.8)
    write_wav_stereo(sfx_dir / "bass_drop.wav", l, l, sr)

    # 4. sub_boom.wav
    n = int(2.6 * sr)
    raw_boom = sfx_dir / "sub_boom_raw.wav"
    l = []
    phase = 0.0
    for i in range(n):
        t = i / sr
        freq = 34.0 + 52.0 * math.exp(-t * 6.0)
        phase += two_pi * freq / sr
        env = min(1.0, t / 0.02) * math.exp(-t * 1.45)
        punch = (rng.random() * 2.0 - 1.0) * math.exp(-t * 28.0) * 0.22
        l.append((math.sin(phase) * 0.85 + punch) * env)
    write_wav_stereo(raw_boom, l, l, sr)
    run_cmd([
        "ffmpeg", "-y", "-i", str(raw_boom),
        "-af", "lowpass=f=220,aecho=0.8:0.7:45|75:0.3|0.2",
        "-ac", "2", "-c:a", "pcm_s16le", str(sfx_dir / "sub_boom.wav"),
    ])
    raw_boom.unlink(missing_ok=True)

    # 5. typewriter.wav
    n = int(0.85 * sr)
    raw_tw = sfx_dir / "typewriter_raw.wav"
    l = [0.0] * n
    for tt in [0.04, 0.14, 0.23, 0.35, 0.46, 0.59]:
        start_i = int(tt * sr)
        for k in range(int(0.045 * sr)):
            idx = start_i + k
            if idx >= n:
                break
            dt = k / sr
            env = math.exp(-dt * 115.0)
            click = ((rng.random() * 2.0 - 1.0) * 0.55 + math.sin(two_pi * 2400 * dt) * 0.30 + math.sin(two_pi * 920 * dt) * 0.25) * env * 0.72
            l[idx] += click
    write_wav_stereo(raw_tw, l, l, sr)
    run_cmd([
        "ffmpeg", "-y", "-i", str(raw_tw),
        "-af", "highpass=f=600,lowpass=f=4800,volume=1.1",
        "-ac", "2", "-c:a", "pcm_s16le", str(sfx_dir / "typewriter.wav"),
    ])
    raw_tw.unlink(missing_ok=True)

    # 6. shutter.wav
    n = int(0.32 * sr)
    raw_sh = sfx_dir / "shutter_raw.wav"
    l = [0.0] * n
    for tt, amp in [(0.01, 0.85), (0.075, 0.55)]:
        start_i = int(tt * sr)
        for k in range(int(0.06 * sr)):
            idx = start_i + k
            if idx >= n:
                break
            dt = k / sr
            env = math.exp(-dt * 85.0)
            body = ((rng.random() * 2.0 - 1.0) * 0.5 + math.sin(two_pi * 380 * dt) * 0.45 + math.sin(two_pi * 1650 * dt) * 0.25) * env * amp
            l[idx] += body
    write_wav_stereo(raw_sh, l, l, sr)
    run_cmd([
        "ffmpeg", "-y", "-i", str(raw_sh),
        "-af", "bandpass=f=1100:width_type=h:w=1800,volume=1.1",
        "-ac", "2", "-c:a", "pcm_s16le", str(sfx_dir / "shutter.wav"),
    ])
    raw_sh.unlink(missing_ok=True)

    # 7. riser.wav (2.8s rising tension sweep + filtered noise swell)
    n = int(2.8 * sr)
    raw_rs = sfx_dir / "riser_raw.wav"
    l = []
    phase = 0.0
    lp = 0.0
    for i in range(n):
        t = i / sr
        prog = t / 2.8
        freq = 48.0 * (2.0 ** (2.6 * (prog ** 1.4)))
        phase += two_pi * freq / sr
        env = (prog ** 1.8) * (1.0 - max(0.0, (t - 2.68) / 0.12))
        nz = (rng.random() * 2.0 - 1.0)
        lp = lp * (0.95 - 0.55 * prog) + nz * (0.05 + 0.55 * prog)
        sig = (math.sin(phase) * 0.55 + lp * 0.65) * env * 0.72
        l.append(sig)
    write_wav_stereo(raw_rs, l, l, sr)
    run_cmd([
        "ffmpeg", "-y", "-i", str(raw_rs),
        "-af", "highpass=f=36,aecho=0.8:0.75:60|95:0.25|0.18,alimiter=limit=0.68",
        "-ac", "2", "-c:a", "pcm_s16le", str(sfx_dir / "riser.wav"),
    ])
    raw_rs.unlink(missing_ok=True)

    # 8. impact_hit.wav (1.1s punchy cinematic low-mid slam + sub tail)
    n = int(1.1 * sr)
    raw_imp = sfx_dir / "impact_raw.wav"
    l = []
    phase = 0.0
    for i in range(n):
        t = i / sr
        freq = 38.0 + 135.0 * math.exp(-t * 14.0)
        phase += two_pi * freq / sr
        env = min(1.0, t / 0.004) * math.exp(-t * 3.1)
        snap = (rng.random() * 2.0 - 1.0) * math.exp(-t * 36.0) * 0.45
        l.append((math.sin(phase) * 0.75 + snap) * env * 0.78)
    write_wav_stereo(raw_imp, l, l, sr)
    run_cmd([
        "ffmpeg", "-y", "-i", str(raw_imp),
        "-af", "lowpass=f=2400,aecho=0.8:0.7:35|70:0.25|0.18,alimiter=limit=0.68",
        "-ac", "2", "-c:a", "pcm_s16le", str(sfx_dir / "impact_hit.wav"),
    ])
    raw_imp.unlink(missing_ok=True)

    # 9. whoosh_fast.wav (0.35s tight montage transition swipe)
    n = int(0.35 * sr)
    raw_wh = sfx_dir / "whoosh_fast_raw.wav"
    l = []
    lp = 0.0
    for i in range(n):
        t = i / sr
        env = math.sin(math.pi * (t / 0.35)) ** 1.15
        nz = (rng.random() * 2.0 - 1.0)
        lp = lp * 0.65 + nz * 0.35
        l.append(lp * env * 0.65)
    write_wav_stereo(raw_wh, l, l, sr)
    run_cmd([
        "ffmpeg", "-y", "-i", str(raw_wh),
        "-af", "bandpass=f=1500:width_type=h:w=1600,alimiter=limit=0.68",
        "-ac", "2", "-c:a", "pcm_s16le", str(sfx_dir / "whoosh_fast.wav"),
    ])
    raw_wh.unlink(missing_ok=True)

    # Ingest user / Epidemic Sound SFX overrides and custom cues (strictly SFX only, never BGM)
    sfx_exts = {".wav", ".mp3", ".flac", ".m4a", ".aac", ".ogg"}
    sfx_sources: List[Path] = []
    default_assets_sfx = ROOT_DIR / "assets" / "sfx"
    if default_assets_sfx.exists() and default_assets_sfx.is_dir():
        sfx_sources.append(default_assets_sfx)
    if custom_sfx_dir and custom_sfx_dir.exists() and custom_sfx_dir.is_dir():
        sfx_sources.append(custom_sfx_dir)
    ingested_sfx = 0
    for src_dir in sfx_sources:
        for p in sorted(src_dir.iterdir(), key=lambda x: x.name.lower()):
            if p.is_file() and p.suffix.lower() in sfx_exts and p.stat().st_size > 512:
                out_wav = sfx_dir / f"{p.stem}.wav"
                run_cmd([
                    "ffmpeg", "-y", "-i", str(p),
                    "-af", f"aresample={sr},loudnorm=I=-16:TP=-2.5:LRA=9,alimiter=limit=0.72",
                    "-ac", "2", "-c:a", "pcm_s16le", str(out_wav),
                ])
                ingested_sfx += 1

    print(f"[audio] SFX pack ready in {sfx_dir} (custom/Epidemic SFX ingested: {ingested_sfx})")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--timeline", type=Path, default=ROOT_DIR / "build" / "timeline.json")
    parser.add_argument("--mood", type=str, default=None)
    parser.add_argument("--bgm", type=Path, default=None, help="Custom BGM file or folder of music tracks (user/Gemini Web)")
    parser.add_argument("--sfx-dir", type=Path, default=None, help="Folder of Epidemic Sound / custom SFX audio cues")
    parser.add_argument("--out-build-dir", type=Path, default=None, help="Override build directory (for isolated runs)")
    args = parser.parse_args()
    cfg = load_config()
    sr = int(cfg["audio"]["sample_rate"])
    tl = json.loads(args.timeline.read_text(encoding="utf-8"))
    dur = float(tl["total_duration_sec"]) + 1.5
    build_dir = args.out_build_dir.resolve() if args.out_build_dir else (ROOT_DIR / "build")
    ensure_dirs(build_dir)
    bgm_resolved = args.bgm.resolve() if args.bgm else None
    sfx_resolved = args.sfx_dir.resolve() if args.sfx_dir else None
    synthesize_dark_ambient(build_dir / "bgm_dark_ambient.wav", dur, sr, mood=args.mood, timeline=tl, bgm_path=bgm_resolved)
    synthesize_ambience_bed(build_dir / "ambience_bed.wav", dur, sr, timeline=tl)
    synthesize_sfx_pack(build_dir / "sfx", sr, custom_sfx_dir=sfx_resolved)


if __name__ == "__main__":
    main()
