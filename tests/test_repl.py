import contextlib
import io
import os
import subprocess
import sys
import unittest

from mini_redis.repl import handle_line, run
from mini_redis.store import MiniRedis

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class _PipeInput(io.StringIO):
    def isatty(self):
        return False


class TestReplLoop(unittest.TestCase):
    def run_repl(self, text):
        out = io.StringIO()
        run(db=MiniRedis(), stdin=_PipeInput(text), stdout=out)
        return out.getvalue()

    def test_prompt_echo_and_output(self):
        output = self.run_repl("SET a 1\nGET a\nquit\n")
        self.assertIn('mini-redis> SET a 1\nOK\n', output)
        self.assertIn('mini-redis> GET a\n"1"\n', output)

    def test_exit_and_quit_stop_loop(self):
        for word in ("exit", "QUIT"):
            output = self.run_repl("{}\nSET a 1\n".format(word))
            self.assertNotIn("OK", output)

    def test_eof_ends_loop(self):
        output = self.run_repl("SET a 1")
        self.assertTrue(output.endswith("OK\nmini-redis> \n"))

    def test_blank_line_prints_nothing(self):
        output = self.run_repl("\nquit\n")
        self.assertEqual(output, "mini-redis> \nmini-redis> quit\n")

    def test_parse_error_does_not_crash(self):
        self.assertEqual(
            handle_line(MiniRedis(), 'SET k "abc'), "(error) ERR unbalanced quotes in request"
        )

    def test_internal_error_is_reported_not_raised(self):
        class BrokenDB(MiniRedis):
            def purge_expired(self):
                raise RuntimeError("boom")

        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            result = handle_line(BrokenDB(), "GET a")
        self.assertEqual(result, "(error) ERR internal error: boom")

    def test_internal_error_traceback_goes_to_stderr(self):
        class BrokenDB(MiniRedis):
            def purge_expired(self):
                raise RuntimeError("boom")

        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            handle_line(BrokenDB(), "GET a")
        self.assertIn("Traceback", err.getvalue())
        self.assertIn("RuntimeError: boom", err.getvalue())


class TestMainEndToEnd(unittest.TestCase):
    """python3 main.py를 실제 프로세스로 실행해 미션 예시를 그대로 재현한다."""

    def test_mission_example_via_subprocess(self):
        script = "\n".join([
            "CONFIG SET maxmemory 30",
            'SET user:1 "Alice"',
            'SET user:2 "Bob"',
            'SET user:3 "Charlie"',
            "GET user:1",
            "INFO memory",
            "CONFIG SET maxmemory abc",
            "GET",
            "HELLO",
            "quit",
        ]) + "\n"
        result = subprocess.run(
            [sys.executable, "main.py"], input=script, cwd=ROOT,
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True, timeout=10,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        expected = (
            "mini-redis> GET user:1\n(nil)\n"
            "mini-redis> INFO memory\nused_memory:22\nmaxmemory:30\nevicted_keys:1\n"
            "mini-redis> CONFIG SET maxmemory abc\n"
            "(error) ERR value is not an integer or out of range\n"
            "mini-redis> GET\n(error) ERR wrong number of arguments for 'GET' command\n"
            "mini-redis> HELLO\n(error) ERR unknown command 'HELLO'\n"
        )
        self.assertIn(expected, result.stdout)


if __name__ == "__main__":
    unittest.main()
