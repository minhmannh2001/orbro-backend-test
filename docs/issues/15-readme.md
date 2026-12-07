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

- [ ] Làm theo README từ một bản clone sạch (máy khác hoặc thư mục mới) thì chạy được demo 4 camera mà không cần hỏi thêm.
- [ ] Mọi lệnh trong README đã được chạy thử và cho đúng kết quả như mô tả.
- [ ] Có bảng biến cấu hình kèm giá trị mặc định.
- [ ] Có liên kết tới CONTEXT.md, ADR, PRD và sơ đồ dataflow.

## Blocked by

- [12](12-scale-to-32.md)
