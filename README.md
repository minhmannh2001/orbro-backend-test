# ORBRO Vina – Backend Engineer Test C (2026.11) · Bài B1

Hệ thống quản lý camera và streaming video: nhận luồng RTSP, giải mã bằng ffmpeg, đẩy ảnh JPEG lên lưới web qua
một WebSocket, giám sát trạng thái từng camera và tự kết nối lại khi có sự cố.

- Đề bài: [TASK.md](TASK.md)
- Báo cáo: [docs/report.md](docs/report.md)
- **Hướng dẫn dùng giao diện, có ảnh chụp màn hình:** [docs/ui-guide.md](docs/ui-guide.md)
- Thuật ngữ: [CONTEXT.md](CONTEXT.md) · Quyết định kiến trúc: [docs/adr/](docs/adr/) · PRD: [docs/prd/](docs/prd/0001-camera-streaming-system.md) · Issue: [docs/issues/](docs/issues/README.md)
- Sơ đồ luồng dữ liệu: [docs/dataflow.html](docs/dataflow.html). Trang giải thích từng phần: [simulator](docs/simulator.html), [backend](docs/backend-tracer.html), [lưới live](docs/live-grid.html), [FPS ô](docs/cell-fps.html)

## 1. Yêu cầu môi trường

| | |
|---|---|
| Bắt buộc | Docker Engine hoặc Docker Desktop, có Compose v2 (`docker compose`) |
| Kiến trúc | amd64 hoặc arm64. Image dựa trên `python:3.12-slim-bookworm`, ffmpeg cài từ Debian |
| Tài nguyên | Mỗi camera 640x360@15 từ nguồn 1080p30 tốn ~0.25 core và ~90 MB RAM (đo được). Máy 10 core chạy được 32 camera ở 10 fps/ô (CPU kín), gãy ở 48. Chi tiết: xem [báo cáo](docs/report.md#4-kết-quả-đo) |
| Đĩa | ~1.2 GB (image 803 MB, video B1 361 MB) |
| Tuỳ chọn | Python ≥ 3.10 trên máy host để chạy test, smoke test và benchmark (chỉ dùng thư viện chuẩn, trừ pytest) |

Không cần GPU. Đã chạy trên macOS 26 (Apple M4, Docker Desktop, VM 10 CPU / 10.7 GB).

## 2. Đặt dữ liệu video

Giải nén `Video_BE.zip` (file đính kèm của đề) vào `data/`. File zip có sẵn thư mục `Video_BE/` bên trong, nên phải
chuyển lên một cấp. File video không được commit.

```bash
mkdir -p data && unzip -q /đường/dẫn/Video_BE.zip -x '__MACOSX/*' -d data && mv data/Video_BE/* data/ && rmdir data/Video_BE
```

```
data/
├── b1_streaming/   17 video cho B1 (H.264, phần lớn 1920x1080 @ 29.97 fps)
└── b2_zone/        5 video cho B2 (không dùng)
```

Thiếu video thì publisher dừng và báo `no .mp4 files in /videos. Unzip Video_BE.zip so the videos are in data/b1_streaming/ on the host.`

## 3. Chạy

```bash
docker compose up -d --build        # MediaMTX + publisher (4 camera giả lập) + backend
python3 scripts/register.py 4       # đăng ký cam01..cam04 (chạy lại không tạo trùng)
```

- Lưới camera: http://localhost:8000
- Tài liệu API tương tác (tạo / sửa / xoá camera): http://localhost:8000/docs
- RTSP từ máy host: `rtsp://localhost:8554/cam01`. Từ trong compose: `rtsp://mediamtx:8554/cam01` (địa chỉ phải dùng khi đăng ký camera).

32 camera:

```bash
CAMERA_COUNT=32 docker compose up -d
python3 scripts/register.py 32
```

Dừng: `docker compose down` (giữ cấu hình camera trong volume `backend-data`), hoặc `docker compose down --volumes` (xoá hết).

## 4. Kiểm tra demo

Giải thích từng phần của giao diện, kèm ảnh chụp: [docs/ui-guide.md](docs/ui-guide.md).

![Lưới 2x2](docs/screenshots/01-grid-2x2.jpg)

| Việc | Cách làm | Kết quả mong đợi |
|---|---|---|
| Đăng ký camera | `/docs` → `POST /cameras`, hoặc `scripts/register.py` | Camera xuất hiện trong dropdown của ô, có hình sau ~2 s |
| Đổi bố cục | Dropdown "Bố cục": 2x2 / 3x3 / 4x4 / 8x4 | Bố cục và cấu hình 32 ô được nhớ sau khi reload |
| Đổi FPS từng ô | Dropdown FPS trên ô | Áp dụng ngay, không ngắt hình; ô hiện "yêu cầu 25 / thực tế 15" khi vượt FPS camera |
| Đổi cấu hình camera | `PATCH /cameras/{id}` với `fps`, `width`, `height` hoặc `url` | Response có `worker_restarted: true`; luồng gián đoạn ~2 s, không tính là Sự cố |
| Giả lập sự cố | `docker compose exec publisher camctl stop cam02` | Badge của ô: Đã kết nối → Mất kết nối → Đang kết nối lại (lặp lại, chờ lâu dần); có toast cảnh báo |
| Hết sự cố | `docker compose exec publisher camctl start cam02` | Badge về Đã kết nối, Uptime đếm lại từ 0 |
| Xem trạng thái | `GET /cameras/{id}/status` | state, since, uptime, reconnect_count, last_error (mật khẩu đã che) |
| Xem sự kiện | Panel "Sự kiện" trên trang, hoặc `GET /events?camera_id=2` | Chuỗi Sự cố / phục hồi theo thời gian |
| CPU / RAM / GPU | Thanh trên cùng; `GET /system` | CPU, RAM, "GPU N/A" kèm lý do; panel "Môi trường" |
| Mọi camera mất cùng lúc | `docker compose stop mediamtx`, rồi `start` | Vài toast riêng + một toast gộp; mọi camera tự phục hồi |

Một lệnh kiểm tra toàn bộ kịch bản sự cố (in PASS/FAIL từng bước, exit code 0 khi đạt):

```bash
python3 scripts/smoke.py
```

## 5. Test và benchmark

```bash
python3 -m pip install -r requirements.txt pytest
python3 -m pytest tests/backend tests/scripts   # unit + integration, cần ffmpeg trên host, ~1 phút
python3 -m pytest tests/compose                 # chạy compose riêng (project orbro-test, cổng 18000/18554), ~2 phút
python3 -m pytest                               # tất cả
```

Benchmark 4 → 8 → 16 → 32 → 48 → 64 camera, mỗi mức 2 phút, 13 video 1080p. Chạy trên compose riêng
(`orbro-bench`, cổng 28000) nên không ảnh hưởng stack demo. Nên dừng stack demo trước để số đo không lẫn:

```bash
docker compose stop
python3 scripts/bench.py --cell-fps 10          # ~15-20 phút; --levels 4,8 --seconds 30 để thử nhanh
```

Kết quả ghi vào `bench/<thời gian>/`: `summary.md` (bảng), `levels.csv`, `cameras.csv`, `system.json` (máy + Capabilities).
Các lần chạy dùng trong báo cáo: [bench/README.md](bench/README.md).

## 6. Cấu hình

Đặt trước lệnh `docker compose up` (ví dụ `CAMERA_COUNT=32 T_STARTUP=20 docker compose up -d`).

| Biến | Mặc định | Ý nghĩa |
|---|---|---|
| `CAMERA_COUNT` | 4 | Số đường dẫn RTSP giả lập (`cam01`..). Camera i phát file thứ (i−1) mod n |
| `VIDEO_FILES` | tất cả `.mp4` | Danh sách file dùng cho giả lập, cách nhau bởi dấu phẩy |
| `RTSP_PORT`, `BACKEND_PORT` | 8554, 8000 | Cổng trên máy host |
| `DECODE` | `cpu` | Decode Profile. Tên khác hoặc `auto` lùi về `cpu`, kèm lý do trong `/system` |
| `T_STARTUP` | 15 | Giây chờ ảnh đầu tiên sau khi khởi động hoặc kết nối lại (> GOP dài nhất của video, 10.4 s) |
| `T_RUN_MIN`, `T_RUN_FRAMES` | 3, 5 | T_run = max(T_RUN_MIN, T_RUN_FRAMES / FPS camera): quá thời gian này không có ảnh thì là Sự cố |
| `BACKOFF_MIN`, `BACKOFF_MAX` | 1, 30 | Chờ giữa các lần kết nối lại: 1 → 2 → 4 … → 30 s |
| `JITTER` | 0.2 | Độ ngẫu nhiên ±20% của backoff |
| `STABLE` | 30 | Ổn định bao nhiêu giây thì backoff về lại mức nhỏ nhất |

Thiết lập của từng camera (URL RTSP, FPS camera 1–60, độ phân giải chẵn 32x32–3840x2160, enabled) nằm trong API.

## 7. Cấu trúc thư mục

```
backend/
├── app.py          HTTP API, nối các phần lại; mỗi camera bật = một Worker + một Supervisor
├── registry.py     Camera Registry (SQLite)
├── schemas.py      Kiểm tra dữ liệu vào, che mật khẩu
├── command.py      Decode Profile + dựng lệnh ffmpeg (hàm thuần)
├── worker.py       Một process ffmpeg: đọc RTSP, xuất chuỗi JPEG ra stdout
├── jpeg.py         Tách chuỗi JPEG theo marker SOI/EOI
├── hub.py          Frame Hub: giữ ảnh mới nhất của mỗi camera
├── supervisor.py   Máy trạng thái của camera (thuần): Sự cố, backoff, Uptime
├── events.py       Lưu sự kiện + giới hạn cảnh báo
├── pacer.py        Bộ giới hạn FPS của từng ô (thuần)
├── delivery.py     Một WebSocket mỗi tab: ghép mọi ô, FPS riêng từng ô
├── probe.py        Platform Probe: OS, container, ffmpeg, GPU
├── metrics.py      FPS nhận, Trễ hệ thống p50/p95, CPU/RAM từng process
└── static/index.html   Web UI (không có bước build)
simulator/          MediaMTX + publisher phát lặp video (`camctl` giả lập sự cố)
scripts/            register.py, smoke.py, bench.py (+ bench_viewer.py)
tests/              backend/ (unit + integration), compose/ (chạy Docker), scripts/
docs/               report, ADR, PRD, issue, trang giải thích
bench/              kết quả benchmark dùng trong report
```

## 8. Giới hạn đã biết

- GPU luôn hiện "N/A": trong Docker Desktop trên macOS container không thấy GPU (không có `/dev/dri`, `nvidia-smi`), và giai đoạn này chỉ decode bằng CPU.
- Không đo FPS nguồn và độ phân giải gốc; FPS ô thực tế = min(FPS ô, FPS camera).
- Trễ hệ thống tính bằng giờ của trình duyệt trừ giờ của container (cùng máy thì đồng bộ). Không gồm phần RTSP và decode; xem báo cáo.
- Không có xác thực người dùng, TLS, hay màn quản trị riêng (dùng `/docs`).
- Webhook cảnh báo chưa làm.

## English summary

B1 camera management and live video wall. MediaMTX plus looping ffmpeg publishers simulate RTSP cameras. The
FastAPI backend runs one single-threaded ffmpeg process per camera that decodes RTSP and writes MJPEG frames to
stdout. A frame hub keeps only the latest frame per camera, and one WebSocket per browser tab multiplexes every
grid cell, each with its own FPS. A pure state-machine supervisor per camera detects incidents (no frame within
T_run, worker exit, startup timeout) and reconnects with capped, jittered exponential backoff. It records events,
rate-limits alerts, persists reconnect counts and reports uptime. `GET /system` shows the platform capabilities
and CPU/RAM per process, with GPU reported as N/A with a reason.

Run it with `docker compose up -d --build && python3 scripts/register.py 4`, then open http://localhost:8000 and
http://localhost:8000/docs. Check it end to end with `python3 scripts/smoke.py`, and measure scaling with
`python3 scripts/bench.py`. See [docs/report.md](docs/report.md) for the design, the measurements and the limits.
