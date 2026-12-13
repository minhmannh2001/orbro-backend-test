# Kết quả benchmark (`scripts/bench.py`)

Máy: Apple M4 (4 P-core + 6 E-core), 16 GB, macOS 26.3.1. Docker Desktop, VM 10 CPU / 10.7 GB. ffmpeg 5.1.9 (Debian 12) trong container.
Mỗi mức chạy 2 phút. Camera 640x360 @ 15 fps, nguồn là 13 video 1080p phát lặp. Nguồn giả lập (MediaMTX + publisher)
chạy trên cùng VM; CPU của nó được đo riêng. Lúc đo có 6 container không liên quan khác đang chạy không tải (~6% CPU, ~360 MB).

| Thư mục | Lệnh ffmpeg | FPS ô của người xem giả | Ghi chú |
|---|---|---|---|
| `1-ffmpeg-default/run1`, `run2` | threading mặc định, scale bicubic | 15 | 2026-12-12. Gãy ở 32 / 16 |
| `2-threads1-bilinear/run1`, `run2` | `-threads 1`, `flags=bilinear` | 15 | 2026-12-13. Gãy ở 32 cả hai lần |
| `3-nice-cell15` | như 2, ffmpeg `nice +5` | 15 | Chỉ mức 16, 32. Gãy ở 32 |
| `4-final-cell10` | như 3 (code hiện tại) | 10 (mặc định của UI) | 32 đạt, gãy ở 48 |

Mỗi thư mục: `summary.md` (bảng), `levels.csv` (một dòng mỗi mức), `cameras.csv` (từng camera), `system.json`
(máy, Docker VM, Capabilities từ `GET /system`).
