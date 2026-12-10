# 04: API quản lý camera đầy đủ (CRUD, Tắt/bật, áp dụng cấu hình)

> Labels: `ready-for-agent` · Type: AFK

## Parent

[PRD 0001](../prd/0001-camera-streaming-system.md)

## What to build

Hoàn thiện Camera Registry và API:

- `GET /cameras`, `GET /cameras/{id}`, `PATCH /cameras/{id}`, `DELETE /cameras/{id}`, cộng trường `enabled` để **Tắt**/bật camera.
- Kiểm tra dữ liệu vào: scheme phải là `rtsp`; FPS camera nằm trong khoảng hợp lệ; width/height là số chẵn và nằm trong giới hạn.
- Mật khẩu trong địa chỉ RTSP bị che ở mọi response và log.
- Registry chỉ ghi trạng thái mong muốn. Một lớp đối chiếu đơn giản thực thi thay đổi:
  - PATCH đổi FPS camera, độ phân giải hoặc URL → restart worker.
  - DELETE hoặc Tắt → dừng worker.
  - Bật lại → khởi động worker.
- Response của PATCH cho biết thay đổi có gây restart worker hay không.

## Acceptance criteria

- [x] Trang tài liệu API tự sinh (`/docs`) thử được cả 5 thao tác.
- [x] PATCH FPS camera từ 15 xuống 5: ảnh snapshot cập nhật theo nhịp mới. Response báo có restart.
- [x] PATCH chỉ đổi tên: worker không restart, response báo không restart.
- [x] DELETE: process ffmpeg của camera đó không còn chạy.
- [x] Tắt camera thì worker dừng; bật lại thì ảnh quay lại.
- [x] Tạo camera với `rtsp://user:secret@host/...` thì chuỗi `secret` không xuất hiện trong bất kỳ response hay dòng log nào.
- [x] Dữ liệu sai (scheme `http`, FPS = 0, width lẻ) trả 422 kèm thông báo rõ ràng.
- [x] API test qua TestClient cho từng tiêu chí trên. Dùng worker giả để kiểm tra lệnh start/stop/restart.

## Blocked by

- [02](02-tracer-bullet-backend.md)

## Kết quả (2026-12-10)

- Test: `python3 -m pytest` → 49 passed (~110 s). `tests/backend/test_crud.py` có 19 test: phần lớn dùng Worker giả (`create_app(..., worker_class=...)`) ghi lại start/stop và dòng lệnh nhận được; 2 test dùng ffmpeg thật (`testsrc`).
- **Luật kiểm tra dữ liệu** (422, thông báo bằng lời): URL phải `rtsp://` và có host; FPS camera 1–60; width 32–3840 và height 32–2160, đều phải chẵn; tên 1–100 ký tự; PATCH không nhận `null`.
- **Đối chiếu** (`reconcile` trong `app.py`): đổi url/fps/width/height khi camera đang bật thì restart worker (`worker_restarted: true`); tắt hoặc xoá thì dừng worker và xoá ảnh khỏi Frame Hub (snapshot 404, không còn ảnh đứng yên); bật lại thì khởi động worker; khi backend khởi động chỉ chạy camera đang bật.
- **PATCH FPS 15 → 5** với ffmpeg thật: nhịp ảnh qua WebSocket giảm từ ~10 xuống 4–6 ảnh/s.
- **Mật khẩu:** URL thật chỉ nằm trong SQLite và dòng lệnh ffmpeg. Mọi response dùng `rtsp://user:***@host/...`. Response 422 mặc định của FastAPI lặp lại giá trị bị từ chối (`input`), có thể là URL chứa mật khẩu, nên đã bỏ trường này. Kiểm tra trên stack Docker: `docker compose logs backend` không có dòng nào chứa mật khẩu.
- `/docs` hiển thị đủ 5 thao tác (đã xem trên Chrome).
- **Lưu ý cho #07:** stderr của ffmpeg có thể chứa URL đầy đủ (ví dụ trong thông báo lỗi kết nối). Hiện chưa ghi stderr ra log; khi Supervisor ghi "lỗi gần nhất", phải che URL bằng `mask_url`.
