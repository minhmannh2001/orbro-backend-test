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

- [ ] Mỗi ô hiển thị FPS thực tế và Trễ hệ thống, cập nhật mỗi giây.
- [ ] Panel hệ thống hiện CPU%, RAM, và "GPU: N/A (lý do)". Lý do khớp với `/system`.
- [ ] Với 4 camera đang chạy, snapshot metrics có đủ 4 process ffmpeg kèm CPU% và RSS.
- [ ] Bật ghi CSV thì file có đủ các cột: thời điểm, camera, FPS nhận, FPS gửi, số ảnh bị bỏ, Trễ hệ thống p50/p95, CPU, RSS.
- [ ] FPS nguồn và độ phân giải gốc của mỗi camera được đo (dời từ #06/#07), hiện trong `GET /cameras/{id}/status`, và đưa vào `Frame.source_fps` để FPS ô thực tế = min(FPS ô, FPS camera, FPS nguồn). Gợi ý: dòng `Stream #0:0: Video: … fps` trong log khởi động ffmpeg (cần `-loglevel info`) hoặc `ffprobe`.
- [ ] Unit test cho phần tổng hợp p50/p95 và tính FPS trên cửa sổ trượt (dùng đồng hồ giả).

## Blocked by

- [06](06-cell-fps-and-layout.md)
- [09](09-platform-probe.md)
