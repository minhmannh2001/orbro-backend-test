# 12: Mở rộng lên 32 camera

> Labels: `ready-for-agent` · Type: AFK

## Parent

[PRD 0001](../prd/0001-camera-streaming-system.md)

## What to build

- Đặt nguồn giả lập thành 32 đường dẫn.
- Thêm cách đăng ký hàng loạt 32 camera (script gọi API).
- Lưới 8x4 hiển thị đủ 32 camera ổn định.
- Rà soát việc dọn process khi tắt hoặc restart backend ở quy mô 32, và sửa các vấn đề lộ ra khi tăng tải: giới hạn file descriptor, thời gian khởi động hàng loạt, reconnect storm khi MediaMTX restart.

## Acceptance criteria

- [x] 32 camera ở trạng thái Đã kết nối, lưới 8x4 chạy trong 10 phút liên tục. Ghi lại FPS từng ô và CPU/RAM.
- [x] Restart MediaMTX: cả 32 camera tự phục hồi về Đã kết nối. Thời điểm thử lại được rải ra nhờ jitter (kiểm tra qua `/events`).
- [x] `docker compose down` và restart backend không để lại process ffmpeg mồ côi.
- [x] Mọi giới hạn hoặc vấn đề phát hiện được ghi lại để đưa vào report.

## Blocked by

- [06](06-cell-fps-and-layout.md)
- [07](07-camera-supervision.md)
- [10](10-metrics.md)

## Kết quả (2026-12-13, đợt C)

- `python3 scripts/register.py 32` đăng ký cam01..cam32 (640x360 @ 15 fps), bỏ qua URL đã có. Test: `test_register_script_adds_each_camera_once`.
- Sửa để đủ CPU cho 32 camera: ffmpeg chạy `-threads 1` + scale `bilinear` (0.46 → 0.245 core mỗi camera, RSS ~200 → 87 MB) và `nice +5` (ưu tiên khâu gửi ảnh khi CPU kín). Thời gian giám sát (`T_STARTUP`, `T_RUN_MIN`, …) đọc từ biến môi trường và hiện ở `/system`.
- Lưới 8x4, 32 camera ở 10 fps/ô, 10 phút trên Chrome: không ô nào rời Đã kết nối quá 5 s; trễ trên ô 47–62 ms; heap JS 10–20 MB, RAM VM 3.7–3.9 GB, không tăng dần; FPS ô trung bình 8–9.4 (5 phút đầu; sau đó script ghi số liệu đọc sai chữ trên ô). Server: FPS nhận trung bình 13.6, thấp nhất 5.8. CPU VM ~100%. Ảnh: `docs/screenshots/grid-8x4-32-cameras.jpg`.
- Restart MediaMTX: 32/32 phục hồi sau 3.4–15.5 s; lần thử lại đầu rải từ 1.2 tới 13 s; 4 cảnh báo riêng + 27 gộp.
- Restart backend: trước và sau đều đúng 32 ffmpeg, 0 zombie. `docker compose down` không để lại container.
- **Giới hạn ghi vào report:** CPU kín ở 32 camera gây 4 báo động giả "no frame for 3.0–3.4 s" trong 10 phút (tự phục hồi). Không gặp giới hạn file descriptor.
