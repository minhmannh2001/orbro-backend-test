# Nhật ký sử dụng AI

> Tài liệu này, kể cả phần Retrospective, do AI (Claude Code) soạn theo yêu cầu của ứng viên, dựa trên lịch sử
> hội thoại và git log. Ứng viên đã đọc lại. Các câu trích trong ngoặc kép là yêu cầu gốc của ứng viên.

## Công cụ

| | |
|---|---|
| Công cụ | Claude Code (CLI), phiên bản 2.1.341 |
| Mô hình | Claude Opus 5.5 (`claude-opus-5-5`), Anthropic |
| Công cụ đi kèm | Claude in Chrome (điều khiển Chrome để kiểm tra UI); skill `/grill-with-docs`, `/to-prd`, `/to-issues`, `/tdd` |
| Thời gian | 2026-12-07 → 2026-12-13 |

## Mục đích sử dụng

1. **Thiết kế:** cùng AI phân tích đề và chốt thuật ngữ (`CONTEXT.md`), quyết định kiến trúc (`docs/adr/`), PRD và chia issue (`docs/prd/`, `docs/issues/`).
2. **Triển khai theo TDD:** mỗi issue đi qua bước lập kế hoạch (ứng viên duyệt), rồi viết test trước, code sau.
3. **Kiểm chứng:** chạy test với ffmpeg thật và Docker Compose; điều khiển Chrome để đo FPS, latency và bộ nhớ trên UI thật; benchmark.
4. **Giải thích:** sinh các trang HTML giải thích luồng dữ liệu (`docs/*.html`) để ứng viên tự hiểu và giải thích lại được code.

## Các đoạn hội thoại chính

### 1. Phân tích đề và chốt kiến trúc (2026-12-07)
- **Yêu cầu:** "tôi sẽ làm bài b1 trong đề này, hãy cùng tôi tìm hiểu thêm" (skill `/grill-with-docs`).
- **AI làm:** hỏi lần lượt từng quyết định, mỗi câu kèm đề xuất: backend tự decode hay relay H.264; mỗi camera một process ffmpeg hay một process chung; tách "FPS" thành FPS nguồn / FPS camera / FPS ô; thêm trạng thái "Đang kết nối" để lần khởi động đầu không bị tính là Sự cố.
- **Kết quả:** `CONTEXT.md`, ADR 0001 (backend decode), ADR 0002 (ffmpeg mỗi camera, xuất JPEG). Sau đó `/to-prd` và `/to-issues` sinh PRD và 15 issue.
- **Ứng viên quyết định:** khi tạo PRD, yêu cầu "cần thiết kế để dễ mở rộng sau này. sẽ có khả năng xác định môi trường để tận dụng tài nguyên có thể dùng". Từ yêu cầu này mới có Decode Profile và Platform Probe (module 3, 4 của PRD). Khi chia issue, yêu cầu issue "đủ nhỏ để có thể kiểm soát và vẫn có thể theo dõi kết quả", nên mỗi issue đều có mốc demo kiểm tra được.

### 2. Hiểu luồng dữ liệu và bộ nhớ của Frame Hub (issue 02, 2026-12-10)
- **Yêu cầu:** "có nhiều component… nên chưa nắm được luồng dữ liệu giữa chúng"; "sau khi đọc xong thì những ảnh kia có còn ở trong hub ko? kiểu hub càng ngày càng chứa nhiều dữ liệu".
- **AI làm:** vẽ sơ đồ luồng dữ liệu (`docs/backend-tracer.html`); giải thích Hub chỉ giữ ảnh mới nhất mỗi camera (ghi đè); đo RSS của backend trong 1 phút để chứng minh (ổn định ~45 MB).
- **Ứng viên kiểm tra:** chạy thử stack ("giờ làm sao thử chạy lên để xem sao"), và tự đặt câu hỏi về bộ nhớ của Hub thay vì chấp nhận thiết kế. AI phải đo để trả lời, không chỉ giải thích.

### 3. FPS riêng cho từng ô và client chậm (issue 06, 2026-12-10)
- **AI đề xuất, ứng viên duyệt:** FPS nguồn để sau (filter `fps` của ffmpeg làm mất thông tin này); "dùng chung byte" = 1 ffmpeg mỗi camera.
- **Kiểm chứng:** test với socket giả gửi chậm 300 ms/ảnh; AI cố ý đổi "một chỗ chờ mỗi ô" thành hàng đợi để chắc test bắt được lỗi (ảnh cũ dần tới 3.7 s, test fail). Trên Chrome: ô A 5 fps, ô B "yêu cầu 25 / thực tế 15", PID ffmpeg giữ nguyên khi đổi FPS.
- **Lỗi AI tự gây ra rồi sửa:** thông báo `cell` chỉ gửi khi FPS thực tế đổi, nên đổi 25 → 30 không cập nhật UI. Test bắt được.

### 4. Giám sát camera và tự kết nối lại (issue 07, 2026-12-12)
- **AI đề xuất, ứng viên duyệt:** kill worker ngay khi Mất kết nối (khác bảng trong PRD) để decoder treo không chiếm CPU lúc chờ backoff.
- **Kiểm chứng:** 18 unit test máy trạng thái với đồng hồ giả; dừng nguồn cam01 trên stack thật và ghi lại chuỗi badge trên Chrome.
- **Lỗi phát hiện:** test "che mật khẩu trong lỗi gần nhất" ban đầu không kiểm tra gì vì dòng lỗi cuối của ffmpeg không chứa URL. AI phát hiện khi thử bỏ phần che mà test vẫn pass, rồi đổi sang lấy 3 dòng cuối.

