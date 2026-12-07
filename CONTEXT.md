# Hệ thống quản lý camera và streaming video (B1)

Hệ thống nhận luồng RTSP từ các camera đã đăng ký, theo dõi tình trạng từng camera, và hiển thị nhiều camera cùng lúc trên một lưới trong trình duyệt.

## Language

### Nguồn và hiển thị

**Camera**:
Một nguồn RTSP đã đăng ký vào hệ thống, ứng với đúng một bản ghi quản lý.
_Avoid_: Kênh, channel, stream (khi nói về thực thể đã đăng ký)

**Ô (cell)**:
Một vị trí trong lưới hiển thị, tại mỗi thời điểm đang xem đúng một **Camera**.
_Avoid_: Tile, khung, viewer

**Lưới (grid)**:
Tập hợp các **Ô** trên màn hình giám sát của một người xem.
_Avoid_: Wall, dashboard

### Nhịp khung hình

**FPS nguồn**:
Số khung hình mỗi giây thật sự có trong luồng của **Camera**. Đọc từ luồng, không cấu hình được.
_Avoid_: FPS gốc, native FPS

**FPS camera**:
Mức trần số khung hình mỗi giây mà hệ thống xử lý cho một **Camera**, cấu hình qua API quản lý, không vượt quá **FPS nguồn**.
_Avoid_: FPS mục tiêu, target FPS

**FPS ô**:
Nhịp khung hình mà một **Ô** yêu cầu được hiển thị, bị giới hạn bởi **FPS camera**.
_Avoid_: FPS hiển thị, display FPS

### Cấu hình

**Độ phân giải camera**:
Kích thước ảnh mà hệ thống tạo ra cho một **Camera**, cấu hình qua API quản lý, dùng chung cho mọi **Ô** đang xem camera đó.
_Avoid_: Độ phân giải gốc (đó là thông số của luồng nguồn, chỉ đọc)

**Áp dụng nóng**:
Thay đổi có hiệu lực ngay mà luồng của **Camera** không bị gián đoạn. Chỉ **FPS ô** có tính chất này.
_Avoid_: Hot reload

### Tình trạng camera

**Đang kết nối**:
Trạng thái của **Camera** vừa được khởi động hoặc vừa đổi cấu hình, chưa nhận được ảnh nào. Không phải **Sự cố**.
_Avoid_: Starting, pending

**Đã kết nối**:
Trạng thái của **Camera** đã nhận được ảnh trong khoảng T_run gần nhất.
_Avoid_: Online, live, healthy

**Mất kết nối**:
Trạng thái của **Camera** vừa được xác định có **Sự cố** và đang chờ trước khi thử lại.
_Avoid_: Offline, down, lỗi

**Đang kết nối lại**:
Trạng thái của **Camera** đã được khởi động lại sau một **Sự cố**, đang chờ ảnh đầu tiên.
_Avoid_: Retrying

**Tắt**:
Trạng thái của **Camera** đã đăng ký nhưng bị vô hiệu hoá, hệ thống không nhận luồng của nó.
_Avoid_: Disabled, paused

**Sự cố**:
Một lần **Camera** không cung cấp ảnh ngoài ý muốn: quá T_run không có ảnh, worker chết, hoặc khởi động quá T_startup mà chưa có ảnh.
_Avoid_: Lỗi, outage, failure

**Số lần kết nối lại**:
Tổng số lần hệ thống khởi động lại **Camera** do **Sự cố**, đếm từ lúc đăng ký và không reset khi restart server.
_Avoid_: Retry count

**Uptime**:
Thời gian **Camera** ở trạng thái **Đã kết nối** liên tục tính đến hiện tại. Mọi gián đoạn luồng đều đưa uptime về 0, kể cả gián đoạn do đổi cấu hình.
_Avoid_: Thời gian chạy, availability

### Độ trễ

**Trễ hệ thống**:
Thời gian từ lúc backend nhận một ảnh của **Camera** đến lúc trình duyệt vẽ ảnh đó lên **Ô**. Được đo liên tục và hiển thị trên UI.
_Avoid_: Latency (nói chung chung), độ trễ (khi không nói rõ loại nào)

**Trễ toàn trình**:
Thời gian từ lúc một khung hình rời nguồn đến lúc nó hiện trên màn hình. Chỉ đo cho report, bằng một camera đo đạc có in giờ lên hình.
_Avoid_: Glass-to-glass (dùng làm chú thích được), end-to-end

## Relationships

- Một **Camera** có thể được xem ở không, một hoặc nhiều **Ô** cùng lúc.
- Một **Ô** xem đúng một **Camera**.
- **FPS ô** thực tế = min(**FPS ô** yêu cầu, **FPS camera**). **FPS camera** ≤ **FPS nguồn**.
- Trạng thái, uptime và số lần kết nối lại thuộc về **Camera**, không thuộc về **Ô**.
- Camera không được hiển thị ở **Ô** nào vẫn tiếp tục được theo dõi tình trạng.
- Đổi **FPS camera**, **Độ phân giải camera** hoặc địa chỉ RTSP làm luồng của **Camera** gián đoạn ngắn và đưa nó về **Đang kết nối**. Gián đoạn này đưa **Uptime** về 0 nhưng không phải **Sự cố**: không tăng **Số lần kết nối lại**, không cảnh báo.
- Mỗi **Sự cố** sinh đúng một chuỗi chuyển trạng thái: **Đã kết nối** (hoặc **Đang kết nối**) → **Mất kết nối** → **Đang kết nối lại** → **Đã kết nối**. Nếu thử lại thất bại thì chuỗi quay lại **Mất kết nối**.

## Example dialogue

> **Dev:** "Ô 1 và ô 2 cùng xem cam01. Ô 2 chọn 25 fps nhưng cam01 đặt FPS camera là 15. Ô 2 nhận bao nhiêu?"
> **Domain expert:** "15. Ô không thể vượt FPS camera, và UI phải cho thấy là đã yêu cầu 25 nhưng thực tế chỉ được 15."
> **Dev:** "Nếu tôi đóng cả hai ô thì cam01 có bị coi là mất kết nối không?"
> **Domain expert:** "Không. Trạng thái là của Camera. Camera vẫn được theo dõi dù không ai xem."

## Flagged ambiguities

- Đề bài dùng "kênh" (trạng thái theo kênh, FPS theo kênh) và "camera" (API quản lý camera) cho cùng một thứ. Đã thống nhất: dùng **Camera**. "Kênh" chỉ là cách gọi khác, quan hệ 1:1.
- Đề chỉ nêu 3 trạng thái (Đã kết nối, Mất kết nối, Đang kết nối lại). Đã thêm **Đang kết nối** để lần khởi động đầu và lần đổi cấu hình không bị tính là **Sự cố**, và thêm **Tắt** cho camera bị vô hiệu hoá.
- "Latency" trong đề không nói đo đoạn nào. Đã tách thành **Trễ hệ thống** (luôn có, nhưng thiếu phần RTSP và decode) và **Trễ toàn trình** (đầy đủ, chỉ đo mẫu). Report phải ghi rõ đang nói loại nào.
- "FPS" trong đề có 3 nghĩa. Đã tách thành **FPS nguồn**, **FPS camera** và **FPS ô**.
