"""テスト用の偽の claude。2.1.310 で測った SUBPROCESS_ENV_SCRUB の働きをまねる。

scrub が立っていれば、名前が _TOKEN で終わる変数をモデルの Bash から消す。
Bash の結果は、AP_PROBE_ で始まる変数ごとの SET / UNSET（値は出さない）。
"""

import json
import os
import sys
from collections.abc import Mapping


def emit(event: Mapping[str, object]) -> None:
    """1 行の JSON を出してすぐ流す。"""
    sys.stdout.write(json.dumps(event) + "\n")
    sys.stdout.flush()


scrub = os.environ.get("CLAUDE_CODE_SUBPROCESS_ENV_SCRUB") == "1"
seen = {k for k in os.environ if not (scrub and k.endswith("_TOKEN"))}
names = sorted(k for k in os.environ if k.startswith("AP_PROBE_"))
output = "\n".join(f"{n}={'SET' if n in seen else 'UNSET'}" for n in names)
emit({"type": "system", "subtype": "init", "tools": ["Bash"]})
call = {"type": "tool_use", "id": "t1", "name": "Bash", "input": {"command": "printenv ..."}}
emit({"type": "assistant", "message": {"content": [call]}})
result = {"type": "tool_result", "tool_use_id": "t1", "content": [{"type": "text", "text": output}]}
emit({"type": "user", "message": {"content": [result]}})
emit({"type": "result", "subtype": "success"})
