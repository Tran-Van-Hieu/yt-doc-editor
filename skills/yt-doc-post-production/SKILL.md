---
name: yt-doc-post-production
description: Self-contained portable CapCut PC documentary editor skill: auto-discovers CapCut on any Windows/macOS machine, supports 7 Intro Styles, enforces 4K-first / min-1080p Wow quality on the first 3 intro stock shots, pairs minimalist GSAP/Canvas HyperFrames graphics with Remotion fallback, aligns verbatim .txt scripts + continuous/split voiceovers via offline faster-whisper + silencedetect, keeps user/Gemini-Web BGM separate from Epidemic Sound MCP SFX, and delivers an 8-track CapCut draft + clean .srt verified by 6 QC gates and 100% contact-sheet review.
---

# YouTube Documentary Pure Video Editing Playbook (`yt-doc-editor` v4.0.1)

## Phase 0 — Cross-Machine Detection & Preflight Setup (Always Run First on a New Machine)

1. Locate the plugin directory containing this skill (two levels above this `SKILL.md`: `<plugin_dir>/engine/`).
2. Resolve the working `yt-doc-factory` folder dynamically:
   - Check the user's active workspace (`scripts/run_episode.py` present), `$YT_DOC_FACTORY_DIR`, `~/yt-doc-factory`, or `~/.gemini/antigravity/scratch/yt-doc-factory`.
   - If none exists yet on this device, choose `~/yt-doc-factory` (or user's active workspace) and bootstrap it cleanly from the plugin's bundled `./engine/`:
     ```powershell
     python "<plugin_dir>/engine/scripts/0_preflight_setup.py" --init-workspace "<workspace_dir>" --auto-install --json
     ```
3. Inspect the JSON output of `0_preflight_setup.py --json`:
   - Confirm **`capcut.detected`**, **`binaries.ffmpeg` / `node`**, **`binaries.hyperframes_ready`** (`Node >= 22.19` + `hyperframes-studio/node_modules`), **`binaries.remotion_node_modules`**, **`python.packages`** (`pycapcut`, `PIL`, `numpy`, `requests`, `faster_whisper`), and **`env_keys`** (`PIXABAY_API_KEY`, `PEXELS_API_KEY`).
   - Check whether **Epidemic Sound MCP** tools exist in your active tool list.
   - **If `missing_to_ask_user` is non-empty OR important optional tools/keys are missing** (e.g., CapCut installed in an unrecognized folder, FFmpeg/Node absent, optional Pixabay/Pexels keys empty, or Epidemic Sound MCP not connected): **pause setup and ask the user clearly in one concise checklist** before starting production. Persist custom CapCut folder with:
     ```powershell
     python scripts/0_preflight_setup.py --set-capcut-dir "<user_capcut_draft_path>"
     ```

---

## Phase 1 — User Inputs & Strict Audio Roles

- **Script (`.txt`):** Keep the user's wording verbatim inside `episodes/<ep>/storyboard.json`.
- **Voiceover (Required):** Accept `--external-voice <file_or_dir>` or `--external-voice-dir <dir>` (continuous recording OR pre-split chunks). Never invoke VoiceStudio TTS. Offline `faster-whisper` + FFmpeg `silencedetect` aligns and splits beats automatically (pass `--no-whisper` only for synthetic non-speech tests).
- **BGM (Music):** Accept `--bgm <file_or_dir>` (user tracks or Gemini Web browser tracks placed in `episodes/<ep>/bgm/`). **Never call Gemini API (`lyria`) for music, and never place Epidemic Sound tracks on the BGM track.**
- **SFX (Epidemic Sound MCP Exclusively):** Search and download matching SFX across the entire video from **Epidemic Sound MCP** into `episodes/<ep>/sfx/`, then pass `--sfx-dir "episodes/<ep>/sfx"`.

---

## Phase 2 — 7 Intro Styles, Top-3 4K/1080p Intro Stock & Minimalist HyperFrames

1. **Choose `intro_style`** in `storyboard.json["intro_style"]` (or inherit profile default):
   - `cold_open_montage` (0–5s shock + `<4.6s` rapid cuts + `sub_boom`), `in_medias_res`, `mystery_question`, `archival_dossier`, `cinematic_breath`, `philosophical_quote`, `sleep_drift`.
2. **Enforce Top-3 Intro Stock Wow Quality:**
   - `2_fetch_stock.py` automatically marks the **first 3 non-Hero stock shots** as `is_intro_wow=True` (`prefer_4k=True`, `min_width=1920`, `min_height=1080`), preferring 4K streams (`3840x2160`) on Pixabay, Pexels, NASA, and LocalCustom, and probes native dimensions via `ffprobe_dimensions` before accepting.
3. **Minimalist HyperFrames Templates (`hyperframes-studio/templates/`):**
   - Use `HyperOrbitalScene`, `HyperMetricScene`, `HyperComparisonScene`, `HyperCurveScene`, `HyperArchivalScene`, `HyperQuoteScene` (or `"render_engine": "hyperframes"` on legacy scene beats).
   - **Minimalist Design Rule:** Keep every frame razor-focused — max 1 headline + 1 focal number/chart/subject, zero excess clutter, all reading text `>= 28px`, passing `npx hyperframes check` cleanly.
4. **Sourcing & Gemini Heroes:**
   - Exploit free built-in stock providers (`LocalCustomProvider`, `Pixabay`, `Pexels`, `NASA`, `Wikimedia Commons`, `Internet Archive`, `Openverse`) and optionally generate bespoke Gemini Ultra/Pro Hero images/videos in `episodes/<ep>/assets/`.

---

## Phase 3 — Autonomous Build, 6-Gate QC & 100% Visual Review

Run inside `<workspace>`:

```powershell
python scripts/run_episode.py "episodes/<ep>/storyboard.json" `
  --external-voice "<voice_file_or_dir>" `
  --bgm "<bgm_file_or_dir>" `
  --sfx-dir "episodes/<ep>/sfx" `
  --draft-name "<capcut_draft_name>"
```

Verification checklist before replying to the user:
1. Confirm `scripts/5b_editor_qc.py` exits `0` with **ALL 6 GATES PASSED** (`blocked=0`, `lock_err=0`, `wl_err=0`, `chroma_err=0`, `reuse>2x=0`, `drift=0.000s`, top-3 intro stock `>= 1080p`).
2. Inspect **100% of generated pages** of `output/qc_all_shots_<ep_id>_p*.png` AND `output/qc_remotion_showcase_<ep_id>.png` (`[REM]` + `[HF]`) with `read_file`. Fix any flaws and re-verify until spotless.
3. Return ONLY the finished CapCut PC draft path, standalone clean toggleable `<ep_id>.srt` path, timeline report (`production_report.md`), and verified QC summary.
