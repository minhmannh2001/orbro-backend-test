# 06: FPS ô (áp dụng nóng) và bố cục lưới tới 8x4

> Labels: `ready-for-agent` · Type: AFK

## Parent

[PRD 0001](../prd/0001-camera-streaming-system.md)

## What to build

Hoàn thiện Delivery và lưới:

- Mỗi Ô có bộ chọn FPS ô. Giá trị mới gửi lên qua `set_fps` và có hiệu lực ngay, không restart worker (**Áp dụng nóng**).
- FPS ô thực tế = min(FPS ô yêu cầu, FPS camera, FPS nguồn đo được). Ô hiển thị cả giá trị yêu cầu lẫn giá trị thực tế.
- Không gửi lại `frame_id` đã gửi.
- Mỗi ô có tối đa 1 ảnh đang chờ gửi. Đang bận thì bỏ ảnh và tăng bộ đếm.
- Nhiều ô cùng xem một camera thì dùng chung byte JPEG, không decode thêm.
- Chọn được bố cục 2x2, 3x3, 4x4, 8x4. Bố cục lưu ở trình duyệt.

## Acceptance criteria

- [ ] Hai ô cùng xem cam01 (FPS camera 15): ô A đặt 5, ô B đặt 25. Ô A nhận ~5 fps, ô B nhận ~15 fps và hiện "yêu cầu 25 / thực tế 15". Chỉ có 1 process ffmpeg cho cam01.
- [ ] Đổi FPS ô không làm ô gián đoạn hình, và không làm thay đổi PID của process ffmpeg.
- [ ] Giả lập client chậm (test với socket giả): bộ nhớ hàng đợi không tăng, bộ đếm "bị bỏ" tăng.
- [ ] Unit test cho bộ giới hạn FPS dùng đồng hồ giả: đúng nhịp; không gửi lại `frame_id` cũ; đúng công thức min.
- [ ] Đổi bố cục giữa 2x2 và 8x4 vẫn giữ cấu hình của các ô còn hiển thị, và giữ nguyên sau khi reload trang.

## Blocked by

- [03](03-live-grid-2x2.md)
