# 08: Lưu sự kiện và cảnh báo thời gian thực

> Labels: `ready-for-agent` · Type: AFK

## Parent

[PRD 0001](../prd/0001-camera-streaming-system.md)

## What to build

- Mỗi lần đổi trạng thái do Supervisor sinh ra được ghi vào bảng `events`: camera, trạng thái trước, trạng thái sau, loại (Sự cố / đổi cấu hình / bật tắt), lý do, thời điểm UTC.
- `GET /events` lọc được theo camera và khoảng thời gian, có phân trang.
- UI có panel danh sách sự kiện, và hiện cảnh báo (toast + highlight ô) khi có Sự cố. Cảnh báo có cooldown theo từng camera.
- Tuỳ chọn: nếu có cấu hình URL webhook thì gửi HTTP POST cho mỗi Sự cố, cũng áp dụng cooldown.

## Acceptance criteria

- [x] Dừng publisher của cam01 thì `GET /events?camera_id=cam01` trả về chuỗi sự kiện đúng thứ tự, có loại "Sự cố".
- [x] PATCH FPS camera sinh sự kiện loại "đổi cấu hình" và không hiện cảnh báo trên UI.
- [x] Camera chập chờn liên tục chỉ sinh tối đa 1 cảnh báo trong mỗi khoảng cooldown. Sự kiện thì vẫn được ghi đủ.
- [x] Dừng MediaMTX (mọi camera mất cùng lúc): UI không bị treo, và cảnh báo được gom hoặc giới hạn.
- [x] Xoá camera thì các sự kiện cũ của nó vẫn còn.
- [x] API test cho các bộ lọc và phân trang của `/events`.

## Blocked by

- [07](07-camera-supervision.md)

## Kết quả (2026-12-12, đợt B)

- Test:
  - `tests/backend/test_alerts.py`: `AlertGate` với đồng hồ giả. Camera chập chờn 2 phút chỉ có 2 cảnh báo; 32 camera cùng lúc cho 3 cảnh báo riêng và 29 `grouped`.
  - `tests/backend/test_events.py`: worker giả. Đổi cấu hình có kind `config` và không cảnh báo; bật/tắt có kind `toggle`; lọc theo camera và thời gian, phân trang; xoá camera vẫn giữ sự kiện.
  - `test_supervision.py`: camera chết với ffmpeg thật. Chuỗi `incident` → `recovery` → `incident` …; chỉ Sự cố đầu tiên được cảnh báo (cooldown); WebSocket nhận sự kiện đúng thứ tự.
  - `test_supervisor.py`: lý do của từng lần chuyển trạng thái.
- `GET /events?camera_id=&since=&until=&limit=&offset=` trả về `{total, items}`, mới nhất trước. Lọc theo id số, không theo tên camera, vì tên có thể trùng.
- **Chrome, dừng MediaMTX 12 s với 4 camera:**
  - Có 3 toast riêng và 1 toast "Sự cố đồng loạt: thêm 1 camera mất kết nối (cam04)".
  - Các lần thử lại thất bại sau đó vẫn được ghi (21 Sự cố không cảnh báo) nhưng không hiện toast. Ô bị Sự cố có viền đỏ 5 s.
  - Cả 4 camera tự về Đã kết nối; WebSocket không rớt.
  - Main thread của tab có lúc trễ tới 0.9 s. Lúc đó tab chạy nền, và Chrome giới hạn timer của tab nền ở mức 1 lần/giây, nên đây không phải giao diện bị treo.
- **Không làm:** webhook.

