# 10: Metrics: FPS, Trễ hệ thống, CPU/RAM/GPU

> Labels: `ready-for-agent` · Type: AFK

## Parent

[PRD 0001](../prd/0001-camera-streaming-system.md)

## What to build

- **Bộ đếm theo camera:** FPS nhận; FPS gửi theo từng ô; số ảnh bị bỏ.
- **Trễ hệ thống** = t_display − t_recv. Trình duyệt tính rồi hiển thị trên ô, đồng thời gửi về server để tổng hợp p50/p95.
- **Bộ lấy mẫu hệ thống (psutil):** CPU và RAM toàn máy, CPU và RSS theo từng process (backend + từng process ffmpeg con).
- **GPU:** adapter do Platform Probe chọn. Giai đoạn 1 là "none", trả về N/A kèm lý do.
- **Phân phối:** snapshot gửi lên UI mỗi giây qua WebSocket, và có tuỳ chọn ghi CSV.
- **UI:** mỗi ô hiện FPS thực tế + Trễ hệ thống. Panel hệ thống hiện CPU / RAM / GPU.

## Acceptance criteria

- [x] Mỗi ô hiển thị FPS thực tế và Trễ hệ thống, cập nhật mỗi giây.
- [x] Panel hệ thống hiện CPU%, RAM, và "GPU: N/A (lý do)". Lý do khớp với `/system`.
- [x] Với 4 camera đang chạy, snapshot metrics có đủ 4 process ffmpeg kèm CPU% và RSS.
- [ ] (đợt C) Bật ghi CSV thì file có đủ các cột: thời điểm, camera, FPS nhận, FPS gửi, số ảnh bị bỏ, Trễ hệ thống p50/p95, CPU, RSS.
- [ ] (bỏ, ghi vào hạn chế) FPS nguồn và độ phân giải gốc của mỗi camera được đo (dời từ #06/#07), hiện trong `GET /cameras/{id}/status`, và đưa vào `Frame.source_fps` để FPS ô thực tế = min(FPS ô, FPS camera, FPS nguồn). Gợi ý: dòng `Stream #0:0: Video: … fps` trong log khởi động ffmpeg (cần `-loglevel info`) hoặc `ffprobe`.
- [x] Unit test cho phần tổng hợp p50/p95 và tính FPS trên cửa sổ trượt (dùng đồng hồ giả).

## Blocked by

- [06](06-cell-fps-and-layout.md)
- [09](09-platform-probe.md)

## Kết quả (2026-12-12, đợt A)

- Test: `tests/backend/test_metrics.py` (FPS trên cửa sổ trượt và p50/p95, đồng hồ giả), `tests/backend/test_system.py` (2 camera với ffmpeg thật: đủ 2 ffmpeg kèm CPU% và RSS, FPS nhận ≈ FPS camera), 2 test WebSocket trong `test_delivery.py` (latency từ trình duyệt thành p50/p95; server đẩy `metrics` mỗi giây).
- `GET /system` có `metrics`; WebSocket gửi cùng nội dung mỗi giây. Trình duyệt tính Trễ hệ thống = t_display − t_recv cho mỗi ảnh vẽ được, hiện trung bình mỗi giây trên ô, và gửi các mẫu về server mỗi giây.
- Chrome, 4 camera: trễ 35–53 ms trên ô; server tính p50 38–57 ms, p95 48–80 ms. Panel: "CPU 14% · RAM 1.9/10.7 GB · GPU N/A · 4 ffmpeg: 124% CPU, 780 MB". CPU% của process tính theo core (100% = 1 core).
- Trễ hệ thống so `time.time()` trong container với `Date.now()` của trình duyệt. Trên cùng một máy, Docker Desktop đồng bộ giờ với máy host; nếu chạy trên máy khác thì phải đồng bộ giờ.
- **Không làm ở đợt này:** ghi CSV (benchmark ở đợt C tự ghi từ `/system`), FPS nguồn và độ phân giải gốc (đưa vào hạn chế của report).
