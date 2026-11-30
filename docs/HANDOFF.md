# Bàn giao sang phiên chạy trên PC

Tài liệu này dành cho phiên Claude Code chạy trực tiếp trên PC (thư mục làm việc
`D:\Work\Projects\000.BRC-AI`). Phiên đó không có nội dung cuộc trò chuyện gốc,
nên mọi thứ cần biết nằm ở đây và trong các file được liên kết.

## Bối cảnh

- Ý tưởng xuất phát từ một video minh họa "Claude Code cross-session messaging":
  Opus làm kiến trúc, Sonnet là phiên chính, các phiên Haiku làm worker, có một
  khối "JEV message router" đứng giữa.
- Phần nghiên cứu được làm trong một phiên cloud ngày 2026-11-25. Phiên cloud
  không nối được vào PC: trang Settings → Code → Remote Control của ứng dụng
  desktop trên PC chỉ có công tắc "Connect new sessions to Remote Control",
  không có danh sách thư mục để chia sẻ.
- Vì vậy các bước cần máy thật (chạy thử Claude Code, gọi Jev bằng khóa thật,
  đọc dự án đang dùng Jev) chuyển sang phiên trên PC.

## Đã xác lập

- Tầng nhắn tin giữa các phiên đã có sẵn trong Claude Code, không cần tự viết.
  Chi tiết: [reference/claude-code-cross-session.md](reference/claude-code-cross-session.md).
- Jev là mô hình ra quyết định qua API đóng, trả về lựa chọn kèm xác suất.
  Chi tiết: [reference/jev-api.md](reference/jev-api.md).
- Các dự án mã nguồn mở tương tự và lý do không chọn làm nền:
  [reference/open-source-survey.md](reference/open-source-survey.md).
- Kiến trúc và lộ trình: [PLAN.md](PLAN.md).

## Chưa biết, cần phiên trên PC trả lời

1. **Dự án "bvn aidd".** Người dùng cho biết có một dự án tên gần như vậy đang
   dùng Jev để định tuyến và quyết định độ lớn task. Phiên cloud không tìm thấy
   repo nào tên chứa "aidd". Hãy tìm nó trong `D:\Work\Projects\000.BRC-AI`,
   đọc các câu hỏi Jev, ngưỡng và cách ánh xạ độ lớn task sang model, để tái sử
   dụng thay vì viết lại.
2. **Hệ điều hành chạy Claude Code:** Windows gốc hay WSL 2. Hai môi trường này
   không nhắn được cho nhau, nên toàn bộ các phiên phải ở cùng một bên.
3. **Phiên bản Claude Code** (`claude --version`): cần từ v2.1.224, hoặc từ
   v2.1.234 nếu chạy Windows gốc.
4. **Dự án đích gồm những phần nào** (frontend, backend, database…), để đặt tên
   và phạm vi cho các worker.
5. **Gọi Jev qua đâu:** trực tiếp TypeSafe hay qua một gateway.

## Việc cần làm trước (giai đoạn 0)

Cập nhật 2026-11-28: các bước 2 và 3 đã chạy trên Linux trong một phiên cloud,
kết quả ở [phase0-results.md](phase0-results.md). Trên PC còn phải làm bước 1,
4, 5, 6 và lặp lại bước 2 để xác nhận trên đúng hệ điều hành đó.

Cập nhật 2026-11-28, phiên trên PC: cả sáu bước đã làm xong trên Windows gốc
(Claude Code 2.1.293). Kết quả ở mục "Kết quả trên PC" của
[phase0-results.md](phase0-results.md); cách bộ Kit AIDD dùng Jev ở
[reference/aidd-jev.md](reference/aidd-jev.md). Jev gọi trực tiếp TypeSafe,
không qua gateway. Danh sách dưới đây giữ lại để đối chiếu.

Làm theo thứ tự; ghi kết quả vào `docs/phase0-results.md`.

1. Ghi lại hệ điều hành và `claude --version`.
2. Thử nhắn tin giữa hai phiên có tên:
   - Terminal A: `claude --name architect --model opus`
   - Terminal B: `claude --name builder --model sonnet`
   - Trong A, gõ `/peers` để xem B có hiện không, rồi yêu cầu Claude gửi một
     tin cho `@builder` và kiểm tra B nhận được.
3. Kiểm tra ba điểm tài liệu chưa nói rõ:
   - Phiên headless `claude -p` với `crossSessionInbound` là `accept` sống bao
     lâu khi chờ tin.
   - Hook `PreToolUse` có khớp được công cụ `SendMessage` không, và có chặn
     được lời gọi không.
   - Tin do một script tự gửi vào socket (`CLAUDE_CODE_MESSAGING_SOCKET`) mang
     tên người gửi là gì.
4. Gọi thử Jev bằng khóa trong biến môi trường `TYPESAFE_API_KEY` với request
   mẫu ở [reference/jev-api.md](reference/jev-api.md). Không ghi khóa vào file
   nào trong repo.
5. Tìm và đọc dự án "bvn aidd" (mục 1 ở trên).
6. Thử graphify trên dự án đích (hơn 1.000 file) theo mục "Cách đo" trong
   [reference/graphify.md](reference/graphify.md): cài `graphifyy`, dựng đồ thị
   chỉ từ code, nối `graphify-mcp` vào một phiên, so token và kết quả có và
   không có đồ thị. Không cài hook của graphify.

## Sau giai đoạn 0

Giai đoạn 1 đã có mã (gói `pwf`, xem README). Trên PC: cài bằng
`pip install -e .`, chạy `pwf init` rồi `pwf up` trong dự án đích, và báo lại
những gì hỏng. Sau đó tiếp tục giai đoạn 2 trong [PLAN.md](PLAN.md).

Để thử router Jev thật: đặt `TYPESAFE_API_KEY`, rồi trong dự án đã `pwf init`
chạy `pwf route --from <tiền-tố>-builder --to <tên-worker> "<tin assign>"`. Lệnh
in câu trả lời của Jev và quyết định, không gửi tin. Nếu response khác dạng
trong [reference/jev-api.md](reference/jev-api.md) thì sửa `pwf/router.py`.
