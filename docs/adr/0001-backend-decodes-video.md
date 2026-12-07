# Backend decode video, gửi JPEG lên web thay vì relay nguyên luồng H.264

Backend tự decode luồng RTSP của từng camera, thu nhỏ ảnh, rồi gửi JPEG lên trình duyệt qua WebSocket theo nhịp FPS riêng của từng ô. Hệ thống không relay nguyên luồng H.264 qua WebRTC/HLS. Lý do: chỉ khi decode ở server mới làm trọn được hai yêu cầu của đề mà không cần transcode. Yêu cầu thứ nhất là đổi FPS cho từng ô (gói H.264 nén phụ thuộc lẫn nhau nên không bỏ bớt được). Yêu cầu thứ hai là xem là sự cố khi "không nhận được frame trong X giây", và việc này bắt được cả decoder treo.

## Considered Options

- **Relay (MediaMTX → WebRTC/HLS, trình duyệt tự decode):** server gần như không tốn CPU, latency thấp nhất. Bị loại vì không đổi được FPS từng ô nếu không transcode, server không thấy frame, và trình duyệt phải decode 32 luồng gốc (~640 Mbps, ước lượng).
- **Lai (relay để hiển thị + backend decode để giám sát):** vẫn tốn CPU decode như A, vẫn không làm được FPS từng ô, lại phải vận hành 2 đường song song.

## Consequences

- CPU server tăng tuyến tính theo số kênh. Decode CPU 1 thread khoảng 1/6 core cho mỗi luồng 1080p30 (đo trên Apple M4, 2026-12-07). Đây là điểm nghẽn đầu tiên khi mở rộng, và phải được đo, ghi vào report.
- Giảm tải bằng 3 cách: decode mỗi camera một lần (fan-out), thu nhỏ ngay sau decode, dùng hardware decode khi có (tự phát hiện, lùi về CPU).
- Relay vẫn là hướng mở rộng hợp lý cho production có nhiều người xem mà không cần FPS từng ô.
