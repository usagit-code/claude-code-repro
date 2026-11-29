"""テスト用の偽の claude。2.1.319 で測った --mcp-config と --disallowedTools の働きをまねる。

--mcp-config のサーバーを起動して initialize と tools/list を送り、道具を mcp__<名前>__<道具> で
init に出す。--disallowedTools mcp__* があれば道具を一覧から外すが、サーバーは起動したままにする。
"""

import json
import subprocess
import sys
from collections.abc import Mapping
from pathlib import Path


def emit(event: Mapping[str, object]) -> None:
    """1 行の JSON を出してすぐ流す。"""
    sys.stdout.write(json.dumps(event) + "\n")
    sys.stdout.flush()


def ask(server: subprocess.Popen[str], number: int, method: str, params: object) -> object:
    """サーバーに 1 つ要求を送り、result を返す。"""
    assert server.stdin is not None
    assert server.stdout is not None
    server.stdin.write(json.dumps({"jsonrpc": "2.0", "id": number, "method": method,
                                   "params": params}) + "\n")  # fmt: skip
    server.stdin.flush()
    return json.loads(server.stdout.readline())["result"]


args = sys.argv[1:]
config = json.loads(Path(args[args.index("--mcp-config") + 1]).read_text(encoding="utf-8"))
tools = args[args.index("--tools") + 1].split(",")
servers = []
for name, spec in config["mcpServers"].items():
    server = subprocess.Popen(  # noqa: S603 — テストが書いた設定の中のコマンド
        [spec["command"], *spec["args"]], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True
    )
    ask(server, 1, "initialize", {"protocolVersion": "2025-06-18"})
    listed = ask(server, 2, "tools/list", {})
    assert isinstance(listed, dict)
    if "mcp__*" not in args:
        tools += [f"mcp__{name}__{t['name']}" for t in listed["tools"]]
    servers.append({"name": name, "status": "connected"})
    assert server.stdin is not None
    server.stdin.close()
    server.wait()
emit({"type": "system", "subtype": "init", "tools": tools, "mcp_servers": servers})
emit({"type": "result", "subtype": "success"})
