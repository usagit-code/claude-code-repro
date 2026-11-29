"""claude -p を子プロセスで回すときの 4 つの落とし穴を避けた、最小の呼び出し。

- 道具は --tools と --allowedTools の両方で絞る（--allowedTools だけでは絞れない）
- 子に ANTHROPIC_API_KEY を渡さない。macOS では SUBPROCESS_ENV_SCRUB でトークンを隠す
  （Linux でサンドボックスと一緒に使うと /tmp が外に開くので立てない）
- 止めるのは SIGTERM。SIGINT では終了コード 0 が返り、成功と見分けられない
- 終わったかは終了コードでなく、result イベントと「自分で止めたか」で判定する
"""

import json
import os
import signal
import subprocess
import sys
from collections.abc import Iterable, Mapping, Sequence


def command(prompt: str, tools: Sequence[str], claude: str = "claude") -> list[str]:
    """道具を tools だけに絞った claude -p の引数の並び。"""
    names = ",".join(tools)
    return [
        claude, "-p", prompt,
        "--tools", names, "--allowedTools", names,
        "--permission-mode", "dontAsk", "--permission-prompts", "none",
        "--disallowedTools", "mcp__*",
        "--no-session-persistence",
        "--output-format", "stream-json", "--verbose",
    ]  # fmt: skip


def child_env(parent: Mapping[str, str], platform: str = sys.platform) -> dict[str, str]:
    """API キーを除き、macOS では scrub を立てた子の環境。"""
    env = {k: v for k, v in parent.items() if k != "ANTHROPIC_API_KEY"}
    if platform == "darwin":
        env["CLAUDE_CODE_SUBPROCESS_ENV_SCRUB"] = "1"
    else:
        env.pop("CLAUDE_CODE_SUBPROCESS_ENV_SCRUB", None)
    return env


def stop(proc: subprocess.Popen[str]) -> None:
    """子のプロセスグループを SIGTERM で止める（start_new_session=True で立てた子）。"""
    os.killpg(proc.pid, signal.SIGTERM)


def finished(lines: Iterable[str], *, stopped_by_me: bool) -> bool:
    """最後まで走ったか。自分で止めておらず、result/success が出たときだけ真。"""
    if stopped_by_me:
        return False
    for line in lines:
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue
        if event.get("type") == "result":
            return event.get("subtype") == "success"
    return False
