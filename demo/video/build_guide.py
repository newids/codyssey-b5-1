"""가이드 모션 그래픽 생성기.

    python3 demo/video/build_guide.py      # demo/video/guide.html 을 다시 만든다

docs/01_GUIDE.md의 Step 1~8과 5장 실행 시나리오를 영상처럼 이어 보여 준다.
리스트 순서, 해시값, 힙 배열, 저장소 상태, 명령 출력은 모두 실제 코드를 실행해 얻는다.
저장소 상태 기록에는 demo/player/build_motion.py의 TracedRedis를 그대로 쓴다.
"""

import json
import os
import re
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, "demo", "player"))

from build_motion import COMMAND_DELAY, Recorder, TracedRedis  # noqa: E402
from mini_redis.hash_map import HashMap, fnv1a_hash  # noqa: E402
from mini_redis.linked_list import DoublyLinkedList  # noqa: E402
from mini_redis.min_heap import MinHeap  # noqa: E402
from mini_redis.parser import tokenize  # noqa: E402
from mini_redis.repl import handle_line  # noqa: E402
from mini_redis.store import MiniRedis  # noqa: E402

GUIDE = os.path.join(ROOT, "docs", "01_GUIDE.md")
PROMPT = "mini-redis> "
HASH_KEYS = tuple("user:{}".format(n) for n in range(1, 8))
HEAP_ITEMS = ((30, "user:1"), (12, "user:2"), (45, "user:3"), (8, "user:4"))
ENGINE_LINES = ('SET user:1 "Alice"', 'SET user:2 "Bob"', "GET user:1")
LRU_LINES = ("CONFIG SET maxmemory 30", 'SET user:1 "Alice"', 'SET user:2 "Bob"', 'SET user:3 "Charlie"')
TTL_LINES = ("EXPIRE user:3 2", "EXPIRE user:2 3", 'SET user:3 "Choi"', "@sleep 2", "DBSIZE", "@sleep 1", "GET user:2")
TOUR_LINES = ('SET user:1 "Alice"', 'SET user:2 "Bob"', 'SET user:3 "Charlie"', 'SET user:4 "Dana"',
              "EXPIRE user:1 30", "EXPIRE user:3 12", "EXPIRE user:2 45")
PARSE_LINE = 'SET name "Kim Coding"'


def read_guide_scenario():
    """가이드 5장의 실행 예를 [(명령, 예상 출력), ...]로 읽는다. 기다리라는 줄은 @sleep으로 바꾼다."""
    with open(GUIDE, encoding="utf-8") as fh:
        section = fh.read().split("## 5. 직접 확인할 실행 시나리오")[1]
    block = section.split("```text\n")[1].split("\n```")[0]
    commands = []
    for line in block.split("\n"):
        wait = re.match(r"\((\d+)초 기다린 뒤\)", line)
        if wait:
            commands.append(("@sleep " + wait.group(1), []))
        elif line.startswith(PROMPT):
            commands.append((line[len(PROMPT):], []))
        else:
            commands[-1][1].append(line)
    return [(command, "\n".join(output)) for command, output in commands]


def trace_commands(db, rec, lines):
    """명령을 실행하며 상태가 달라진 단계만 남긴다."""
    first = len(rec.chapters[-1]["cmds"])
    for line in lines:
        rec.command(line)
        if line.startswith("@sleep"):
            db.now += int(line.split()[1])
            db.trace("wait", "", "time.time")
            continue
        db.now += COMMAND_DELAY
        rec.output(handle_line(db, line) if line != "quit" else "")
        db.trace("out", "", "commands.execute")
    return [slim(command) for command in rec.chapters[-1]["cmds"][first:]]


def slim(command):
    steps = []
    for step in command["steps"]:
        item = {"op": step["op"], "k": step.get("k"), "s": step["s"]}
        if step["op"] == "find":
            item["bucket"] = step["bucket"]
        if not steps or step["op"] in ("find", "over") or item["s"] != steps[-1]["s"]:
            steps.append(item)
    return {"line": command["line"], "out": command["out"], "steps": steps}


def new_engine():
    rec = Recorder()
    rec.chapter("guide", "", "", "", "store")
    return TracedRedis(rec), rec


