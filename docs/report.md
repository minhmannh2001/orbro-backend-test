# Báo cáo – Bài B1: Hệ thống quản lý camera và streaming video

ORBRO Backend Test C (2026.11). Cách chạy: [README](../README.md). Số liệu gốc: [`bench/`](../bench/README.md).

## 1. Phân tích vấn đề

Cần xem nhiều luồng RTSP trên lưới web (≥ 4, tới 32), đổi FPS từng ô, hiển thị trạng thái, FPS, độ trễ, CPU/GPU/RAM, CRUD
camera và giám sát (phát hiện sự cố, tự kết nối lại, uptime). Ba điểm quyết định thiết kế: (1) trình duyệt không đọc RTSP,
server phải relay H.264 hoặc decode rồi gửi ảnh; (2) "FPS" có ba nghĩa ([CONTEXT.md](../CONTEXT.md)): FPS nguồn, FPS camera
(hệ thống decode và xuất), FPS ô (một ô hiển thị); đổi FPS ô phải áp dụng ngay, không gián đoạn camera; (3) "sự cố" phải
tách khỏi gián đoạn có chủ đích (đổi cấu hình) và lần khởi động đầu, nếu không sẽ báo động giả.

## 2. Kiến trúc

```
MediaMTX + ffmpeg -c copy (video phát lặp) ──RTSP/TCP──► Worker: 1 ffmpeg / camera (decode → fps → scale → MJPEG → stdout)
  ──JPEG──► Frame Hub (ảnh mới nhất / camera) ──► Delivery: 1 WebSocket / tab, CellPacer / ô ──► canvas trên trình duyệt
                └──► Supervisor (máy trạng thái / camera) ──► Event Store + AlertGate (SQLite) ──► badge, toast, /events
```

Backend Python (FastAPI, asyncio) không xử lý pixel: ffmpeg làm hết, Python chỉ tách JPEG từ pipe, điều phối và gửi.
Mỗi ảnh là một message WebSocket nhị phân: header JSON `{cell, camera, frame_id, t_recv, t_sent}` + JPEG. REST:
`/cameras` (CRUD), `/cameras/{id}/status`, `/events`, `/system`; tài liệu ở `/docs`. Cấu hình lưu SQLite trên volume Docker.

## 3. Quyết định thiết kế cốt lõi

**Decode ở server, gửi JPEG** ([ADR 0001](adr/0001-backend-decodes-video.md)). Relay H.264 gần như không tốn CPU, nhưng gói
H.264 phụ thuộc nhau nên không bỏ bớt được để có FPS riêng từng ô nếu không transcode, và server không thấy từng frame để
biết "không nhận được frame". JPEG độc lập: decode một lần, phục vụ nhiều ô ở các FPS khác nhau chỉ bằng cách chọn ảnh.
Đổi lại, CPU tăng tuyến tính theo số camera.

**Đồng thời: một process ffmpeg mỗi camera** ([ADR 0002](adr/0002-ffmpeg-process-per-camera-outputs-jpeg.md)). Decoder treo
thì kill được, lỗi không lan sang camera khác, và hệ điều hành chia process ra mọi core, không vướng GIL. Python là một
event loop làm việc nhẹ. Mỗi ffmpeg chạy `-threads 1` (nhiều process đã dùng hết core, threading riêng tốn thêm ~45% CPU)
và `nice +5` (khi CPU kín, gửi ảnh cho người xem được ưu tiên hơn decode).

**FPS từng ô.** FPS camera quyết định ffmpeg làm bao nhiêu việc (đổi thì restart ffmpeg, không tính là sự cố). FPS ô chỉ
quyết định gửi bao nhiêu ảnh: `CellPacer` (hàm thuần) chọn ảnh theo nhịp 1/FPS ô, không gửi lại `frame_id` cũ; FPS thực tế
= min(FPS ô, FPS camera). Đổi FPS ô áp dụng ngay, PID ffmpeg giữ nguyên. Mỗi ô có tối đa một ảnh chờ gửi: client chậm thì
ảnh mới thay ảnh cũ và đếm "bỏ", bộ nhớ không phình (có test: đổi thành hàng đợi thì ảnh trễ dần tới 3.7 s, test fail).

**Giám sát.** `Supervisor` là máy trạng thái thuần (test bằng đồng hồ giả): Đang kết nối → Đã kết nối → Mất kết nối →
Đang kết nối lại, và Tắt. Sự cố = ffmpeg thoát, hoặc quá T_run = max(3 s, 5/FPS camera) không có ảnh (bắt cả decoder treo),
hoặc quá T_startup = 15 s chưa có ảnh đầu (GOP dài nhất của bộ video là 10.4 s). Kết nối lại với backoff 1 → 30 s, jitter
±20%. Mọi lần đổi trạng thái ghi vào bảng `events` kèm lý do; cảnh báo tối đa 1 lần / camera / 60 s và 3 lần / 10 s toàn hệ
thống, phần vượt gộp lại.

## 4. Kết quả đo

**Môi trường:** Apple M4 (4P + 6E core), 16 GB, macOS 26.3.1; Docker Desktop VM 10 CPU / 10.7 GB; không GPU trong container
(`/system`: GPU N/A). Nguồn giả lập chạy cùng VM. Camera 640x360 @ 15 fps; nguồn 1080p, phần lớn 29.97 fps.

**Chi phí một camera** (ffmpeg `-benchmark`, 1080p30 → 640x360@15): mặc định 0.46 core; `-threads 1` 0.32;
`-threads 1` + scale `bilinear` (đang dùng) **0.245**; riêng decode 0.216 (mức sàn khi decode bằng CPU).

