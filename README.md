# YouTube Documentary Editor (`yt-doc-editor` v4.0.1)

Self-contained, cross-machine portable Antigravity plugin for autonomous CapCut PC documentary video post-production — now featuring **7 Intro Styles**, **Intro Top-3 4K/1080p Wow Quality Gate**, and a **Minimalist HyperFrames (`hyperframes@0.10.25`) + Remotion** dual-engine graphics pipeline.

## What's New in `v4.0.0`
- **v4.0.1 Long-Form Polish:** Verified end-to-end on a 32.8-minute wildlife documentary (`345` shots): auto-scaled breathing pauses (`>= 6%`) on long beats, 4K video-first intro stage before NASA stills, clean template mtime cache invalidation, and hardened `wildlife_nature` zoo/farm/aquarium filters.
- **7 Intro Styles (`intro_style`):** Choose per episode or profile default across `cold_open_montage`, `in_medias_res`, `mystery_question`, `archival_dossier`, `cinematic_breath`, `philosophical_quote`, and `sleep_drift`.
- **First-3 Intro Stock "Wow" Gate:** Automatically prioritizes native **4K UHD (`3840x2160`)** and strictly rejects `< 1920x1080` sources across `Pixabay`, `Pexels`, `NASA`, and `LocalCustom` for the opening 3 stock shots, verified in QC Gate 6.
- **Upgraded Minimalist HyperFrames Engine:** 6 data-driven HTML+GSAP+Canvas templates (`HyperOrbitalScene`, `HyperMetricScene`, `HyperComparisonScene`, `HyperCurveScene`, `HyperArchivalScene`, `HyperQuoteScene`) built with strict focal minimalism (no excess clutter, `>= 28px` typography, automatic `npx hyperframes check` layout/contrast validation, and clean Remotion fallback on Node `< 22.19`).

## 1-Click Install on Any New Machine (Windows / macOS)

### Option A: From Release ZIP (`yt-doc-editor-v4.0.1.zip`)
1. Unzip `yt-doc-editor-v4.0.1.zip`.
2. Run the 1-click installer inside `yt-doc-editor/`:
   - **Windows:** Double-click **`install.bat`** *(or run `powershell -ExecutionPolicy Bypass -File .\install.ps1`)*.
   - **macOS / Linux:** Run **`bash ./install.sh`**.
3. Restart Antigravity (or start a new conversation) and say:
   > `Kiểm tra máy mới bằng yt-doc-editor`

### Option B: From Git Repository
```bash
git clone https://github.com/Tran-Van-Hieu/yt-doc-editor.git
cd yt-doc-editor
# Windows: .\install.bat   |   macOS/Linux: bash ./install.sh
```

## Pure Video Editing Contract
- **Inputs:** Verbatim `.txt` script + matching continuous/split voiceover + user/Gemini-Web BGM + Epidemic Sound MCP exclusively for SFX + free stock (4K/1080p first-3 intro) & optional Gemini Ultra/Pro images/videos.
- **Outputs:** Native 8-track **CapCut PC Project** + standalone clean **`.srt`** file (no VoiceStudio, no Gemini API BGM, no full `.mp4` final render, no YouTube SEO pack).
