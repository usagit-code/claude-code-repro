"""claude -p を SIGINT・SIGTERM で止めたときの終了コードと result イベントを見る。

使い方（Claude Code にログインした端末で。haiku を 3 回呼ぶ）:

    python3 repro_interrupt.py

最初の 1 回は止めない対照、続く 2 回は最初のイベントの 1 秒後に信号を送る。
ANTHROPIC_API_KEY は子に渡さない（渡すと API の課金になる）。
CLAUDE_BIN で claude の場所を替えられる。
"""

import json
import os
import signal
import subprocess
import sys
import time

PROMPT = "Write the integers from 1 to 150, one per line, and nothing else."
ARGS = (
    "-p", PROMPT,
    "--model", "haiku", "--effort", "low",
    "--tools", "",
    "--disallowedTools", "mcp__*",
    "--max-turns", "1",
    "--max-budget-usd", "0.05",
    "--no-session-persistence",
    "--output-format", "stream-json", "--verbose",
)  # fmt: skip
LIMIT_SECONDS = 120


def child_env() -> dict[str, str]:
    """親の環境から API キーを除いたもの。"""
    return {k: v for k, v in os.environ.items() if k != "ANTHROPIC_API_KEY"}


def run(sig: signal.Signals | None, delay: float = 1.0) -> dict[str, object]:
    """1 回 claude -p を動かし、sig があれば最初のイベントの delay 秒後に送る。"""
    command = [os.environ.get("CLAUDE_BIN", "claude"), *ARGS]
    with subprocess.Popen(  # noqa: S603 — 固定の引数の並び。シェルを通さない
        command,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        text=True,
        encoding="utf-8",
        env=child_env(),
        start_new_session=True,
    ) as proc:
        out = proc.stdout
        first = out.readline() if out else ""
        if sig is not None and first:
            time.sleep(delay)
            os.killpg(proc.pid, sig)
        rest = out.read() if out else ""
        code = proc.wait(timeout=LIMIT_SECONDS)
    kinds = []
    for line in (first + rest).splitlines():
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue
        kinds.append("/".join(str(event[k]) for k in ("type", "subtype") if k in event))
    results = [k for k in kinds if k.startswith("result")]
    return {
        "signal": sig.name if sig else "none",
        "exit_code": code,
        "result": results[-1] if results else "(none)",
    }


def main() -> int:
    """対照・SIGINT・SIGTERM を 1 回ずつ動かし、表にして出す。"""
    rows = [run(None), run(signal.SIGINT), run(signal.SIGTERM)]
    lines = [f"{'signal':8} {'exit_code':>9}  result"]
    lines += [f"{r['signal']:8} {r['exit_code']:>9}  {r['result']}" for r in rows]
    sys.stdout.write("\n".join(lines) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
