# 01: Nguồn giả lập: MediaMTX + publisher phát lặp video

> Labels: `ready-for-agent` · Type: AFK

## Parent

[PRD 0001](../prd/0001-camera-streaming-system.md)

## What to build

Một lệnh Docker Compose dựng nguồn camera giả lập:

- Một RTSP server MediaMTX.
- N publisher ffmpeg, mỗi publisher phát lặp vô hạn một file video (không transcode, RTSP qua TCP) thành một đường dẫn `camNN`.
- Số camera N và cách gán file cho từng đường dẫn được tham số hoá. Một file có thể phục vụ nhiều đường dẫn.
- Thiếu thư mục hoặc file video thì báo lỗi rõ ràng.

Issue này cũng phải kiểm chứng một rủi ro: timestamp nhảy về 0 ở điểm nối vòng lặp có gây lỗi ở đầu nhận không. Đầu nhận dùng chính dòng lệnh ffmpeg xuất JPEG như ADR 0002. Nếu có lỗi thì xử lý ngay tại publisher, và ghi lại kết quả kiểm chứng.

## Acceptance criteria

- [x] Khởi động compose với N=4 thì `ffprobe` đọc được cả 4 đường dẫn RTSP (codec H.264, đúng độ phân giải của file nguồn).
- [x] Đổi N (ví dụ 4 → 8) chỉ cần sửa một tham số.
- [x] Thiếu file video thì có thông báo lỗi rõ ràng, chỉ ra đường dẫn cần đặt file.
- [x] Đọc một luồng dùng clip ngắn (chair, 4.6 s) qua ít nhất 10 vòng lặp bằng dòng lệnh ffmpeg xuất JPEG: số ảnh nhận được khớp với kỳ vọng theo FPS, và không có khoảng ngừng nào vượt T_run (3 s) ở điểm nối. Kết quả và log được ghi lại.
- [x] Dừng một publisher thì đường dẫn đó biến mất; bật lại thì đường dẫn quay lại. Cách làm được ghi lại để dùng cho các issue sau.

## Blocked by

None - can start immediately

## Kết quả (2026-12-07, Apple M4 / Docker Desktop, MediaMTX 1.22.1, ffmpeg của Debian bookworm trong image)

- Test: `python3 -m pytest tests/simulator` → 6 passed (~75 s, chưa tính lần build image đầu tiên).
- **Điểm nối vòng lặp:** đọc cam01 (chair, 4.6 s) trong 50 s, qua khoảng 10 điểm nối, bằng dòng lệnh của ADR 0002 (fps=15, scale 640x360, MJPEG). Kết quả: 715 ảnh trong ~47.6 s ≈ 15.0 fps, khoảng ngừng lớn nhất 81 ms, không có cảnh báo DTS/timestamp. **Rủi ro không xảy ra.** Cảnh báo duy nhất là `swscaler: deprecated pixel format used` (vô hại), sẽ xử lý ở Command Builder (#02).
- **Kiểm tra thủ công `CAMERA_COUNT=17`:** 17/17 đường dẫn đọc được từ host qua `rtsp://localhost:8554/camNN`, gồm cả 2 file có B-frame (cam03 = fall2, cam14 = lpr). Không có cảnh báo từ publisher.
- **Giả lập camera hỏng:** `docker compose exec publisher camctl stop camNN` / `camctl start camNN`. Lệnh stop tạo cờ và kill ffmpeg của camera đó, các camera khác không bị ảnh hưởng.
- `docker compose down` mất ~0.4 s nhờ `init: true`.
