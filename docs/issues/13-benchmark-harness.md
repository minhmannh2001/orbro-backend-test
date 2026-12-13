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

- [x] Một lệnh chạy hết các mức và sinh CSV cùng bảng tóm tắt.
- [x] Bảng tóm tắt có đủ: số camera, FPS trung bình / thấp nhất, Trễ hệ thống p50/p95, CPU hệ thống, CPU nguồn giả lập, RAM.
- [x] Ghi được điểm gãy (hoặc ghi rõ là 64 camera vẫn đạt).
- [x] Chạy lại 2 lần cho kết quả cùng xu hướng. Chênh lệch được ghi chú.

## Blocked by

- [12](12-scale-to-32.md)

## Kết quả (2026-12-13, đợt C)

- `python3 scripts/bench.py [--levels 4,8,16,32,48,64] [--seconds 120] [--cell-fps 15] [--keep]` chạy compose riêng `orbro-bench` (cổng 28000/28554), người xem giả chạy trong container, CPU từng container lấy từ `docker stats`. Kết quả vào `bench/<thời điểm>/`: `levels.csv`, `cameras.csv`, `summary.md`, `system.json`.
- Điểm gãy: FPS nhận < 80% FPS camera, hoặc FPS tới người xem < 80% FPS ô người xem yêu cầu.
- Kết quả cuối (10 fps/ô): 4, 8, 16, 32 đạt; gãy ở 48. Ở 15 fps/ô: gãy ở 32.
- Lặp lại: hai lần chạy cùng cấu hình cho cùng điểm gãy, chênh lệch FPS < 0.5 fps. Lần ffmpeg mặc định cho điểm gãy 32 và 16, do 16 camera đã sát giới hạn CPU.
- Mô tả từng lần chạy: `bench/README.md`.
