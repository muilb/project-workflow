"""pwf: bộ lệnh điều phối nhiều phiên Claude Code cho một dự án."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import List, Optional

from . import __version__, checks, guard, launch, mcp_server, messages, project
from . import router as router_mod
from . import team as team_mod


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="pwf", description=__doc__)
    p.add_argument("--version", action="version", version=__version__)
    sub = p.add_subparsers(dest="cmd", required=True)

    i = sub.add_parser("init", help="khảo sát dự án và sinh .workflow/")
    i.add_argument("path", nargs="?", default=".")
    i.add_argument("--prefix", help="tiền tố tên phiên (mặc định: tên thư mục)")
    i.add_argument("--workers", type=int, default=1, metavar="N",
                   help="số worker bật sẵn, theo các thư mục lớn nhất (mặc định 1)")
    g = i.add_mutually_exclusive_group()
    g.add_argument("--graph", dest="graph", action="store_true", default=None,
                   help="luôn dựng đồ thị graphify")
    g.add_argument("--no-graph", dest="graph", action="store_false",
                   help="không dựng đồ thị")

    for name, text in (("up", "bật các phiên"), ("down", "tắt các phiên"),
                       ("status", "xem trạng thái")):
        c = sub.add_parser(name, help=text)
        c.add_argument("--backend", choices=launch.BACKENDS, default=None,
                       help="tmux, wt (Windows Terminal), console (mỗi phiên một "
                            "cửa sổ console Windows) hoặc print (chỉ in lệnh)")
        if name != "status":
            c.add_argument("sessions", nargs="*", help="chỉ các phiên này")
        else:
            c.add_argument("--watch", type=float, metavar="GIÂY", help="làm mới liên tục")

    sub.add_parser("tasks", help="trạng thái các task theo sổ tin")

    o = sub.add_parser("reopen", help="đặt lại bộ đếm tin của một task đã chạm giới hạn")
    o.add_argument("task")
    x = sub.add_parser("cancel", help="đóng một task bị bỏ; các phiên không gửi tiếp được về nó")
    x.add_argument("task")
    sub.add_parser("router-stats", help="tổng hợp log quyết định của router")
    sub.add_parser("check", help="rà cấu hình và rào chắn của dự án")

    r = sub.add_parser("route", help="hỏi router một tin sẽ được xử lý thế nào, không gửi")
    r.add_argument("--from", dest="sender", required=True, help="tên phiên gửi")
    r.add_argument("--to", required=True, help="tên phiên định gửi")
    r.add_argument("text", help="nội dung tin; '-' để đọc từ stdin")

    m = sub.add_parser("mcp", help="MCP server cho công cụ route (Claude Code gọi)")
    m.add_argument("--root", required=True)
    m.add_argument("--session", required=True)

    h = sub.add_parser("guard", help="hook PreToolUse cho SendMessage (Claude Code gọi)")
    h.add_argument("--root", required=True)
    h.add_argument("--session", required=True)
    return p


def route(team, sender: str, to: str, text: str) -> int:
    """Chạy đúng các bước của hook nhưng không gửi và không ghi sổ."""
    out = router_mod.preview(team, sender, to, text)
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 2 if out["action"] == "block" and out["applied"] else 0


def main(argv: Optional[List[str]] = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if not hasattr(stream, "reconfigure"):
            continue
        if stream.isatty():
            stream.reconfigure(errors="replace")
        else:
            # Qua pipe hay file, Windows dùng bảng mã của máy (cp1252, cp932...)
            # và làm mất dấu tiếng Việt. Bên đọc thường là một phiên Claude chạy
            # `pwf tasks` hay `pwf status`, nó đọc UTF-8.
            stream.reconfigure(encoding="utf-8", errors="replace")
    if hasattr(sys.stdin, "reconfigure") and not sys.stdin.isatty():
        sys.stdin.reconfigure(encoding="utf-8")  # `pwf route ... -` đọc tin từ pipe
    args = build_parser().parse_args(argv)
    try:
        if args.cmd == "init":
            project.init(Path(args.path), args.prefix, args.graph, workers=args.workers)
            return 0
        if args.cmd == "mcp":
            return mcp_server.serve(Path(args.root), args.session)
        if args.cmd == "guard":
            return guard.main(args.root, args.session)
        team = team_mod.load(team_mod.find_root(Path.cwd()))
        backend = getattr(args, "backend", None) or launch.default_backend()
        if args.cmd == "route":
            return route(team, args.sender, args.to,
                         sys.stdin.read() if args.text == "-" else args.text)
        if args.cmd == "reopen":
            if not messages.reopen(team.root, args.task):
                raise team_mod.TeamError(f"Không có task '{args.task}' trong sổ tin")
            print(f"{args.task}: đã mở lại")
            return 0
        if args.cmd == "cancel":
            if not messages.cancel(team.root, args.task):
                now = messages.state(team.root, args.task)
                raise team_mod.TeamError(f"Task '{args.task}' {now}, không hủy được" if now
                                         else f"Không có task '{args.task}' trong sổ tin")
            print(f"{args.task}: đã hủy. Các phiên đang làm task này không tự dừng; "
                  "hãy bảo chúng dừng, hoặc chúng sẽ bị chặn ở tin kế tiếp.")
            return 0
        if args.cmd == "check":
            findings = checks.run(team)
            if not findings:
                print("Không thấy vấn đề nào.")
            return 1 if checks.report(findings) else 0
        if args.cmd == "router-stats":
            return launch.router_stats(team)
        if args.cmd == "tasks":
            return launch.tasks(team)
        if args.cmd == "status":
            if args.watch:
                return launch.watch(team, backend, args.watch)
            return launch.status(team, backend)
        unknown = set(args.sessions) - {s.name for s in team.sessions}
        if unknown:
            raise team_mod.TeamError(f"Không có phiên: {', '.join(sorted(unknown))}")
        if args.cmd == "up" and checks.report(checks.run(team)):
            print("pwf: sửa các lỗi trên rồi chạy lại `pwf up`.", file=sys.stderr)
            return 1
        fn = launch.up if args.cmd == "up" else launch.down
        return fn(team, backend, args.sessions or None)
    except (team_mod.TeamError, router_mod.RouterError) as e:
        print(f"pwf: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
