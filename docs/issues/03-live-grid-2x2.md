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

- [x] Với 4 camera đã đăng ký, mở trang và chọn 4 camera thì cả 4 ô chạy video live đồng thời.
- [x] Toàn bộ ảnh đi qua đúng 1 kết nối WebSocket (kiểm tra bằng DevTools).
- [x] Restart backend thì sau khi backend lên lại, trang tự khôi phục cả 4 ô mà không cần reload.
- [x] Để trang mở 10 phút, bộ nhớ của tab không tăng liên tục (đo bằng DevTools).

## Blocked by

- [02](02-tracer-bullet-backend.md)

## Kết quả (2026-12-10, Apple M4 / Docker Desktop, Chrome)

- Test: `python3 -m pytest` → 30 passed (~105 s). Delivery có 5 test trong `tests/backend/test_delivery.py` (TestClient, ffmpeg `testsrc`) và 1 test trong compose chạy WebSocket qua uvicorn thật.
- **Lỗi tìm ra khi chạy thật:** image chưa có thư viện WebSocket cho uvicorn (`No supported WebSocket library detected`). TestClient không cần thư viện này nên test cục bộ không bắt được; test compose mới bắt được, và đã sửa bằng cách thêm `websockets` vào `requirements.txt`.
- **4 ô live cùng lúc:** cả 4 camera (cam01–cam04) chạy, mỗi ô ~9–10 fps (delivery cố định 10 fps, camera 15 fps).
- **1 kết nối:** ngoài trang HTML, trang chỉ gọi HTTP `/cameras` (và favicon); trong container backend chỉ có 1 kết nối TCP đang mở tới cổng 8000.
- **Restart backend:** WebSocket cũ đóng, trang tự mở socket mới sau ~1 s, gửi lại subscription; không reload trang (`performance` chỉ có 1 navigation); cả 4 ô quay lại 10 fps.
- **Bộ nhớ tab trong 10 phút** (`performance.memory.usedJSHeapSize`, mẫu mỗi phút): 15.1 → 13.6 → 15.6 → 12.5 → 13.7 → 12.0 → 12.4 → 10.1 → 15.5 → 13.8 → 11.7 MB. Dao động răng cưa do GC, không tăng dần.
- Server gửi đều 9.6 ảnh/s mỗi ô. Có lúc trình duyệt chỉ vẽ 5–6 fps nhưng không lặp lại được khi đo lại (0 ảnh bị bỏ do `busy`, giải mã JPEG < 1 ms); nghi do cửa sổ Chrome bị che hoặc máy bận lúc đó.
- **Số liệu cho benchmark (#13):** container backend dùng ~174% CPU với 4 camera (chair, door, fall2, far; xuất 640x360 @ 15 fps), tức ~0.43 core mỗi camera. Cao hơn nhiều so với ước tính 1/6 core (đo decode đơn thuần, 1 thread, ngoài Docker), cần đo kỹ ở #13.
- Chưa làm (theo kế hoạch): FPS riêng từng ô và bố cục lớn hơn (#06); hiện tất cả ô dùng chung 10 fps.
