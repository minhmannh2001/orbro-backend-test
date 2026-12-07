# Mỗi camera một process ffmpeg, xuất thẳng chuỗi JPEG

Mỗi camera chạy một process ffmpeg riêng. Process này làm trọn chuỗi: decode, hạ về FPS camera, thu nhỏ về độ phân giải của camera, nén JPEG, rồi ghi chuỗi JPEG ra stdout. Backend không bao giờ đụng tới pixel. Nó chỉ tách ảnh từ pipe, giữ ảnh mới nhất cho mỗi camera và gửi ảnh đi theo FPS ô.

Có ba lý do:
- Decoder treo trong thread (PyAV/OpenCV) không kill được. Một process thì kill được, và lỗi của một camera không lan sang camera khác.
- Thu nhỏ + nén JPEG bên trong ffmpeg chỉ tốn thêm khoảng 19% CPU so với decode thuần. Số đo: 0.93 s so với 0.78 s cho clip 1080p30 dài 4.6 s, 1 thread, trên Apple M4, 2026-12-07.
- Mỗi ảnh JPEG độc lập với nhau, nên đổi FPS ô chỉ là bỏ bớt ảnh, áp dụng nóng được.

## Considered Options

- **Thread + thư viện trong process (PyAV/OpenCV):** tốn ít RAM hơn và đổi cấu hình tức thì được. Bị loại vì không kill được decoder treo, và lỗi trong thư viện C có thể làm sập cả server.
- **GStreamer:** linh hoạt, nhưng khó cài đặt đồng nhất trên nhiều máy và khó tự giải thích.

## Consequences

- Đổi FPS camera, độ phân giải hoặc URL đều phải restart ffmpeg. Hình sẽ gián đoạn cho tới keyframe kế tiếp (tới 4.17 s với lpr). Health Monitor phải coi đây là trạng thái "đang áp dụng cấu hình", không tính là sự cố.
- Mỗi camera chỉ có một kích thước đầu ra. Muốn ô lớn và ô nhỏ có độ phân giải khác nhau thì phải nén thêm lần nữa. Hiện tại chưa làm.
- RAM chủ yếu nằm ở các process ffmpeg. Ước lượng khoảng 50 MB/process, 32 camera ≈ 1.6 GB. Con số này phải được đo lại khi chạy thật.
- Khi server tắt, phải dọn hết các process con.
