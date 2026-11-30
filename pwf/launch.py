"""Bật, tắt và xem trạng thái các phiên Claude Code của một dự án."""
from __future__ import annotations

import functools
import json
import os
import shlex
import shutil
import subprocess
import sys
import time
from importlib import resources
from pathlib import Path
from typing import List, Optional

from . import messages
from . import router as router_mod
from .project import GRAPH_DIR
from .team import WORKFLOW_DIR, Session, Team, TeamError

BACKENDS = ("tmux", "wt", "console", "print")


def default_backend() -> str:
    if os.name == "nt":
        # Windows 10 thường không có Windows Terminal: mở mỗi phiên một cửa sổ console.
        return "wt" if shutil.which("wt") else "console"
    return "tmux" if shutil.which("tmux") else "print"


def hook_command(parts: List[str], windows: Optional[bool] = None) -> str:
    """Ghép lệnh hook thành một chuỗi chạy được trong shell mà Claude Code dùng.

    Trên Windows, Claude Code chạy hook qua Git Bash nếu có; dấu `\\` trong
    đường dẫn bị bash nuốt mất, lệnh thoát mã 127 và hook thành ra không chặn.
    Dấu `/` chạy được ở cả Git Bash, cmd và PowerShell.
    """
    if windows is None:
        windows = os.name == "nt"
    if not windows:
        return shlex.join(parts)
    out = []
    for p in parts:
        p = p.replace("\\", "/")
        out.append(f'"{p}"' if (not p or any(c in p for c in " \t&()[]{}^=;!'+,`~")) else p)
    return " ".join(out)


def print_command(cwd: str, argv: List[str], windows: Optional[bool] = None) -> str:
    """Dòng lệnh để người dùng tự dán. Trên Windows viết theo PowerShell."""
    if windows is None:
        windows = os.name == "nt"
    if not windows:
        return f"cd {shlex.join([cwd])} && {shlex.join(argv)}"
    safe = set("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_./\\:")
    q = lambda s: s if s and set(s) <= safe else "'" + s.replace("'", "''") + "'"
    return f"Set-Location {q(cwd)}; & " + " ".join(q(a) for a in argv)


def tmux_session(team: Team) -> str:
    return f"pwf-{team.project}"


def branch_of(s: Session) -> str:
    return s.branch or f"pwf/{s.name}"


# ---------- file sinh ra cho từng phiên ----------

def role_prompt(team: Team, s: Session) -> str:
    base = resources.files("pwf").joinpath(f"templates/roles/{s.role}.md").read_text(
        encoding="utf-8"
    )
    peers = ", ".join(s.can_send_to) or "(không có)"
    scope = ", ".join(s.scope) or "toàn bộ dự án"
    text = (
        base.replace("{{name}}", s.name)
        .replace("{{project}}", team.project)
        .replace("{{peers}}", peers)
        .replace("{{scope}}", scope)
        .replace("{{main_branch}}", team.main_branch)
    )
    text += "\n\n" + messages.prompt_section(
        s.role, [team.session(n).role for n in s.can_send_to]
    )
    if s.role != "worker" and graph_server(team):
        text += "\n\n" + GRAPH_NOTE
    if team.router != "none":
        text += "\n\n" + ROUTE_NOTE
    for extra in (f"{s.role}.md", f"{s.name}.md"):
        p = team.root / WORKFLOW_DIR / "roles" / extra
        if p.is_file():
            text += "\n\n" + p.read_text(encoding="utf-8")
    return text


ROUTE_NOTE = """\
## Công cụ route

Phiên này có công cụ `route` (MCP server `pwf`). Đưa cho nó tên phiên định gửi
và toàn văn tin; nó cho biết tin có đúng mẫu không và router sẽ cho qua, đổi
người nhận hay chặn, mà không gửi tin. Dùng khi chưa chắc nên giao việc cho
phiên nào."""


GRAPH_NOTE = """\
## Đồ thị mã nguồn

Phiên này có MCP server `graphify` đọc đồ thị của dự án, dựng từ nhánh chính.
Dùng nó khi chia việc và khi xem một thay đổi lan tới đâu. Đồ thị có thể cũ:
đọc file thật trước khi kết luận. Khi giao việc, chép phần liên quan vào trường
`Ngữ cảnh` để phiên nhận không phải tự tra."""


