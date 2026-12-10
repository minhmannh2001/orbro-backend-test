# ORBRO Vina – Backend Engineer Test C (2026.11)

Đề bài: [TASK.md](TASK.md)

## Dữ liệu

Giải nén từ `Video_BE.zip` (file đính kèm của đề) vào `data/`. File video không được commit (xem `.gitignore`).

```
data/
├── b1_streaming/   17 video cho B1 (H.264, phần lớn 1920x1080 @ 29.97 fps)
└── b2_zone/        5 video cho B2
```

## Nguồn camera giả lập

Yêu cầu: Docker (Compose v2). Video phải nằm trong `data/b1_streaming/`.

```bash
docker compose up -d                      # MediaMTX + publisher, mặc định 4 camera
CAMERA_COUNT=17 docker compose up -d      # đổi số camera
VIDEO_FILES=lpr.mp4,helmet.mp4 docker compose up -d   # chọn file; camera i dùng file (i-1) mod n
ffprobe -rtsp_transport tcp rtsp://localhost:8554/cam01   # kiểm tra một luồng
docker compose exec publisher camctl stop cam02           # giả lập camera hỏng
docker compose exec publisher camctl start cam02          # camera hoạt động lại
```

Mặc định camera thứ i dùng file thứ (i-1) mod n, theo thứ tự tên file. Ví dụ: cam01 = chair, cam03 = fall2, cam14 = lpr.

Test (chỉ cần Docker, ffprobe/ffmpeg chạy bên trong container):

```bash
python3 -m pip install pytest
python3 -m pytest tests/compose/test_simulator.py          # thêm -m "not slow" để bỏ test 50 s
```

## Backend

Chạy cùng compose ở trên, API ở `http://localhost:8000` (trang thử API: `/docs`).

```bash
curl -X POST localhost:8000/cameras -H 'Content-Type: application/json' \
  -d '{"name":"cam01","url":"rtsp://mediamtx:8554/cam01","fps":15,"width":640,"height":360}'
curl -o snap.jpg localhost:8000/cameras/1/snapshot.jpg   # ảnh mới nhất của camera 1
```

Địa chỉ RTSP là địa chỉ nhìn từ container backend (`mediamtx:8554`), không phải `localhost`.

Xem video live: mở http://localhost:8000. Lưới 2x2, mỗi ô chọn một camera đã đăng ký (lần đầu ô i tự nhận camera thứ i).
Mọi ô dùng chung một WebSocket; mất kết nối thì trang tự kết nối lại.

Test:

```bash
python3 -m pip install -r requirements.txt pytest
python3 -m pytest tests/backend     # cần ffmpeg trên host, không cần Docker
python3 -m pytest                   # tất cả, gồm test chạy Docker Compose
```
