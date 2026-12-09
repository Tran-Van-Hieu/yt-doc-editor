# Quy trình Chuẩn v4.0.1 — YouTube Documentary Pure Post-Production Studio (Portable CapCut PC + Minimalist HyperFrames Edition)

Hệ thống hậu kỳ thuần túy chạy đa máy (Windows / macOS): tự động dò thư mục CapCut PC, tự chuẩn hóa & cắt voice bằng `faster-whisper` offline + `silencedetect`, tự động chọn **1 trong 7 kiểu mở đầu (`intro_style`)**, bắt buộc **3 stock đầu tiên trong Intro đạt chuẩn 4K ưu tiên / tối thiểu Full HD 1080p**, kết hợp đồ họa **Minimalist HyperFrames (`hyperframes@0.10.25`) + Broadcast Remotion**, stock miễn phí, Hero ảnh/video Gemini, SFX từ Epidemic Sound MCP và xuất thẳng **Project CapCut PC + file `.srt` sạch** sau 6-Gate QC + soi 100% khung hình.

---

## Bước 0 — Tự động Kiểm tra & Cài đặt trên Máy Mới (`scripts/0_preflight_setup.py`)

- Khi chạy lần đầu trên bất kỳ máy nào, gọi:
  ```powershell
  python scripts/0_preflight_setup.py --json
  ```
- Tự động quét thư mục dự án **CapCut PC** (`CAPCUT_DRAFT_ROOT`, AppData/LocalAppData, JianyingPro, macOS Movies, các ổ D:/E:/F:/CapCut Drafts) và lưu cấu hình máy cục bộ vào `config.local.json`. Nếu cài CapCut ở đường dẫn lạ không quét thấy, hỏi người dùng mở **CapCut → Settings → Save to** rồi lưu bằng `--set-capcut-dir "<path>"`.
- Tự kiểm tra Python (`pycapcut`, `Pillow`, `numpy`, `requests`, `faster_whisper`), `ffmpeg`/`ffprobe`, `Node.js >= 22.19` + `hyperframes-studio/node_modules` + `remotion-studio/node_modules`, API key stock (`.env`) và kết nối Epidemic Sound MCP. Nếu máy dùng Node cũ `< 22.19`, hệ thống tự fallback mượt sang Remotion.

---

## Bước 1 — 7 Kiểu Mở Đầu (`intro_style`) & Chuẩn 3 Stock Đầu Tiên (4K / min 1080p)

- **7 Intro Styles (`storyboard.json["intro_style"]` hoặc mặc định theo profile):**
  1. `cold_open_montage` — 0–5s shock + 5–22s cắt nhanh (`<4.6s/shot`) + silence drop `sub_boom`.
  2. `in_medias_res` — Vào thẳng cao trào giữa sự kiện, giữ nhịp chắc (`<= 9.0s/shot`).
  3. `mystery_question` — Mở khí quyển + câu hỏi trung tâm tối giản (`HyperQuoteScene`).
  4. `archival_dossier` — Tư liệu lịch sử / hồ sơ nhân vật + callout (`<= 8.5s/shot`).
  5. `cinematic_breath` — Thước phim đại cảnh 4K/1080p chậm rãi để giọng đọc & nhạc thở (`<= 10.0s/shot`).
  6. `philosophical_quote` — Trích dẫn triết học tinh gọn & cảnh tĩnh mặc tưởng (`<= 12.0s`).
  7. `sleep_drift` — Nhịp ngủ êm dịu (`8–18s/shot`, dissolve `0.7s`, không SFX giật mình).
- **Cổng Chất Lượng 3 Stock Đầu Tiên (Intro Top-3 Wow Gate):**
  - 3 stock shot đầu tiên trong phần Intro bắt buộc đạt độ phân giải gốc **`>= 1920x1080`** (ưu tiên chọn stream **4K `3840x2160`** từ Pixabay/Pexels/NASA/Local). Mọi clip 720p/SD đều bị `2_fetch_stock.py` từ chối tự động và bị `5b_editor_qc.py` (Gate 6) bắt lỗi nếu vi phạm.

---

## Bước 2 — Minimalist HyperFrames Engine (`hyperframes-studio/`) + Remotion Fallback

- 6 template dữ liệu/chuyển động GSAP + Canvas tối giản (`zero clutter`, tối đa 1 tiêu đề + 1 con số/đồ thị trọng tâm, chữ đọc `>= 28px`, tuyệt đối không chèn nhiều chữ thừa hay footer rườm rà):
  - `HyperOrbitalScene` (`orbital_trajectory`) — Quỹ đạo 3D nghiêng + điểm mốc + 1 chỉ số live.
  - `HyperMetricScene` (`hero_metric`) — 1 con số khổng lồ giữa khung hình + nền sóng/plasma.
  - `HyperComparisonScene` (`clean_comparison`) — 2–4 thanh so sánh rộng thoáng, không giải thích dài.
  - `HyperCurveScene` (`signal_curve`) — Đường cong telemetry mượt + 1 readout tách biệt trục Y.
  - `HyperArchivalScene` (`archival_callout`) — Trích đoạn tư liệu ngắn với vệt highlight vàng ấm.
  - `HyperQuoteScene` (`minimal_thesis_quote`) — Thẻ chương / câu hỏi / trích dẫn tối giản.
- Có thể dùng trực tiếp `scene: "HyperOrbitalScene"` (hoặc giữ scene cũ và thêm `"render_engine": "hyperframes"`). Mọi scene đều qua `npx hyperframes check` (0 lỗi layout, 0 lỗi contrast) trước khi render.

---

## Nguyên liệu Đầu vào & Quy tắc Âm thanh Tuyệt đối

1. **Kịch bản gốc (`.txt`):** Giữ nguyên **100%** văn bản của bạn.
2. **Giọng đọc (Voiceover — không dùng VoiceStudio local):** `--external-voice` / `--external-voice-dir`, chuẩn hóa `-15 LUFS`, cắt bằng `faster-whisper` + `silencedetect` (`>= 6%` breathing).
3. **Nhạc nền (BGM — không Gemini API & không Epidemic Sound):** Chỉ dùng nhạc của bạn hoặc nhạc tạo trên Gemini Web.
4. **SFX (Epidemic Sound MCP độc quyền cho SFX):** Tải SFX vào `episodes/<ep>/sfx/`, truyền `--sfx-dir`.
5. **Đầu ra Thuần Edit Video:** Project CapCut PC 8 track + 1 file `.srt` sạch + 6-Gate QC + soi 100% contact sheet & Graphics showcase.
