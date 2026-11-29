"""再現のスクリプトが、偽の claude に対して表を正しく作るかを見る。

本物の claude の振る舞いは確かめない（それは各スクリプトを手元で 1 回打って確かめる）。
"""

import os
import signal
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
for _d in ("allowedtools", "sigint-exit-code", "env-scrub", "mcp-disallowed", "headless-call"):
    sys.path.insert(0, str(ROOT / _d))
import headless_call
import repro_env_scrub
import repro_interrupt
import repro_mcp_disallow
import repro_tools_flag

HERE = Path(__file__).resolve().parent / "fakes"
FAKE = HERE / "fake_claude.py"


def use_fake(case: unittest.TestCase, fake: Path) -> None:
    """偽の claude を指す実行ファイルを作り、CLAUDE_BIN と作り物の API キーを置く。"""
    tmp = tempfile.TemporaryDirectory()
    case.addCleanup(tmp.cleanup)
    wrapper = Path(tmp.name) / "claude"
    wrapper.write_text(f'#!/bin/sh\nexec "{sys.executable}" "{fake}" "$@"\n', encoding="utf-8")
    wrapper.chmod(wrapper.stat().st_mode | stat.S_IXUSR)
    patcher = mock.patch.dict(
        os.environ, {"CLAUDE_BIN": str(wrapper), "ANTHROPIC_API_KEY": "dummy"}
    )
    patcher.start()
    case.addCleanup(patcher.stop)


class ReproInterruptTest(unittest.TestCase):
    """repro_interrupt.run の 3 通りの呼び方。"""

    def setUp(self) -> None:
        """信号の扱いをまねる偽の claude を使う。"""
        use_fake(self, FAKE)

    def test_control_finishes_with_success(self) -> None:
        """止めなければ 0 で result/success。"""
        row = repro_interrupt.run(None)
        self.assertEqual(row, {"signal": "none", "exit_code": 0, "result": "result/success"})

    def test_sigint_exits_zero_without_result(self) -> None:
        """SIGINT では result が無いまま 0。"""
        row = repro_interrupt.run(signal.SIGINT, delay=0.2)
        self.assertEqual(row, {"signal": "SIGINT", "exit_code": 0, "result": "(none)"})

    def test_sigterm_exits_143(self) -> None:
        """SIGTERM では 143。"""
        row = repro_interrupt.run(signal.SIGTERM, delay=0.2)
        self.assertEqual(row, {"signal": "SIGTERM", "exit_code": 143, "result": "(none)"})

    def test_api_key_is_not_passed(self) -> None:
        """子の環境に ANTHROPIC_API_KEY を渡さない。"""
        self.assertNotIn("ANTHROPIC_API_KEY", repro_interrupt.child_env())


class ReproToolsFlagTest(unittest.TestCase):
    """repro_tools_flag.run の 2 通りの呼び方。"""

    def setUp(self) -> None:
        """--tools の有無で道具の一覧を変える偽の claude を使う。"""
        use_fake(self, HERE / "fake_claude_tools.py")

    def test_allowed_tools_alone_leaves_bash(self) -> None:
        """--allowedTools だけでは Bash が一覧に残り、呼ばれる。"""
        row = repro_tools_flag.run(repro_tools_flag.ARMS["--allowedTools Read"])
        self.assertEqual(row, {"bash_in_tools": True, "bash_calls": 1, "denials": 0})

    def test_tools_removes_bash(self) -> None:
        """--tools Read を足すと Bash は一覧から消え、呼ばれない。"""
        row = repro_tools_flag.run(repro_tools_flag.ARMS["--tools Read --allowedTools Read"])
        self.assertEqual(row, {"bash_in_tools": False, "bash_calls": 0, "denials": 0})

    def test_api_key_is_not_passed(self) -> None:
        """子の環境に ANTHROPIC_API_KEY を渡さない。"""
        self.assertNotIn("ANTHROPIC_API_KEY", repro_tools_flag.child_env())