def tasks(team: Team, say=print) -> int:
    rows = messages.tasks(team.root)
    if not rows:
        say("Chưa có task nào trong sổ tin.")
    for e in rows:
        say(f"  {e['task']:<14} {e['state']:<9} {e['from']} → {e['to']} "
            f"({e['type']}, {e['time']}, {e['count']}/{team.messages_per_task} tin)")
    return 0


def session_settings(team: Team, s: Session) -> dict:
    command = hook_command(
        [sys.executable, "-m", "pwf", "guard", "--root", str(team.root), "--session", s.name]
    )
    return {
        "crossSessionInbound": s.inbound,
        # Theo tài liệu, khóa này khiến Claude Code từ chối chế độ bỏ qua quyền.
        "permissions": {"disableBypassPermissionsMode": "disable"},
        "hooks": {
            "PreToolUse": [
                {"matcher": "SendMessage", "hooks": [{"type": "command", "command": command}]}
            ]
        },
    }


@functools.lru_cache(maxsize=None)
def _graphify_mcp_works(exe: str) -> bool:
    # Cài `graphifyy` thiếu phần phụ `[mcp]` thì lệnh vẫn có trên PATH nhưng thoát
    # ngay với ImportError; phiên chỉ báo server `failed` và không ai biết.
    try:
        return subprocess.run([exe, "--help"], capture_output=True, timeout=60).returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def graph_server(team: Team) -> Optional[dict]:
    """Mọi phiên đọc chung đồ thị ở thư mục gốc, kể cả phiên chạy trong worktree."""
    graph = team.root / GRAPH_DIR / "graph.json"
    exe = shutil.which("graphify-mcp")
    if not graph.is_file() or not exe or not _graphify_mcp_works(exe):
        return None
    return {"command": exe, "args": [str(graph)], "env": {"GRAPHIFY_QUERY_LOG_DISABLE": "1"}}


def mcp_config(team: Team, s: Session) -> Optional[dict]:
    servers = {}
    graph = graph_server(team)
    if graph:
        servers["graphify"] = graph
    if team.router != "none":
        servers["pwf"] = {"command": sys.executable,
                          "args": ["-m", "pwf", "mcp", "--root", str(team.root), "--session", s.name]}
    return {"mcpServers": servers} if servers else None


def prepare(team: Team, s: Session) -> List[str]:
    """Ghi các file của phiên vào `.workflow/run/` và trả về argv để chạy."""
    run = team.run_dir
    run.mkdir(parents=True, exist_ok=True)
    prompt = run / f"{s.name}.prompt.md"
    settings = run / f"{s.name}.settings.json"
    prompt.write_text(role_prompt(team, s), encoding="utf-8")
    settings.write_text(json.dumps(session_settings(team, s), indent=2), encoding="utf-8")
    argv = [
        shutil.which("claude") or "claude",
        "--name", s.name,
        "--model", s.model,
        "--permission-mode", s.permission_mode,
        "--settings", str(settings),
        "--append-system-prompt-file", str(prompt),
    ]
    mcp = mcp_config(team, s)
    if mcp:
        path = run / f"{s.name}.mcp.json"
        path.write_text(json.dumps(mcp, indent=2), encoding="utf-8")
        argv += ["--mcp-config", str(path)]
    return argv


# ---------- worktree ----------

def _git(root: Path, *args: str) -> subprocess.CompletedProcess:
    # git in UTF-8 (tiêu đề commit, đường dẫn). Để Python tự chọn bảng mã thì
    # trên Windows nó giải mã bằng cp1252 và văng UnicodeDecodeError.
    return subprocess.run(["git", "-C", str(root), *args], capture_output=True,
                          encoding="utf-8", errors="replace")


