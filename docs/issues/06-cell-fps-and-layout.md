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

- [x] Hai ô cùng xem cam01 (FPS camera 15): ô A đặt 5, ô B đặt 25. Ô A nhận ~5 fps, ô B nhận ~15 fps và hiện "yêu cầu 25 / thực tế 15". Chỉ có 1 process ffmpeg cho cam01.
- [x] Đổi FPS ô không làm ô gián đoạn hình, và không làm thay đổi PID của process ffmpeg.
- [x] Giả lập client chậm (test với socket giả): bộ nhớ hàng đợi không tăng, bộ đếm "bị bỏ" tăng.
- [x] Unit test cho bộ giới hạn FPS dùng đồng hồ giả: đúng nhịp; không gửi lại `frame_id` cũ; đúng công thức min.
- [x] Đổi bố cục giữa 2x2 và 8x4 vẫn giữ cấu hình của các ô còn hiển thị, và giữ nguyên sau khi reload trang.

## Blocked by

- [03](03-live-grid-2x2.md)

## Kết quả (2026-12-10)

- Test: `python3 -m pytest` → 57 passed (~2 phút). Mới: `tests/backend/test_pacer.py` (4 test, đồng hồ giả), 3 test FPS ô trong `test_delivery.py` (ffmpeg thật), `tests/backend/test_slow_client.py` (socket giả chậm).
- **Bộ giới hạn FPS** (`backend/pacer.py`, hàm thuần): FPS ô thực tế = min(FPS ô, FPS camera, FPS nguồn). Không gửi lại `frame_id` đã gửi. Khi theo kịp thì giữ đúng nhịp trung bình; sau một lúc không có ảnh mới thì bắt đầu nhịp mới, không gửi dồn.
- **FPS nguồn** chưa đo được: filter `fps` của ffmpeg luôn xuất đúng FPS camera (nhân đôi ảnh nếu nguồn chậm hơn), nên đếm ảnh không cho biết FPS nguồn. `Frame.source_fps` đã có chỗ, đang là `None` và bị bỏ qua trong công thức; #07 sẽ đọc từ log khởi động của ffmpeg. Video của đề đều ≥ 29.97 fps nên với FPS camera ≤ 30 kết quả không đổi.
- **Client chậm** (mỗi lần gửi 300 ms, 4 ô × 15 fps): ảnh nhận được không cũ dần (tuổi ảnh < 1.5 s suốt 4 s), bộ đếm "bị bỏ" tăng đều. Thử đổi ô chờ thành hàng đợi: ảnh cũ dần tới 3.7 s và test fail.
- **Dùng chung byte JPEG:** mỗi camera chỉ có 1 ffmpeg (đã kiểm tra: 1 process cho cam01 khi 2 ô cùng xem). Mỗi ô vẫn có message riêng (header riêng + cùng đối tượng JPEG), tức chép ~30 KB, không giải mã thêm.
- **Chrome:** ô A (cam01, 5) nhận 5 fps; ô B (cam01, 25) hiện "yêu cầu 25 / thực tế 15" và nhận 15 fps; 0 ảnh bị bỏ. Đổi FPS ô: PID ffmpeg giữ nguyên (9). Đổi 2x2 → 8x4 → 2x2 và reload: cấu hình 4 ô đầu và ô 20 (chỉ hiện ở 8x4) đều còn.
- Giao thức thêm: `subscribe` nhận `fps`; `set_fps`; server gửi `{"type":"cell", requested, effective}` khi một trong hai đổi và `{"type":"stats"}` mỗi giây.
