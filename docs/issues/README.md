# Issues: B1 camera streaming

Nguồn: [PRD 0001](../prd/0001-camera-streaming-system.md). Đánh dấu `[x]` khi mọi acceptance criteria của issue đã đạt.

| | # | Issue | Loại | Bị chặn bởi | Mốc demo |
|---|---|---|---|---|---|
| [ ] | 01 | [Nguồn giả lập](01-source-simulator.md) | AFK | — | `ffprobe` đọc được 4 luồng RTSP |
| [ ] | 02 | [Tracer bullet backend](02-tracer-bullet-backend.md) | AFK | 01 | `curl` lấy được snapshot JPEG |
| [ ] | 03 | [Lưới 2x2 live](03-live-grid-2x2.md) | AFK | 02 | **Video lên web** |
| [ ] | 04 | [CRUD API](04-camera-crud-api.md) | AFK | 02 | `/docs` thử đủ CRUD |
| [ ] | 05 | [Màn quản trị](05-admin-ui.md) | AFK | 03, 04 | Tạo/sửa/xoá camera trên UI |
| [ ] | 06 | [FPS ô + bố cục](06-cell-fps-and-layout.md) | AFK | 03 | Đổi FPS ô áp dụng nóng; 8x4 |
| [ ] | 07 | [Giám sát camera](07-camera-supervision.md) | AFK | 03, 04 | Dừng publisher → tự kết nối lại |
| [ ] | 08 | [Sự kiện + cảnh báo](08-events-and-alerts.md) | AFK | 07 | Cảnh báo realtime, `/events` |
| [ ] | 09 | [Platform Probe](09-platform-probe.md) | AFK | 02, 03 | Panel "Môi trường", `/system` |
| [ ] | 10 | [Metrics](10-metrics.md) | AFK | 06, 09 | FPS, Trễ hệ thống, CPU/RAM/GPU |
| [ ] | 11 | [Smoke test e2e](11-e2e-smoke-test.md) | AFK | 07, 08 | 1 lệnh, PASS/FAIL |
| [ ] | 12 | [32 camera](12-scale-to-32.md) | AFK | 06, 07, 10 | Lưới 8x4 chạy 10 phút |
| [ ] | 13 | [Benchmark 4 → 64](13-benchmark-harness.md) | AFK | 12 | CSV + bảng tóm tắt |
| [ ] | 14 | [Trễ toàn trình](14-end-to-end-latency.md) | HITL | 10 | Bảng đo + ảnh chụp |
| [ ] | 15 | [README tái lập](15-readme.md) | AFK | 12 | Clone sạch chạy được |

Thứ tự gợi ý: 01 → 02 → 03 → (04, 06, 09 song song) → (05, 07, 10) → 08 → 11 → 12 → (13, 14, 15).
