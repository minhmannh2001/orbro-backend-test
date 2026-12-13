# Hướng dẫn sử dụng giao diện

Tài liệu này giới thiệu ngắn cách hệ thống hoạt động và cách dùng qua giao diện web. Cách cài đặt và chạy: [README](../README.md).
Ảnh chụp ngày 2026-12-13 trên Chrome, stack chạy với `CAMERA_COUNT=8` và 8 camera đã đăng ký.

## 1. Hệ thống hoạt động thế nào

```
Video phát lặp ──RTSP──► ffmpeg (1 process / camera) ──JPEG──► backend ──WebSocket──► lưới trên trình duyệt
 (MediaMTX)              decode, giảm FPS, thu nhỏ            giữ ảnh mới nhất,       mỗi ô chọn camera
                                                               giám sát trạng thái     và FPS riêng
```

- **Nguồn giả lập:** MediaMTX phát các video trong `data/b1_streaming/` thành `rtsp://mediamtx:8554/cam01`, `cam02`, …
  (số luồng theo `CAMERA_COUNT`, mặc định 4).
- **Camera** là một bản ghi trong backend: tên, URL RTSP, FPS camera, độ phân giải. Mỗi camera đang bật có một process
  ffmpeg đọc RTSP và xuất ảnh JPEG ở FPS camera và độ phân giải đó.
- **Ô** trên lưới chọn một camera để xem, và có **FPS ô** riêng. Nhiều ô có thể xem cùng một camera ở các FPS khác nhau;
  camera chỉ được decode một lần.
- **Giám sát:** backend theo dõi từng camera. Không nhận được ảnh trong vài giây hoặc ffmpeg thoát thì camera chuyển sang
  Mất kết nối, rồi tự kết nối lại với thời gian chờ tăng dần (1 → 2 → 4 … → 30 s).

## 2. Đăng ký camera

Giao diện lưới không có form thêm camera. Dùng một trong hai cách:

**Script** (nhanh nhất): `python3 scripts/register.py 4` đăng ký cam01..cam04 ở 640x360, 15 fps. Chạy lại không tạo trùng.

**Trang API tương tác** http://localhost:8000/docs: mở `POST /cameras` → **Try it out** → sửa nội dung → **Execute**.

![Trang /docs liệt kê các API](screenshots/09-api-docs.jpg)

![POST /cameras với nội dung mẫu](screenshots/10-api-create-camera.jpg)

Nội dung gửi lên, ví dụ:

```json
{ "name": "cong-truoc", "url": "rtsp://mediamtx:8554/cam01", "fps": 15, "width": 640, "height": 360 }
```

| Trường | Giới hạn |
|---|---|
| `name` | 1–100 ký tự |
| `url` | `rtsp://…`. Trong compose dùng `mediamtx:8554`, không dùng `localhost`. Mật khẩu trong URL luôn được che thành `***` khi trả về |
| `fps` | 1–60 (FPS camera) |
| `width`, `height` | số chẵn, 32–3840 × 32–2160 |
| `enabled` | `false` để tắt camera (dừng ffmpeg, trạng thái Tắt) |

Sửa: `PATCH /cameras/{id}` (chỉ gửi trường cần đổi). Đổi `fps`, `width`, `height` hoặc `url` thì ffmpeg khởi động lại, hình
gián đoạn vài giây; không tính là sự cố. Xoá: `DELETE /cameras/{id}`.

## 3. Lưới camera

Mở http://localhost:8000.

![Lưới 2x2 với 4 camera](screenshots/01-grid-2x2.jpg)

### Thanh trên cùng

![Thanh trên cùng](screenshots/02-top-bar.png)

Từ trái sang phải:

- **Bố cục:** 2x2, 3x3, 4x4, 8x4 (tối đa 32 ô).
- **CPU, RAM:** của máy (hoặc VM Docker) mà backend thấy. **GPU N/A** nghĩa là không đo được GPU trong môi trường này.
- **N ffmpeg: CPU, RAM:** tổng tài nguyên của các process ffmpeg đang chạy (thường là phần lớn chi phí).
- **▶ Sự kiện**, **▶ Môi trường:** mở hai bảng ở mục 5 và 6.
- **Kết nối với server:** xanh "đã kết nối"; đỏ "mất kết nối, thử lại…" thì trang tự kết nối lại mỗi giây.

