# PRD: Hệ thống quản lý camera và streaming video (B1)

> Labels: `ready-for-agent`
> Thuật ngữ theo [CONTEXT.md](../../CONTEXT.md). Quyết định kiến trúc: [ADR 0001](../adr/0001-backend-decodes-video.md), [ADR 0002](../adr/0002-ffmpeg-process-per-camera-outputs-jpeg.md). Sơ đồ luồng dữ liệu: [dataflow.html](../dataflow.html).

## Problem Statement

Người vận hành cần theo dõi cùng lúc nhiều **Camera** RTSP trên trình duyệt và biết ngay camera nào đang có **Sự cố**. Hiện chưa có công cụ nào cho phép:

- đăng ký và quản lý camera qua API;
- xem nhiều camera trên một **Lưới**, mỗi **Ô** có nhịp khung hình riêng;
- biết trạng thái, **Uptime**, **Số lần kết nối lại**, FPS và **Trễ hệ thống** của từng camera;
- biết hệ thống đang tốn bao nhiêu CPU, RAM và GPU.

Họ cũng cần hệ thống tự kết nối lại khi luồng bị đứt hoặc decoder bị treo, thay vì phải khởi động lại bằng tay.

Không có camera thật. Nguồn phải được giả lập bằng cách phát lặp các file video có sẵn thành luồng RTSP trên máy local.

Người chấm bài phải tái hiện được toàn bộ hệ thống chỉ bằng README, trên máy bất kỳ (macOS, Windows, Ubuntu), mà không phụ thuộc phần cứng đặc thù.

Hệ thống phải mở rộng được về sau. Đặc biệt, nó phải nhận biết được môi trường đang chạy, để sau này tận dụng được tài nguyên sẵn có (GPU, bộ giải mã phần cứng) mà không phải viết lại kiến trúc.

## Solution

Một hệ thống chạy bằng Docker Compose, gồm ba phần:

1. **Nguồn giả lập.** Một RTSP server (MediaMTX) cùng các publisher ffmpeg phát lặp vô hạn các file video, không transcode, thành các đường dẫn RTSP riêng (cam01, cam02, …). Một file có thể phát ra nhiều đường dẫn để đủ 32 camera hoặc hơn.

2. **Backend Python (FastAPI).** Các thành phần chính:
   - API quản lý camera (CRUD) lưu trong SQLite.
   - Mỗi camera có một process ffmpeg riêng. Process này decode, hạ về **FPS camera**, thu nhỏ về **Độ phân giải camera**, nén JPEG, rồi xuất chuỗi JPEG ra stdout (ADR 0002).
   - Backend giữ ảnh JPEG mới nhất của mỗi camera và đẩy lên trình duyệt qua một WebSocket duy nhất, theo **FPS ô** của từng ô.
   - Một bộ giám sát theo dõi thời điểm có ảnh mới nhất. Nó phát hiện **Sự cố**, tự kết nối lại với backoff, và ghi sự kiện.
   - Một bộ dò môi trường (**Platform Probe**) chạy lúc khởi động. Nó báo cáo hệ điều hành, việc có chạy trong container hay không, bản ffmpeg có những bộ tăng tốc nào, và có GPU nào. Bộ chọn cách decode (**Decode Profile**) dựa vào kết quả này. Giai đoạn 1 chỉ có profile CPU, nhưng thêm profile GPU về sau chỉ là thêm một profile mới.

3. **Web UI.** Gồm:
   - Lưới từ 2x2 đến 8x4 ô.
   - Mỗi ô có: badge trạng thái, FPS thực tế, Trễ hệ thống, Uptime, và bộ chọn FPS ô.
   - Một panel hệ thống: CPU, RAM, GPU. GPU hiện "N/A" kèm lý do khi không đo được.
   - Màn quản trị camera.
   - Danh sách sự kiện và cảnh báo thời gian thực.

