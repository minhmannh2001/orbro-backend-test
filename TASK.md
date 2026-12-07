# [ORBRO Vina] Backend Engineer Test C (2026.11)

> Bản chép lại từ trang Notion của đề bài (truy cập 2026-12-07):
> https://app.notion.com/p/ORBRO-Vina-Backend-Engineer-Test-C-2026-11-4276ca680e6380ebaeb4c380fe213ae3
> File đính kèm `Video_BE.zip` (417.2 MiB) đã giải nén vào `data/`.

## 1. Hướng dẫn chung

Bài test này nhằm đánh giá cách ứng viên hiểu một vấn đề sát với thực tế công việc, cách ứng dụng công cụ AI, và khả năng tạo ra kết quả có thể tái lập (reproducible).

Việc đánh giá sẽ xem xét đồng thời các khía cạnh sau:

- **Mức độ hiểu công việc:** Kỹ sư Backend có hiểu cấu trúc dịch vụ và các vấn đề vận hành thực tế hay không.
- **Khả năng ứng dụng AI:** Có sử dụng công cụ AI cho quá trình thiết kế, triển khai và kiểm chứng hay không (thay vì chỉ sao chép đơn thuần).
- **Mức độ hiểu của bản thân và khả năng kiểm chứng:** Ứng viên có thể tự giải thích và chỉnh sửa đầu ra đã nộp hay không, đồng thời các căn cứ và nguồn trích dẫn có thể xác minh được không.

*Lưu ý về thời hạn và quy cách nộp bài:*

- Thời hạn nộp bài tối đa là **7 ngày** kể từ ngày bắt đầu nhận bài test.
- **Sau khi xem kỹ nội dung đề bài, ứng viên vui lòng phản hồi lại ngày dự kiến hoàn thành và nộp bài.**
- Trước thời hạn deadline (7 ngày), ứng viên được phép chủ động nộp lại bài **1 lần duy nhất** để bổ sung hoặc chỉnh sửa. Các bài nộp lại sau khi đã quá hạn sẽ không được chấp nhận.
- Ngôn ngữ trình bày có thể chọn Tiếng Hàn hoặc Tiếng Anh. Nếu viết bằng Tiếng Việt, vui lòng đính kèm 1 đoạn tóm tắt bằng Tiếng Anh.

## 2. Tài liệu cần nộp

- **Báo cáo:** Bao gồm bài tập đã chọn, phân tích vấn đề, phương pháp triển khai, kết quả đo lường, hạn chế và hướng cải thiện. Khuyến nghị phần nội dung chính (body) tối đa 2 trang A4; các phần code, nhật ký sử dụng AI và danh sách nguồn trích dẫn không tính vào giới hạn dung lượng này.
- **Code:** Nộp dưới dạng GitHub Repository hoặc file zip.
- **README:** Bao gồm cách cài đặt, cách chạy, môi trường thực thi, cấu trúc file chính và cách xác nhận/chạy demo.
- **Demo hoặc Tài liệu kết quả:** Đính kèm các tài liệu cần thiết như video chạy thử, ảnh chụp màn hình, log thực thi, hoặc hình ảnh kết quả.
- **Nhật ký sử dụng AI:** Ghi rõ tên công cụ, tên mô hình, phiên bản, mục đích sử dụng, ít nhất 5 đoạn hội thoại chính, và những nội dung ứng viên đã tự kiểm tra, chỉnh sửa.
- **Đánh giá quá trình sử dụng AI (AI Retrospective):** Viết khoảng 300~500 chữ trình bày rõ những khâu AI đã hỗ trợ hiệu quả, những nội dung bạn phải tự kiểm chứng (verify) thủ công, và các trường hợp AI xử lý còn thiếu sót hoặc sai lệch.
- **Danh sách nguồn trích dẫn:** URL và ngày truy cập của các mô hình, thư viện, tài liệu, dữ liệu công khai... đã sử dụng.

