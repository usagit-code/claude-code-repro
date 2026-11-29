"""テスト用の偽の claude。2.1.308 で測った --tools と --allowedTools の違いをまねる。

--tools があればその道具だけを init に出し、無ければ Bash を含む既定の道具を出す。
Bash が一覧にあれば Bash を 1 回呼ぶ。
"""

import json
import sys
from collections.abc import Mapping


def emit(event: Mapping[str, object]) -> None:
    """1 行の JSON を出してすぐ流す。"""
    sys.stdout.write(json.dumps(event) + "\n")
    sys.stdout.flush()


args = sys.argv[1:]
tools = args[args.index("--tools") + 1].split(",") if "--tools" in args else ["Bash", "Read"]
emit({"type": "system", "subtype": "init", "tools": tools})
if "Bash" in tools:
    call = {"type": "tool_use", "name": "Bash", "input": {"command": "date"}}
    emit({"type": "assistant", "message": {"content": [call]}})
emit({"type": "assistant", "message": {"content": [{"type": "text", "text": "done"}]}})
emit({"type": "result", "subtype": "success", "permission_denials": []})
