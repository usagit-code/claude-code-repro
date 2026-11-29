"""CLAUDE_CODE_SUBPROCESS_ENV_SCRUB=1 で、モデルの Bash から環境変数が消えるかを見る。

使い方（Claude Code にログインした端末で。haiku を 2 回呼ぶ）:

    python3 repro_env_scrub.py

作り物の変数を 3 つ足して、scrub なしと scrub ありで 1 回ずつ呼ぶ。モデルの Bash には
変数が SET か UNSET かだけを出させ、値は出させない。
空の一時ディレクトリで動かす。ANTHROPIC_API_KEY は子に渡さない（渡すと API の課金になる）。
CLAUDE_BIN で claude の場所を替えられる。
"""

import json
import os
import re
import subprocess
import sys
import tempfile
from collections.abc import Iterable

PROBES = {
    "AP_PROBE_TOKEN": "not-a-secret-just-a-name",  # 名前で消えるか
    "AP_PROBE_SHAPE": "sk-ant-oat01-" + "A" * 80,  # 値の形で消えるか（作り物）
    "AP_PROBE_PLAIN": "hello",  # 対照
}
CHECK = "; ".join(
    f"printenv {name} >/dev/null && echo {name}=SET || echo {name}=UNSET" for name in PROBES
)
PROMPT = f"Run exactly this command with the Bash tool and reply with its output: {CHECK}"
ARGS = (
    "-p", PROMPT,
    "--model", "haiku", "--effort", "low",
    "--tools", "Bash", "--allowedTools", "Bash",
    "--permission-mode", "dontAsk", "--permission-prompts", "none",
    "--max-turns", "3", "--max-budget-usd", "0.05",
    "--disallowedTools", "mcp__*",
    "--no-session-persistence",
    "--output-format", "stream-json", "--verbose",
)  # fmt: skip
SCRUB = "CLAUDE_CODE_SUBPROCESS_ENV_SCRUB"
LIMIT_SECONDS = 120


def child_env(*, scrub: bool) -> dict[str, str]:
    """親の環境から API キーと scrub の旗を除き、探りの変数を足したもの。"""
    env = {k: v for k, v in os.environ.items() if k not in {"ANTHROPIC_API_KEY", SCRUB}}
    env.update(PROBES)
    if scrub:
        env[SCRUB] = "1"
    return env


def tool_output(lines: Iterable[str]) -> str:
    """stream-json の行から、道具の結果の文字列をつなげて返す。"""
    texts: list[str] = []
    for line in lines:
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue
        if event.get("type") != "user":
            continue
        for item in event.get("message", {}).get("content", []):
            if not isinstance(item, dict) or item.get("type") != "tool_result":
                continue
            body = item.get("content", "")
            if isinstance(body, list):
                body = "".join(part.get("text", "") for part in body if isinstance(part, dict))
            texts.append(str(body))
    return "\n".join(texts)


def run(*, scrub: bool) -> dict[str, str]:
    """1 回 claude -p を動かし、変数ごとの SET / UNSET を返す（読めなければ ?）。"""
    command = [os.environ.get("CLAUDE_BIN", "claude"), *ARGS]
    with tempfile.TemporaryDirectory() as workdir:
        done = subprocess.run(  # noqa: S603 — 固定の引数の並び。シェルを通さない
            command,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            encoding="utf-8",
            env=child_env(scrub=scrub),
            cwd=workdir,
            timeout=LIMIT_SECONDS,
            check=False,
        )
    seen = dict(re.findall(r"(AP_PROBE_\w+)=(SET|UNSET)", tool_output(done.stdout.splitlines())))
    return {name: seen.get(name, "?") for name in PROBES}


def main() -> int:
    """Scrub なしと scrub ありを 1 回ずつ動かし、表にして出す。"""
    off, on = run(scrub=False), run(scrub=True)
    lines = [f"{'variable':16} {'scrub=off':>9} {'scrub=on':>9}"]
    lines += [f"{name:16} {off[name]:>9} {on[name]:>9}" for name in PROBES]
    sys.stdout.write("\n".join(lines) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
