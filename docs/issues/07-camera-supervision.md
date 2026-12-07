# 07: Giám sát camera: trạng thái, Sự cố, tự kết nối lại, Uptime

> Labels: `ready-for-agent` · Type: AFK

## Parent

[PRD 0001](../prd/0001-camera-streaming-system.md)

## What to build

Camera Supervisor theo bảng chuyển trạng thái trong PRD (module 7):

- **Lõi thuần:** nhận (trạng thái, sự kiện, thời điểm) và trả về (trạng thái mới, danh sách hành động).
- **Vỏ async:** thực thi hành động, nhận ảnh và sự kiện thoát từ Worker, chạy nhịp kiểm tra khoảng 0.5 s.
- **Tham số:** T_startup = 10 s; T_run = max(3 s, 5 / FPS camera); backoff 1 → 30 s với jitter ±20%, reset sau 30 s ổn định. Tất cả cấu hình được.
- **Lưu trữ:** Số lần kết nối lại được lưu trong SQLite.
- **Đổi cấu hình:** đưa camera về Đang kết nối. Không phải Sự cố, nhưng Uptime về 0.
- **API:** `GET /cameras/{id}/status` trả về trạng thái, thời điểm đổi trạng thái gần nhất, Uptime, Số lần kết nối lại, lỗi gần nhất.
- **UI:** mỗi ô hiện badge trạng thái (màu + nhãn) và Uptime. Trạng thái được đẩy qua WebSocket.

## Acceptance criteria

- [ ] Unit test cho lõi, với đồng hồ giả, phủ từng dòng của bảng chuyển trạng thái.
- [ ] Unit test: backoff tăng dần, có trần, jitter nằm trong biên, reset sau khi ổn định.
- [ ] Unit test: process vẫn sống nhưng không có ảnh quá T_run thì sinh Sự cố (decoder treo).
- [ ] Unit test: đổi cấu hình thì Uptime về 0, không tăng Số lần kết nối lại, không sinh hành động cảnh báo.
- [ ] Thực tế: dừng publisher của cam01 thì ô chuyển Mất kết nối → Đang kết nối lại (lặp lại với backoff tăng dần). Bật lại publisher thì ô về Đã kết nối trong vòng (backoff hiện tại + T_startup).
- [ ] Số lần kết nối lại còn nguyên sau khi restart backend.
- [ ] Camera không được xem ở ô nào vẫn có trạng thái đúng trong `GET /cameras/{id}/status`.

## Blocked by

- [03](03-live-grid-2x2.md)
- [04](04-camera-crud-api.md)
