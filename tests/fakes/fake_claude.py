"""テスト用の偽の claude。2.1.319 で測った止まり方をまねる。

SIGINT では result を出さずに 0 で、SIGTERM では 143 で終わる。
止めなければ result/success を出して 0 で終わる。
"""

import json
import signal
import sys
import time
from types import FrameType


def stop(code: int) -> "signal._HANDLER":
    """信号を受けたら code で終わる。"""

    def handler(_sig: int, _frame: FrameType | None) -> None:
        sys.stdout.flush()
        sys.exit(code)

    return handler


signal.signal(signal.SIGINT, stop(0))
signal.signal(signal.SIGTERM, stop(143))


def emit(event: dict[str, str]) -> None:
    """1 行の JSON を出してすぐ流す。"""
    sys.stdout.write(json.dumps(event) + "\n")
    sys.stdout.flush()


emit({"type": "system", "subtype": "init"})
time.sleep(2)
emit({"type": "assistant"})
emit({"type": "result", "subtype": "success"})