**Benchmark** (`scripts/bench.py`, 2 phút mỗi mức, người xem giả nhận mọi camera ở 10 fps/ô):

| Camera | FPS nhận TB / thấp nhất | FPS tới người xem | Trễ hệ thống p50 / p95 | CPU VM | RAM / ffmpeg |
|---|---|---|---|---|---|
| 4 | 15.0 / 14.99 | 10.0 | 36 / 74 ms | 10% | 87 MB |
| 16 | 15.0 / 14.98 | 10.0 | 40 / 80 ms | 50% | 87 MB |
| 32 | 14.81 / 13.94 | 8.1 | 24 / 89 ms | 99.8% | 91 MB |
| 48 | 10.6 / 6.1 | 4.3 | 155 / 457 ms | 98% | **điểm gãy** |

- **32 camera chạy được nhưng sát giới hạn:** CPU kín, camera nhận ≥ 93% FPS, người xem nhận 81% FPS ô. Ở 15 fps/ô thì 32
  camera không đạt (9.8 fps). Nguồn giả lập tự nó tốn 0.9 core ở 32 camera; camera thật sẽ không có phần này.
- **Trước/sau tối ưu** (cùng benchmark, 15 fps/ô): ffmpeg mặc định gãy ở 16 camera, ~200 MB mỗi ffmpeg; sau `-threads 1` +
  `bilinear` 16 camera đạt đủ, 87 MB mỗi ffmpeg; thêm `nice +5` giảm trễ p95 ở 32 camera từ 240 xuống 100 ms. Lặp lại
  cùng cấu hình cho cùng điểm gãy, chênh lệch < 0.5 fps.
- **Chrome, lưới 8x4, 32 camera, 10 phút** ([ảnh](screenshots/grid-8x4-32-cameras.jpg)): trễ trên ô 47–62 ms, heap JS
  10–20 MB và RAM VM 3.7–3.9 GB không tăng dần; FPS ô trung bình 8–9.4. Vì CPU kín nên có **4 báo động giả** "no frame for
  3.0–3.4 s", mỗi lần tự phục hồi.
- **Giám sát:** tắt nguồn một camera: phát hiện sau 0.11–0.41 s, bật lại thì kết nối sau 4.6–5.0 s (`scripts/smoke.py`,
  3/3 PASS). Restart MediaMTX với 32 camera: lần thử lại đầu rải từ 1.2 tới 13 s nhờ jitter, 32/32 phục hồi sau 3.4–15.5 s,
  4 cảnh báo riêng + 27 gộp. Restart backend: đúng 32 ffmpeg, 0 zombie.

## 5. Hạn chế và hướng cải thiện

- **CPU là giới hạn chính** (≥ 0.216 core / camera chỉ để decode 1080p). Cải thiện theo thứ tự hiệu quả: dùng sub-stream
  độ phân giải thấp của camera cho lưới; hardware decode qua một Decode Profile mới (VideoToolbox, NVDEC, VAAPI), kiến trúc
  đã chừa chỗ (`DECODE`, Platform Probe) nhưng Docker trên macOS không dùng được GPU nên chưa làm; quá 32 camera thì chia ra
  nhiều máy decode. Khi CPU kín, T_run 3 s gây báo động giả: nên giới hạn số camera theo năng lực đo được.
- **Băng thông:** ~30 KB × 10 fps × 32 ô ≈ 77 Mbps mỗi tab; mỗi camera chỉ có một độ phân giải đầu ra.
- **Trễ hệ thống** chỉ tính từ lúc backend nhận frame tới lúc trình duyệt vẽ; chưa đo trễ toàn trình từ camera.
- **Chưa làm:** đo FPS nguồn, màn quản trị riêng (dùng `/docs`), webhook, xác thực và TLS.

## Phụ lục

- Nhật ký sử dụng AI và AI Retrospective: [ai-log.md](ai-log.md)
- Ảnh chụp màn hình: [docs/screenshots/](screenshots/)

### Nguồn trích dẫn (truy cập 2026-12-13)

| Nguồn | URL |
|---|---|
| Video thử nghiệm | `Video_BE.zip`, đính kèm đề bài của ORBRO |
| FFmpeg 5.1 (ffmpeg, filter `fps`/`scale`, MJPEG, `-threads`, `-benchmark`) | https://ffmpeg.org/ffmpeg.html, https://ffmpeg.org/ffmpeg-filters.html, https://ffmpeg.org/ffmpeg-scaler.html |
| MediaMTX 1.22.1 (RTSP server giả lập camera) | https://github.com/bluenviron/mediamtx |
| FastAPI 0.135.1 (API, WebSocket, tài liệu `/docs`) | https://fastapi.tiangolo.com/ |
| Uvicorn 0.41.0 | https://www.uvicorn.org/ |
| websockets 16.0 | https://websockets.readthedocs.io/ |
| psutil 7.2.2 (CPU/RAM từng process) | https://psutil.readthedocs.io/ |
| SQLite (WAL) | https://www.sqlite.org/wal.html |
| Python 3.12 asyncio | https://docs.python.org/3.12/library/asyncio.html |
| `createImageBitmap` (vẽ JPEG lên canvas) | https://developer.mozilla.org/en-US/docs/Web/API/Window/createImageBitmap |
| Docker Compose | https://docs.docker.com/compose/ |
| Claude Code, mô hình Claude Opus 5.5 (Anthropic) | https://docs.anthropic.com/en/docs/claude-code |
