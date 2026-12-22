"""시연 모션 그래픽(demo/motion)이 실제 엔진 동작과 같은 내용을 보여 주는지 확인한다."""

import contextlib
import io
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "demo", "motion"))
sys.path.insert(0, os.path.join(ROOT, "demo"))

import bonus_demo  # noqa: E402
import build_motion  # noqa: E402
import run_demo  # noqa: E402
from mini_redis.repl import handle_line  # noqa: E402
from mini_redis.store import MiniRedis  # noqa: E402
from tests.fake_clock import FakeClock  # noqa: E402


class MotionTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.programs = build_motion.build()

    def commands(self, program):
        for chapter in self.programs[program]["chapters"]:
            for command in chapter["cmds"]:
                yield chapter, command

    def test_outputs_match_plain_engine(self):
        """기록용 엔진의 출력이 원래 엔진의 출력과 모두 같다."""
        for program in (0, 1):
            clock = FakeClock()
            db = MiniRedis(clock=clock)
            for _, command in self.commands(program):
                line = command["line"]
                if line.startswith("@sleep"):
                    clock.advance(int(line.split()[1]))
                elif line == "@buckets":
                    self.assertEqual(command["out"], run_demo.bucket_report(db))
                elif line != "quit":
                    clock.advance(build_motion.COMMAND_DELAY)
                    self.assertEqual(command["out"], handle_line(db, line), line)

    def test_bonus_outputs_appear_in_bonus_demo(self):
        """보너스 결과가 bonus_demo.py의 출력에 그대로 나온다."""
        with contextlib.redirect_stdout(io.StringIO()) as captured:
            bonus_demo.main()
        printed = captured.getvalue()
        for chapter, command in self.commands(2):
            if chapter["id"] in ("b1", "b2", "b5", "b5b") or "순회" in command["line"] or "delete" in command["line"]:
                self.assertIn(command["out"], printed, command["line"])

    def test_state_is_consistent_after_each_command(self):
        """명령이 끝난 시점에는 해시맵, LRU, used_memory가 서로 맞는다."""
        for program in (0, 1):
            for _, command in self.commands(program):
                state = command["steps"][-1]["s"]
                pairs = [pair for bucket in state["b"] for pair in bucket]
                self.assertEqual(sorted(p[0] for p in pairs), sorted(state["lru"]))
                self.assertEqual(sorted(m[0] for m in state["mem"]), sorted(state["lru"]))
                self.assertEqual(sum(m[1] for m in state["mem"]), state["used"])

    def test_resize_moves_every_key_once(self):
        """확장 장면: 7번째 키에서 버킷이 16개가 되고, 키마다 한 번씩 새 배열로 옮긴다."""
        steps = [step for chapter, command in self.commands(0) if chapter["id"] == "e2-4" for step in command["steps"]]
        moved = [step for step in steps if step["op"] == "rehash"]
        self.assertEqual(sorted(step["k"] for step in moved), ["user:{}".format(n) for n in range(1, 8)])
        for step in moved:  # 옮기는 동안에도 키는 기존 배열이나 새 배열 중 한 곳에만 있다
            self.assertEqual(sum(len(bucket) for bucket in step["s"]["old"] + step["s"]["b"]), 7)
        self.assertEqual([len(steps[0]["s"]["b"]), len(steps[-1]["s"]["b"])], [8, 16])

    def test_every_step_has_explanation_and_focus(self):
        """모든 단계에 쉬운 설명과 주목할 곳이 있고, 그 영역이 화면에 있다."""
        areas = {"store": "cmd mem hash lru heap old new", "array": "cmd arr", "deque": "cmd dq0 dq1 dq2",
                 "tree": "cmd tree row", "bst": "cmd tree row", "pubsub": "cmd pub ch q0 q1"}
        for program in (0, 1, 2):
            for chapter, command in self.commands(program):
                for step in command["steps"]:
                    self.assertTrue(step["why"], step["cap"])
                    self.assertIn(len(step["at"]), (1, 2), step["cap"])
                    for area, tag in step["at"]:
                        self.assertIn(area, areas[chapter["scene"]].split(), step["cap"])
                        self.assertTrue(tag)

    def test_generated_html_is_up_to_date(self):
        """엔진, 시나리오, 템플릿을 고쳤다면 build_motion.py를 다시 실행해야 한다."""
        path = os.path.join(ROOT, "demo", "motion", "index.html")
        with open(path, encoding="utf-8") as fh:
            self.assertTrue(fh.read() == build_motion.render(), "python3 demo/motion/build_motion.py 를 다시 실행하세요")


if __name__ == "__main__":
    unittest.main()
