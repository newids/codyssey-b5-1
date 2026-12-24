"""가이드 모션 그래픽(demo/video/index.html)이 가이드 문서, 실제 엔진과 같은 내용인지 확인한다."""

import json
import os
import re
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "demo", "video"))

import build_guide  # noqa: E402


class GuideMotionTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = build_guide.build()

    def test_scenario_outputs_match_guide_document(self):
        """가이드 5장에 적힌 출력과 엔진의 출력이 모두 같다."""
        scenario = build_guide.read_guide_scenario()
        self.assertGreater(len(scenario), 10)
        self.assertEqual([(c["line"], c["out"]) for c in self.data["result"]], scenario)

    def test_lru_scene_matches_guide_table(self):
        """가이드 Step 5의 손계산 표처럼 11, 20, 33을 거쳐 22가 된다."""
        used = [step["s"]["used"] for command in self.data["lru"] for step in command["steps"]]
        self.assertEqual([n for i, n in enumerate(used) if i == 0 or used[i - 1] != n], [0, 11, 20, 33, 22])

    def test_stale_heap_record_does_not_delete_key(self):
        """덮어쓴 키의 낡은 기록은 버려지고, 만료된 키만 지워진다."""
        after = {c["line"]: c["steps"][-1]["s"] for c in self.data["ttl"]}
        self.assertEqual(after["DBSIZE"]["lru"], ["user:3", "user:2"])
        self.assertEqual(len(after["DBSIZE"]["heap"]), 1)
        self.assertEqual(after["GET user:2"]["lru"], ["user:3"])

    def test_tour_scene_shows_same_keys_in_every_structure(self):
        """둘러보기 장면: 해시맵과 LRU의 키가 같고, 힙은 먼저 만료될 키가 맨 앞이다."""
        tour = self.data["tour"]
        in_hash = {entry[0] for bucket in tour["b"] for entry in bucket}
        self.assertEqual(in_hash, set(tour["lru"]))
        self.assertEqual(tour["lru"][0], "user:4")
        self.assertEqual(tour["heap"][0][1], "user:3")
        self.assertTrue(all(record[1] in in_hash and record[2] for record in tour["heap"]))

    def test_shots_are_inlined(self):
        """연출 코드가 HTML 안에 들어가 파일 하나로 열린다."""
        html = build_guide.render([])
        self.assertNotIn("/*SHOTS*/", html)
        self.assertIn("function drawTour(", html)

    def test_hash_scene_grows_from_8_to_16(self):
        self.assertEqual((self.data["hash"]["before"], self.data["hash"]["after"]), (8, 16))
        for key in self.data["hash"]["keys"]:
            self.assertIn(key["to"] - key["from"], (0, 8))

    def test_generated_html_is_up_to_date(self):
        """테스트 수만 달라진 경우는 넘어가고, 엔진·가이드·템플릿이 바뀌면 다시 만들게 한다."""
        with open(os.path.join(ROOT, "demo", "video", "index.html"), encoding="utf-8") as fh:
            html = fh.read()
        tests = json.loads(re.search(r"const TESTS=(\[.*\]);", html).group(1))
        self.assertTrue(html == build_guide.render(tests), "python3 demo/video/build_guide.py 를 다시 실행하세요")


if __name__ == "__main__":
    unittest.main()
