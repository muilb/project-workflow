# project-workflow

Hệ thống phối hợp nhiều phiên Claude Code trên cùng một máy: một phiên kiến trúc
(architect), một phiên xây dựng (builder) và các phiên worker, nhắn tin cho nhau
bằng tính năng cross-session messaging có sẵn của Claude Code. Jev (mô hình ra
quyết định của TypeSafe AI) chọn phiên nhận tin và ước lượng độ lớn của task.

## Dùng thử

Cần Python 3.9 trở lên, git, Claude Code từ v2.1.224, và tmux (Linux, macOS, WSL)
hoặc Windows Terminal.

```bash
pip install -e .
```

Trong thư mục dự án đích:

```bash
pwf init
```

Lệnh này sinh `.workflow/team.yaml` với ba phiên (architect, builder, một
worker). Xem lại file rồi bật cả cụm:

```bash
pwf up
```

Trên Windows không có Windows Terminal, `pwf up` mở mỗi phiên trong một cửa sổ
console riêng (backend `console`).

`pwf status` xem trạng thái, `pwf down` tắt. Mỗi phiên trừ architect chạy trong
một git worktree riêng ở `../<tên-dự-án>.worktrees/`. Một hook chặn mọi tin gửi
tới phiên ngoài danh sách `can_send_to` của phiên gửi.

Các phiên trao đổi bằng bốn mẫu tin cố định: `assign` (giao việc), `result`
(kết quả), `blocked` (bị chặn), `signoff` (ký duyệt). Tin sai mẫu bị chặn.
`pwf tasks` cho biết mỗi task đang ở bước nào.

Router Jev tắt theo mặc định. Bật bằng `router: jev` trong `.workflow/team.yaml`,
với khóa trong biến môi trường `TYPESAFE_API_KEY`. Lúc đầu nó chỉ quan sát: hỏi
Jev và ghi log, không chặn hay đổi gì. Đặt `mode: enforce` trong
`.workflow/thresholds.yaml` để áp dụng. Xem trước quyết định cho một tin bằng
`pwf route`.

`pwf check` rà cấu hình và chạy trước mỗi `pwf up`. Mỗi task dừng lại sau 12
tin để hai phiên không nhắn qua lại mãi; mở lại bằng `pwf reopen <mã-task>`.
Bỏ một task giữa chừng thì đóng nó bằng `pwf cancel <mã-task>`.

`pwf init --workers 3` bật sẵn ba worker. `pwf status --watch 5` là bảng trạng
thái của cả cụm. `pwf router-stats` tổng hợp log quyết định của router.

Mọi giai đoạn trong kế hoạch đã có mã. Đã chạy trên Linux và Windows 10, và router đã
gọi Jev thật ở chế độ chỉ quan sát. Còn thiếu: một task thật với cụm
phiên tương tác đã đi hết vòng trên Windows. Còn thiếu: chỉnh ngưỡng router
theo log thật.
Xem [docs/phase0-results.md](docs/phase0-results.md).

## Đọc theo thứ tự

1. [docs/HANDOFF.md](docs/HANDOFF.md): bối cảnh và việc cần làm tiếp trên PC.
2. [docs/phase0-results.md](docs/phase0-results.md): những gì đã chạy thử thật.
3. [docs/PLAN.md](docs/PLAN.md): kiến trúc và các giai đoạn.
4. Tài liệu tham khảo đã kiểm chứng:
   - [docs/reference/claude-code-cross-session.md](docs/reference/claude-code-cross-session.md)
   - [docs/reference/jev-api.md](docs/reference/jev-api.md)
   - [docs/reference/aidd-jev.md](docs/reference/aidd-jev.md)
   - [docs/reference/open-source-survey.md](docs/reference/open-source-survey.md)
   - [docs/reference/graphify.md](docs/reference/graphify.md)
