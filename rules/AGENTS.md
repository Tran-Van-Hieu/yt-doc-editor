# YouTube Documentary Pure Video Editor Rules (`yt-doc-editor` v3.0.0)

Enforce these post-production rules on any Windows or macOS machine:

0. **Cross-Machine Portability, CapCut Auto-Scan & First-Run Onboarding:**
   - **Never hardcode usernames, home directories, or CapCut paths.**
   - Resolve the workspace dynamically in this order:
     1) User's active workspace if it contains `scripts/run_episode.py`,
     2) `YT_DOC_FACTORY_DIR` environment variable,
     3) Existing `~/yt-doc-factory` or `~/.gemini/antigravity/scratch/yt-doc-factory`,
     4) Otherwise initialize a fresh workspace from this plugin's bundled `./engine/` directory (`<plugin_dir>/engine/scripts/0_preflight_setup.py --init-workspace <workspace_dir> --auto-install`).
   - On the first run on a new machine (or whenever environment state is unverified), run `python scripts/0_preflight_setup.py --json` BEFORE editing:
     - `0_preflight_setup.py` automatically scans for CapCut PC (`CAPCUT_DRAFT_ROOT`, `%LOCALAPPDATA%\CapCut\...`, `JianyingPro`, alternate drives `D:/E:/F:`, or macOS `~/Movies/CapCut/...`) and persists it in `config.local.json`.
     - If **ANY required or helpful piece is missing** (`missing_to_ask_user` or missing optional stock API keys / Epidemic Sound MCP connection), **stop and ask the user upfront** in plain language what is missing and exact steps to supply it (e.g., asking for their CapCut Drafts path from CapCut -> Settings -> Save to, permission to install FFmpeg/Node.js, optional free Pixabay/Pexels API keys, or connecting Epidemic Sound MCP).

1. **Pure Video Editing Scope Only:**
   - Keep the user's `.txt` script verbatim — never rewrite narration prose unless fixing an obvious typo with permission.
   - Deliver ONLY an editable **CapCut PC Project** plus a **clean toggleable `.srt` subtitle file** (`add_subtitle_track: false` by default).
   - NEVER generate VoiceStudio TTS, NEVER render a final `.mp4` via Remotion, and NEVER generate YouTube SEO/thumbnail packages.

2. **Autonomous Creative Direction & Adaptive Niche Pacing:**
   - Autonomously design `storyboard.json`, Remotion scenes, Hero assets, SFX cues, and color grades and run straight through CapCut PC export without pausing for intermediate storyboard approval.
   - Match the topic profile in `profiles/`:
     - `space_sleep`: Calm Sleep cosmos (`pacing_mode: "sleep"`, `max_shot_sec: 18.0` honored end-to-end in stock splitting, CapCut export, and QC; `0.7s` gentle transitions; deeper `0.85s–1.80s` breathing gaps; skip aggressive Hook cuts).
     - `stoic_philosophy`: Contemplative Stoic essays (`pacing_mode: "reflective"`, `max_shot_sec: 12.0`, austere classical imagery, `0.72s–1.50s` breathing gaps).
     - `wildlife_nature`, `war_history`, `biography_history`, `science_nature`, `space_cosmos`, `history_geopolitics`, `finance_economy`, `psychology_behavior`: Enforce Broadcast 30s Cold-Open Hook (`0–5s` Shock + `5–22s` Rapid Montage `1.2–2.2s/shot` + `22–32s` `0.65s` Silence Drop -> `sub_boom`).
   - Enforce Sequence-First + Setting-Lock (zero literal "see-say" cuts violating `setting_lock`).

3. **Strict Audio Role Separation:**
   - **Voiceover (Required from User):** Accept continuous recording or pre-split folder (`--external-voice` / `--external-voice-dir`). Normalize to `-15 LUFS`, align via offline `faster-whisper` + `silencedetect` into `build/voice_beats/beat_XXX.wav`, and maintain `>= 6%` editorial breathing across CapCut's `narration` track. Never call local VoiceStudio TTS.
   - **BGM (Music):** Use ONLY user-supplied tracks (`--bgm <file_or_dir>`) or user/browser-created Gemini Web music tracks. **NEVER call Gemini API (`lyria`) for music, and NEVER use Epidemic Sound for background music.**
   - **SFX (Sound Effects):** Use **Epidemic Sound MCP EXCLUSIVELY for sound effects (`sfx`)** across the video — download SFX into `episodes/<ep>/sfx/` and pass `--sfx-dir` (never place Epidemic Sound tracks on the BGM track).

4. **Expanded Royalty-Free Stock & Optional Gemini Ultra/Pro Media:**
   - Source clean 16:9 HD royalty-free footage and archival stills via `LocalCustomProvider` (automatically scanning both `episodes/<ep>/assets/` and `assets/stock_custom/`), `Pixabay`, `Pexels`, `Wikimedia Commons`, `NASA`, `Internet Archive`, `Openverse`, and other accessible free royalty-free video sources. Never zoom/pan real HD stock videos artificially.
   - Optionally leverage the user's **Gemini Ultra/Pro** account (`image-generator` or Gemini Web) to create cohesive Hero images (`.png`/`.jpg`) AND Hero videos (`.mp4`/`.mov`) anchored to `setting_lock` inside `episodes/<ep>/assets/` (`hero_image` / `hero_video`).

5. **Broadcast Remotion, 6-Gate QC & 100%-Shot Visual Self-Review:**
   - Use local `.woff2` typography (`Newsreader`, `Inter`, `JetBrains Mono`), `GENRE_THEMES`, `MotionPrimitives`, paper/film grain overlays, and edge-to-edge editorial layouts.
   - Run `scripts/5b_editor_qc.py` until **ALL 6 GATES PASSED** (`blocked=0`, `lock_err=0`, `wl_err=0`, `chroma_err=0`, `reuse>2x=0`, `drift=0.000s`).
   - Inspect **100% of generated contact sheets** (`qc_all_shots_*.png` AND auto-generated `qc_remotion_showcase_*.png`) with `read_file` and fix every typo, crop, margin, whitespace, chroma, or off-topic flaw before reporting completion.