### 5. Số liệu PRD sai: GOP dài 10.4 s (đợt A, 2026-12-12)
- **Hiện tượng:** cam03 luôn có Số lần kết nối lại > 0 sau mỗi lần khởi động.
- **AI làm:** đo thời gian tới ảnh đầu tiên (2.7 / 4.7 / 10.4 s), đo khoảng cách keyframe của cả 17 video: `fall2.mp4` có keyframe ở 0 s và 10.42 s, trong khi PRD (do AI viết ở bước 1) ghi "GOP tối đa 4.17 s".
- **Sửa:** T_startup 10 → 15 s; sửa PRD. Restart 3 lần, không còn Sự cố nhầm.

### 6. Benchmark cho thấy chưa đạt 32 camera (đợt C, 2026-12-12/13)
- **Kết quả lần đầu:** gãy ở 16–32 camera; mỗi ffmpeg tốn 0.33–0.49 core, cao hơn nhiều so với ước lượng trong PRD.
- **AI làm:** đo từng phương án trên một file 1080p30: mặc định 0.46 core; `-threads 1` 0.32; thêm scale `bilinear` 0.245; chỉ decode 0.216 (mức sàn). Áp dụng `-threads 1` + `bilinear`, chạy lại benchmark 2 lần.
- **Ứng viên quyết định:** giữ benchmark trên compose riêng để không ảnh hưởng dữ liệu của stack demo; dừng giữa chừng khi cần tắt máy và tiếp tục hôm sau.

## Những gì ứng viên đã tự kiểm tra / chỉnh sửa

- **Duyệt kế hoạch trước khi viết code:** với mỗi issue, AI trình bày giao diện, danh sách test và các đề xuất lệch khỏi PRD; ứng viên trả lời "ok" rồi AI mới làm. Các đề xuất lệch PRD (FPS nguồn để sau, kill worker sớm, cắt webhook, gộp issue) đều được ứng viên duyệt.
- **Tự hiểu trước khi đi tiếp:** sau các issue 01, 02, 03 và 06, ứng viên yêu cầu trang HTML giải thích ("giải thích cho tôi cách hoạt động…", "vẽ 1 sơ đồ html…", "ở issue này, đã làm gì") và hỏi lại phần chưa rõ: luồng dữ liệu giữa các thành phần, bộ nhớ của Hub, issue 07 làm gì.
- **Kiểm soát việc đưa code lên GitHub:** chỉ commit/push sau khi xem kết quả và đồng ý; dùng tài khoản GitHub cá nhân thay vì tài khoản công ty.
- **Ưu tiên theo hạn nộp:** hỏi "nên làm như thế nào, gộp những cái nào lại", rồi chấp nhận gộp thành 4 đợt và hoãn issue 05 (màn quản trị) và 14 (đo trễ toàn trình thủ công).
- **Kiểm chứng tự động thay vì tin lời AI:** toàn bộ kết luận trong báo cáo dựa trên test chạy được (`python3 -m pytest`, `scripts/smoke.py`) và số đo trong `bench/`, không dựa trên ước lượng.

## AI Retrospective

**AI hỗ trợ hiệu quả ở đâu.** Phần đáng giá nhất là giai đoạn thiết kế. Thay vì đọc đề rồi viết code ngay, AI hỏi
lần lượt từng quyết định và luôn kèm đề xuất. Nhờ vậy những chỗ mơ hồ trong đề được làm rõ sớm: "FPS" có ba nghĩa
khác nhau, cần thêm trạng thái "Đang kết nối" để lần khởi động đầu không bị tính là sự cố, và trạng thái thuộc về
camera chứ không thuộc về ô. Thứ hai là cách làm TDD theo từng lát mỏng. Mỗi issue có một mốc demo nhỏ, test viết
trước code, nên lỗi lộ ra ngay trong issue đó. Thứ ba, AI tự đo bằng công cụ thật (ffmpeg `-benchmark`, psutil,
điều khiển Chrome để đọc FPS và bộ nhớ trên giao diện) thay vì đoán, và các trang HTML giải thích giúp tôi nắm luồng
dữ liệu để tự giải thích lại được hệ thống.

**Những gì phải tự kiểm chứng.** Mọi con số AI đưa ra trước khi đo đều cần xem lại. PRD do AI viết ghi GOP dài
nhất của bộ video là 4.17 s; đo thật thì `fall2.mp4` là 10.4 s, nên camera này bị báo sự cố nhầm mỗi lần khởi động.
Ước lượng "32 camera ≈ 6.5 core" quá lạc quan: benchmark đầu tiên gãy ở 16–32 camera vì mỗi ffmpeg tốn gần nửa
core. Kết quả trên giao diện (badge, toast, FPS từng ô) phải được xem trên trình duyệt thật, vì test với TestClient
không bắt được lỗi thiếu thư viện WebSocket trong Docker.

**AI còn thiếu sót hoặc sai ở đâu.** Có những test do AI viết chạy qua nhưng không kiểm tra điều nó tuyên bố: test
che mật khẩu trong thông báo lỗi pass cả khi bỏ phần che, vì dòng lỗi được chọn không chứa URL. Cách khắc phục là
yêu cầu mỗi test pass ngay từ đầu phải qua một lần "đột biến" code để chứng minh test có thể fail. AI cũng có lúc
viết sai dữ liệu test rồi phải sửa test chứ không phải sửa code, và dùng lệnh không có trên macOS (`timeout`) làm
một lần chạy test không có kết quả mà thoạt nhìn tưởng là pass. Bài học chung: AI làm nhanh và có hệ thống, nhưng
mỗi khẳng định phải có một phép đo hoặc một test có thể fail đứng sau.