Kèm theo là một script benchmark. Script tăng dần số camera (4 → 8 → 16 → 32 → 48 → 64) và xuất CSV làm số liệu cho report.

## User Stories

### Nguồn giả lập và cài đặt

1. Là người chấm bài, tôi muốn khởi động toàn bộ hệ thống bằng một lệnh Docker Compose, để tái hiện kết quả mà không phải cài thủ công từng thành phần.
2. Là người chấm bài, tôi muốn hệ thống chạy được trên macOS, Windows và Ubuntu mà không cần GPU, để kết quả không phụ thuộc phần cứng của tôi.
3. Là người chấm bài, tôi muốn được báo lỗi rõ ràng khi thư mục video chưa được giải nén đúng chỗ, để biết phải sửa gì.
4. Là người vận hành, tôi muốn mỗi file video được phát lặp vô hạn thành một luồng RTSP, để có nguồn giống camera thật chạy liên tục.
5. Là người vận hành, tôi muốn phát một file thành nhiều đường dẫn RTSP, để giả lập đủ 32 camera trở lên từ 17 file có sẵn.
6. Là người vận hành, tôi muốn số camera giả lập được cấu hình bằng một tham số, để chuyển nhanh giữa demo 4 camera và benchmark 64 camera.
7. Là người vận hành, tôi muốn tắt hoặc tạm dừng một publisher, để giả lập camera hỏng và kiểm tra cơ chế kết nối lại.
8. Là người vận hành, tôi muốn điểm nối giữa hai vòng lặp video không bị hệ thống coi là **Sự cố**, để trạng thái và **Uptime** phản ánh đúng thực tế.

### Quản lý camera (API)

9. Là quản trị viên, tôi muốn đăng ký camera với tên, địa chỉ RTSP, **FPS camera** và **Độ phân giải camera**, để đưa nguồn mới vào hệ thống.
10. Là quản trị viên, tôi muốn camera vừa đăng ký được hệ thống nhận luồng ngay mà không cần khởi động lại, để thao tác có hiệu lực tức thì.
11. Là quản trị viên, tôi muốn xem danh sách tất cả camera kèm trạng thái hiện tại, để có cái nhìn tổng quan.
12. Là quản trị viên, tôi muốn xem chi tiết một camera, gồm cấu hình và thông số thật của luồng (**FPS nguồn**, độ phân giải gốc), để đối chiếu cấu hình với thực tế.
13. Là quản trị viên, tôi muốn sửa cấu hình camera và thấy thay đổi được áp dụng vào luồng đang chạy, để không phải xoá rồi tạo lại.
14. Là quản trị viên, tôi muốn biết thay đổi nào làm luồng gián đoạn ngắn (FPS camera, độ phân giải, địa chỉ RTSP), để chủ động thời điểm thay đổi.
15. Là quản trị viên, tôi muốn xoá camera và chắc chắn process xử lý của nó bị dừng hẳn, để không có process mồ côi tiêu tốn tài nguyên.
16. Là quản trị viên, tôi muốn **Tắt** một camera mà không xoá cấu hình, để tạm ngừng nhận luồng rồi bật lại sau.
17. Là quản trị viên, tôi muốn mật khẩu trong địa chỉ RTSP không bao giờ hiện ra trong response, log hay UI, để không lộ thông tin đăng nhập camera.
18. Là quản trị viên, tôi muốn dữ liệu sai (scheme không phải rtsp, FPS ngoài khoảng cho phép, kích thước không hợp lệ) bị từ chối với thông báo rõ ràng, để không tạo camera hỏng.
19. Là quản trị viên, tôi muốn tra trạng thái của một camera qua API, để tích hợp với công cụ giám sát khác.
20. Là người chấm bài, tôi muốn có tài liệu API tương tác tự sinh, để thử các API mà không cần viết client.
21. Là quản trị viên, tôi muốn cấu hình camera và **Số lần kết nối lại** được giữ nguyên khi restart hệ thống, để không mất dữ liệu.

