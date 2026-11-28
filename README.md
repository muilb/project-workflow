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

Mới xong giai đoạn 1. Chưa có router Jev.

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
