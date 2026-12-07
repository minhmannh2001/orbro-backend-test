# 05: Màn quản trị camera trên UI

> Labels: `ready-for-agent` · Type: AFK

## Parent

[PRD 0001](../prd/0001-camera-streaming-system.md)

## What to build

Thêm màn quản trị vào Web UI, gọi API của issue 04:

- Bảng danh sách camera.
- Form tạo và sửa camera (tên, địa chỉ RTSP, FPS camera, độ phân giải, enabled).
- Nút xoá, có bước xác nhận.
- Hiển thị lỗi kiểm tra dữ liệu từ API.
- Báo cho người dùng khi một thay đổi sẽ làm luồng gián đoạn ngắn.

Dropdown chọn camera ở các ô của lưới tự cập nhật khi danh sách camera thay đổi.

## Acceptance criteria

- [ ] Tạo camera từ UI xong thì camera đó chọn được ngay ở một ô và chạy video.
- [ ] Sửa FPS camera từ UI: UI báo trước là luồng sẽ gián đoạn, và ô đang xem camera đó hiển thị theo nhịp mới.
- [ ] Nhập sai dữ liệu thì form hiện đúng thông báo lỗi của API.
- [ ] Xoá camera thì nó biến mất khỏi danh sách, và ô đang xem nó chuyển về trạng thái trống.
- [ ] Địa chỉ RTSP hiển thị trên UI luôn đã che mật khẩu.

## Blocked by

- [03](03-live-grid-2x2.md)
- [04](04-camera-crud-api.md)
