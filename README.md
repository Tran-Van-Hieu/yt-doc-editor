# YouTube Documentary Editor (`yt-doc-editor` v3.0.0)

Self-contained, cross-machine portable Antigravity plugin for autonomous CapCut PC documentary video post-production.

## 1-Click Install on Any New Machine (Windows / macOS)

### Option A: From Release ZIP (`yt-doc-editor-v3.0.0.zip`)
1. Unzip `yt-doc-editor-v3.0.0.zip`.
2. Run the 1-click installer inside `yt-doc-editor/`:
   - **Windows:** Double-click **`install.bat`** *(or run `powershell -ExecutionPolicy Bypass -File .\install.ps1`)*.
   - **macOS / Linux:** Run **`bash ./install.sh`**.
3. Restart Antigravity (or start a new conversation) and say:
   > `Kiểm tra máy mới bằng yt-doc-editor`

### Option B: From Git Repository
```bash
git clone <your-repo-url> yt-doc-editor
cd yt-doc-editor
# Windows: .\install.bat   |   macOS/Linux: bash ./install.sh
```

## How Cross-Machine Auto-Setup Works
On the first run on any machine, `engine/scripts/0_preflight_setup.py` automatically:
1. Initializes a clean local workspace (`~/yt-doc-factory` or your active workspace),
2. Auto-detects **CapCut PC Drafts** (`CAPCUT_DRAFT_ROOT`, `%LOCALAPPDATA%\CapCut\...`, `JianyingPro`, alternate drives `D:/E:/F:`, or macOS `~/Movies/CapCut/...`) and saves it to `config.local.json`,
3. Checks FFmpeg, Node.js, Remotion `node_modules`, Python packages (`pycapcut`, `Pillow`, `numpy`, `requests`, `faster-whisper`), optional stock keys, and Epidemic Sound MCP — asking you upfront for anything missing.

## Pure Video Editing Contract
- **Inputs:** Verbatim `.txt` script + matching continuous/split voiceover + user/Gemini-Web BGM + Epidemic Sound MCP exclusively for SFX + free stock & optional Gemini Ultra/Pro images/videos.
- **Outputs:** Native 8-track **CapCut PC Project** + standalone clean **`.srt`** file (no VoiceStudio, no Gemini API BGM, no direct `.mp4` render, no YouTube SEO pack).
