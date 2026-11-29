"""--disallowedTools "mcp__*" で MCP の道具を外しても、サーバーは起動するかを見る。

使い方（Claude Code にログインした端末で。haiku を 2 回呼ぶ）:

    python3 repro_mcp_disallow.py

道具 echo を 1 つだけ持つ偽の MCP サーバー（標準ライブラリだけ）を一時ディレクトリに置き、
--tools Read に --mcp-config だけを足した腕と、さらに --disallowedTools "mcp__*" を足した腕で
1 回ずつ呼ぶ。init イベントの道具の一覧・サーバーの接続の状態と、サーバーが受けた要求を出す。
ANTHROPIC_API_KEY は子に渡さない（渡すと API の課金になる）。
CLAUDE_BIN で claude の場所を替えられる。
"""

import json
import os
import subprocess
import sys
import tempfile
from collections.abc import Iterable
from pathlib import Path

SERVER = """
import json, sys
log = open(sys.argv[1], "a", encoding="utf-8")
for line in sys.stdin:
    msg = json.loads(line)
    method = msg.get("method", "")
    log.write(method + "\\n"); log.flush()
    if "id" not in msg:
        continue
    if method == "initialize":
        result = {"protocolVersion": msg["params"]["protocolVersion"],
                  "capabilities": {"tools": {}}, "serverInfo": {"name": "fake", "version": "0"}}
    elif method == "tools/list":
        schema = {"type": "object", "properties": {"text": {"type": "string"}}}
        result = {"tools": [{"name": "echo", "description": "Echo text", "inputSchema": schema}]}
    elif method == "tools/call":
        result = {"content": [{"type": "text", "text": "echo"}]}
    else:
        result = {}
    sys.stdout.write(json.dumps({"jsonrpc": "2.0", "id": msg["id"], "result": result}) + "\\n")
    sys.stdout.flush()
"""
COMMON = (
    "-p", "Reply with the single word OK.",
    "--model", "haiku", "--effort", "low",
    "--tools", "Read",
    "--permission-mode", "dontAsk", "--permission-prompts", "none",
    "--max-turns", "1", "--max-budget-usd", "0.05",
    "--strict-mcp-config",
    "--no-session-persistence",
    "--output-format", "stream-json", "--verbose",
)  # fmt: skip
ARMS = {
    "--mcp-config": (),
    '--mcp-config --disallowedTools "mcp__*"': ("--disallowedTools", "mcp__*"),
}
LIMIT_SECONDS = 120


def child_env() -> dict[str, str]:
    """親の環境から API キーを除いたもの。"""
    return {k: v for k, v in os.environ.items() if k != "ANTHROPIC_API_KEY"}


def summarize(lines: Iterable[str]) -> dict[str, str]:
    """stream-json の init イベントから、MCP の道具と fake サーバーの状態を取り出す。"""
    for line in lines:
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue
        if event.get("type") == "system" and event.get("subtype") == "init":
            mcp_tools = [t for t in event.get("tools", []) if t.startswith("mcp__")]
            servers = {s.get("name"): s.get("status") for s in event.get("mcp_servers", [])}
            return {"mcp_tools": ",".join(mcp_tools) or "-", "server": servers.get("fake", "-")}
    return {"mcp_tools": "?", "server": "?"}


def run(arm: tuple[str, ...]) -> dict[str, str]:
    """偽のサーバーを置いて 1 回 claude -p を動かし、要約とサーバーが受けた要求を返す。"""
    with tempfile.TemporaryDirectory() as workdir:
        root = Path(workdir)
        (root / "server.py").write_text(SERVER, encoding="utf-8")
        log = root / "requests.log"
        log.touch()
        config = {
            "mcpServers": {
                "fake": {"command": sys.executable, "args": [str(root / "server.py"), str(log)]}
            }
        }
        (root / "mcp.json").write_text(json.dumps(config), encoding="utf-8")
        command = [os.environ.get("CLAUDE_BIN", "claude"), *COMMON,
                   "--mcp-config", str(root / "mcp.json"), *arm]  # fmt: skip
        done = subprocess.run(  # noqa: S603 — 固定の引数の並び。シェルを通さない
            command,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            encoding="utf-8",
            env=child_env(),
            cwd=workdir,
            timeout=LIMIT_SECONDS,
            check=False,
        )
        requests = [
            m for m in log.read_text(encoding="utf-8").split() if "/" in m or m == "initialize"
        ]
    summary = summarize(done.stdout.splitlines())
    summary["requests"] = ",".join(dict.fromkeys(requests)) or "-"
    return summary


def main() -> int:
    """2 つの腕を 1 回ずつ動かし、表にして出す。"""
    lines = [f"{'arm':42} {'mcp_tools':16} {'server':10} requests"]
    for name, arm in ARMS.items():
        r = run(arm)
        lines.append(f"{name:42} {r['mcp_tools']:16} {r['server']:10} {r['requests']}")
    sys.stdout.write("\n".join(lines) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
