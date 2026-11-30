"""MCP server tối giản (stdio) cho công cụ `route`.

Phiên hỏi trước một tin sẽ được hook xử lý thế nào, không gửi và không ghi sổ.
Viết tay theo JSON-RPC 2.0, mỗi dòng một thông điệp, để không thêm phụ thuộc.
"""
from __future__ import annotations

import io
import json
import sys
from pathlib import Path
from typing import Optional

from . import __version__
from . import router as router_mod
from . import team as team_mod

TOOL = {
    "name": "route",
    "description": (
        "Xem trước một tin gửi cho phiên khác sẽ được xử lý thế nào: có đúng mẫu không, "
        "router cho qua, đổi người nhận hay chặn. Không gửi tin và không ghi sổ. "
        "Gọi trước SendMessage khi chưa chắc nên giao việc cho phiên nào."
    ),
    "inputSchema": {
        "type": "object",
        "properties": {
            "to": {"type": "string", "description": "Tên phiên định gửi"},
            "message": {"type": "string", "description": "Toàn văn tin định gửi"},
        },
        "required": ["to", "message"],
    },
}


def handle(req: dict, root: Path, sender: str, router=None) -> Optional[dict]:
    """Trả về response, hoặc None nếu thông điệp là notification."""
    method, rid = req.get("method"), req.get("id")
    if rid is None:
        return None
    ok = lambda result: {"jsonrpc": "2.0", "id": rid, "result": result}
    if method == "initialize":
        version = (req.get("params") or {}).get("protocolVersion", "2024-11-05")
        return ok({"protocolVersion": version, "capabilities": {"tools": {}},
                   "serverInfo": {"name": "pwf", "version": __version__}})
    if method == "ping":
        return ok({})
    if method == "tools/list":
        return ok({"tools": [TOOL]})
    if method == "tools/call":
        params = req.get("params") or {}
        args = params.get("arguments") or {}
        try:
            if params.get("name") != "route":
                raise team_mod.TeamError(f"Không có công cụ '{params.get('name')}'")
            team = team_mod.load(root)
            out = router_mod.preview(team, sender, str(args.get("to", "")),
                                     str(args.get("message", "")), router)
            # `applied` nói quyết định của router có hiệu lực hay chỉ quan sát;
            # nói rõ thêm là chưa có tin nào được gửi, để phiên không hiểu nhầm.
            text = ("Xem trước: chưa gửi tin nào.\n"
                    + json.dumps(out, ensure_ascii=False, indent=2))
            return ok({"content": [{"type": "text", "text": text}]})
        except Exception as e:  # noqa: BLE001 - lỗi nào cũng trả về cho phiên, không làm sập server
            return ok({"content": [{"type": "text", "text": f"Lỗi: {e}"}], "isError": True})
    return {"jsonrpc": "2.0", "id": rid,
            "error": {"code": -32601, "message": f"Không hỗ trợ {method}"}}


def serve(root: Path, sender: str, stdin=None, stdout=None) -> int:
    stdin = stdin or io.TextIOWrapper(sys.stdin.buffer, encoding="utf-8")
    stdout = stdout or io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", newline="\n")
    for line in stdin:
        line = line.strip()
        if not line:
            continue
        try:
            resp = handle(json.loads(line), root, sender)
        except ValueError:
            resp = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "JSON sai"}}
        if resp is not None:
            stdout.write(json.dumps(resp, ensure_ascii=False) + "\n")
            stdout.flush()
    return 0