### Xem video trên lưới

22. Là người vận hành, tôi muốn xem đồng thời ít nhất 4 camera trên một **Lưới**, để giám sát nhiều khu vực cùng lúc.
23. Là người vận hành, tôi muốn đổi bố cục lưới (2x2, 3x3, 4x4, 8x4), để xem tối đa 32 camera.
24. Là người vận hành, tôi muốn chọn camera cho từng **Ô**, để sắp xếp màn hình theo nhu cầu.
25. Là người vận hành, tôi muốn xem cùng một camera ở nhiều ô, mà hệ thống không phải decode camera đó nhiều lần.
26. Là người vận hành, tôi muốn đổi **FPS ô** của từng ô và thấy hiệu lực ngay, không gián đoạn hình (**Áp dụng nóng**), để giảm tải cho những ô ít quan trọng.
27. Là người vận hành, tôi muốn thấy cả FPS ô yêu cầu lẫn FPS ô thực tế khi yêu cầu vượt **FPS camera**, để hiểu vì sao ô không đạt nhịp mong muốn.
28. Là người vận hành, tôi muốn trình duyệt chậm hoặc tab chạy nền không làm chậm hay làm treo hệ thống, để các người xem khác không bị ảnh hưởng.
29. Là người vận hành, tôi muốn trình duyệt tự kết nối lại và khôi phục các ô sau khi mất mạng hoặc reload trang, để không phải thiết lập lại.
30. Là người vận hành, tôi muốn tab trình duyệt không bị rò rỉ bộ nhớ khi để mở lâu, để màn hình giám sát chạy được cả ngày.

### Trạng thái và giám sát camera

31. Là người vận hành, tôi muốn mỗi ô hiển thị trạng thái camera (**Đang kết nối**, **Đã kết nối**, **Mất kết nối**, **Đang kết nối lại**, **Tắt**) bằng màu và nhãn rõ ràng, để nhận ra sự cố ngay.
32. Là người vận hành, tôi muốn hệ thống xác định **Sự cố** khi không nhận được ảnh trong khoảng T_run, để phát hiện cả trường hợp mất kết nối lẫn decoder treo mà kết nối vẫn mở.
33. Là người vận hành, tôi muốn lần khởi động đầu và lần đổi cấu hình được phép chờ lâu hơn (T_startup), để camera có keyframe thưa không bị báo động giả.
34. Là người vận hành, tôi muốn hệ thống tự kết nối lại với khoảng chờ tăng dần, có trần và có độ ngẫu nhiên, để không dội tải vào camera hỏng hay vào server khi nhiều camera mất cùng lúc.
35. Là người vận hành, tôi muốn thấy **Uptime** của từng camera, để biết luồng đã ổn định bao lâu.
36. Là người vận hành, tôi muốn thấy **Số lần kết nối lại**, lỗi gần nhất và thời điểm đổi trạng thái gần nhất của từng camera, để đánh giá độ ổn định của nguồn.
37. Là người vận hành, tôi muốn camera không được xem ở ô nào vẫn được theo dõi tình trạng, để không bỏ sót sự cố của camera đang ẩn.
38. Là người vận hành, tôi muốn mỗi lần đổi trạng thái được lưu thành sự kiện, để tra lại lịch sử sự cố.
39. Là người vận hành, tôi muốn nhận cảnh báo thời gian thực trên UI khi xảy ra **Sự cố**, để phản ứng kịp thời.
40. Là người vận hành, tôi muốn cảnh báo được giới hạn tần suất theo từng camera, để không bị ngập cảnh báo khi một camera chập chờn hoặc khi nhiều camera mất cùng lúc.
41. Là người vận hành, tôi muốn gián đoạn do đổi cấu hình không bị tính là **Sự cố** và không sinh cảnh báo, để lịch sử sự cố chỉ chứa sự cố thật.

### Đo lường và tài nguyên

