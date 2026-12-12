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

- [x] Unit test cho lõi, với đồng hồ giả, phủ từng dòng của bảng chuyển trạng thái.
- [x] Unit test: backoff tăng dần, có trần, jitter nằm trong biên, reset sau khi ổn định.
- [x] Unit test: process vẫn sống nhưng không có ảnh quá T_run thì sinh Sự cố (decoder treo).
- [x] Unit test: đổi cấu hình thì Uptime về 0, không tăng Số lần kết nối lại, không sinh hành động cảnh báo.
- [x] Thực tế: dừng publisher của cam01 thì ô chuyển Mất kết nối → Đang kết nối lại (lặp lại với backoff tăng dần). Bật lại publisher thì ô về Đã kết nối trong vòng (backoff hiện tại + T_startup).
- [x] Số lần kết nối lại còn nguyên sau khi restart backend.
- [x] Camera không được xem ở ô nào vẫn có trạng thái đúng trong `GET /cameras/{id}/status`.

## Blocked by

- [03](03-live-grid-2x2.md)
- [04](04-camera-crud-api.md)

## Kết quả (2026-12-10)

- Test: `python3 -m pytest` → 79 passed (~2.5 phút).
  - `tests/backend/test_supervisor.py`: 18 test lõi với đồng hồ giả. Phủ đủ 9 dòng của bảng chuyển trạng thái; backoff 1 → 2 → 4 → 8 → 16 → 30 → 30; jitter nằm trong ±20%; reset sau 30 s ổn định (kết nối lại được nhưng chỉ sống 5 s thì không reset); decoder treo; đổi cấu hình.
  - `tests/backend/test_supervision.py`: app thật với ffmpeg và timing ngắn. Camera không ô nào xem vẫn lên Đã kết nối; camera chết (cổng 1) thì Mất kết nối ↔ Đang kết nối lại; Số lần kết nối lại còn nguyên khi tạo lại app trên cùng DB; lỗi gần nhất có URL đã che mật khẩu (bỏ phần che thì test fail).
  - `tests/compose/test_backend.py`: `camctl stop cam02` thì thấy connected → lost → reconnecting, khoảng cách giữa các lần thử tăng dần. Bật lại thì Đã kết nối sau 12.6 s (giới hạn: backoff 8 s × 1.2 + T_startup 10 s + 3 s).
- **Lõi** (`backend/supervisor.py`): `Supervisor.handle(event, now) -> actions`. Không có timer riêng: mốc thử lại nằm trong lõi, nhịp `tick` 0.5 s kiểm tra mốc đó, T_startup, T_run và việc reset backoff. Backoff chỉ tăng khi một lần thử lại thất bại.
- **Vỏ** (`backend/app.py`): mọi sự kiện và hành động chạy tuần tự dưới một lock. Worker thoát chỉ được ghi nhận, rồi lần tick kế tiếp đưa vào lõi. Ảnh và sự kiện thoát của worker đã bị dừng có chủ đích thì bỏ qua (lỗi này lộ ra khi xoá camera lúc worker cũ còn gửi ảnh).
- **Khác bảng:** worker bị kill ngay khi vào Mất kết nối thay vì lúc hết backoff, để decoder treo không chiếm CPU suốt thời gian chờ. Kết quả quan sát được vẫn như bảng.
- **Lỗi gần nhất** = 3 dòng cuối stderr của ffmpeg, đã che mật khẩu. Dòng cuối thường không chứa URL nên không đủ để biết camera nào lỗi.
- **Chrome:** dừng cam01 25 s thì badge của ô hiện Đã kết nối → Mất kết nối → Đang kết nối lại (lặp lại, khoảng cách tăng dần) và tooltip hiện "404 Not Found". Bật lại thì về Đã kết nối sau ~14 s (backoff lúc đó 16 s ±20% + T_startup = tối đa 29 s). Restart container backend: Số lần kết nối lại vẫn là 5.
- **Giới hạn:** badge cập nhật mỗi giây nên có thể không hiện các lần Đang kết nối lại rất ngắn (RTSP trả 404 ngay). `GET /status` và `reconnect_count` vẫn đếm đủ.
- **Dời sang #10:** FPS nguồn và độ phân giải gốc.
- **Sửa sau (2026-12-12, đợt A):** T_startup mặc định 10 s → 15 s. `fall2.mp4` (cam03) có keyframe ở 0 s và 10.42 s, nên lúc bắt đầu đọc giữa chừng có thể chờ ảnh đầu tiên tới ~10.4 s (đã đo: 2.7 / 4.7 / 10.4 s) và bị tính nhầm là Sự cố.
