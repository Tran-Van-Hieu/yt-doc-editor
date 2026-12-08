# YouTube Documentary Pure Video Editor Rules (`yt-doc-editor` v4.0.0)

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
     - Check `hyperframes_ready` (`Node >= 22.19` + `hyperframes-studio/node_modules`); if older Node is installed, fall back automatically to Remotion.
     - If **ANY required or helpful piece is missing** (`missing_to_ask_user` or missing optional stock API keys / Epidemic Sound MCP connection), **stop and ask the user upfront** in plain language what is missing and exact steps to supply it.

1. **Pure Video Editing Scope Only:**
   - Keep the user's `.txt` script verbatim — never rewrite narration prose unless fixing an obvious typo with permission.
   - Deliver ONLY an editable **CapCut PC Project** plus a **clean toggleable `.srt` subtitle file** (`add_subtitle_track: false` by default).
   - NEVER generate VoiceStudio TTS, NEVER render a final `.mp4` via Remotion, and NEVER generate YouTube SEO/thumbnail packages.

2. **Autonomous Creative Direction, 7 Intro Styles & Niche Pacing:**
   - Autonomously select an `intro_style` matching the script & genre profile (or respect user override in `storyboard.json["intro_style"]`):
     - `cold_open_montage` (0–5s shock + 5–22s `<4.6s/shot` rapid montage + silence drop -> `sub_boom`),
     - `in_medias_res` (steady dramatic turning-point opening `<= 9.0s/shot`),
     - `mystery_question` (atmospheric opening + minimalist thesis question),
     - `archival_dossier` (archival plates & dossier focus `<= 8.5s/shot`),
     - `cinematic_breath` (sweeping 4K/1080p slow-burn holds with soft transitions `<= 10.0s/shot`),
     - `philosophical_quote` (minimalist timeless quote + austere reflective holds `<= 12.0s/shot`),
     - `sleep_drift` (calm sleep cosmos `8–18s/shot`, `0.7s` soft dissolves, zero shock SFX).
   - Gate 2 only enforces `<4.6s` rapid hook shots when `intro_style == "cold_open_montage"` and `skip_rapid_hook_qc` is false.
   - Enforce Sequence-First + Setting-Lock (zero literal "see-say" cuts violating `setting_lock`).

3. **First-3 Intro Stock Shots = Maximum "Wow" Quality (4K Preferred, Min 1080p):**
   - For the **first 3 stock shots** in every episode (`2_fetch_stock.py`), ALWAYS enforce native source dimensions `>= 1920x1080` and prioritize **4K UHD (`3840x2160`)** awe-inspiring moving footage over static images or low-res clips.
   - Never allow sub-1080p (`720p`/SD) fallback or dull/generic filler on the opening 3 stock shots; verify Gate 6 `[INTRO WOW]` passes with `0` sub-1080p intro stock hits.

4. **Strict Audio Role Separation:**
   - **Voiceover (Required from User):** Accept continuous recording or pre-split folder (`--external-voice` / `--external-voice-dir`). Normalize to `-15 LUFS`, align via offline `faster-whisper` + `silencedetect` into `build/voice_beats/beat_XXX.wav`, and maintain `>= 6%` editorial breathing across CapCut's `narration` track. Never call local VoiceStudio TTS.
   - **BGM (Music):** Use ONLY user-supplied tracks (`--bgm <file_or_dir>`) or user/browser-created Gemini Web music tracks. **NEVER call Gemini API (`lyria`) for music, and NEVER use Epidemic Sound for background music.**
   - **SFX (Sound Effects):** Use **Epidemic Sound MCP EXCLUSIVELY for sound effects (`sfx`)** across the video — download SFX into `episodes/<ep>/sfx/` and pass `--sfx-dir` (never place Epidemic Sound tracks on the BGM track).

5. **Minimalist HyperFrames + Remotion Graphics, 6-Gate QC & 100% Visual Review:**
   - Prefer **Minimalist HyperFrames (`hyperframes-studio/`)** templates (`HyperOrbitalScene`, `HyperMetricScene`, `HyperComparisonScene`, `HyperCurveScene`, `HyperArchivalScene`, `HyperQuoteScene` or `render_engine: "hyperframes"`), keeping frames **ultra-focused and clutter-free**: maximum 1 concise headline + 1 monumental figure/chart/visual subject + `>= 35%` clean negative space + zero excess kickers/footers/micro-text (`>= 28px`). Pass `npx hyperframes check` with `0` layout/contrast errors before rendering. Fall back cleanly to Remotion when Node `< 22.19`.
   - Run `scripts/5b_editor_qc.py` until **ALL 6 GATES PASSED** (`blocked=0`, `lock_err=0`, `wl_err=0`, `chroma_err=0`, `reuse>2x=0`, `drift=0.000s`, top-3 intro stock `>= 1080p`).
   - Inspect **100% of generated contact sheets** (`qc_all_shots_*.png` AND unified `[REM]`/`[HF]` `qc_remotion_showcase_*.png`) with `read_file` and fix any visual or text flaw before reporting completion.
