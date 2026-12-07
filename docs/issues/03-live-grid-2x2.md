# 03: Lưới 2x2 xem video live qua WebSocket

> Labels: `ready-for-agent` · Type: AFK

## Parent

[PRD 0001](../prd/0001-camera-streaming-system.md)

## What to build

Một trang web tĩnh do backend phục vụ:

- Lưới 2x2. Mỗi Ô có dropdown chọn Camera trong danh sách đã đăng ký.
- Trang mở một WebSocket duy nhất. Mỗi ô gửi `subscribe` (ô, camera). Server đẩy ảnh JPEG mới nhất xuống dưới dạng message nhị phân (header + JPEG) ở một FPS cố định.
- UI vẽ ảnh bằng `createImageBitmap` lên canvas.
- Mất kết nối WebSocket thì trang tự kết nối lại và gửi lại các subscription.

## Acceptance criteria

- [ ] Với 4 camera đã đăng ký, mở trang và chọn 4 camera thì cả 4 ô chạy video live đồng thời.
- [ ] Toàn bộ ảnh đi qua đúng 1 kết nối WebSocket (kiểm tra bằng DevTools).
- [ ] Restart backend thì sau khi backend lên lại, trang tự khôi phục cả 4 ô mà không cần reload.
- [ ] Để trang mở 10 phút, bộ nhớ của tab không tăng liên tục (đo bằng DevTools).

## Blocked by

- [02](02-tracer-bullet-backend.md)