class ReproEnvScrubTest(unittest.TestCase):
    """repro_env_scrub.run の 2 通りの呼び方。"""

    def setUp(self) -> None:
        """Scrub で _TOKEN の変数を消す偽の claude を使う。"""
        use_fake(self, HERE / "fake_claude_env.py")

    def test_without_scrub_all_set(self) -> None:
        """Scrub なしでは 3 つとも見える。"""
        self.assertEqual(set(repro_env_scrub.run(scrub=False).values()), {"SET"})

    def test_with_scrub_token_unset(self) -> None:
        """Scrub ありでは _TOKEN だけ消える。"""
        row = repro_env_scrub.run(scrub=True)
        expected = {"AP_PROBE_TOKEN": "UNSET", "AP_PROBE_SHAPE": "SET", "AP_PROBE_PLAIN": "SET"}
        self.assertEqual(row, expected)

    def test_parent_scrub_flag_does_not_leak(self) -> None:
        """親に scrub の旗が立っていても、scrub なしの呼び出しには渡さない。"""
        with mock.patch.dict(os.environ, {repro_env_scrub.SCRUB: "1"}):
            env = repro_env_scrub.child_env(scrub=False)
        self.assertNotIn(repro_env_scrub.SCRUB, env)
        self.assertNotIn("ANTHROPIC_API_KEY", env)

    def test_check_prints_no_values(self) -> None:
        """モデルに打たせるコマンドに、探りの値が入らない。"""
        for value in repro_env_scrub.PROBES.values():
            self.assertNotIn(value, repro_env_scrub.PROMPT)


class ReproMcpDisallowTest(unittest.TestCase):
    """repro_mcp_disallow.run の 2 通りの呼び方。"""

    def setUp(self) -> None:
        """MCP のサーバーを起動し、mcp__* の指定で道具だけを外す偽の claude を使う。"""
        use_fake(self, HERE / "fake_claude_mcp.py")

    def test_mcp_config_adds_server_tool(self) -> None:
        """--tools Read でも、MCP の道具が一覧に足される。"""
        row = repro_mcp_disallow.run(repro_mcp_disallow.ARMS["--mcp-config"])
        self.assertEqual(row["mcp_tools"], "mcp__fake__echo")
        self.assertEqual(row["server"], "connected")

    def test_disallow_hides_tool_but_server_runs(self) -> None:
        """mcp__* を外すと道具は消えるが、サーバーは tools/list まで受ける。"""
        arm = repro_mcp_disallow.ARMS['--mcp-config --disallowedTools "mcp__*"']
        row = repro_mcp_disallow.run(arm)
        self.assertEqual(row["mcp_tools"], "-")
        self.assertEqual(row["server"], "connected")
        self.assertEqual(row["requests"], "initialize,tools/list")

    def test_api_key_is_not_passed(self) -> None:
        """子の環境に ANTHROPIC_API_KEY を渡さない。"""
        self.assertNotIn("ANTHROPIC_API_KEY", repro_mcp_disallow.child_env())


class HeadlessCallTest(unittest.TestCase):
    """headless_call の部品。"""

    def test_command_narrows_with_both_flags(self) -> None:
        """道具は --tools と --allowedTools の両方に同じ並びで渡す。"""
        argv = headless_call.command("hi", ["Read", "Grep"])
        self.assertEqual(argv[argv.index("--tools") + 1], "Read,Grep")
        self.assertEqual(argv[argv.index("--allowedTools") + 1], "Read,Grep")

    def test_env_on_macos_scrubs(self) -> None:
        """API キーを除き、macOS では scrub を立てる。"""
        env = headless_call.child_env({"ANTHROPIC_API_KEY": "x", "PATH": "/bin"}, "darwin")
        self.assertEqual(env, {"PATH": "/bin", "CLAUDE_CODE_SUBPROCESS_ENV_SCRUB": "1"})

    def test_env_on_linux_does_not_scrub(self) -> None:
        """Linux では、親に立っていても scrub を外す。"""
        parent = {"CLAUDE_CODE_SUBPROCESS_ENV_SCRUB": "1", "PATH": "/bin"}
        self.assertEqual(headless_call.child_env(parent, "linux"), {"PATH": "/bin"})

    def test_finished_needs_success_and_no_stop(self) -> None:
        """result/success があり、自分で止めていないときだけ最後まで走ったと見る。"""
        ok = ['{"type": "system"}', '{"type": "result", "subtype": "success"}']
        self.assertTrue(headless_call.finished(ok, stopped_by_me=False))
        self.assertFalse(headless_call.finished(ok, stopped_by_me=True))
        self.assertFalse(headless_call.finished(['{"type": "system"}'], stopped_by_me=False))

    def test_stop_sends_sigterm_and_child_exits_143(self) -> None:
        """Stop で SIGTERM を送ると、偽の claude は 143 で終わる。"""
        with subprocess.Popen(  # noqa: S603 — テストの偽物を固定の引数で動かす
            [sys.executable, str(FAKE)],
            stdout=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            start_new_session=True,
        ) as proc:
            first = proc.stdout.readline() if proc.stdout else ""
            headless_call.stop(proc)
            code = proc.wait(timeout=10)
        self.assertTrue(first)
        self.assertEqual(code, 143)


if __name__ == "__main__":
    unittest.main()
