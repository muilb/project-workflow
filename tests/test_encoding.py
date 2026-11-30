"""Bảng mã trên Windows khi máy không bật chế độ UTF-8 của Python.

Mỗi lệnh chạy trong một tiến trình con với `-X utf8=0` và không có
PYTHONUTF8/PYTHONIOENCODING, để máy nào chạy test cũng gặp đúng điều kiện đó.
Trên Linux và macOS các test này vẫn qua, nhưng chỉ trên Windows chúng mới bắt
được lỗi.
"""
import os
import subprocess
import sys
from pathlib import Path

import pwf
from pwf import checks, project
from pwf import team as team_mod

from test_pwf import ASSIGN, make_repo, repo  # noqa: F401
from test_router import server, team2  # noqa: F401

SRC = str(Path(pwf.__file__).resolve().parent.parent)


def plain_python(args, cwd, stdin=None, **extra_env):
    env = {k: v for k, v in os.environ.items() if k not in ("PYTHONUTF8", "PYTHONIOENCODING")}
    env["PYTHONPATH"] = SRC + os.pathsep + env.get("PYTHONPATH", "")
    env.update(extra_env)
    return subprocess.run([sys.executable, "-X", "utf8=0", *args], cwd=cwd, env=env,
                          capture_output=True, input=stdin)


def vietnamese_repo(tmp_path):
    root = make_repo(tmp_path, ["backend/a.py", "backend/b.py", "web/a.ts"])
    # "ờ" trong UTF-8 có byte 0x9D, không có trong cp1252.
    subprocess.run(["git", "-C", str(root), "-c", "user.name=t", "-c", "user.email=t@t",
                    "commit", "-q", "--allow-empty", "-m", "sửa lỗi chờ đợi"],
                   check=True, capture_output=True)
    project.init(root, None, graph=False, say=lambda *_: None)
    return root


def test_piped_output_is_utf8(tmp_path):
    root = vietnamese_repo(tmp_path)
    for cmd, needle in (("status", "Dự án shop"), ("tasks", "Chưa có task nào")):
        r = plain_python(["-m", "pwf", cmd], root)
        assert r.returncode == 0, r.stderr
        assert needle in r.stdout.decode("utf-8")


def test_route_reads_piped_message_as_utf8(team2, server):
    (team2 / ".workflow" / "thresholds.yaml").write_text(
        f"endpoint: {server['url']}\n", encoding="utf-8")
    r = plain_python(["-m", "pwf", "route", "--from", "shop-builder", "--to", "shop-backend", "-"],
                     team2, stdin=ASSIGN.encode("utf-8"), TYPESAFE_API_KEY="test-key")
    assert r.returncode == 0, r.stderr
    assert server["requests"][-1][1]["state"] == ASSIGN
    assert "router chọn shop-web" in r.stdout.decode("utf-8")


def test_worktree_creation_reads_git_output_as_utf8(tmp_path):
    root = vietnamese_repo(tmp_path)
    # `git worktree add` in ra "HEAD is now at <mã> <tiêu đề commit>".
    code = ("import sys; from pathlib import Path; from pwf import launch, team as t; "
            "team = t.load(Path(sys.argv[1])); "
            "print([launch.ensure_worktree(team, s) for s in team.sessions])")
    r = plain_python(["-c", code, str(root)], root)
    assert r.returncode == 0, r.stderr
    assert b"UnicodeDecodeError" not in r.stderr
    assert r.stdout.decode("utf-8").strip() == "[None, None, None]"
    assert (root.parent / "shop.worktrees" / "backend" / ".git").exists()


def test_check_reads_gitignore_that_is_not_utf8(tmp_path):
    root = vietnamese_repo(tmp_path)
    ignore = root / ".gitignore"
    ignore.write_bytes("# 無視するファイル\n".encode("cp932") + ignore.read_bytes())
    found = checks.run(team_mod.load(root), version=(2, 1, 332), env={})
    assert not any(".gitignore" in text for _, text in found)