def trace_list():
    lst, frames = DoublyLinkedList(), []

    def frame(call):
        frames.append({"call": call, "keys": lst.to_list()})

    frame("DoublyLinkedList()")
    nodes = []
    for key in HASH_KEYS[:3]:
        nodes.append(lst.insert_front(key))
        frame('insert_front("{}")'.format(key))
    lst.move_to_front(nodes[0])
    frame("move_to_front(node)")
    lst.remove_back()
    frame("remove_back()")
    return frames


def trace_hash():
    key = HASH_KEYS[0]
    bytes_ = [{"ch": ch, "byte": ord(ch), "h": fnv1a_hash(key[:i + 1])} for i, ch in enumerate(key)]
    table, frames = HashMap(), []
    for item in HASH_KEYS:
        before = table.capacity()
        table.put(item, "")
        frames.append({"key": item, "from": fnv1a_hash(item) % before, "to": table._index(item)})
    return {"bytes": bytes_, "keys": [dict(f, to=table._index(f["key"])) for f in frames],
            "before": before, "after": table.capacity()}


class FilmHeap(MinHeap):
    """배열이 바뀔 때마다 순서를 남기는 최소 힙."""

    def __init__(self):
        super().__init__()
        self.frames = [{"op": "start", "items": []}]

    def record(self, op):
        self.frames.append({"op": op, "items": [list(item) for item in self.to_list()]})

    def _heapify_up(self, i):
        self.record("push")
        super()._heapify_up(i)

    def _heapify_down(self, i):
        self.record("pop")
        super()._heapify_down(i)

    def _swap(self, i, j):
        super()._swap(i, j)
        self.record("swap")


def trace_heap():
    heap = FilmHeap()
    for item in HEAP_ITEMS:
        heap.push(item)
    heap.pop()
    return heap.frames


def build():
    engine_db, engine_rec = new_engine()
    lru_db, lru_rec = new_engine()
    result_db, result_rec = new_engine()
    tour_db, tour_rec = new_engine()
    scenario = read_guide_scenario()
    return {
        "list": trace_list(),
        "hash": trace_hash(),
        "heap": trace_heap(),
        "engine": trace_commands(engine_db, engine_rec, ENGINE_LINES),
        "lru": trace_commands(lru_db, lru_rec, LRU_LINES),
        "ttl": trace_commands(lru_db, lru_rec, TTL_LINES),  # Step 5가 끝난 상태에서 이어진다
        "tour": trace_commands(tour_db, tour_rec, TOUR_LINES)[-1]["steps"][-1]["s"],
        "parse": {"line": PARSE_LINE, "tokens": tokenize(PARSE_LINE), "out": handle_line(MiniRedis(), PARSE_LINE)},
        "result": trace_commands(result_db, result_rec, [line for line, _ in scenario]),
    }


def count_tests():
    """테스트 파일별 테스트 수 [[파일, 개수], ...]."""
    folder, counts = os.path.join(ROOT, "tests"), []
    for name in sorted(os.listdir(folder)):
        if name.startswith("test_") and name.endswith(".py"):
            suite = unittest.defaultTestLoader.discover(folder, pattern=name, top_level_dir=ROOT)
            counts.append([name[:-3], suite.countTestCases()])
    return counts


def to_json(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")


def read_source(name):
    with open(os.path.join(HERE, name), encoding="utf-8") as fh:
        return fh.read()


def render(tests):
    template = read_source("guide_template.html").replace("/*SHOTS*/", read_source("guide_shots.js"))
    template = template.replace("/*CUES*/", read_source("guide_cues.js"))
    return template.replace("/*DATA*/{}", to_json(build())).replace("/*TESTS*/[]", to_json(tests))


def main():
    path = os.path.join(HERE, "guide.html")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(render(count_tests()))
    # 화면에 '모두 통과'라고 나오므로 실제로 통과하는지 확인한다.
    suite = unittest.defaultTestLoader.discover(os.path.join(ROOT, "tests"), top_level_dir=ROOT)
    if not unittest.TextTestRunner(verbosity=0).run(suite).wasSuccessful():
        sys.exit("테스트가 실패했습니다. 고친 뒤 다시 만드세요.")
    print("{} ({:,} bytes)".format(path, os.path.getsize(path)))


if __name__ == "__main__":
    main()
