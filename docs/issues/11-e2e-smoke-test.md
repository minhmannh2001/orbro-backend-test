# 11: Smoke test end-to-end: sự cố và phục hồi

> Labels: `ready-for-agent` · Type: AFK

## Parent

[PRD 0001](../prd/0001-camera-streaming-system.md)

## What to build

Một script chạy trên compose. Script tự động:

1. Đăng ký camera và chờ Đã kết nối.
2. Dừng publisher của camera đó, kiểm tra Mất kết nối rồi Đang kết nối lại.
3. Bật lại publisher, kiểm tra Đã kết nối.
4. Kiểm tra Số lần kết nối lại đã tăng và `/events` có chuỗi sự kiện tương ứng.
5. PATCH FPS camera, kiểm tra không sinh Sự cố.
6. Xoá camera, kiểm tra không còn process ffmpeg của nó.

Script in ra kết quả PASS/FAIL cho từng bước, kèm thời gian phát hiện Sự cố thực tế (số liệu cho report).

## Acceptance criteria

- [ ] Một lệnh duy nhất chạy toàn bộ kịch bản, trả exit code 0 khi mọi bước PASS.
- [ ] Output có thời gian từ lúc dừng publisher đến lúc phát hiện Mất kết nối. Con số này phải ≤ T_run + nhịp kiểm tra.
- [ ] Chạy 3 lần liên tiếp đều PASS (không chập chờn).
- [ ] README có hướng dẫn chạy script (có thể bổ sung ở issue 15).

## Blocked by

- [07](07-camera-supervision.md)
- [08](08-events-and-alerts.md)