42. Là người vận hành, tôi muốn thấy FPS thực tế và **Trễ hệ thống** của từng camera, để biết chất lượng hiển thị.
43. Là người vận hành, tôi muốn thấy mức dùng CPU và RAM của toàn hệ thống, để biết còn dư tài nguyên hay không.
44. Là người vận hành, tôi muốn thấy mức dùng GPU khi đo được, và khi không đo được thì thấy "N/A" kèm lý do cụ thể, để không hiểu nhầm số liệu.
45. Là người chấm bài, tôi muốn xem hệ thống đã nhận biết môi trường thế nào (hệ điều hành, có chạy trong container không, ffmpeg hỗ trợ gì, có GPU nào, đang decode bằng cách nào), để hiểu số liệu đo được sinh ra trong điều kiện nào.
46. Là người phân tích hiệu năng, tôi muốn chạy một script benchmark tăng dần số camera và xuất CSV (FPS từng camera, Trễ hệ thống p50/p95, CPU, RAM từng process, số frame bị bỏ), để có số liệu thật cho report.
47. Là người phân tích hiệu năng, tôi muốn CPU của nguồn giả lập được đo tách riêng với CPU của hệ thống, để số liệu không bị lẫn.
48. Là người phân tích hiệu năng, tôi muốn benchmark đẩy vượt 32 camera (48, 64) cho tới khi hệ thống không theo kịp, để xác định điểm nghẽn bằng số đo chứ không chỉ bằng suy đoán.
49. Là người phân tích hiệu năng, tôi muốn đo **Trễ toàn trình** trên một camera đo đạc có in giờ lên hình, để biết phần độ trễ mà Trễ hệ thống bỏ sót.

### Mở rộng về sau

50. Là nhà phát triển, tôi muốn thêm một cách decode bằng phần cứng (VideoToolbox, CUDA, VAAPI) chỉ bằng cách thêm một **Decode Profile** mới, không phải sửa giám sát, API hay UI.
51. Là nhà phát triển, tôi muốn cách decode được chọn qua cấu hình (mặc định CPU), và một profile không khả dụng sẽ tự lùi về CPU kèm cảnh báo, để hệ thống không bao giờ không chạy được vì thiếu phần cứng.
52. Là nhà phát triển, tôi muốn thêm nguồn đo GPU mới (ví dụ nvidia-smi) bằng một adapter, do Platform Probe chọn theo môi trường.
53. Là nhà phát triển, tôi muốn logic giám sát, giới hạn FPS và dựng lệnh ffmpeg là các hàm thuần test được độc lập, để sửa đổi an toàn.

## Implementation Decisions

### Kiến trúc (đã chốt)

- Backend tự decode, không relay nguyên luồng H.264 (ADR 0001).
- Mỗi camera có một process ffmpeg riêng, xuất thẳng chuỗi JPEG. Backend không xử lý pixel (ADR 0002).
- Ngôn ngữ: Python, FastAPI, asyncio. Lưu trữ: SQLite, một file đặt trên Docker volume.
- Đóng gói: Docker Compose là cách chạy duy nhất trong giai đoạn 1. Image phải build được cho cả amd64 và arm64.
- Giai đoạn 1 chỉ decode bằng CPU. Hardware decode và đo GPU thật là phần mở rộng.

### Các module

1. **Source Simulator** (chỉ có cấu hình). MediaMTX cùng các publisher ffmpeg chạy `-re -stream_loop -1 -c copy` qua RTSP/TCP. Số camera và cách gán file cho từng đường dẫn được tham số hoá. Cần kiểm chứng sớm: timestamp nhảy về 0 ở điểm nối vòng lặp có gây lỗi ở đầu nhận không. Nếu có, xử lý ngay tại publisher.

2. **Camera Registry**. Interface: create, get, list, update, delete; trả về bản ghi đã che mật khẩu; phát tín hiệu "camera X đã thay đổi" cho Supervisor. Kiểm tra dữ liệu vào: scheme phải là `rtsp`, FPS camera trong khoảng hợp lệ, width/height là số chẵn và nằm trong giới hạn. Registry chỉ lưu *trạng thái mong muốn*, không trực tiếp điều khiển worker.