def ensure_worktree(team: Team, s: Session) -> Optional[str]:
    """Tạo worktree nếu chưa có. Trả về lỗi, hoặc None."""
    if not s.worktree:
        return None
    path = team.cwd(s)
    if (path / ".git").exists():
        return None
    branch = branch_of(s)
    exists = _git(team.root, "rev-parse", "--verify", "--quiet", f"refs/heads/{branch}")
    args = ["worktree", "add", str(path)]
    args += [branch] if exists.returncode == 0 else ["-b", branch, team.main_branch]
    r = _git(team.root, *args)
    return None if r.returncode == 0 else r.stderr.strip()


# ---------- backend ----------

def tmux_windows(team: Team) -> List[str]:
    r = subprocess.run(
        ["tmux", "list-windows", "-t", tmux_session(team), "-F", "#{window_name}"],
        capture_output=True, encoding="utf-8", errors="replace",
    )
    return r.stdout.split() if r.returncode == 0 else []


def start(team: Team, s: Session, argv: List[str], backend: str, say=print) -> None:
    cwd = str(team.cwd(s))
    if backend == "tmux":
        name, cmd = tmux_session(team), shlex.join(argv)
        has = subprocess.run(["tmux", "has-session", "-t", name], capture_output=True)
        head = (["new-window", "-d", "-t", name] if has.returncode == 0
                else ["new-session", "-d", "-s", name])
        subprocess.run(["tmux", *head, "-n", s.name, "-c", cwd, cmd], check=True)
        # Không cho tmux đổi tên cửa sổ, vì `status` và `down` tìm theo tên.
        subprocess.run(["tmux", "set-window-option", "-t", f"{name}:{s.name}",
                        "automatic-rename", "off"], capture_output=True)
    elif backend == "wt":
        subprocess.Popen(["wt", "-w", tmux_session(team), "new-tab", "--title", s.name,
                          "-d", cwd, "--", *argv])
    elif backend == "console":
        if os.name != "nt":
            raise TeamError("Backend `console` chỉ dùng trên Windows.")
        # `cmd /k` giữ cửa sổ lại nếu claude thoát lỗi. Cặp nháy ngoài cùng bị
        # cmd bóc đi, nhờ đó đường dẫn có dấu cách bên trong vẫn đúng.
        line = f'cmd /k "title {s.name} & {subprocess.list2cmdline(argv)}"'
        subprocess.Popen(line, cwd=cwd, creationflags=subprocess.CREATE_NEW_CONSOLE)
    else:
        say(print_command(cwd, argv))


def up(team: Team, backend: str, only: Optional[List[str]] = None, say=print) -> int:
    running = tmux_windows(team) if backend == "tmux" else []
    failed = 0
    for s in team.sessions:
        if only and s.name not in only:
            continue
        if s.name in running:
            say(f"{s.name}: đang chạy, bỏ qua")
            continue
        err = ensure_worktree(team, s)
        if err:
            say(f"{s.name}: không tạo được worktree: {err}")
            failed += 1
            continue
        start(team, s, prepare(team, s), backend, say)
        if backend != "print":
            say(f"{s.name}: đã bật ({s.model}) tại {team.cwd(s)}")
    if backend == "tmux" and not failed:
        say(f"Xem các phiên: tmux attach -t {tmux_session(team)}")
    return 1 if failed else 0


def down(team: Team, backend: str, only: Optional[List[str]] = None, say=print) -> int:
    if backend != "tmux":
        say("Backend này không tắt phiên tự động được; hãy đóng các tab của phiên.")
        return 0
    running = tmux_windows(team)
    for s in team.sessions:
        if (only and s.name not in only) or s.name not in running:
            continue
        subprocess.run(["tmux", "kill-window", "-t", f"{tmux_session(team)}:{s.name}"])
        say(f"{s.name}: đã tắt")
    say("Worktree và nhánh được giữ nguyên.")
    return 0


def stale_lock(path: Path) -> bool:
    """Worktree còn `index.lock`: mọi lệnh git ghi vào đó sẽ lỗi cho tới khi gỡ file."""
    r = _git(path, "rev-parse", "--absolute-git-dir")
    return r.returncode == 0 and (Path(r.stdout.strip()) / "index.lock").exists()


