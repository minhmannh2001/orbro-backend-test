# 13: Benchmark: tăng dần 4 → 64 camera

> Labels: `ready-for-agent` · Type: AFK

## Parent

[PRD 0001](../prd/0001-camera-streaming-system.md)

## What to build

Một script benchmark:

- Chạy lần lượt các mức 4, 8, 16, 32, 48, 64 camera. Mỗi mức chạy 2 phút, dùng 13 file 1080p30 phát lặp.
- Mỗi mức ghi CSV gồm: FPS nhận từng camera, Trễ hệ thống p50/p95, CPU toàn máy, CPU và RSS theo process, số ảnh bị bỏ.
- CPU của nguồn giả lập (MediaMTX + publisher) được đo tách riêng.
- Kết quả ghi kèm thông tin thiết bị và Capabilities từ `/system`.
- Script tự dừng sớm khi hệ thống rõ ràng không theo kịp, ví dụ FPS trung bình < 80% FPS camera. Mức đó được ghi là điểm gãy.
- Sinh một bảng tóm tắt (markdown) để dán vào report.

## Acceptance criteria

- [ ] Một lệnh chạy hết các mức và sinh CSV cùng bảng tóm tắt.
- [ ] Bảng tóm tắt có đủ: số camera, FPS trung bình / thấp nhất, Trễ hệ thống p50/p95, CPU hệ thống, CPU nguồn giả lập, RAM.
- [ ] Ghi được điểm gãy (hoặc ghi rõ là 64 camera vẫn đạt).
- [ ] Chạy lại 2 lần cho kết quả cùng xu hướng. Chênh lệch được ghi chú.

## Blocked by

- [12](12-scale-to-32.md)