3. **Platform Probe** (module sâu, chạy một lần lúc khởi động). Trả về một bản mô tả `Capabilities` gồm:
   - hệ điều hành, kiến trúc CPU, có chạy trong container không, số core và RAM mà tiến trình thấy được;
   - phiên bản ffmpeg, danh sách hwaccel, có encoder MJPEG không, có các filter liên quan (scale, fps, drawtext) không;
   - các thiết bị GPU phát hiện được (ví dụ có `/dev/dri`, có lệnh `nvidia-smi` chạy được), kèm vendor nếu biết;
   - nguồn đo GPU được chọn, hoặc "none" kèm lý do bằng lời;
   - danh sách Decode Profile khả dụng và profile đang dùng.

   Probe phải chịu được lỗi: thiếu công cụ thì ghi nhận là "không có" chứ không crash. Kết quả được công bố qua API hệ thống và hiển thị trên UI.

4. **Decode Profile + FFmpeg Command Builder** (module sâu, hàm thuần).
   - Một Decode Profile có: tên; một điều kiện khả dụng dựa trên `Capabilities`; và phần tham số ffmpeg riêng của nó (tham số đầu vào, các bước filter trước khi thu nhỏ).
   - Command Builder nhận (cấu hình camera, profile) và trả về danh sách tham số ffmpeg đầy đủ: RTSP qua TCP, cờ giảm buffer, filter `fps` theo FPS camera, `scale` theo Độ phân giải camera, encoder MJPEG với chất lượng cố định, xuất image2pipe ra stdout, log ra stderr.
   - Chính sách chọn profile: biến cấu hình `DECODE` (mặc định `cpu`). Tên profile không tồn tại hoặc không khả dụng thì lùi về `cpu`, ghi cảnh báo và hiển thị lý do trong Capabilities.
   - Giai đoạn 1 chỉ có profile `cpu`. Giá trị `auto` (chạy thử rồi chọn profile tốt nhất) được dành sẵn tên, sẽ làm ở giai đoạn sau.

5. **Worker** (module sâu). Bọc một process ffmpeg cho một camera.
   - Interface: start, stop (dừng nhẹ rồi kill nếu quá hạn), một luồng ảnh JPEG đầu ra kèm `frame_id` và `t_recv`, và sự kiện thoát kèm exit code và vài dòng stderr cuối.
   - Phần tách JPEG là hàm thuần: nhận các đoạn byte bất kỳ và trả về các ảnh JPEG hoàn chỉnh, tách theo marker SOI/EOI, chịu được trường hợp một ảnh bị cắt qua nhiều lần đọc.
   - Worker đọc thông tin luồng nguồn (FPS nguồn, độ phân giải gốc) từ log khởi động của ffmpeg nếu có, rồi báo lên để hiển thị trong trạng thái camera.

6. **Frame Hub**. Giữ đúng một ảnh JPEG mới nhất cho mỗi camera, kèm metadata. Ghi đè, không chặn, không có hàng đợi.

