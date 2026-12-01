# Kết quả giai đoạn 0

Chạy ngày 2026-11-28 trong container Linux của một phiên cloud, **không phải
trên PC**. Claude Code v2.1.332, các phiên thử dùng model Haiku. Phần chạy
trên PC nằm ở mục "Kết quả trên PC" bên dưới.

## Đã kiểm chứng

| Câu hỏi | Kết quả |
|---|---|
| Hai phiên có tên thấy nhau không | Có. `ListAgents` liệt kê phiên kia theo tên, kèm định danh ngắn (`pw-builder [46ed9e]`), trạng thái `idle`/`busy` |
| Gửi và nhận tin | Có. `SendMessage` trả về `success: true` và `msg_id`; phiên nhận thấy đúng tên người gửi và trả lời lại được |
| Hook `PreToolUse` có khớp `SendMessage` không | Có, với `matcher: "SendMessage"`. Hook nhận `tool_input` gồm `to`, `message`, `summary` |
| Hook có chặn được không | Có. Thoát mã 2 thì tin không được gửi, stderr trả về cho Claude |
| Hook có đổi được người nhận không | Có. Trả `hookSpecificOutput.updatedInput` với `to` khác thì tin đi tới phiên mới; phiên gửi thấy người nhận thật trong kết quả |
| Phiên `claude -p` sống bao lâu khi chờ tin | Không chờ. Phiên một lượt thoát ngay khi xong (khoảng 6 giây). Tin trả lời đến trong lúc nó còn chạy thì vẫn được xử lý |
| Giữ phiên headless sống để nhận tin | Được, bằng `--input-format stream-json` và giữ stdin mở. Tin đến lúc rảnh mở một lượt mới |
| `--append-system-prompt-file` | Dùng được, dù `claude --help` không liệt kê riêng |
| Graphify dựng đồ thị chỉ từ code | Được: `GRAPHIFY_BACKEND=none graphify update .` (bản 0.9.119), không gọi LLM. `graphify-mcp <graph.json>` chạy qua stdio |

## Ghi nhận thêm

