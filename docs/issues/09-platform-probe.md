# 09: Platform Probe và Decode Profile: nhận biết môi trường

> Labels: `ready-for-agent` · Type: AFK

## Parent

[PRD 0001](../prd/0001-camera-streaming-system.md)

## What to build

Theo PRD, module 3 và 4:

- **Platform Probe** chạy một lần lúc khởi động và tạo bản mô tả Capabilities gồm:
  - hệ điều hành và kiến trúc CPU, có chạy trong container không;
  - số core và RAM mà tiến trình thấy được;
  - phiên bản ffmpeg, danh sách hwaccel, có encoder MJPEG không, có các filter scale / fps / drawtext không;
  - thiết bị GPU phát hiện được (`/dev/dri`, `nvidia-smi`);
  - nguồn đo GPU ("none" kèm lý do);
  - các Decode Profile khả dụng và profile đang dùng.
- Probe không bao giờ crash vì thiếu công cụ.
- **Chọn profile:** biến cấu hình `DECODE` (mặc định `cpu`). Tên profile không tồn tại hoặc không khả dụng thì lùi về `cpu`, kèm lý do. Giá trị `auto` được dành sẵn tên, hiện hành xử như `cpu` và có ghi chú.
- **API + UI:** `GET /system` trả về Capabilities. UI có panel "Môi trường".

Mục tiêu: thêm hardware decode sau này chỉ cần thêm một Decode Profile, không phải sửa Supervisor, API hay UI.

## Acceptance criteria

- [x] `GET /system` trong Docker trên máy dev trả về: in_container = true, kiến trúc arm64, danh sách hwaccel của ffmpeg trong image, decode profile = `cpu`, GPU = none kèm lý do.
- [x] `DECODE=videotoolbox` (không khả dụng trong container) thì hệ thống vẫn chạy bằng `cpu`, log có cảnh báo, và `/system` ghi rõ lý do lùi về cpu.
- [x] Unit test cho Probe với output mẫu của `ffmpeg -hwaccels`, `-encoders`, `-filters` (fixture text), và trường hợp thiếu `nvidia-smi` hoặc thiếu ffmpeg.
- [x] Unit test cho chính sách chọn profile: tên lạ, profile không khả dụng, `auto`.
- [x] Panel "Môi trường" trên UI hiển thị các thông tin trên.

## Blocked by

- [02](02-tracer-bullet-backend.md)
- [03](03-live-grid-2x2.md)

## Kết quả (2026-12-12, đợt A)

- Test: `tests/backend/test_probe.py` (output mẫu của ffmpeg; thiếu ffmpeg hoặc nvidia-smi vẫn trả về Capabilities hợp lệ; phát hiện container và GPU), `tests/backend/test_command.py` (chọn profile: `cpu`, `videotoolbox` lùi về cpu kèm lý do, `auto`), `tests/backend/test_system.py`, `tests/compose/test_backend.py::test_system_describes_the_container_and_why_gpu_is_not_measured`.
- Trong Docker trên máy dev: Linux aarch64 trong container, 10 core, 10.7 GB; ffmpeg 5.1.9 có MJPEG, `scale`, `fps`, **`drawtext`** (gỡ rủi ro của #14); hwaccel vdpau/cuda/vaapi/drm/opencl/vulkan nhưng không có `/dev/dri` hay `nvidia-smi`, nên GPU = none kèm lý do.
- `DECODE=videotoolbox`: log `WARNING: decode profile 'videotoolbox' is not available here; using cpu`, và `/system` có `decode.reason`.
- Profile mới chỉ cần thêm vào `PROFILES` trong `backend/command.py`. Giai đoạn này chưa kiểm tra profile có khả dụng theo Capabilities hay không, vì chỉ có `cpu`.
- Panel "Môi trường" trên UI hiện các thông tin trên (đã kiểm tra trên Chrome).
