---
name: yt-doc-post-production
description: Self-contained portable CapCut PC documentary editor skill: auto-discovers CapCut on any Windows/macOS machine, bootstraps dependencies via preflight setup, keeps .txt scripts verbatim, aligns continuous/split user voiceovers with offline faster-whisper + silencedetect, keeps user/Gemini-Web BGM separate from Epidemic Sound MCP SFX, leverages free stock + Gemini Ultra/Pro images/videos, and delivers an autonomously edited 8-track CapCut draft + clean .srt verified by 6 QC gates and 100% contact-sheet review.
---

# YouTube Documentary Pure Video Editing Playbook (`yt-doc-editor` v3.0.0)

## Phase 0 — Cross-Machine Detection & Preflight Setup (Always Run First on a New Machine)

1. Locate the plugin directory containing this skill (two levels above this `SKILL.md`: `<plugin_dir>/engine/`).
2. Resolve the working `yt-doc-factory` folder dynamically:
   - Check the user's active workspace (`scripts/run_episode.py` present), `$YT_DOC_FACTORY_DIR`, `~/yt-doc-factory`, or `~/.gemini/antigravity/scratch/yt-doc-factory`.
   - If none exists yet on this device, choose `~/yt-doc-factory` (or user's active workspace) and bootstrap it cleanly from the plugin's bundled `./engine/`:
     ```powershell
     python "<plugin_dir>/engine/scripts/0_preflight_setup.py" --init-workspace "<workspace_dir>" --auto-install --json
     ```
3. Inspect the JSON output of `0_preflight_setup.py --json`:
   - Confirm **`capcut.detected`**, **`binaries.ffmpeg` / `node`**, **`python.packages`** (`pycapcut`, `PIL`, `numpy`, `requests`, `faster_whisper`), and **`env_keys`** (`PIXABAY_API_KEY`, `PEXELS_API_KEY`).
   - Check whether **Epidemic Sound MCP** tools exist in your active tool list.
   - **If `missing_to_ask_user` is non-empty OR important optional tools/keys are missing** (e.g., CapCut installed in an unrecognized folder, FFmpeg/Node absent, optional Pixabay/Pexels keys empty, or Epidemic Sound MCP not connected): **pause setup and ask the user clearly in one concise checklist** for what is needed before starting production. Once the user supplies a custom CapCut folder, persist it with:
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

## Phase 2 — Autonomous Niche Direction & Sourcing

Autonomously select the matching profile in `<workspace>/profiles/` without asking for intermediate storyboard approval:
- `space_sleep.json` (`pacing_mode: "sleep"`, `max_shot_sec: 18.0`, slow soft dissolves, deep pauses)
- `stoic_philosophy.json` (`pacing_mode: "reflective"`, `max_shot_sec: 12.0`)
- `wildlife_nature.json`, `war_history.json`, `biography_history.json`, `science_nature.json`, `space_cosmos.json`, `history_geopolitics.json`, `finance_economy.json`, `psychology_behavior.json`

Run stock + Hero media sourcing (`2_fetch_stock.py`), exploiting free built-in stock providers (`LocalCustomProvider` scanning both `episodes/<ep>/assets/` and `assets/stock_custom/`, `Pixabay`, `Pexels`, `Wikimedia Commons`, `NASA`, `Internet Archive`, `Openverse`) plus any accessible clean free stock downloads, and optionally generate bespoke Gemini Ultra/Pro **Hero images (`hero_image`) or Hero videos (`hero_video`, `.mp4`/`.mov`)** saved to `episodes/<ep>/assets/`.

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
1. Confirm `scripts/5b_editor_qc.py` exits `0` with **ALL 6 GATES PASSED** (`blocked=0`, `lock_err=0`, `wl_err=0`, `chroma_err=0`, `reuse>2x=0`, `drift=0.000s`).
2. Inspect **100% of generated pages** of `output/qc_all_shots_<ep_id>_p*.png` AND `output/qc_remotion_showcase_<ep_id>.png` with `read_file`. Fix any typos, margin clips, awkward whitespace, chroma halos, overlaps, or off-topic frames and re-verify until completely clean.
3. Return ONLY the finished CapCut PC draft path, standalone clean toggleable `<ep_id>.srt` path, timeline report (`production_report.md`), and verified QC summary — never render a final Remotion `.mp4` and never generate YouTube SEO/thumbnail packages.
