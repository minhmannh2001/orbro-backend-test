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

- [ ] Trang tài liệu API tự sinh (`/docs`) thử được cả 5 thao tác.
- [ ] PATCH FPS camera từ 15 xuống 5: ảnh snapshot cập nhật theo nhịp mới. Response báo có restart.
- [ ] PATCH chỉ đổi tên: worker không restart, response báo không restart.
- [ ] DELETE: process ffmpeg của camera đó không còn chạy.
- [ ] Tắt camera thì worker dừng; bật lại thì ảnh quay lại.
- [ ] Tạo camera với `rtsp://user:secret@host/...` thì chuỗi `secret` không xuất hiện trong bất kỳ response hay dòng log nào.
- [ ] Dữ liệu sai (scheme `http`, FPS = 0, width lẻ) trả 422 kèm thông báo rõ ràng.
- [ ] API test qua TestClient cho từng tiêu chí trên. Dùng worker giả để kiểm tra lệnh start/stop/restart.

## Blocked by

- [02](02-tracer-bullet-backend.md)