> **Lưu ý quan trọng:**
> - Chỉ sử dụng các thông tin có thể xác minh công khai. Việc đưa ra khẳng định không có nguồn, code không thể thực thi, hoặc cấu trúc triển khai mà ứng viên không thể tự giải thích sẽ bị trừ điểm.
> - Kết quả đo lường phải được viết dựa trên giá trị xác nhận trong môi trường thực thi thực tế. Ghi kèm thông tin thiết bị chạy (CPU, GPU, RAM...). Nếu ghi hiệu năng dự kiến ở một cấu hình khác, phải giải thích kèm theo căn cứ.

## 3. Lựa chọn bài tập

Vui lòng chọn **1 trong 2** bài tập dưới đây để triển khai:

- **B1.** Hệ thống quản lý camera và streaming video
- **B2.** Hệ thống AI phát hiện sự kiện xâm nhập

Hệ thống bạn chọn triển khai phải hoạt động được trong thực tế, đồng thời người chấm có thể tái hiện (reproduce) quá trình chạy code dựa trên hướng dẫn từ README.

Cả hai bài tập đều yêu cầu triển khai nhận đầu vào video dựa trên luồng RTSP camera (RTSP camera stream). Ứng viên cần thiết lập phát lặp lại (loop) file video mà công ty cung cấp dưới dạng luồng RTSP trên môi trường local, sau đó sử dụng API đăng ký camera để thêm địa chỉ RTSP này vào hệ thống và tiến hành triển khai các chức năng tiếp theo.

### B1. Hệ thống quản lý camera và streaming video

**Mục tiêu:** Triển khai hệ thống cho phép giám sát nhiều luồng video trên giao diện web, đồng thời quản lý thông tin camera và trạng thái của các luồng stream.

**Yêu cầu triển khai:**

- Có thể giám sát video trên giao diện web.
- Phát lặp lại file video được cung cấp thành luồng RTSP trên môi trường local.
- Triển khai API đăng ký camera RTSP.
- Nhận đầu vào là luồng RTSP từ camera đã đăng ký.
- Hiển thị đồng thời tối thiểu 4 video.
- Cấu trúc hệ thống có khả năng mở rộng (scale) lên đến 32 kênh.
- Màn hình hiển thị video dạng lưới (grid).
- Tính năng thay đổi FPS cho từng ô trong grid.
- Hiển thị trạng thái theo từng kênh: Đã kết nối, Mất kết nối, Đang kết nối lại.
- Hiển thị FPS hoặc độ trễ (latency) theo từng kênh.
- Hiển thị mức sử dụng CPU, GPU, Memory.

**Yêu cầu quản lý camera:**

- API Đăng ký (Create), Tra cứu (Read), Sửa (Update), Xóa (Delete) camera.
- Quản lý các thiết lập camera như RTSP URL, độ phân giải, FPS...
- Tra cứu trạng thái của từng camera.

**Giám sát trạng thái:**

- Phát hiện lỗi kết nối stream.
- Đánh giá là có sự cố (장애) khi không nhận được frame nào trong một khoảng thời gian nhất định.
- Thử tự động kết nối lại (auto-reconnect).
- Ghi log số lần kết nối lại hoặc trạng thái gần nhất.
- Hiển thị thời gian hoạt động liên tục (uptime) theo từng kênh.

**Điểm cộng (Bonus points):**

- Khi thay đổi cấu hình, áp dụng ngay vào luồng stream đang chạy.
- Gửi cảnh báo hoặc lưu lại sự kiện khi xảy ra sự cố.

**Nội dung cần có trong báo cáo:**

- **Cấu trúc hệ thống:** Đầu vào video, nhận stream, giải mã (decoding), truyền tải lên giao diện web, API hoặc màn hình quản trị.
- **Quyết định thiết kế cốt lõi:** Phương thức xử lý stream, cấu trúc xử lý đồng thời, cách điều khiển FPS theo từng ô grid, phương pháp giám sát trạng thái.
- **Kết quả đo lường:** Số kênh xử lý đồng thời, FPS theo từng kênh, độ trễ, mức sử dụng CPU, GPU, bộ nhớ.
- **Xem xét khía cạnh vận hành & mở rộng:** Xử lý đứt stream, decoder bị treo, tăng dung lượng bộ nhớ, xác định điểm nghẽn (bottleneck) đầu tiên khi nâng từ 8 kênh lên 80 kênh trở lên.

