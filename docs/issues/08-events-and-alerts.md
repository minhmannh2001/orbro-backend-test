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

- [ ] Dừng publisher của cam01 thì `GET /events?camera_id=cam01` trả về chuỗi sự kiện đúng thứ tự, có loại "Sự cố".
- [ ] PATCH FPS camera sinh sự kiện loại "đổi cấu hình" và không hiện cảnh báo trên UI.
- [ ] Camera chập chờn liên tục chỉ sinh tối đa 1 cảnh báo trong mỗi khoảng cooldown. Sự kiện thì vẫn được ghi đủ.
- [ ] Dừng MediaMTX (mọi camera mất cùng lúc): UI không bị treo, và cảnh báo được gom hoặc giới hạn.
- [ ] Xoá camera thì các sự kiện cũ của nó vẫn còn.
- [ ] API test cho các bộ lọc và phân trang của `/events`.

## Blocked by

- [07](07-camera-supervision.md)
