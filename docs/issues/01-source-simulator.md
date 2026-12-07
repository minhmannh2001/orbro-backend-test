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

- [ ] Khởi động compose với N=4 thì `ffprobe` đọc được cả 4 đường dẫn RTSP (codec H.264, đúng độ phân giải của file nguồn).
- [ ] Đổi N (ví dụ 4 → 8) chỉ cần sửa một tham số.
- [ ] Thiếu file video thì có thông báo lỗi rõ ràng, chỉ ra đường dẫn cần đặt file.
- [ ] Đọc một luồng dùng clip ngắn (chair, 4.6 s) qua ít nhất 10 vòng lặp bằng dòng lệnh ffmpeg xuất JPEG: số ảnh nhận được khớp với kỳ vọng theo FPS, và không có khoảng ngừng nào vượt T_run (3 s) ở điểm nối. Kết quả và log được ghi lại.
- [ ] Dừng một publisher thì đường dẫn đó biến mất; bật lại thì đường dẫn quay lại. Cách làm được ghi lại để dùng cho các issue sau.

## Blocked by

None - can start immediately
