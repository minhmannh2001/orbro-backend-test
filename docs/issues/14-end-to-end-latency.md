# 14: Đo Trễ toàn trình bằng camera đo đạc

> Labels: `needs-human` · Type: HITL

## Parent

[PRD 0001](../prd/0001-camera-streaming-system.md)

## What to build

- Thêm một "camera đo đạc" vào nguồn giả lập. Publisher của nó in giờ hệ thống (có mili-giây) lên hình, nên camera này phải transcode thay vì `-c copy`.
- Kiểm chứng trước: bản ffmpeg trong image có filter `drawtext` không (bản Homebrew trên máy dev không có). Nếu không có thì chọn cách khác và ghi lại.
- Người thực hiện chụp vài màn hình: ô của camera đo đạc nằm cạnh đồng hồ hệ thống. Từ đó tính Trễ toàn trình, so với Trễ hệ thống cùng thời điểm, và suy ra phần trễ mà Trễ hệ thống bỏ sót (RTSP + decode + buffer).

Cần người thật vì phải chụp và đọc ảnh thủ công, và phải quyết định cách làm nếu không có `drawtext`.

## Acceptance criteria

- [ ] Camera đo đạc chạy được và hiển thị giờ có mili-giây trên ô.
- [ ] Có ít nhất 10 mẫu đo, kèm ảnh chụp màn hình.
- [ ] Có bảng: Trễ toàn trình, Trễ hệ thống, chênh lệch (min / trung bình / max), kèm ghi chú về điều kiện đo.

## Blocked by

- [10](10-metrics.md)
