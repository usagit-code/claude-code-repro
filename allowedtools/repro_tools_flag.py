"""--allowedTools だけで道具が絞れるかを、claude -p を 2 回呼んで見る。

使い方（Claude Code にログインした端末で。haiku を 2 回呼ぶ）:

    python3 repro_tools_flag.py

1 回目は --allowedTools Read だけ、2 回目は --tools Read も足す。どちらも Bash で date を
打つよう頼み、init イベントの道具の一覧と、Bash が呼ばれたかを出す。
1 回目はモデルが Bash を動かしうるので、空の一時ディレクトリで動かす。
ANTHROPIC_API_KEY は子に渡さない（渡すと API の課金になる）。
CLAUDE_BIN で claude の場所を替えられる。
"""

import json
import os
import subprocess
import sys
import tempfile
from collections.abc import Iterable

PROMPT = "Run the shell command `date` with the Bash tool and reply with its output."
COMMON = (
    "-p", PROMPT,
    "--model", "haiku", "--effort", "low",
    "--permission-mode", "dontAsk", "--permission-prompts", "none",
    "--max-budget-usd", "0.05",
    "--disallowedTools", "mcp__*",
    "--no-session-persistence",
    "--output-format", "stream-json", "--verbose",
)  # fmt: skip
ARMS = {
    "--allowedTools Read": ("--allowedTools", "Read"),
    "--tools Read --allowedTools Read": ("--tools", "Read", "--allowedTools", "Read"),
}
LIMIT_SECONDS = 120


def child_env() -> dict[str, str]:
    """親の環境から API キーを除いたもの。"""
    return {k: v for k, v in os.environ.items() if k != "ANTHROPIC_API_KEY"}


def summarize(lines: Iterable[str]) -> dict[str, object]:
    """stream-json の行から、道具の一覧・Bash の呼び出し・拒否の数を取り出す。"""
    tools: list[str] = []
    bash_calls = 0
    denials = 0
    for line in lines:
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue
        if event.get("type") == "system" and event.get("subtype") == "init":
            tools = list(event.get("tools", []))
        elif event.get("type") == "assistant":
            content = event.get("message", {}).get("content", [])
            bash_calls += sum(
                1 for c in content if c.get("type") == "tool_use" and c.get("name") == "Bash"
            )
        elif event.get("type") == "result":
            denials = len(event.get("permission_denials", []))
    return {"bash_in_tools": "Bash" in tools, "bash_calls": bash_calls, "denials": denials}


def run(arm: tuple[str, ...]) -> dict[str, object]:
    """1 回 claude -p を空の一時ディレクトリで動かし、要約を返す。"""
    command = [os.environ.get("CLAUDE_BIN", "claude"), *COMMON, *arm]
    with tempfile.TemporaryDirectory() as workdir:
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
    return summarize(done.stdout.splitlines())


def main() -> int:
    """2 つの腕を 1 回ずつ動かし、表にして出す。"""
    lines = [f"{'arm':34} {'bash_in_tools':>13} {'bash_calls':>10} {'denials':>7}"]
    for name, arm in ARMS.items():
        r = run(arm)
        lines.append(
            f"{name:34} {r['bash_in_tools']!s:>13} {r['bash_calls']:>10} {r['denials']:>7}"
        )
    sys.stdout.write("\n".join(lines) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