def status(team: Team, backend: str, say=print) -> int:
    """Bảng trạng thái của cả cụm: phiên, task đang mở, router."""
    running = tmux_windows(team) if backend == "tmux" else None
    say(f"Dự án {team.project} · {team.root}")
    say("Phiên:")
    for s in team.sessions:
        state = "?" if running is None else ("chạy" if s.name in running else "tắt")
        path = team.cwd(s)
        if not s.worktree:
            tree = "thư mục gốc"
        elif not (path / ".git").exists():
            tree = "worktree chưa tạo"
        else:
            dirty = len(_git(path, "status", "--porcelain").stdout.splitlines())
            head = _git(path, "rev-parse", "--abbrev-ref", "HEAD").stdout.strip()
            ahead = _git(path, "rev-list", "--count", f"{team.main_branch}..HEAD").stdout.strip()
            tree = f"{head}, {ahead or '?'} commit chưa gộp, {dirty} file chưa commit"
        if stale_lock(path):
            tree += " · CÒN index.lock: git đang chạy, hoặc một phiên bị ngắt giữa chừng"
        say(f"  {s.name:<28} {s.role:<10} {s.model:<8} {state:<5} {tree}")

    rows = messages.tasks(team.root)
    open_rows = [e for e in rows if e["state"] not in messages.CLOSED]
    done = sum(1 for e in rows if e["state"] == "xong")
    cancelled = len(rows) - len(open_rows) - done
    say(f"Task: {len(open_rows)} đang mở, {done} đã xong"
        + (f", {cancelled} đã hủy" if cancelled else ""))
    for e in open_rows:
        mark = "  (chạm giới hạn tin)" if e["count"] >= team.messages_per_task else ""
        say(f"  {e['task']:<14} {e['state']:<9} {e['from']} → {e['to']} "
            f"({e['count']}/{team.messages_per_task} tin){mark}")

    if team.router == "none":
        say("Router: tắt")
    else:
        log = router_mod.read_log(team.root)
        by = {}
        for d in log:
            # Ở chế độ observe, quyết định chặn hay đổi hướng chỉ được ghi lại.
            key = d["action"] if d.get("applied", True) else f"{d['action']} (chỉ quan sát)"
            by[key] = by.get(key, 0) + 1
        errors = sum(1 for d in log if d.get("error"))
        parts = ", ".join(f"{k} {v}" for k, v in sorted(by.items())) or "chưa có quyết định"
        say(f"Router: {team.router} · {parts}" + (f" · {errors} lỗi" if errors else ""))
    return 0


def watch(team: Team, backend: str, seconds: float) -> int:
    try:
        while True:
            print("\033[2J\033[H", end="")
            status(team, backend)
            print(f"\n(làm mới mỗi {seconds:g} giây; Ctrl+C để thoát)")
            time.sleep(seconds)
    except KeyboardInterrupt:
        return 0


def router_stats(team: Team, say=print) -> int:
    cfg = router_mod.load_config(team.root)
    st = router_mod.stats(router_mod.read_log(team.root), messages.entries(team.root),
                          cfg["thresholds"])
    if not st["total"]:
        say("Chưa có quyết định nào trong log của router.")
        return 0
    say(f"Quyết định: {st['total']} · lỗi: {st['errors']}")
    say("  theo hành động: " + ", ".join(f"{k} {v}" for k, v in sorted(st["actions"].items())))
    if st["models"]:
        say("  theo model: " + ", ".join(f"{k} {v}" for k, v in sorted(st["models"].items())))
    say(f"  lựa chọn người nhận sát ngưỡng {cfg['thresholds']['recipient_min']} (trong 0,1): "
        f"{st['near_threshold']}")
    o = st["outcomes"]
    judged = o["hợp"] + o["nghi sai"]
    say(f"Tin giao việc được cho đi: hợp {o['hợp']}, nghi sai {o['nghi sai']}, chưa rõ {o['chưa rõ']}"
        + (f" · tỉ lệ hợp {o['hợp'] / judged:.0%}" if judged else ""))
    say("  (hợp: worker trả `result`; nghi sai: worker trả `blocked`)")
    for x in st["suspects"]:
        say(f"  nghi sai: {x['task']} → {x['to']} ({x['action']}): {x['state'][:80]}")
    return 0