7. **Camera Supervisor** (module sâu, máy trạng thái thuần cộng một lớp vỏ async mỏng).
   - Lõi thuần nhận vào (trạng thái hiện tại, sự kiện, thời điểm) và trả về (trạng thái mới, danh sách hành động). Các sự kiện: đã khởi động, nhận ảnh, nhịp kiểm tra, worker thoát, đổi cấu hình, bật/tắt. Các hành động: khởi động worker, kill worker, hẹn giờ backoff, ghi sự kiện, cập nhật số lần kết nối lại.
   - Lớp vỏ async lo đối chiếu Registry với các worker đang chạy, thực thi hành động, và dọn hết process con khi tắt server.
   - Quy tắc chuyển trạng thái:

     | Từ | Điều kiện | Sang | Ghi chú |
     |---|---|---|---|
     | Đang kết nối | có ảnh đầu tiên | Đã kết nối | Bắt đầu tính Uptime |
     | Đang kết nối | quá T_startup, hoặc worker thoát | Mất kết nối | Sự cố |
     | Đã kết nối | quá T_run không có ảnh, hoặc worker thoát | Mất kết nối | Sự cố, Uptime về 0 |
     | Mất kết nối | hết thời gian backoff | Đang kết nối lại | Kill worker cũ nếu còn, khởi động worker mới, Số lần kết nối lại +1 |
     | Đang kết nối lại | có ảnh đầu tiên | Đã kết nối | |
     | Đang kết nối lại | quá T_startup, hoặc worker thoát | Mất kết nối | Backoff tăng |
     | bất kỳ (trừ Tắt) | đổi FPS camera / độ phân giải / URL | Đang kết nối | Không phải Sự cố, Uptime về 0, không cảnh báo |
     | bất kỳ | tắt camera | Tắt | Dừng worker |
     | Tắt | bật camera | Đang kết nối | |

   - Tham số mặc định, đều cấu hình được:
     - T_startup = 15 s (ban đầu 10 s; tăng vì GOP của `fall2.mp4` là 10.4 s, đo ngày 2026-12-12).
     - T_run = max(3 s, 5 / FPS camera).
     - Backoff 1 → 2 → 4 → 8 → 16 → 30 s (trần), jitter ±20%.
     - Backoff reset sau khi camera ổn định 30 s.
     - Nhịp kiểm tra khoảng 0.5 s.
   - Các mốc thời gian dùng đồng hồ monotonic. Thời điểm ghi vào sự kiện dùng giờ thực (UTC).

8. **Delivery** (module sâu). Một WebSocket cho mỗi tab trình duyệt, ghép tất cả các ô.
   - Mỗi subscription gồm: ô, camera, FPS ô.
   - FPS ô thực tế = min(FPS ô yêu cầu, FPS camera, FPS nguồn đo được).
   - Bộ giới hạn FPS gửi ảnh mới nhất theo nhịp 1/FPS ô, và bỏ qua nếu `frame_id` không đổi.
   - Mỗi ô có tối đa một ảnh đang chờ gửi. Đang bận thì bỏ ảnh và tăng bộ đếm "bị bỏ".
   - Các ô cùng xem một camera gửi chung một chuỗi byte JPEG.

9. **Event Store + Alerts**.
   - Lưu mỗi lần đổi trạng thái: camera, trạng thái trước, trạng thái sau, lý do, loại (Sự cố / đổi cấu hình / bật tắt), thời điểm.
   - Đẩy sự kiện lên UI qua WebSocket.
   - Cảnh báo có cooldown theo từng camera.
   - Webhook là phần tuỳ chọn, chỉ cần một HTTP POST khi đã cấu hình URL.

10. **Metrics**.
    - Bộ đếm theo camera: FPS nhận, FPS gửi theo ô, số ảnh bị bỏ, Trễ hệ thống. Trễ hệ thống do trình duyệt tính bằng t_display − t_recv rồi gửi ngược về, hoặc hiển thị trực tiếp.
    - Bộ lấy mẫu hệ thống: CPU, RAM toàn máy và theo từng process (bao gồm các process ffmpeg con), dùng psutil.
    - Nguồn đo GPU là adapter do Platform Probe chọn. Giai đoạn 1 chỉ có adapter "none", trả về N/A kèm lý do.
    - Snapshot gửi lên UI mỗi giây và có thể ghi ra CSV.

11. **HTTP API + Web UI**. FastAPI phục vụ API, trang tài liệu tự sinh, WebSocket và một trang HTML/JS tĩnh (không có bước build). UI vẽ ảnh bằng `createImageBitmap` và canvas, không tạo blob URL mà không thu hồi. Bố cục lưới chỉ lưu phía trình duyệt.

