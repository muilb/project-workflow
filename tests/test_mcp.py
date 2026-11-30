import io
import json
import subprocess
import sys

from pwf import launch, mcp_server, router
from pwf import team as team_mod
from test_pwf import ASSIGN, RESULT, repo, run_guard  # noqa: F401
from test_router import FakeJev, answers, team2  # noqa: F401


def parsed(res):
    head, _, body = res["content"][0]["text"].partition("\n")
    assert head == "Xem trước: chưa gửi tin nào."
    return json.loads(body)


def call(root, sender, to, message, r=None, rid=7):
    req = {"jsonrpc": "2.0", "id": rid, "method": "tools/call",
           "params": {"name": "route", "arguments": {"to": to, "message": message}}}
    resp = mcp_server.handle(req, root, sender, r)
    assert resp["id"] == rid
    return resp["result"]


def test_handshake_and_tool_listing(repo):
    init = mcp_server.handle({"jsonrpc": "2.0", "id": 1, "method": "initialize",
                              "params": {"protocolVersion": "2025-06-18"}}, repo, "shop-builder")
    assert init["result"]["protocolVersion"] == "2025-06-18"
    assert init["result"]["capabilities"] == {"tools": {}}
    assert mcp_server.handle({"jsonrpc": "2.0", "method": "notifications/initialized"},
                             repo, "shop-builder") is None
    tools = mcp_server.handle({"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
                              repo, "shop-builder")["result"]["tools"]
    assert [t["name"] for t in tools] == ["route"]
    assert tools[0]["inputSchema"]["required"] == ["to", "message"]
    bad = mcp_server.handle({"jsonrpc": "2.0", "id": 3, "method": "resources/list"},
                            repo, "shop-builder")
    assert bad["error"]["code"] == -32601


def test_route_previews_template_and_flow_without_router(repo):
    out = parsed(call(repo, "shop-builder", "shop-backend", ASSIGN))
    assert out["action"] == "allow" and "router đang tắt" in out["reason"]
    out = parsed(call(repo, "shop-builder", "shop-backend", "làm giúp"))
    assert out["action"] == "block" and "[pwf:assign]" in out["reason"]
    out = parsed(call(repo, "shop-backend", "shop-architect", RESULT))
    assert out["action"] == "block" and "shop-builder" in out["reason"]
    assert not (repo / ".workflow" / "log").exists()  # xem trước không ghi gì


def test_route_reports_router_decision(team2):
    r = router.JevRouter(dict(router.load_config(team2), mode="enforce"),
                         post=FakeJev(ans=answers(choice="shop-web", p=0.95)))
    out = parsed(call(team2, "shop-builder", "shop-backend", ASSIGN, r))
    assert out["action"] == "redirect" and out["to"] == "shop-web" and out["applied"]
    assert not (team2 / ".workflow" / "log").exists()


def test_tool_errors_do_not_crash_the_server(repo):
    res = call(repo, "shop-nobody", "shop-backend", ASSIGN)
    assert res["isError"] and "shop-nobody" in res["content"][0]["text"]


def test_serve_over_stdio_in_a_subprocess(repo):
    lines = [{"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}},
             {"jsonrpc": "2.0", "method": "notifications/initialized"},
             {"jsonrpc": "2.0", "id": 2, "method": "tools/call",
              "params": {"name": "route", "arguments": {"to": "shop-backend", "message": ASSIGN}}}]
    data = ("\n".join(json.dumps(l, ensure_ascii=False) for l in lines) + "\nnot json\n").encode("utf-8")
    p = subprocess.run([sys.executable, "-X", "utf8=0", "-m", "pwf", "mcp", "--root", str(repo),
                        "--session", "shop-builder"], input=data, capture_output=True, timeout=60)
    out = [json.loads(l) for l in p.stdout.decode("utf-8").splitlines()]
    assert [o.get("id") for o in out] == [1, 2, None]
    assert "router đang tắt" in out[1]["result"]["content"][0]["text"]
    assert out[2]["error"]["code"] == -32700


def test_sessions_get_route_server_only_when_router_is_on(repo, team2=None):
    team = team_mod.load(repo)
    s = team.session("shop-builder")
    assert launch.mcp_config(team, s) is None
    assert "Công cụ route" not in launch.role_prompt(team, s)
    team.router = "jev"
    cfg = launch.mcp_config(team, s)["mcpServers"]["pwf"]
    assert cfg["args"][-3:] == [str(repo), "--session", "shop-builder"]
    argv = launch.prepare(team, s)
    path = argv[argv.index("--mcp-config") + 1]
    assert path.endswith("shop-builder.mcp.json")
    assert "Công cụ route" in launch.role_prompt(team, s)


def test_broken_graphify_mcp_is_not_attached(repo, tmp_path, monkeypatch):
    (repo / "graphify-out").mkdir()
    (repo / "graphify-out" / "graph.json").write_text("{}", encoding="utf-8")
    monkeypatch.setattr(launch.shutil, "which", lambda name: f"/x/{name}")
    launch._graphify_mcp_works.cache_clear()
    monkeypatch.setattr(launch.subprocess, "run",
                        lambda *a, **k: subprocess.CompletedProcess(a, 1))
    assert launch.graph_server(team_mod.load(repo)) is None
    launch._graphify_mcp_works.cache_clear()
    monkeypatch.setattr(launch.subprocess, "run",
                        lambda *a, **k: subprocess.CompletedProcess(a, 0))
    assert launch.graph_server(team_mod.load(repo))["args"] == [str(repo / "graphify-out" / "graph.json")]
    launch._graphify_mcp_works.cache_clear()
