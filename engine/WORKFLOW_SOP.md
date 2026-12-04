# Quy trình Chuẩn v3.0.0 — YouTube Documentary Pure Post-Production Studio (Portable CapCut PC Edition)

Hệ thống hậu kỳ thuần túy chạy đa máy (Windows / macOS): tự động dò thư mục CapCut PC, tự chuẩn hóa & cắt voice bằng `faster-whisper` offline + `silencedetect`, tự quyết định đồ họa Broadcast Remotion, stock miễn phí, Hero ảnh/video Gemini, SFX từ Epidemic Sound MCP và xuất thẳng **Project CapCut PC + file `.srt` sạch** sau 6-Gate QC + soi 100% khung hình.

---

## Bước 0 — Tự động Kiểm tra & Cài đặt trên Máy Mới (`scripts/0_preflight_setup.py`)

- Khi chạy lần đầu trên bất kỳ máy nào, gọi:
  ```powershell
  python scripts/0_preflight_setup.py --json
  ```
- Tự động quét thư mục dự án **CapCut PC** (`CAPCUT_DRAFT_ROOT`, AppData/LocalAppData, JianyingPro, macOS Movies, các ổ D:/E:/F:/CapCut Drafts) và lưu cấu hình máy cục bộ vào `config.local.json`. Nếu cài CapCut ở đường dẫn lạ không quét thấy, hỏi người dùng mở **CapCut → Settings → Save to** rồi lưu bằng `--set-capcut-dir "<path>"`.
- Tự kiểm tra Python (`pycapcut`, `Pillow`, `numpy`, `requests`, `faster_whisper`), `ffmpeg`/`ffprobe`, `Node.js`/`remotion-studio/node_modules`, API key stock (`.env`) và kết nối Epidemic Sound MCP. Nếu thiếu thành phần nào sẽ **hỏi người dùng ngay từ đầu** hoặc tự cài qua `--auto-install`.

---

## Nguyên liệu Đầu vào & Quy tắc Âm thanh Tuyệt đối

1. **Kịch bản gốc (`.txt`):** Giữ nguyên **100%** văn bản của bạn.
2. **Giọng đọc (Voiceover theo kịch bản — không dùng VoiceStudio local):**
   * Nhận 1 file liên mạch hoặc thư mục chia sẵn (`--external-voice <file_or_dir>` / `--external-voice-dir <dir>`).
   * Chuẩn hóa `-15 LUFS / -3.0 dBTP`, dùng **`faster-whisper` offline + FFmpeg `silencedetect`** cắt chính xác giữa các câu (`build/voice_beats/beat_XXX.wav`) và chèn khoảng thở tự nhiên (`>= 6%`).
3. **Nhạc nền (BGM — không gọi Gemini API & không lấy Epidemic Sound):**
   * Chỉ nhận nhạc nền từ bạn (`--bgm <file_or_dir>`) hoặc nhạc tạo thủ công trên web Gemini lưu vào thư mục nhạc.
4. **SFX (Dùng Epidemic Sound MCP làm SFX cho toàn bộ video):**
   * Tải SFX phù hợp từng cảnh vào `episodes/<ep>/sfx/`, truyền `--sfx-dir` để chuẩn hóa toàn bộ hiệu ứng. Tuyệt đối không đặt track Epidemic Sound vào track BGM.
5. **Hình ảnh & Video:**
   * 8 provider miễn phí tích hợp (`LocalCustomProvider` quét cả `episodes/<ep>/assets/` lẫn `assets/stock_custom/`, `Pixabay`, `Pexels`, `NASA`, `Internet Archive`, `Openverse`, `Wikimedia Commons`) + các nguồn stock miễn phí tải được video HD sạch.
   * Tùy chọn **Gemini Ultra/Pro** tạo ảnh Hero (`.png`/`.jpg`) hoặc **video Hero (`.mp4`/`.mov`)** đặt trong `episodes/<ep>/assets/` và khai báo `hero_image` / `hero_video`.
6. **Đầu ra Thuần Edit Video:**
   * Chỉ xuất **Project CapCut PC 8 track** + **1 file `.srt` sạch** rời bật/tắt tùy ý (`add_subtitle_track: false` trong `config.json`). Không render `.mp4` Remotion, không tạo SEO/Thumbnail.

---

## 10 Hồ sơ Chủ đề & Pacing Đồng Bộ (`profiles/*.json`)

- `space_sleep.json`: `pacing_mode: "sleep"`, giữ nguyên cảnh dài tối đa `<= 18s` xuyên suốt từ `2_fetch_stock.py` → `5_export_capcut.py` → `5b_editor_qc.py`, crossfade dịu `0.7s`, khoảng thở `0.85s–1.80s`.
- `stoic_philosophy.json`: `pacing_mode: "reflective"`, `<= 12s`, `0.72s–1.50s` khoảng thở.
- `wildlife_nature.json`, `war_history.json`, `biography_history.json`, `science_nature.json`, `space_cosmos.json`, `history_geopolitics.json`, `finance_economy.json`, `psychology_behavior.json`: 30s Cold-Open Hook chuẩn Broadcast + Sequence-First + Setting-Lock.