12. **Benchmark Harness**. Một script điều khiển số camera giả lập và số camera đăng ký theo từng mức (4, 8, 16, 32, 48, 64), mỗi mức chạy 2 phút với 13 file 1080p30, và xuất CSV. CPU của nguồn giả lập được đo tách riêng. Script ghi kèm thông tin thiết bị và `Capabilities` vào kết quả.

### API contract (mức tài nguyên)

- `POST /cameras`: tạo camera. Body gồm tên, địa chỉ RTSP, FPS camera, width, height, enabled. Trả 201 kèm bản ghi (URL đã che mật khẩu) và trạng thái ban đầu.
- `GET /cameras`, `GET /cameras/{id}`: danh sách / chi tiết, kèm trạng thái tóm tắt.
- `PATCH /cameras/{id}`: sửa một phần cấu hình. Response cho biết thay đổi có gây khởi động lại worker hay không.
- `DELETE /cameras/{id}`: xoá camera, dừng worker, giữ lại sự kiện cũ.
- `GET /cameras/{id}/status`: trạng thái, thời điểm đổi trạng thái gần nhất, Uptime, Số lần kết nối lại, lỗi gần nhất, FPS nhận, FPS nguồn, độ phân giải gốc.
- `GET /events`: lọc theo camera và khoảng thời gian, có phân trang.
- `GET /system`: Capabilities và snapshot metrics hiện tại.
- WebSocket:
  - Trình duyệt gửi lên các message JSON: `subscribe` (ô, camera, FPS ô), `set_fps` (ô, FPS ô), `unsubscribe` (ô), và báo cáo Trễ hệ thống.
  - Server gửi xuống: message nhị phân cho ảnh (header gồm camera, `frame_id`, `t_recv`, `t_sent`, sau đó là JPEG), và các message JSON loại `status`, `event`, `metrics`.

### Schema

- `cameras`: id, tên, địa chỉ RTSP, FPS camera, width, height, enabled, Số lần kết nối lại, thời điểm tạo, thời điểm cập nhật.
- `events`: id, camera id, thời điểm, trạng thái trước, trạng thái sau, loại, lý do.
- SQLite bật chế độ WAL.

## Testing Decisions

- **Thế nào là một test tốt:** test hành vi nhìn thấy được từ bên ngoài qua interface công khai của module (đầu vào → đầu ra / trạng thái / hành động), không test chi tiết bên trong. Không phụ thuộc thời gian thật: các module cần thời gian nhận đồng hồ giả từ bên ngoài. Test phải chạy được trên mọi máy có Python và ffmpeg, không cần Docker hay GPU, trừ smoke test.
- **Các module được test (người dùng chọn: tất cả):**
  - **Camera Supervisor:** toàn bộ bảng chuyển trạng thái; backoff tăng dần, có trần, có jitter trong biên; backoff reset sau khi ổn định; Uptime về 0 khi có Sự cố và khi đổi cấu hình; đổi cấu hình không tăng Số lần kết nối lại và không sinh cảnh báo; decoder treo (process sống nhưng không có ảnh) dẫn tới Sự cố.
  - **Worker / tách JPEG:** ảnh bị cắt qua nhiều đoạn, nhiều ảnh trong một đoạn, byte rác trước SOI. Integration: chạy ffmpeg thật với nguồn `testsrc` của lavfi, kiểm tra nhận được ảnh JPEG hợp lệ đúng nhịp; kill process thì sự kiện thoát được phát.
  - **Command Builder + Platform Probe:** cấu hình camera + profile `cpu` sinh ra tham số đúng; profile không khả dụng lùi về `cpu` kèm lý do; Probe phân tích đúng output mẫu của `ffmpeg -hwaccels`, `-encoders`, `-filters`; thiếu công cụ thì vẫn trả về Capabilities hợp lệ.
  - **Delivery:** FPS ô thực tế = min(...); không gửi lại `frame_id` cũ; client chậm thì bỏ ảnh, không tăng bộ nhớ; nhiều ô cùng camera dùng chung byte.
  - **Registry + API:** CRUD qua TestClient của FastAPI với SQLite tạm; mật khẩu bị che trong mọi response; dữ liệu sai bị từ chối; PATCH báo đúng việc có khởi động lại worker hay không; xoá camera thì worker bị dừng (dùng worker giả).