Bố cục và camera, FPS của từng ô được lưu trong trình duyệt: tải lại trang vẫn giữ nguyên.

### Mỗi ô

![Phần đầu của một ô](screenshots/03-cell-header.png)

- **Dropdown camera** (`1. cam02`: id và tên camera). Chọn `—` để bỏ trống ô.
- **Dropdown FPS ô:** 1, 5, 10, 15, 25, 30. Áp dụng ngay, không làm gián đoạn camera.
- **Dòng thông tin:** `thực tế 5 · 5 fps · trễ 49 ms · bỏ 0`
  - *thực tế*: FPS ô hiệu lực, bằng min(FPS ô, FPS camera);
  - *fps*: số ảnh ô thực sự nhận trong giây vừa qua;
  - *trễ*: từ lúc backend nhận ảnh tới lúc trình duyệt vẽ xong;
  - *bỏ*: số ảnh server bỏ vì trình duyệt nhận không kịp (ảnh mới thay ảnh cũ, không xếp hàng).
- **Badge trạng thái** góc dưới trái: Đang kết nối, Đã kết nối · uptime, Mất kết nối, Đang kết nối lại, Tắt.

Khi chọn FPS ô cao hơn FPS camera, dòng thông tin chuyển màu cam và ghi rõ yêu cầu và thực tế:

![Ô yêu cầu 30 fps nhưng camera chỉ có 15](screenshots/05-cell-fps-capped.png)

![Lưới 3x3, mỗi ô một FPS khác nhau: 10, 30 (bị giới hạn 15), 1](screenshots/04-grid-3x3-cell-fps.jpg)

## 4. Khi camera gặp sự cố

Giả lập: `docker compose exec publisher camctl stop cam02` (bật lại: `camctl start cam02`).

![Sự cố ở cam02: viền đỏ, badge Mất kết nối, thông báo góc dưới phải](screenshots/06-incident-toast.jpg)

- Ô của camera đó có **viền đỏ** trong 5 giây, badge chuyển **Mất kết nối**, rồi xen kẽ **Đang kết nối lại** trong lúc thử
  lại. Ảnh cuối cùng vẫn được giữ trên ô.
- **Thông báo** góc dưới phải: tên camera và lý do (ví dụ `worker exited`, `no frame for 3.1 s`). Mỗi camera tối đa một
  thông báo mỗi 60 s; nhiều camera hỏng cùng lúc thì chỉ hiện 3 thông báo riêng, phần còn lại gộp thành một.
- Khi nguồn trở lại, badge về **Đã kết nối** và uptime đếm lại từ 0. Số lần kết nối lại xem ở `GET /cameras/{id}/status`.

## 5. Bảng Sự kiện

Bấm **▶ Sự kiện** trên thanh trên cùng.

![Bảng sự kiện](screenshots/07-events-panel.jpg)

Mỗi dòng là một lần đổi trạng thái: giờ, camera, trạng thái cũ → mới, loại (Sự cố màu đỏ, phục hồi, đổi cấu hình, bật/tắt) và lý do,
ví dụ `retry after 4.3 s backoff`. Dòng mới nhất ở trên. Lịch sử đầy đủ, có lọc theo camera và thời gian:
`GET /events?camera_id=1&since=2026-12-13T00:00:00Z`.

## 6. Bảng Môi trường

Bấm **▶ Môi trường**.

![Bảng môi trường](screenshots/08-environment-panel.jpg)

Backend tự dò khi khởi động: hệ điều hành, số core và RAM nhìn thấy, phiên bản ffmpeg và các filter cần dùng, các kiểu
hardware decode ffmpeg hỗ trợ, GPU và lý do không đo được, và cách decode đang dùng (`cpu`). Cùng dữ liệu ở `GET /system`.

## 7. Lưới 32 camera

```bash
CAMERA_COUNT=32 docker compose up -d
python3 scripts/register.py 32
```

Chọn bố cục 8x4 rồi gán camera cho từng ô. Trên máy đo (10 core), 32 camera chạy được ở 10 fps/ô nhưng CPU gần 100%;
xem [báo cáo](report.md#4-kết-quả-đo).

![Lưới 8x4 với 32 camera](screenshots/grid-8x4-32-cameras.jpg)