### B2. Hệ thống AI phát hiện sự kiện xâm nhập

**Mục tiêu:** Triển khai hệ thống giám sát video trên giao diện web, có khả năng phát sinh sự kiện (event) khi có người hoặc xe cộ đi vào khu vực cần phát hiện (RoI - Region of Interest).

**Yêu cầu triển khai:**

- Có thể giám sát video trên giao diện web.
- Phát lặp lại file video được cung cấp thành luồng RTSP trên môi trường local.
- Triển khai API đăng ký camera RTSP.
- Nhận đầu vào là luồng RTSP từ camera đã đăng ký.
- **Thiết lập khu vực phát hiện (RoI):** Tùy chọn thiết lập qua tọa độ hình chữ nhật, tọa độ đa giác, file cấu hình (config file), hoặc giao diện UI đơn giản.
- Phát hiện đối tượng người hoặc xe cộ (được phép sử dụng các mô hình pre-trained công khai).
- Đánh giá xem đối tượng được phát hiện có đi vào khu vực chỉ định hay không.
- Lưu dữ liệu về sự kiện xâm nhập.
- Lưu sự kiện theo từng camera đã đăng ký.
- Tra cứu danh sách sự kiện trên giao diện web.
- Hiển thị trạng thái hoặc cảnh báo trên giao diện web khi phát sinh sự kiện.

**Mỗi sự kiện phải bao gồm tối thiểu các thông tin sau:**

- Thời gian phát sinh.
- ID Camera.
- Loại sự kiện.
- Lớp đối tượng (Object class).
- ID khu vực phát hiện.
- Giá trị độ tin cậy (Confidence score).
- Hình ảnh chụp lại (Capture) hoặc số thứ tự khung hình (Frame number).

**Điểm cộng (Bonus points):**

- Xử lý để không phát sinh sự kiện trùng lặp khi cùng một đối tượng tiếp tục dừng/ở lại trong khu vực phát hiện.
- Phân biệt rõ các trạng thái: Đi vào (Enter), Lưu lại (Dwell/Loiter), Đi ra (Exit).
- Truyền tải sự kiện theo thời gian thực qua WebSocket, SSE, hoặc webhook...
- Lưu lại ảnh chụp màn hình cảnh xảy ra sự kiện.

**Nội dung cần có trong báo cáo:**

- Phương pháp phát video local thành luồng RTSP.
- Cấu trúc API đăng ký camera và phương pháp quản lý địa chỉ RTSP đã đăng ký.
- Phương pháp thiết lập khu vực phát hiện (RoI).
- Mô hình phát hiện đối tượng đã sử dụng và lý do lựa chọn.
- Logic đánh giá xâm nhập: Dựa trên tâm đối tượng, mức độ đè lấp bounding box, hay cách xử lý đối tượng nằm trên đường ranh giới.
- Phương pháp chống sự kiện trùng lặp: Debounce, xử lý lưu lại, xử lý tái xâm nhập...
- Cấu trúc dữ liệu của sự kiện.
- Kết quả đo lường: FPS suy luận (Inference FPS), độ trễ, mức sử dụng CPU, mức sử dụng GPU, VRAM, dung lượng bộ nhớ.

📎 `Video_BE.zip` (417.2 MiB)

## 4. Tiêu chí đánh giá

| Hạng mục | |
|---|---|
| Mức độ hiểu bài tập | 15% |
| Mức độ hoàn thiện của bản triển khai | 30% |
| Cấu trúc hệ thống và quyết định thiết kế | 20% |
| Xem xét khía cạnh vận hành & mở rộng | 15% |
| Chất lượng code và khả năng tái lập thực thi | 10% |
| Quá trình ứng dụng AI và tự kiểm chứng | 10% |

**Chúc bạn tự tin làm bài và đạt kết quả cao nhất**

**ORBRO rất mong chờ được đón nhận những góc nhìn và giải pháp đột phá từ bạn!**