- **Smoke test end-to-end** (script, chạy với Docker Compose): đăng ký camera → chờ Đã kết nối → dừng publisher → thấy Mất kết nối → Đang kết nối lại → bật lại publisher → thấy Đã kết nối, và có sự kiện được ghi.
- **Prior art:** repo chưa có code hay test. Dùng pytest (kèm hỗ trợ asyncio) làm nền tảng.

## Out of Scope

- Profile decode bằng phần cứng (VideoToolbox, CUDA/NVDEC, VAAPI/QSV, D3D11VA) và chế độ `DECODE=auto`. Kiến trúc đã chừa chỗ cho chúng (module 3, 4).
- Đo GPU thật (nvidia-smi, intel_gpu_top, powermetrics). Giai đoạn 1 chỉ hiển thị N/A kèm lý do.
- Cách chạy native ngoài Docker.
- Relay nguyên luồng qua WebRTC/HLS (đã loại, xem ADR 0001).
- Nhiều độ phân giải cho cùng một camera (ô lớn và ô nhỏ có kích thước khác nhau).
- Xác thực người dùng, phân quyền, TLS.
- Lưu bố cục lưới phía server, hoặc nhiều người dùng có bố cục riêng.
- Ghi hình, phát lại, PTZ, phân tích AI.
- Chạy phân tán trên nhiều máy. Phần này chỉ phân tích trong report (điểm nghẽn khi lên 80+ camera).

## Further Notes

- **Số liệu đã đo** (Apple M4, 4 P-core + 6 E-core, 16 GB, 2026-12-07):
  - Decode 1080p30 bằng CPU, 1 thread, tốn khoảng 1/6 core.
  - Decode + hạ về 15 fps + thu nhỏ 640x360 + JPEG tốn thêm ~19% (0.93 s so với 0.78 s cho clip 4.6 s); ảnh JPEG trung bình ~30 KB.
  - VideoToolbox tốn CPU ít hơn khoảng 7 lần (dữ liệu cho phần hướng cải thiện).
  - Docker VM trên máy này được cấp 10 CPU và ~10 GB RAM.
- **Ước lượng cần xác nhận bằng benchmark:**
  - 32 camera ≈ 6.5 core. Ước lượng này lạc quan vì có E-core.
  - RAM ~50 MB cho mỗi process ffmpeg.
  - Băng thông nhận vào 80 × 20 Mbps ≈ 1.6 Gbps, vượt mạng LAN 1 Gbps.
- **Rủi ro chưa kiểm chứng:**
  - Timestamp nhảy về 0 ở điểm nối vòng lặp video.
  - Bản ffmpeg trong image có filter `drawtext` hay không. Cần có để đo Trễ toàn trình; bản Homebrew trên máy dev không có.
- **Dữ liệu video:** 17 file H.264 có thông số lẫn lộn (800x600 đến 1080p, 24–60 fps, `fall2` và `lpr` có B-frame). GOP từ 0.5 s đến 10.4 s (`fall2.mp4`: keyframe ở 0 s và 10.42 s; bản ghi cũ "tối đa 4.17 s" chỉ đúng với `lpr`); đây là căn cứ cho T_startup.
- **Thứ tự triển khai gợi ý** (mỗi bước chạy được và kiểm tra được):
  1. Source Simulator.
  2. Registry + Probe + Command Builder + Worker + Frame Hub.
  3. Delivery + Web UI.
  4. Supervisor + Event Store.
  5. Metrics.
  6. Mở rộng lên 32 camera và chạy benchmark.