- `claude --bg` từ chối chạy trong thư mục chưa được tin cậy ("Workspace not
  trusted"); phải mở `claude` tương tác một lần ở thư mục đó trước. Mỗi
  worktree mới là một thư mục mới nên sẽ gặp hộp thoại này lần đầu.
- `SendMessage` là công cụ nạp trễ: phiên gọi `ToolSearch` trước lần gửi đầu.
- Mọi phiên cùng người dùng đều hiện trong `ListAgents`, kể cả phiên của dự án
  khác. Tiền tố tên là cần thiết.
- Graphify chia rất mịn: 246 file cho ra 381 cụm. Cụm không ánh xạ thẳng thành
  worker được, nên `pwf init` đề xuất worker theo thư mục.

## Chưa kiểm chứng được

- **Tin do script tự gửi vào socket.** Socket nằm ở `/tmp/cc-socks/<pid>.sock`.
  Hai dạng JSON đoán thử đều không được chuyển cho phiên nhận; định dạng dòng
  tin không có trong tài liệu. Không còn cần cho thiết kế, vì hook đã làm được
  việc chặn và đổi hướng.
- Phiên tương tác trong tmux: container này dừng ở màn hình chọn giao diện lần
  đầu nên không thử tiếp. `pwf up` tạo đúng cửa sổ tmux; phần còn lại cần máy
  đã đăng nhập.

## Hệ quả cho thiết kế

1. Quy tắc gửi tin ép được bằng hook, không chỉ dựa vào prompt vai trò. Giai
   đoạn 1 đã dùng: `pwf guard` chặn mọi `SendMessage` tới phiên ngoài
   `can_send_to`.
2. Jev đứng giữa đường được. Router ở giai đoạn 3 có thể là một hook
   `PreToolUse` tự gọi Jev rồi đổi `to` hoặc chặn, thay vì trông vào việc
   Claude nhớ gọi công cụ `route` trước khi gửi.
3. Worker nên là phiên tương tác (tmux hoặc tab terminal). Phiên `-p` một lượt
   không ở lại nhận việc; cách giữ stdin mở chạy được nhưng không ai xem được
   phiên đó.

## Kết quả trên PC (2026-11-28)

Năm việc để lại cho phiên trên PC đã làm xong. Dự án đích là một bản sao cục bộ
của một repo C# thật (5.156 file, 4.079 file `.cs`), để không đụng repo gốc.

### 1. Môi trường

| Mục | Giá trị |
|---|---|
| Hệ điều hành | Windows gốc: Windows 10 Pro 10.0.19045. Máy có WSL 2 (Ubuntu 22.04) nhưng Claude Code chạy bên Windows |
| Claude Code | 2.1.293, đủ mức tối thiểu 2.1.234 cho Windows gốc |
| Python, git | 3.12.10, 2.45.2 |
| Windows Terminal | Không có (`wt` không có trên PATH) |
| tmux | Không có |

### 2. `pwf` trên Windows

`pip install -e .` cài được, 12 test ban đầu đạt. `pwf init` chạy đúng: nhận ra
repo git, đếm file, đề xuất ba worker theo thư mục cấp hai. `pwf up` tạo đúng
worktree và nhánh. Những chỗ hỏng:

| Chỗ hỏng | Hậu quả | Xử lý |
|---|---|---|
| Lệnh hook ghi đường dẫn bằng dấu `\`. Claude Code trên Windows chạy hook qua Git Bash, bash nuốt dấu `\` | Lệnh thoát mã 127, không phải mã 2, nên hook **không chặn gì**: mọi tin đều đi qua | Đã sửa: lệnh hook trên Windows dùng dấu `/`. Chạy được ở Git Bash, cmd và PowerShell |
| Không có Windows Terminal thì `pwf up` rơi về `print` | Không phiên nào được bật | Đã sửa: thêm backend `console`, mở mỗi phiên trong một cửa sổ console riêng; là mặc định khi không có `wt` |
| Backend `print` in `cd X && claude ...` | Không dán được vào PowerShell 5.1 (không có `&&`) | Đã sửa: trên Windows in theo cú pháp PowerShell |
| `pwf init --no-graph` báo "dưới 500 file" dù dự án có 5.156 file | Thông báo sai | Đã sửa |
| `.gitignore` được đọc và ghi ở chế độ văn bản | Trên Windows, file dùng LF sẽ bị đổi cả file sang CRLF | Đã sửa: giữ nguyên kiểu xuống dòng |
| `pip install graphifyy` thiếu phần phụ `mcp` | `graphify-mcp` có trên PATH nhưng thoát ngay với `ImportError`; phiên báo server `failed` và vẫn chạy tiếp, không ai biết | Đã sửa lời nhắc thành `graphifyy[mcp]`. `pwf` chưa tự kiểm tra server có khởi động được không |

Sau khi sửa: 15 test đạt trên Windows. Máy này đặt sẵn `PYTHONUTF8=1`; con số
đó chưa nói gì về máy Windows không đặt biến này (xem mục "Giai đoạn 2 đến 5
trên Windows").

Chưa thử được: backend `wt`, vì máy không có Windows Terminal. `pwf down` và
cột trạng thái của `pwf status` không biết phiên nào đang chạy ở backend
`console` (chỉ tmux mới biết).

### Hai phiên và hook trên Windows

Lặp lại phép thử của phiên cloud, dùng đúng file settings do `pwf up` sinh ra,
hai phiên headless model Haiku:

| Câu hỏi | Kết quả trên Windows |
|---|---|
| Hai phiên có tên thấy nhau không | Có. `ListAgents` liệt kê `pos3-builder [68c53a]`, trạng thái `idle` |
| Gửi và nhận tin | Có. `SendMessage` trả `success: true` và `msg_id`; phiên nhận (giữ stdin mở) mở lượt mới, thấy đúng tên người gửi và nội dung |
| Hook chặn tin ngoài `can_send_to` | Có, sau khi sửa dấu `\`. Phiên gửi nhận lại nguyên văn lý do chặn và không thử tên khác |
| Backend `console` | Mở được cửa sổ, tiến trình `claude` chạy với đúng tham số. Chưa có người nhìn vào cửa sổ để xác nhận hộp thoại tin cậy thư mục |

Phiên của Claude Desktop cũng hiện trong `ListAgents` của các phiên thử. Tiền
tố tên theo dự án vẫn là thứ duy nhất tách các dự án.

### 3. Jev

Gọi thẳng `https://api.typesafe.ai/v1/systemone` bằng khóa trong
`TYPESAFE_API_KEY`, không qua gateway: HTTP 200 sau khoảng 0,4 giây, model trả
lời là `jev-1.14.0`, 461 token đầu vào. Response thật và phần đối chiếu ở
[reference/aidd-jev.md](reference/aidd-jev.md). Hai điểm khác với ghi chú cũ:

- `confidence` của câu `choice` không bằng `probabilities[choice]` (0,66 so
  với 0,77).
- Với task mẫu đụng cả database lẫn API, câu `fits_any` chỉ được 0,53, tức rơi
  vào vùng giữa. Router phải có nhánh cho vùng này.

### 4. Dự án AIDD

Ghi ở [reference/aidd-jev.md](reference/aidd-jev.md). Ba điều quyết định thiết
kế router:

- Dự án được chỉ định không cài phần Jev; bộ câu hỏi lấy từ bản gốc của bộ Kit
  trên cùng máy.
- Độ lớn task do một cây quyết định bốn câu hỏi chấm, không do Jev. Model tra
  theo bảng (mức, bước).
- Bộ Kit không có ngưỡng xác suất nào để chép. Nó lấy thẳng `choice`, mỗi câu
  có sẵn lựa chọn "không đủ thông tin", và mặc định chỉ quan sát.

### 5. Graphify

Graphify 0.9.119, `GRAPHIFY_BACKEND=none`, không cài hook.

| Mục | Giá trị |
|---|---|
| Dựng đồ thị | 116 giây cho 4.492 file, không gọi LLM |
| Kích thước | 40.489 nút, 112.847 cạnh, 851 cụm |
| `graph.json` | 87 MB; `GRAPH_REPORT.md` 210 KB |
| `graphify-mcp` khởi động | Thêm khoảng 8 giây cho mỗi phiên |

Phép đo: 8 câu hỏi, mỗi câu chạy hai lượt bằng Haiku, một lượt chỉ có Read,
Grep, Glob, một lượt thêm `graphify-mcp` và một câu nhắc ưu tiên dùng đồ thị.
Đáp án chuẩn lấy bằng grep trước khi chạy.

| | Không đồ thị | Có đồ thị |
|---|---|---|
| Trả lời đúng | 8/8 | 8/8 |
| Token đầu vào (kể cả cache) | 788.949 | 941.220 (+19%) |
| Trong đó ghi cache | 79.513 | 96.925 (+22%) |
| Token đầu ra | 6.228 | 8.087 |
| Lượt gọi công cụ | 15 | 22 |
| Chi phí | 0,026 USD | 0,032 USD (+22%) |
| Thời gian trung bình mỗi câu | 9,0 giây | 17,6 giây |

Theo nhóm, token đầu vào: 5 câu cấu trúc tăng từ 512.602 lên 700.123; 3 câu
định vị chỗ sửa giảm từ 276.347 xuống 241.097, nhưng cả ba lượt đó đều không
gọi đồ thị lần nào, nên chênh lệch này là nhiễu giữa các lượt chạy.

Dù được nhắc, Haiku chỉ gọi đồ thị ở 3 trên 8 lượt (4 lời gọi), và lượt nào
gọi đồ thị cũng grep lại sau đó.

Kết luận: theo tiêu chí trong graphify.md (token không giảm rõ ở nhóm câu hỏi
cấu trúc thì tắt), **để graphify tắt cho dự án này**. Với mã C# đặt tên rõ
ràng, grep trả lời các câu "ai implement, ai gọi" trong một hoặc hai lượt.

Giới hạn của phép đo: câu hỏi do phiên này tự soạn, không phải task thật đã làm
xong; toàn câu hỏi tra cứu, không có lượt sửa mã nào; mỗi câu chỉ chạy một lần
mỗi bên; chỉ đo Haiku. Chưa đo loại câu hỏi mà grep yếu, ví dụ đường đi qua
nhiều tầng hoặc phạm vi ảnh hưởng của một thay đổi.

## Giai đoạn 2 đến 5 trên Windows (2026-11-30)

Chạy nhánh `claude/eloquent-albattani-oj2930` tại commit gộp `88a0e94`, trên
cùng máy và cùng dự án thử như trên (Windows 10 gốc, Python 3.12.10, Claude
Code 2.1.293).

### Bộ test

| Điều kiện | Kết quả |
|---|---|
| Máy như sẵn có (`PYTHONUTF8=1`, `PYTHONIOENCODING=utf-8`) | 67 qua, 0 hỏng |
| Gỡ hai biến đó, tức như một máy Windows thông thường | 29 qua, 16 hỏng, 22 lỗi; tất cả là `UnicodeDecodeError: 'charmap' codec can't decode byte 0x81` |
| Sau khi sửa, cả hai điều kiện | 71 qua, 0 hỏng |

38 chỗ hỏng đều nằm trong test, không nằm trong `pwf`: test đọc và ghi
`team.yaml`, `thresholds.yaml`, file vai trò mà không nêu bảng mã, nên Python
dùng cp1252 của máy. Đã thêm `encoding="utf-8"` cho mọi chỗ đó.

### Chỗ hỏng trong `pwf` khi máy không bật chế độ UTF-8

| Chỗ hỏng | Hậu quả | Xử lý |
|---|---|---|
| Đầu ra của `pwf` qua pipe hoặc file dùng bảng mã của máy | `pwf status`, `pwf tasks` in `D? án`, `Ch?a có task`. Phiên Claude chạy các lệnh này qua công cụ Bash sẽ đọc phải chữ mất dấu. In thẳng ra console thì không sao | Đã sửa: khi stdout hoặc stderr không phải console, `pwf` ghi UTF-8 |
| `pwf route ... -` đọc tin từ stdin bằng bảng mã của máy | Tin tiếng Việt gửi cho Jev bị vỡ dấu | Đã sửa: stdin không phải console thì đọc UTF-8 |
| Kết quả của git được giải mã bằng bảng mã của máy | `pwf up` văng `UnicodeDecodeError ... byte 0x9d` trong luồng đọc khi `git worktree add` in ra tiêu đề commit tiếng Việt (ví dụ có chữ "ờ"). Worktree vẫn được tạo, lệnh vẫn thoát mã 0 | Đã sửa: mọi lời gọi git, tmux, graphify và `claude --version` giải mã UTF-8, ký tự lạ thì thay thế |
| `pwf check` đọc `.gitignore` như UTF-8 chặt | `.gitignore` có chú thích Shift-JIS hoặc cp1252 làm `pwf check` và `pwf up` dừng vì ngoại lệ | Đã sửa: ký tự không đọc được thì thay thế |
| `pwf check` không in gì khi không có vấn đề | Không phân biệt được "đã rà, sạch" với "chưa chạy" | Đã sửa: in `Không thấy vấn đề nào.` |

Hook `pwf guard` không hỏng: nó tự bọc stdin và stderr bằng UTF-8, và cho kết
quả giống nhau khi có và không có `PYTHONUTF8`.

Bốn test mới trong `tests/test_encoding.py` chạy `pwf` trong tiến trình con với
`-X utf8=0` và gỡ các biến bảng mã, nên máy nào chạy cũng gặp đúng điều kiện
của một máy Windows thông thường. Bỏ bản sửa thì cả bốn test hỏng.

### Các lệnh mới trong dự án thử

`team.yaml` sinh từ giai đoạn 1 (không có khóa `router`, `limits`) dùng được
nguyên trạng.

| Lệnh | Kết quả |
|---|---|
| `pwf check` | Thoát mã 0, không cảnh báo nào |
| `pwf up --backend print` | In ba dòng lệnh theo cú pháp PowerShell, sinh lại settings và prompt |
| `pwf status` | In bảng phiên, task, router. Cột trạng thái là `?` cho cả ba phiên vì chỉ backend tmux biết phiên nào đang chạy |
| `pwf tasks`, `pwf router-stats` | Chạy được, cả khi sổ trống lẫn khi có dữ liệu |

### Hai phiên Haiku thật, kiểm tra mẫu tin

Cùng cách thử như lần trước: phiên nhận `pos3-builder` giữ stdin mở, phiên gửi
`pos3-infrastructures`, cả hai dùng settings do `pwf up` sinh ra.

| Phép thử | Kết quả |
|---|---|
| Worker gửi builder một tin tự do | Bị chặn. Phiên gửi nhận lại lý do chặn bằng tiếng Việt đủ dấu, kèm hai mẫu `result` và `blocked`: `Dòng đầu phải có dạng [pwf:<loại>] <mã-task>, ví dụ [pwf:assign] T-12. Gửi lại theo đúng một trong các mẫu sau: ...` |
| Worker gửi builder tin `[pwf:result] T-1` đủ ba trường | Đi qua (`success: true`). Phiên nhận thấy đúng từng dòng, đủ dấu. `pwf tasks` hiện `T-1  chờ xem  pos3-infrastructures → pos3-builder (result, 2026-11-30T15:28:05, 1/12 tin)` |
| Tin đúng mẫu bị chặn vì "thiếu trường" hay "Dòng đầu" | Không xảy ra. Bảng mã stdin của hook đúng trên Windows |

Ghi nhận về lời gọi `SendMessage` trên Claude Code 2.1.293: `tool_input` có các
khóa `to`, `message`, `summary`, `type`, `recipient`, `recipient_kind` và
`content`. Khóa `content` chỉ là bản xem trước, bị cắt và kết thúc bằng `…`.
Hook đọc `message` trước nên đúng; nếu đổi thứ tự sang `content` thì hook sẽ
kiểm tra một tin cụt.

### Router với Jev thật, chỉ quan sát

Đặt `router: jev` trong `team.yaml` của dự án thử, giữ `mode: observe`, khóa
chỉ nằm trong biến môi trường. Bật thêm worker thứ hai (`pos3-domain`) để câu
`recipient` được hỏi, và đặt `description` cho cả hai worker. Bốn tin giả lập
qua `pwf route`, mỗi lời gọi mất khoảng 0,6 giây, model trả lời là
`jev-1.14.0`, không lần nào có `error`:

| Tin | `action` | `applied` | Câu trả lời của Jev |
|---|---|---|---|
| Việc hạ tầng nhỏ, gửi đúng worker hạ tầng | `allow` | `true` | `leaks` 0,04; `fits_any` 0,95; `task_size` 0,02 (confidence 0,98); `recipient` chọn worker hạ tầng, xác suất 1,0 |
| Việc nghiệp vụ, gửi nhầm worker hạ tầng | `redirect` sang `pos3-domain` | `false` | `leaks` 0,03; `fits_any` 0,94; `task_size` 0,12 (0,91); `recipient` chọn worker nghiệp vụ, xác suất 1,0 |
| Thiết kế lại cả luồng thanh toán | `block`, lý do "Task cần thiết kế hoặc phải chia nhỏ" | `false` | `leaks` 0,09; `fits_any` 0,90; `task_size` 2,99 (1,0); `recipient` 0,8 và 0,2, confidence 0,6 |
| Tin `result` của worker | `allow`, "không rò rỉ" | `true` | Chỉ hỏi `leaks`: 0,04 |

Dạng response khớp với mã: mỗi câu `score` có thêm `legend` và `probabilities`,
mỗi câu `choice` có `confidence`; mã bỏ qua các khóa thừa này.

Chạy thêm một lần qua chính hook (`pwf guard`, tin việc nghiệp vụ gửi nhầm):
hook thoát mã 0, tin đi tới người nhận ban đầu, `router.jsonl` ghi
`action: redirect, applied: false`, `pwf router-stats` in `Quyết định: 1 · lỗi:
0`, `pwf status` in `Router: jev · redirect 1`.

Khi không có khóa: `pwf check` cảnh báo, `pwf route` in `action: block,
applied: false` với `error: RouterError: Chưa đặt biến môi trường
TYPESAFE_API_KEY`.

Ghi nhận từ lần thử này:

- Worker không có `description` thì `scope` (đường dẫn thật trong dự án) được
  gửi cho Jev. Lần thử này đặt `description` trung tính để tên thư mục của dự
  án không rời máy. Đã sửa: `pwf check` cảnh báo từng worker thiếu
  `description` khi bật router, và `pwf init` ghi sẵn dòng gợi ý trong
  `team.yaml`. Router vẫn gửi `scope` nếu bỏ qua cảnh báo.
- Cảnh báo thiếu khóa của `pwf check` nói mọi tin giao việc sẽ bị chặn, dù ở
  `mode: observe` không tin nào bị chặn. Đã sửa: lời cảnh báo theo đúng chế độ.
- `pwf status` in `redirect 1` mà không nói quyết định đó chưa được áp dụng. Đã
  sửa: in `redirect (chỉ quan sát) 1`.
- Bốn tin thử là tin soạn sẵn, rõ ràng. Chưa có tin nào rơi vào vùng giữa, nên
  các ngưỡng trong `router.yaml` chưa được kiểm tra bằng số liệu thật.

### Công cụ MCP `route` trên Windows

Tại commit `7c90bbb`: 80 test qua, cả khi có và không có `PYTHONUTF8`.

Với `router: jev`, `pwf up --backend print` ghi `.workflow/run/<phiên>.mcp.json`
gồm hai server (`graphify` và `pwf`). Một phiên Haiku headless chạy với file
đó và `--strict-mcp-config`:

| Câu hỏi | Kết quả |
|---|---|
| Server `pwf` có khởi động không | Có. Phiên báo `pwf: connected`, thấy công cụ `mcp__pwf__route` |
| Gọi `route` với một tin `assign` gửi nhầm worker | Trả `Xem trước: chưa gửi tin nào.` kèm JSON `action: redirect, applied: false`, đủ câu trả lời của Jev (`jev-1.14.0`) |
| Gọi `route` với tin sai mẫu | Trả `action: block, applied: true`, lý do và mẫu tin bằng tiếng Việt đủ dấu |
| Tiếng Việt qua stdio của MCP | Đúng cả hai chiều: tin gửi vào và kết quả trả ra |

Đường dẫn trong file `.mcp.json` dùng dấu `\` (Claude Code khởi động MCP server
trực tiếp, không qua Git Bash) và chạy được.

## Task thật với cụm phiên tương tác (2026-11-30)

Người dùng ngồi ở máy, chạy `pwf up` (backend `console`) trong dự án thử: bốn
cửa sổ, architect dùng Opus, builder dùng Sonnet, hai worker dùng Haiku.
`router: jev` ở `mode: observe`, architect để `inbound: hold`. Số liệu dưới
đây lấy từ sổ tin, log router, git và nhật ký của từng phiên; phần nhìn thấy
trên màn hình là do người dùng kể lại:

| Câu hỏi | Người dùng thấy |
|---|---|
| Hộp thoại tin cậy thư mục | Không thấy hiện ở cửa sổ nào |
| Phiên có hỏi xin quyền trước khi chạy lệnh không | Có (architect chạy ở `permission_mode: default`). Chưa đếm số lần |
| Khi tin bị giữ, có nút hay phím nào để mở hoặc duyệt tin không | Không thấy nút nào, chỉ có dòng thông báo |

Có hai task. Task đầu do người dùng tự nêu và dừng giữa chừng; task sau đi hết
vòng.

### Task 1: sửa lỗi lint cả dự án (dừng giữa chừng)

| Giờ | Sự kiện |
|---|---|
| 17:47:06 | `pwf up` mở bốn phiên |
| 17:48:17 | Người dùng gõ task vào architect |
| 17:48 đến 17:51 | Architect chạy công cụ định dạng ở chế độ chỉ kiểm tra (2 phút 14 giây), thấy lỗi ở 4.235 file, rồi hỏi lại người dùng về phạm vi |
| 17:52:00 | Architect gửi `assign T-LINT-1` cho builder, sau khi xem trước bằng `route` |
| 17:52 đến 18:02 | Builder tự làm, không giao cho worker nào. Công cụ định dạng ghi lại 4.050 file |
| 18:02:14 | Người dùng ngắt builder đúng lúc nó chạy `git add` và `git commit`, rồi đóng cửa sổ |

Ghi nhận:

- `pwf status` báo builder có 4.050 file chưa commit. `git diff` chỉ thấy 178
  file đổi, và bỏ qua khoảng trắng thì còn 27 file. Phần còn lại là file bị
  ghi lại với kiểu xuống dòng khác. Con số của `pwf status` đúng theo
  `git status` nhưng dễ gây hiểu nhầm về độ lớn của thay đổi.
- Ngắt phiên giữa lúc git đang chạy để lại `index.lock` trong worktree. Sau đó
  mọi lệnh git ghi vào worktree ấy đều báo lỗi, cho tới khi gỡ file khóa bằng
  tay. `pwf` không phát hiện và không báo điều này.
- Task liên module nên builder tự làm là đúng luật. Vì vậy task này không thử
  được chặng builder giao cho worker.
- Không có cách hủy một task. Khi người dùng bảo bỏ `T-LINT-1`, architect ghi
  lệnh hủy vào trường `Ngữ cảnh` của tin giao task mới, và tự nhận xét: mẫu
  tin không có loại "hủy". `T-LINT-1` vì thế nằm mãi ở trạng thái "đang làm"
  trong `pwf status` và `pwf tasks`.
- `pwf up <tên-phiên>` mở lại được riêng một phiên. Phiên mới không nhớ gì của
  phiên cũ, và tin giao việc cũ không được gửi lại.

### Task 2: sửa một lỗi trong một file unit test (đi hết vòng)

Task: một bộ unit test báo lỗi ở bước dọn dẹp vì ghi file vào một thư mục
chưa tồn tại. Chỉ sửa một file test, nằm trong `scope` của worker `pos3-domain`.

| Giờ | Sự kiện |
|---|---|
| 18:03:53 | Mở lại phiên builder |
| 18:04:57 | Người dùng gõ task vào architect |
| 18:05:19 | Architect gửi `assign T-TEST-1` cho builder (đọc file trước, xem trước bằng `route`) |
| 18:06:04 | Builder gửi `assign` cho `pos3-domain` (xem trước bằng `route`) |
| 18:06 đến 18:08 | Worker chạy test trước khi sửa, sửa, chạy lại test, commit |
| 18:08:34 | Worker gửi `result` cho builder (xem trước bằng `route`) |
| 18:08:46 | Builder xem diff, gộp fast-forward commit của worker vào nhánh của mình |
| 18:09:43 | Builder gửi `result` cho architect. Tin **bị giữ** |
| 18:12:14 | Người dùng gõ `accept` vào ô nhập của architect |
| 18:12 đến 18:15 | Architect xem diff, tạo một worktree tạm, chạy test trên cả nhánh mới và `master` |
| 18:15:38 | Architect gửi `signoff` với quyết định `duyệt` |

Từ lúc gõ task tới lúc ký duyệt: 10 phút 41 giây, trong đó 2 phút 31 giây là
tin nằm chờ ở architect. Sáu tin trong sổ, đúng mẫu ngay lần gửi đầu.

| Câu hỏi | Kết quả |
|---|---|
| Tin bị hook `pwf guard` chặn | 0 |
| Các phiên có tự dùng đúng mẫu tin không | Có, cả 6 tin. 4 trong 6 lần gửi được xem trước bằng công cụ `route` mà không ai nhắc |
| Worker có giữ trong `scope` không | Có: một file, 3 dòng thêm, 9 dòng xóa. Worker `pos3-infrastructures` không nhận tin nào và không chạy lượt nào |
| Architect có xem diff trước khi ký duyệt không | Có. Nó chạy `git diff master...<nhánh>`, rồi tự chạy test trên cả hai nhánh để tách lỗi có sẵn khỏi lỗi do thay đổi |
| Kết quả có đúng không | Có. Chạy lại độc lập sau đó: lỗi ở bước dọn dẹp đã hết, hai ca hỏng có sẵn từ trước vẫn còn, đúng như cả ba phiên đã báo |
| Router | 6 quyết định, 0 lỗi, tất cả `allow`, model `jev-1.14.0` |

### Tin bị giữ ở architect

Đây là chỗ luồng không chạy như thiết kế. Khi tin `result` của builder tới,
cửa sổ architect hiện một dòng thông báo:

```
Held peer message — from <địa chỉ> (peer claims name: pos3-builder); preview:
«pwf:result T-TEST-1» …[4 lines, 1031 chars total — expand to review before
approving] — not delivered to Claude (1 held). Your "crossSessionInbound"
setting is "hold"; set it to "accept" to deliver held messages.
```

Phiên builder nhận lại một thông báo rằng tin bị giữ, chưa tới nơi, và không
được gửi lại; nó báo đúng như vậy cho người dùng.

Người dùng gõ `accept` vào ô nhập của architect. Chữ đó đi vào như một câu
lệnh thường, **không thả tin**: nhật ký của architect không có lần nào nhận
tin `result` qua cross-session. Architect hiểu `accept` là bảo nó nghiệm thu,
tự tìm nhánh mới trong git, xem diff, chạy test rồi ký duyệt. Trong tin ký
duyệt nó ghi rõ là builder chưa gửi `result`.

Hệ quả:

- Task vẫn xong đúng, nhưng nhờ architect tự tìm ra nhánh, không nhờ tin của
  builder. Nội dung tin `result` (đã làm gì, test nào đã chạy) không bao giờ
  tới architect.
- Sổ tin ghi tin `result` lúc hook cho qua, không phải lúc tin tới nơi.
  `pwf tasks` vì thế báo "chờ xem" trong khi architect chưa thấy gì.
- Thao tác thả một tin bị giữ chưa được xác định. Thông báo chỉ nêu hai gợi ý:
  "expand to review before approving", và đổi `crossSessionInbound` sang
  `accept`. Người dùng không thấy nút hay phím nào trong cửa sổ console để làm
  việc đầu. Prompt vai trò của architect và README chưa nói gì về việc này.
  Với `inbound: hold`, ở backend `console` trên Claude Code 2.1.293, tin gửi
  cho architect coi như không tới được.

### Ghi nhận khác về thiết kế

Ghi nguyên trạng, chưa đổi gì trong `pwf`:

- **Nhánh.** Prompt của worker bảo commit vào nhánh của worktree
  (`pwf/<tên-phiên>`). Thực tế architect viết trong tin giao việc "làm trên
  nhánh riêng tách từ master", builder viết "commit trên nhánh mới
  `pwf/T-TEST-1`", và worker làm theo tin. Ở task 1 builder cũng tự tạo
  `pwf/T-LINT-1`. Kết quả là mỗi task một nhánh, còn nhánh `pwf/<tên-phiên>`
  của worker không được dùng. `pwf status` vẫn đọc đúng vì nó hỏi nhánh hiện
  tại của worktree.
- **Thao tác ngoài repo.** Bộ test ghi file vào một thư mục cố định ngoài
  repo. Builder đã xóa các file và thư mục đó sau khi kiểm tra; architect đã
  đổi tên thư mục đó để dựng lại điều kiện lỗi, và tạo rồi gỡ một worktree
  tạm. Các việc này hợp lý cho task, nhưng `scope` và hook của `pwf` chỉ quản
  tin nhắn, không quản việc phiên đụng tới gì trên máy.
- **Chỉ số `leaks` với tin thật.** Cả ba tin `assign` thật đều được chấm
  `leaks` 0,41, trong khi các tin giả lập trước đó chỉ 0,03 đến 0,09 và các
  tin `result`, `signoff` thật là 0,06 đến 0,11. Tin giao việc thật có đường
  dẫn, tên lớp và một đoạn `Ngữ cảnh` dài. Ngưỡng chặn là 0,7 nên chưa tin
  nào bị ảnh hưởng, nhưng khoảng cách tới ngưỡng nhỏ hơn nhiều so với lúc thử
  bằng tin soạn sẵn.
- **Câu `recipient` chỉ được hỏi một lần** (builder giao cho worker): xác suất
  0,99 cho worker mà builder đã chọn, `fits_any` 0,92, `task_size` 0,01.
  `pwf router-stats` xếp lượt này vào "hợp".
- **Worker đoán sai đường dẫn ở lệnh đầu tiên** (một đường dẫn không có thật),
  rồi tự sửa bằng thư mục làm việc hiện tại. Mất khoảng 20 giây.
- **Một lệnh của builder bị chặn bởi hook riêng của máy này** (không phải của
  `pwf`); nó tự chuyển sang cách khác.

Lượng dùng theo nhật ký phiên, cho cả hai task:

| Phiên | Model | Token ra | Đọc cache | Ghi cache |
|---|---|---|---|---|
| architect | Opus | 24.246 | 2.870.904 | 88.013 |
| builder, phiên đầu (task 1) | Sonnet | 18.903 | 2.446.129 | 53.411 |
| builder, phiên sau (task 2) | Sonnet | 17.504 | 1.226.616 | 97.070 |
| `pos3-domain` | Haiku | 15.659 | 1.476.277 | 89.122 |
| `pos3-infrastructures` | Haiku | 0 | 0 | 0 |

## Các thay đổi sau lần chạy task thật, thử trên Windows (2026-12-01)

Tại commit `fc387cb`: 84 test qua, cả khi có và không có `PYTHONUTF8` và
`PYTHONIOENCODING`. Không phải sửa gì cho Windows.

Thử bằng lệnh trong dự án thử, trên sổ tin thật của lần chạy hôm trước:

| Thay đổi | Phép thử | Kết quả |
|---|---|---|
| Cảnh báo `inbound` | `pwf check` với architect còn `inbound: hold` | Cảnh báo: `pos3-architect: inbound là hold nên tin gửi tới phiên này bị giữ lại và không tới nơi; cửa sổ phiên chưa có cách thả tin.` Đổi sang `accept` thì hết, in `Không thấy vấn đề nào.` |
| `pwf cancel` | Hủy `T-LINT-1` đang "đang làm" | `pwf tasks` hiện "đã hủy"; `pwf status` in `Task: 0 đang mở, 1 đã xong, 1 đã hủy` |
| | Hủy `T-TEST-1` đã xong | Từ chối, thoát mã 1: `pwf: Task 'T-TEST-1' xong, không hủy được`. Đủ dấu, kể cả khi không có `PYTHONUTF8` và đọc qua pipe |
| | Hủy task không có, và hủy lần hai | Từ chối, thoát mã 1, mỗi trường hợp một câu riêng |
| `index.lock` | Tạo file khóa rỗng trong thư mục git của một worktree | `pwf status` thêm `· CÒN index.lock: git đang chạy, hoặc một phiên bị ngắt giữa chừng` đúng dòng của phiên đó. Xóa file thì hết. Đặt khóa ở thư mục gốc thì dòng của architect được đánh dấu |
| Nhánh theo task | `pwf up --backend print`, đọc prompt sinh ra | Prompt của architect, builder và worker đều có đoạn về nhánh `pwf/<mã-task>`; mẫu `assign` có dòng `Nhánh:` không bắt buộc. Đủ dấu |

Trên Windows, `git rev-parse --absolute-git-dir` trả đường dẫn dạng
`D:/.../.git/worktrees/<tên>` (dấu `/`, có ổ đĩa). `stale_lock` đọc đúng đường
dẫn này.

Thử bằng ba phiên Haiku headless, dùng settings do `pwf up` sinh ra:

| Phép thử | Kết quả |
|---|---|
| Worker gửi `result` cho task đã hủy | Hook chặn. Phiên gửi nhận lại: `Task T-LINT-1 đã bị người dùng hủy. Dừng việc đang làm cho task này, không gửi thêm tin về nó, và để nguyên các thay đổi chưa commit cho người dùng xem.` Phiên không thử lại |
| Builder gửi `result` cho architect có `inbound: accept` | Tin tới nơi: phiên architect (giữ stdin mở) mở lượt mới, thấy đúng tên người gửi và đủ bốn dòng của tin. Không có thông báo "Held peer message", phiên gửi không nhận thông báo bị giữ |

Giới hạn: phép thử thứ hai là phiên headless, cả hai phiên ở chế độ quyền mặc
định. Chưa chạy lại với cụm phiên tương tác, nơi architect ở `default` còn
builder ở `acceptEdits`. Lần chạy tương tác hôm trước cho thấy hai chế độ quyền
khác nhau không làm tin bị giữ ở chiều architect gửi builder (builder để
`accept`), nên nhiều khả năng chiều ngược lại cũng tới, nhưng chưa có bằng
chứng trực tiếp.

Ghi nhận nhỏ về lời văn, chưa sửa: câu từ chối `Task 'T-TEST-1' xong, không
hủy được` ghép thẳng tên trạng thái vào câu; "đã xong" sẽ dễ đọc hơn.

## Còn lại

1. Thử backend `wt` trên máy có Windows Terminal.
2. Chạy lại một task thật bằng cụm phiên tương tác sau các thay đổi trên, để
   xác nhận tin `result` tới được architect tương tác, và xem các phiên có theo
   quy ước nhánh `pwf/<mã-task>` không.
3. Sổ tin vẫn ghi tin lúc hook cho qua, không phải lúc tin tới nơi.
4. `pwf` nên biết phiên nào đang chạy ở backend `console`.
5. Nếu muốn đo lại graphify: dùng task thật, thêm câu hỏi nhiều tầng, và đo cả
   Sonnet.
6. Router mới có 6 quyết định thật ở `mode: observe`. Cần thêm task thật, rồi
   xem `pwf router-stats` và chỉ số `leaks` của tin `assign` (0,41 ở lần chạy
   đầu) trước khi chỉnh ngưỡng hay bật `enforce`.
