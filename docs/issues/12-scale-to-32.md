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

- [ ] 32 camera ở trạng thái Đã kết nối, lưới 8x4 chạy trong 10 phút liên tục. Ghi lại FPS từng ô và CPU/RAM.
- [ ] Restart MediaMTX: cả 32 camera tự phục hồi về Đã kết nối. Thời điểm thử lại được rải ra nhờ jitter (kiểm tra qua `/events`).
- [ ] `docker compose down` và restart backend không để lại process ffmpeg mồ côi.
- [ ] Mọi giới hạn hoặc vấn đề phát hiện được ghi lại để đưa vào report.

## Blocked by

- [06](06-cell-fps-and-layout.md)
- [07](07-camera-supervision.md)
- [10](10-metrics.md)
