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

- [x] `POST /cameras` trả 201 kèm id. Camera vẫn còn sau khi restart backend, và worker được khởi động lại cho nó.
- [x] Gọi snapshot hai lần cách nhau 1 s trả về hai ảnh JPEG hợp lệ khác nhau, đúng Độ phân giải camera.
- [x] Unit test cho bộ tách JPEG: ảnh bị cắt qua nhiều đoạn byte, nhiều ảnh trong một đoạn, byte rác trước SOI.
- [x] Unit test cho Command Builder: cấu hình camera + profile `cpu` sinh ra tham số đúng (RTSP/TCP, filter fps + scale, encoder MJPEG, xuất ra pipe).
- [x] Integration test cho Worker dùng nguồn `testsrc` của ffmpeg: nhận được ảnh đúng nhịp; kill process thì sự kiện thoát được phát kèm exit code.
- [x] API test cho `POST /cameras` dùng FastAPI TestClient và SQLite tạm.
- [x] Tắt backend thì không còn process ffmpeg con nào.

## Blocked by

- [01](01-source-simulator.md)

## Kết quả (2026-12-08, Apple M4 / Docker Desktop)

- Test: `python3 -m pytest` → 22 passed (~90 s). Trong đó `tests/backend` (14 test, ~6 s) chỉ cần Python + ffmpeg trên host; `tests/compose` cần Docker.
- Test API và Worker chạy ffmpeg thật với nguồn `testsrc`: app nhận hàm dựng lệnh qua tham số `command`, nên không cần RTSP.
- Kiểm tra "không còn ffmpeg con" bằng `pgrep -P <pid của test>` trước và sau khi tắt app. Đã thử bỏ bước dừng worker: test fail như mong đợi.
- **Cảnh báo `deprecated pixel format` đã hết:** Command Builder chuyển ảnh sang yuv420p full range (`scale=...:out_range=full,format=yuv420p`) và gắn `-color_range pc -strict -1`. JPEG ra vẫn là full range (`yuvj420p,pc` theo ffprobe), đúng chuẩn JPEG. Có test chạy đúng lệnh này trong container với luồng cam01 thật và kiểm tra stderr rỗng.
- Restart container backend: camera vẫn còn (SQLite trên volume `backend-data`) và snapshot hoạt động lại.
- Chưa làm (theo kế hoạch): worker chết thì camera cứ chết, chưa có reconnect (#07); chưa validate input và chưa che mật khẩu (#04).
