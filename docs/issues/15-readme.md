# 15: README tái lập

> Labels: `ready-for-agent` · Type: AFK

## Parent

[PRD 0001](../prd/0001-camera-streaming-system.md)

## What to build

Viết lại README theo yêu cầu của đề:

- Yêu cầu môi trường: Docker, dung lượng đĩa, kiến trúc amd64/arm64.
- Bước đặt dữ liệu video.
- Lệnh chạy.
- Cách mở UI và trang tài liệu API.
- Cách kiểm tra demo: đăng ký camera, đổi FPS ô, giả lập sự cố bằng cách dừng publisher, xem sự kiện.
- Cách chạy test, smoke test và benchmark.
- Cấu trúc các thư mục chính.
- Các biến cấu hình: số camera, `DECODE`, T_startup, T_run, backoff.
- Giới hạn đã biết, ví dụ GPU hiển thị N/A trong Docker trên macOS.

Có thêm một đoạn tóm tắt tiếng Anh.

## Acceptance criteria

- [x] Làm theo README từ một bản clone sạch (máy khác hoặc thư mục mới) thì chạy được demo 4 camera mà không cần hỏi thêm.
- [x] Mọi lệnh trong README đã được chạy thử và cho đúng kết quả như mô tả.
- [x] Có bảng biến cấu hình kèm giá trị mặc định.
- [x] Có liên kết tới CONTEXT.md, ADR, PRD và sơ đồ dataflow.

## Blocked by

- [12](12-scale-to-32.md)

## Kết quả (2026-12-13, đợt D)

- Clone sạch vào thư mục mới, làm theo README: giải nén video, `docker compose up -d --build`, `register.py 4` (chạy 2 lần, lần 2 không tạo trùng). 4 camera Đã kết nối; `/docs` và snapshot trả 200; RTSP từ host đọc được.
- Đã chạy: `scripts/smoke.py` (7/7 PASS), `pytest tests/backend tests/scripts` (98 pass), `bench.py --levels 4,8 --seconds 30` (không có điểm gãy).
- Lỗi phát hiện và đã sửa: `Video_BE.zip` có sẵn thư mục `Video_BE/` bên trong, giải nén thẳng vào `data/` thì sai đường dẫn. README giờ có lệnh giải nén đúng.
