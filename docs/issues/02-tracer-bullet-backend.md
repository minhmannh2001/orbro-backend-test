# 02: Tracer bullet backend: đăng ký camera → xem được ảnh mới nhất

> Labels: `ready-for-agent` · Type: AFK

## Parent

[PRD 0001](../prd/0001-camera-streaming-system.md)

## What to build

Đường đi mỏng nhất xuyên qua backend:

- Gọi `POST /cameras` (tên, địa chỉ RTSP, FPS camera, width, height). Bản ghi được lưu vào SQLite.
- Backend khởi động ngay một process ffmpeg cho camera đó. Dòng lệnh do Command Builder dựng với profile `cpu`.
- Backend đọc chuỗi JPEG từ stdout, tách thành từng ảnh và giữ ảnh mới nhất trong Frame Hub.
- Một endpoint snapshot trả về ảnh JPEG mới nhất của camera, để kiểm tra bằng `curl`.

Backend chạy như một service trong cùng compose với issue 01.

## Acceptance criteria

- [ ] `POST /cameras` trả 201 kèm id. Camera vẫn còn sau khi restart backend, và worker được khởi động lại cho nó.
- [ ] Gọi snapshot hai lần cách nhau 1 s trả về hai ảnh JPEG hợp lệ khác nhau, đúng Độ phân giải camera.
- [ ] Unit test cho bộ tách JPEG: ảnh bị cắt qua nhiều đoạn byte, nhiều ảnh trong một đoạn, byte rác trước SOI.
- [ ] Unit test cho Command Builder: cấu hình camera + profile `cpu` sinh ra tham số đúng (RTSP/TCP, filter fps + scale, encoder MJPEG, xuất ra pipe).
- [ ] Integration test cho Worker dùng nguồn `testsrc` của ffmpeg: nhận được ảnh đúng nhịp; kill process thì sự kiện thoát được phát kèm exit code.
- [ ] API test cho `POST /cameras` dùng FastAPI TestClient và SQLite tạm.
- [ ] Tắt backend thì không còn process ffmpeg con nào.

## Blocked by

- [01](01-source-simulator.md)
