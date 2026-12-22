"""시연 모션 그래픽 생성기.

    python3 demo/motion/build_motion.py      # demo/motion/index.html 을 다시 만든다

시연 시나리오를 실제 Mini Redis 엔진으로 실행하면서 자료구조가 바뀔 때마다 상태를 기록하고,
그 기록을 template.html에 넣어 파일 하나짜리 HTML을 만든다. 화면의 상태와 출력은 모두 이 기록에서 나온다.

- 엔진 코드는 고치지 않는다. 자료구조를 상속한 Traced* 클래스가 연산 직후에 기록만 남긴다.
- 시계는 가짜 시계를 쓴다(명령마다 0.15초, @sleep N은 N초). 빌드가 빠르고 결과가 항상 같다.
- 엔진(mini_redis/)이 아닌 시연 도구이므로 기록용으로 dict를 쓴다.
"""

import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
DEMO = os.path.dirname(HERE)
sys.path.insert(0, os.path.dirname(DEMO))

from mini_redis.binary_tree import BinaryTree  # noqa: E402
from mini_redis.bst import BinarySearchTree  # noqa: E402
from mini_redis.deque import Deque, Queue, Stack  # noqa: E402
from mini_redis.dynamic_array import DynamicArray  # noqa: E402
from mini_redis.hash_map import HashMap, fnv1a_hash  # noqa: E402
from mini_redis.linked_list import DoublyLinkedList  # noqa: E402
from mini_redis.min_heap import MinHeap  # noqa: E402
from mini_redis.parser import ParseError, tokenize  # noqa: E402
from mini_redis.pubsub import PubSub, Subscriber  # noqa: E402
from mini_redis.repl import EXIT_WORDS, handle_line  # noqa: E402
from mini_redis.store import MiniRedis, OutOfMemoryError, entry_size  # noqa: E402

COMMAND_DELAY = 0.15  # run_demo.py의 기본 --delay와 같다


def josa(value, with_final, without_final):
    """숫자로 끝나는 말에 맞는 조사를 붙인다(1은 '일', 2는 '이'로 읽는다)."""
    return "{}{}".format(value, with_final if str(value)[-1] in "013678" else without_final)


class Recorder:
    """장(chapter) → 명령(command) → 단계(step) 순서로 기록을 쌓는다."""

    def __init__(self):
        self.chapters = []

    def chapter(self, cid, label, title, desc, scene):
        self.chapters.append(
            {"id": cid, "label": label, "title": title, "desc": desc, "scene": scene, "cmds": []})

    def command(self, line, tokens=None, prompt=True):
        self.chapters[-1]["cmds"].append(
            {"line": line, "tokens": tokens, "prompt": prompt, "out": "", "steps": []})

    def output(self, text):
        self.chapters[-1]["cmds"][-1]["out"] = text

    def step(self, op, cap, src, state, key=None, ms=None, **extra):
        item = {"op": op, "cap": cap, "src": src, "s": state}
        if key is not None:
            item["k"] = key
        if ms is not None:
            item["ms"] = ms
        item.update(extra)
        self.chapters[-1]["cmds"][-1]["steps"].append(item)


# ---------------------------------------------------------------------------
# 저장소 계측
# ---------------------------------------------------------------------------
class TracedMap(HashMap):
    def __init__(self, db):
        super().__init__()
        self._db = db

    def put(self, key, value):
        super().put(key, value)
        self._db.trace("put", "해시맵 {}번 버킷에 {} 엔트리를 넣습니다.".format(self._index(key), key),
                       "HashMap.put", key)

    def remove(self, key):
        removed = super().remove(key)
        self._db.trace("remove", "{}: 해시맵 {}번 버킷에서 {} 엔트리를 뺍니다.".format(
            self._db.reason, self._index(key), key), "MiniRedis._delete", key)
        return removed


class TracedLRU(DoublyLinkedList):
    def __init__(self, db):
        super().__init__()
        self._db = db
        self._moving = False

    def insert_front(self, data):
        node = super().insert_front(data)
        self._db.trace("lru", "새 키 {} 노드를 LRU 리스트 맨 앞에 연결합니다.".format(data),
                       "DoublyLinkedList.insert_front", data)
        return node

    def remove_node(self, node):
        data = super().remove_node(node)
        if not self._moving:
            self._db.trace("remove", "LRU 리스트에서도 {} 노드를 떼어 냅니다. 앞뒤 포인터만 바꾸므로 O(1)입니다.".format(data),
                           "DoublyLinkedList.remove_node", data)
        return data

    def move_to_front(self, node):
        already = self.peek_front() == node.data
        self._moving = True
        super().move_to_front(node)
        self._moving = False
        cap = "{} 노드는 이미 LRU 맨 앞이라 순서가 그대로입니다." if already else "{} 노드를 LRU 맨 앞으로 옮깁니다."
        cap = cap.format(node.data)
        if self._db.ttl_cleared:
            cap = "값을 덮어쓰면서 만료 시각을 지웁니다. 힙에 남은 기록은 낡은 기록이 되어 나중에 버려집니다."
        self._db.trace("ttl" if self._db.ttl_cleared else "lru", cap, "MiniRedis.set" if self._db.ttl_cleared else "DoublyLinkedList.move_to_front", node.data)


class TracedTTLHeap(MinHeap):
    def __init__(self, db):
        super().__init__()
        self._db = db

    def push(self, item):
        super().push(item)
        self._db.trace("ttl", "만료 시각 t={:.2f}초를 엔트리에 적고 TTL 힙에 (시각, 키)를 넣습니다.".format(item[0]),
                       "MinHeap.push", item[1])

    def pop(self):
        live = self._db.is_live(self.peek())
        item = super().pop()
        self._db.reason = "TTL 만료"
        cap = "힙 루트의 만료 시각이 지났습니다. 기록을 꺼내 {} 키를 지웁니다." if live \
            else "꺼낸 기록이 {} 엔트리의 현재 만료 시각과 달라 버립니다."
        self._db.trace("ttl", cap.format(item[1]), "MiniRedis.purge_expired", item[1])
        return item


class TracedHub(PubSub):
    def __init__(self, db):
        super().__init__()
        self._db = db

    def subscribe(self, subscriber, channel):
        count = super().subscribe(subscriber, channel)
        self._db.trace("sub", "{} 채널의 구독자 목록에 이 세션을 추가합니다.".format(channel), "PubSub.subscribe", channel)
        return count

    def unsubscribe(self, subscriber, channel):
        count = super().unsubscribe(subscriber, channel)
        self._db.trace("sub", "{} 채널의 구독자 목록에서 이 세션을 뺍니다. 구독자가 없는 채널은 사라집니다.".format(channel),
                       "PubSub.unsubscribe", channel)
        return count

    def publish(self, channel, message):
        count = super().publish(channel, message)
        if count == 0:
            self._db.trace("drop", "{} 채널에 구독자가 없어 메시지가 전달되지 않습니다.".format(channel),
                           "PubSub.publish", channel, msg=message)
        return count


class TracedSubscriber(Subscriber):
    def __init__(self, db):
        super().__init__("cli")
        self._db = db

    def deliver(self, channel, message):
        super().deliver(channel, message)
        self._db.trace("sub", "{} 채널 구독자의 메시지 큐 뒤에 메시지를 넣습니다.".format(channel),
                       "Subscriber.deliver", channel)


class TracedRedis(MiniRedis):
    """연산이 끝날 때마다 현재 상태를 Recorder에 남기는 MiniRedis."""

    def __init__(self, rec):
        self.rec = rec
        self.now = 0.0
        self.reason = ""
        self.ttl_cleared = False  # 지금 실행 중인 SET이 기존 TTL을 지우는지
        self._used = 0
        self._evicted = 0
        self._quiet = True
        self._ledger = []  # used_memory에 반영된 [키, 바이트]
        self._ttl_total = {}
        self._peeked = None
        super().__init__(clock=lambda: self.now)
        self._data = TracedMap(self)
        self._lru = TracedLRU(self)
        self._ttl_heap = TracedTTLHeap(self)
        self.pubsub = TracedHub(self)
        self.client = TracedSubscriber(self)
        self._last_key = None
        self._quiet = False

    # ---- 상태 기록 ----
    def is_live(self, item):
        entry = HashMap.get(self._data, item[1])
        return entry is not None and entry.expire_at == item[0]

    def snapshot(self):
        buckets = []
        for bucket in self._data._buckets:
            buckets.append([] if bucket is None else [
                [n.data.key, n.data.value.value, n.data.value.expire_at] for n in bucket.iter_nodes()])
        heap = [[e, k, self.is_live((e, k)), self._ttl_total.get(k, 1)] for e, k in self._ttl_heap.to_list()]
        return {"b": buckets, "lru": self.lru_order(), "heap": heap, "mem": [list(x) for x in self._ledger],
                "used": self._used, "max": self.maxmemory, "ev": self._evicted, "t": round(self.now, 2)}

    def pubsub_snapshot(self):
        channels = [[c, [n.data.name for n in self.pubsub._channels.get(c).iter_nodes()]]
                    for c in self.pubsub._channels.keys()]
        return {"ch": channels, "q": [list(x) for x in self.client._buffer._deque.to_list()], "db": self._data.size()}

    def trace(self, op, cap, src, key=None, **extra):
        self._last_key = key if key is not None else self._last_key
        if self._quiet:
            return
        state = self.pubsub_snapshot() if self.rec.chapters[-1]["scene"] == "pubsub" else self.snapshot()
        self.rec.step(op, cap, src, state, key, **extra)

    @property
    def used_memory(self):
        return self._used

    @used_memory.setter
    def used_memory(self, value):
        old, self._used = self._used, value
        if self._quiet or old == value:
            return
        key, diff = self._last_key, value - old
        self._ledger = [x for x in self._ledger if x[0] != key]
        if diff > 0:
            self._ledger.append([key, diff])
        limit = ""
        if diff > 0 and 0 < self.maxmemory and value <= self.maxmemory:
            limit = " maxmemory {} 이하이므로 제거할 키가 없습니다.".format(self.maxmemory)
        cap = "used_memory에 {} 크기 {}바이트를 {}. {} → {}.{}".format(
            key, abs(diff), "더합니다" if diff > 0 else "뺍니다", old, value, limit)
        self.trace("mem", cap, "entry_size", key)

    @property
    def evicted_keys(self):
        return self._evicted

    @evicted_keys.setter
    def evicted_keys(self, value):
        self._evicted = value
        if not self._quiet:
            self.trace("evict", "evicted_keys가 {} 됩니다. used_memory {} maxmemory {} 이하입니다.".format(
                josa(value, "이", "가"), josa(self._used, "은", "는"), self.maxmemory), "MiniRedis._evict_if_needed")

    # ---- 흐름 기록 ----
    def _get_alive(self, key):
        entry = super()._get_alive(key)
        if not self._quiet:
            hashed = fnv1a_hash(key)
            index = hashed % self._data.capacity()
            self.trace("find", "FNV-1a({}) = {}, 8로 나눈 나머지는 {}. {}번 버킷에 키가 {}.".format(
                key, hashed, index, index, "있습니다" if entry is not None else "없습니다"),
                "HashMap._find_node", key, bucket=index)
        return entry

    def _evict_if_needed(self):
        if 0 < self.maxmemory < self._used:
            victim = self._lru.peek_back()
            self.trace("over", "used_memory {} > maxmemory {}. LRU 맨 뒤의 {} 키가 제거 대상입니다.".format(
                self._used, self.maxmemory, victim), "MiniRedis._evict_if_needed", victim)
            self.reason = "LRU 제거"
        super()._evict_if_needed()

    def purge_expired(self):
        root = self._ttl_heap.peek()
        if root is not None and root[0] > self.now and root != self._peeked:
            self._peeked = root
            self.trace("ttl", "명령 실행 전에 힙 루트를 확인합니다. {:.2f}초 남아 있어 지울 키가 없습니다.".format(
                root[0] - self.now), "MiniRedis.purge_expired", root[1])
        return super().purge_expired()

    def set(self, key, value):
        old = HashMap.get(self._data, key)
        self.ttl_cleared = old is not None and old.expire_at is not None
        try:
            super().set(key, value)
        except OutOfMemoryError:
            self.trace("error", "{} 엔트리는 {}바이트로 maxmemory {}보다 큽니다. 상태를 바꾸기 전에 멈춥니다.".format(
                key, entry_size(key, value), self.maxmemory), "MiniRedis.set", key)
            raise
        finally:
            self.ttl_cleared = False

    def delete(self, key):
        self.reason = "DEL"
        return super().delete(key)

    def expire(self, key, seconds):
        self.reason = "EXPIRE {}".format(seconds)
        self._ttl_total[key] = seconds
        return super().expire(key, seconds)

    def keys(self):
        self._quiet = True
        result = super().keys()
        self._quiet = False
        return result


def explain(db, tokens, out):
    """명령이 끝난 뒤 출력에 붙일 설명과 관련 코드 위치."""
    if tokens is None:
        return "닫는 따옴표가 없어 토큰을 나누는 단계에서 끝납니다. 저장소는 그대로입니다.", "parser.tokenize"
    cmd = tokens[0].upper()
    if "unknown command" in out:
        return "지원하는 명령이 아니어서 실행하지 않습니다. 저장소는 그대로입니다.", "commands.execute"
    if "wrong number" in out:
        return "인자 개수 검사에서 끝납니다. 저장소는 그대로입니다.", "commands._arity_ok"
    if "not an integer" in out:
        return "{} 값은 허용하는 정수가 아니어서 에러를 냅니다. 저장소는 그대로입니다.".format(tokens[-1]), "commands.parse_int"
    if "OOM" in out:
        return "OOM 에러를 출력합니다. 기존 데이터와 used_memory는 그대로입니다.", "commands._cmd_set"
    if cmd == "GET":
        return ("키가 없으므로 (nil)을 출력합니다." if out == "(nil)" else "값을 큰따옴표로 감싸 출력합니다."), "commands._cmd_get"
    if cmd == "TTL":
        if out.endswith(" -2"):
            return "키가 없으면 -2를 출력합니다.", "MiniRedis.ttl"
        if out.endswith(" -1"):
            return "키는 있지만 만료 시각이 없으면 -1을 출력합니다.", "MiniRedis.ttl"
        left = HashMap.get(db._data, tokens[1]).expire_at - db.now
        return "남은 시간 {:.2f}초에서 소수점 아래를 버립니다.".format(left), "MiniRedis.ttl"
    if cmd == "KEYS":
        return "0번 버킷부터 차례로 훑어 키를 모읍니다. 입력한 순서와 다를 수 있습니다.", "HashMap.keys"
    if cmd == "DBSIZE":
        note = " Pub/Sub 채널은 세지 않습니다." if db.rec.chapters[-1]["scene"] == "pubsub" else ""
        return "해시맵에 저장된 키 개수를 출력합니다." + note, "HashMap.size"
    if cmd == "INFO":
        return "메모리 사용량, 한도, LRU로 제거한 키 개수를 출력합니다.", "MiniRedis.memory_info"
    if cmd == "CONFIG":
        return "maxmemory를 {}바이트로 설정합니다.".format(db.maxmemory), "MiniRedis.set_maxmemory"
    if cmd == "EXISTS":
        return "키가 있으면 1, 없으면 0입니다. LRU 순서는 바꾸지 않습니다.", "MiniRedis.exists"
    if cmd == "PUBLISH" and out == "(integer) 0":
        return "받은 구독자가 없어 0을 출력합니다.", "commands._cmd_publish"
    if cmd == "PUBLISH":
        return "메시지를 받은 구독자 수를 출력하고, 큐에 쌓인 메시지를 꺼내 보여 줍니다.", "commands._cmd_publish"
    if cmd in ("SUBSCRIBE", "UNSUBSCRIBE"):
        return "처리한 채널과 남은 구독 채널 수를 출력합니다.", "commands._pubsub_reply"
    if cmd == "SET":
        return "저장이 끝나 OK를 출력합니다.", "commands._cmd_set"
    if out.endswith(" 0"):
        return "대상 키가 없어 0을 출력합니다.", "commands.execute"
    return "처리에 성공해 1을 출력합니다.", "commands.execute"


def run_command(rec, db, line):
    try:
        tokens = tokenize(line)
    except ParseError:
        tokens = None
    rec.command(line, tokens)
    if line.lower() in EXIT_WORDS:
        db.trace("out", "REPL을 종료합니다. 인메모리 저장소이므로 데이터는 남지 않습니다.", "repl.run")
        return
    cap = "입력을 토큰 {}개로 나눕니다.".format(len(tokens)) if tokens else "입력 한 줄을 읽어 토큰으로 나눕니다."
    db.trace("input", cap, "parser.tokenize")
    db.now += COMMAND_DELAY
    out = handle_line(db, line)
    rec.output(out)
    cap, src = explain(db, tokens, out)
    db.trace("error" if out.startswith("(error)") else "out", cap, src, show=True)


def run_sleep(rec, db, seconds):
    rec.command("@sleep {}".format(seconds), prompt=False)
    for i in range(1, seconds + 1):
        db.now += 1
        expired = [k for e, k, live, _ in db.snapshot()["heap"] if live and e <= db.now]
        cap = "{}초가 지났습니다.".format(i)
        if expired:
            cap += " {} 키의 만료 시각이 지났지만, 다음 명령이 올 때까지 데이터는 그대로 남아 있습니다.".format(expired[0])
        db.trace("wait", cap, "time.time", expired[0] if expired else None, ms=3400 if i == seconds else 1000)
    rec.output("... {}초 경과".format(seconds))


def read_lines(name):
    with open(os.path.join(DEMO, name), encoding="utf-8") as fh:
        return [line.strip() for line in fh if line.strip()]


EVAL_CHAPTERS = (
    ("e1-1", "1-1", "String 기본 명령", "SET, GET, EXISTS, DBSIZE, KEYS, DEL이 해시맵과 LRU 리스트를 어떻게 바꾸는지 봅니다."),
    ("e1-2", "1-2", "LRU 자동 제거", "maxmemory를 30바이트로 두고 세 번째 키를 저장할 때 어떤 키가 제거되는지 봅니다."),
    ("e1-3", "1-3", "INFO memory", "제거가 끝난 뒤 used_memory와 evicted_keys 값을 확인합니다."),
    ("e1-2b", "1-2 보충", "GET이 바꾸는 LRU 순서", "user:2를 조회한 뒤 새 키를 저장하면 user:3이 제거되는 과정을 봅니다."),
    ("e1-4", "1-4", "TTL 만료", "만료 시각이 힙에 들어가고, 3초 뒤 다음 명령에서 키가 지워지는 과정을 봅니다."),
    ("e1-4b", "1-4 보충", "TTL 초기화와 즉시 삭제", "SET으로 덮어쓰면 TTL이 사라지고, EXPIRE 0은 키를 바로 지웁니다."),
    ("e1-5", "1-5", "에러 처리", "잘못된 명령은 단계별 검사에서 멈추고 저장소 상태를 바꾸지 않습니다."),
)


def trace_eval():
    rec = Recorder()
    db = TracedRedis(rec)
    chapters = iter(EVAL_CHAPTERS)
    for line in read_lines("scenario_full.txt"):
        if line.startswith("#"):
            rec.chapter(*next(chapters), "store")
        elif line.startswith("@sleep"):
            run_sleep(rec, db, int(line.split()[1]))
        else:
            run_command(rec, db, line)
    return rec.chapters


def trace_mission():
    rec = Recorder()
    db = TracedRedis(rec)
    rec.chapter("mission", "미션 예시", "미션 예시 재현", "미션 문서에 나온 명령을 순서대로 실행합니다.", "store")
    for line in read_lines("scenario_mission.txt"):
        run_command(rec, db, line)
    return rec.chapters


# ---------------------------------------------------------------------------
# 보너스 계측 (bonus_demo.py와 같은 순서, 같은 입력)
# ---------------------------------------------------------------------------
class TracedArray(DynamicArray):
    def __init__(self, rec, capacity):
        super().__init__(capacity)
        self._rec = rec
        self.copied = 0

    def state(self):
        return {"cap": self.capacity(), "items": self.to_list(), "copied": self.copied}

    def _grow(self):
        self._rec.step("over", "{}칸이 모두 찼습니다. 추가하기 전에 저장소를 늘려야 합니다.".format(self.capacity()),
                       "DynamicArray.append", self.state())
        self.copied += len(self)
        super()._grow()
        self._rec.step("mem", "{}칸짜리 새 저장소를 만들고 원소 {}개를 옮깁니다.".format(self.capacity(), len(self)),
                       "DynamicArray._grow", self.state())


def bonus_array(rec):
    rec.chapter("b1", "보너스 1", "동적 배열", "가득 찬 상태에서 원소를 추가하면 용량이 2배로 늘어납니다.", "array")
    arr = TracedArray(rec, 1)
    for n in range(1, 10):
        rec.command("append({})".format(n), prompt=False)
        before = arr.capacity()
        arr.append(n)
        grown = "  ← 확장 {} → {}".format(before, arr.capacity()) if arr.capacity() != before else ""
        rec.output("length={} capacity={}{}".format(len(arr), arr.capacity(), grown))
        cap = "원소 뒤 첫 번째 빈칸에 {} 씁니다.".format(josa(n, "을", "를"))
        if n == 9:
            cap += " 지금까지 복사는 모두 {}번으로 append 9번의 2배보다 적습니다.".format(arr.copied)
        rec.step("put", cap, "DynamicArray.append", arr.state(), n, show=True, ms=2600 if n == 9 else 1300)
    rec.command("set(0, 100)", prompt=False)
    arr.set(0, 100)
    rec.output("get(0) = {}".format(arr.get(0)))
    rec.step("put", "0번 칸의 값을 100으로 바꿉니다.", "DynamicArray.set", arr.state(), 100, show=True)
    rec.command("remove(1)", prompt=False)
    removed = arr.remove(1)
    rec.output("{} → {}".format(removed, arr.to_list()))
    rec.step("remove", "1번 칸의 {}를 지우고 뒤 원소를 한 칸씩 당깁니다. 그래서 O(n)입니다.".format(removed),
             "DynamicArray.remove", arr.state(), show=True)


def bonus_deque(rec):
    rec.chapter("b2", "보너스 2", "스택, 큐, 덱", "같은 순서로 넣어도 꺼내는 쪽에 따라 결과 순서가 달라집니다.", "deque")
    stack, queue, dq = Stack(), Queue(), Deque()
    outs, outq, outd = [], [], []

    def state():
        return {"rows": [["스택", stack._deque.to_list(), list(outs)], ["큐", queue._deque.to_list(), list(outq)],
                         ["덱", dq.to_list(), list(outd)]]}

    rec.command("push/enqueue 1, 2, 3", prompt=False)
    for n in (1, 2, 3):
        stack.push(n)
        queue.enqueue(n)
        rec.step("put", "스택과 큐의 뒤쪽에 {} 넣습니다.".format(josa(n, "을", "를")), "Deque.push_back", state(), ms=1100)
    rec.command("Stack pop", prompt=False)
    for _ in range(3):
        outs.append(stack.pop())
        rec.step("remove", "스택은 뒤쪽에서 {} 꺼냅니다.".format(josa(outs[-1], "을", "를")), "Stack.pop", state(), ms=1100)
    rec.output("{}".format(outs))
    rec.step("out", "마지막에 넣은 원소가 먼저 나왔습니다(LIFO).", "Stack.pop", state(), show=True)
    rec.command("Queue dequeue", prompt=False)
    for _ in range(3):
        outq.append(queue.dequeue())
        rec.step("remove", "큐는 앞쪽에서 {} 꺼냅니다.".format(josa(outq[-1], "을", "를")), "Queue.dequeue", state(), ms=1100)
    rec.output("{}".format(outq))
    rec.step("out", "먼저 넣은 원소가 먼저 나왔습니다(FIFO).", "Queue.dequeue", state(), show=True)
    rec.command("Deque", prompt=False)
    for side, value in (("back", "b"), ("front", "a"), ("back", "c")):
        getattr(dq, "push_" + side)(value)
        rec.step("put", "덱 {}쪽에 {}를 넣습니다.".format("뒤" if side == "back" else "앞", value),
                 "Deque.push_" + side, state(), ms=1100)
    text = "{}  ".format(dq.to_list())
    outd.append(dq.pop_front())
    rec.step("remove", "덱 앞쪽에서 a를 꺼냅니다.", "Deque.pop_front", state(), ms=1100)
    outd.append(dq.pop_back())
    rec.output(text + "pop_front={} pop_back={}".format(*outd))
    rec.step("remove", "덱 뒤쪽에서 c를 꺼냅니다. 양쪽 끝 연산이 모두 O(1)입니다.", "Deque.pop_back", state(), show=True)


class TracedHeap(MinHeap):
    def __init__(self, rec):
        super().__init__()
        self._rec = rec

    def push(self, item):
        self._items.append(item)
        self._rec.step("put", "{} 배열 맨 끝({}번)에 넣습니다.".format(josa(item, "을", "를"), len(self) - 1), "MinHeap.push",
                       {"heap": self.to_list()}, item, ms=1200)
        self._heapify_up(len(self) - 1)

    def _swap(self, i, j):
        small, big = self._items[i], self._items[j]
        super()._swap(i, j)
        self._rec.step("lru", "{} 부모 {}보다 작아 자리를 바꿉니다.".format(josa(small, "이", "가"), big), "MinHeap._heapify_up",
                       {"heap": self.to_list()}, small, ms=1300)


def bonus_tree(rec):
    rec.chapter("b3", "보너스 3", "힙 배열과 이진 트리 순회", "힙 배열을 완전 이진 트리로 그리고 네 가지 순서로 방문합니다.", "tree")
    heap = TracedHeap(rec)
    for n in (9, 4, 7, 1, 8, 2, 6):
        rec.command("push({})".format(n), prompt=False)
        heap.push(n)
        rec.output("{}".format(heap.to_list()))
    items = heap.to_list()
    tree = BinaryTree.from_array(items)
    for name, method, note in (
        ("전위", "preorder", "루트, 왼쪽, 오른쪽 순서로 방문했습니다."),
        ("중위", "inorder", "왼쪽, 루트, 오른쪽 순서로 방문했습니다."),
        ("후위", "postorder", "왼쪽, 오른쪽, 루트 순서로 방문했습니다."),
        ("레벨", "level_order", "위층부터 왼쪽에서 오른쪽으로 방문했습니다. 힙 배열 순서와 같습니다."),
    ):
        rec.command("{} 순회".format(name), prompt=False)
        order = getattr(tree, method)()
        for i in range(len(order)):
            rec.step("find", "{} 순회 {}번째로 {} 방문합니다.".format(name, i + 1, josa(order[i], "을", "를")), "BinaryTree." + method,
                     {"heap": items, "visit": order[:i + 1]}, order[i], ms=650)
        rec.output("{}".format(order))
        rec.step("out", note, "BinaryTree." + method, {"heap": items, "visit": order}, show=True)


def bst_nodes(bst):
    """[키, 부모 키, 깊이] 목록을 중위 순서로 돌려준다."""
    found = []

    def walk(node, parent, depth):
        if node is None:
            return
        walk(node.left, node.key, depth + 1)
        found.append([node.key, parent, depth])
        walk(node.right, node.key, depth + 1)

    walk(bst.root, None, 0)
    return found


def bst_path(bst, key):
    path, node = [], bst.root
    while node is not None:
        path.append(node.key)
        if node.key == key:
            break
        node = node.left if key < node.key else node.right
    return path


def bonus_bst(rec):
    rec.chapter("b4", "보너스 4", "이진 탐색 트리", "삽입과 탐색이 지나는 경로, 자식이 둘인 노드를 지우는 과정을 봅니다.", "bst")
    bst = BinarySearchTree()
    for key in ("user:5", "user:2", "user:8", "user:1", "user:3", "user:9"):
        rec.command("insert('{}')".format(key), prompt=False)
        bst.insert(key)
        path = bst_path(bst, key)
        cap = "빈 트리의 루트가 됩니다." if len(path) == 1 else "{} 아래 {}쪽 빈자리에 넣습니다.".format(
            path[-2], "왼" if key < path[-2] else "오른")
        rec.output("{}".format(bst.inorder()))
        rec.step("put", cap, "BinarySearchTree.insert", {"n": bst_nodes(bst), "path": path}, key, show=True)
    for key in ("user:3", "user:7"):
        rec.command("search('{}')".format(key), prompt=False)
        path = bst_path(bst, key)
        for i in range(len(path)):
            cap = "{} 같아 탐색을 마칩니다.".format(josa(path[i], "과", "와")) if path[i] == key else "{}보다 {} {}쪽으로 내려갑니다.".format(
                path[i], "작아" if key < path[i] else "커서", "왼" if key < path[i] else "오른")
            rec.step("find", cap, "BinarySearchTree.search", {"n": bst_nodes(bst), "path": path[:i + 1]}, path[i], ms=1300)
        found = bst.search(key)
        rec.output("{}".format(found))
        rec.step("out", "키를 찾았습니다." if found else "내려갈 자식이 없어 키가 없다고 판단합니다.",
                 "BinarySearchTree.search", {"n": bst_nodes(bst), "path": path}, show=True)
    rec.command("delete('user:5')", prompt=False)
    succ = bst.root.right
    while succ.left is not None:
        succ = succ.left
    rec.step("over", "user:5는 자식이 둘입니다. 오른쪽 서브트리에서 가장 작은 {}이 자리를 대신합니다.".format(succ.key),
             "BinarySearchTree.delete", {"n": bst_nodes(bst), "path": [succ.key], "del": "user:5"}, succ.key)
    bst.delete("user:5")
    rec.output("{}".format(bst.inorder()))
    rec.step("remove", "{}이 루트로 올라가고 user:9는 그 오른쪽 자식이 됩니다.".format(bst.root.key),
             "BinarySearchTree.delete", {"n": bst_nodes(bst), "path": [bst.root.key]}, bst.root.key, show=True)
    rec.command("min / max", prompt=False)
    rec.output("min = {}, max = {}".format(bst.min(), bst.max()))
    rec.step("out", "가장 왼쪽 노드가 최솟값, 가장 오른쪽 노드가 최댓값입니다.", "BinarySearchTree.min",
             {"n": bst_nodes(bst), "path": [bst.min(), bst.max()]}, show=True)


PUBSUB_LINES = (
    "PUBLISH news hello", "SUBSCRIBE news sports", 'PUBLISH news "breaking news"', "PUBLISH sports goal",
    "PUBLISH weather sunny", "UNSUBSCRIBE news", "PUBLISH news ignored", "DBSIZE")


def bonus_pubsub(rec):
    rec.chapter("b5", "보너스 5", "Pub/Sub", "채널에 발행한 메시지가 구독자의 큐를 거쳐 출력되는 과정을 봅니다.", "pubsub")
    db = TracedRedis(rec)
    for line in PUBSUB_LINES:
        run_command(rec, db, line)


def trace_bonus():
    rec = Recorder()
    for part in (bonus_array, bonus_deque, bonus_tree, bonus_bst, bonus_pubsub):
        part(rec)
    return rec.chapters


def build():
    """모션 그래픽에 넣을 전체 기록."""
    return [
        {"id": "eval", "name": "평가 시연", "run": "python3 demo/run_demo.py", "chapters": trace_eval()},
        {"id": "mission", "name": "미션 예시", "run": "python3 main.py < demo/scenario_mission.txt",
         "chapters": trace_mission()},
        {"id": "bonus", "name": "보너스 1~5", "run": "python3 demo/bonus_demo.py", "chapters": trace_bonus()},
    ]


def render():
    with open(os.path.join(HERE, "template.html"), encoding="utf-8") as fh:
        template = fh.read()
    data = json.dumps(build(), ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    return template.replace("/*DATA*/[]", data)


def main():
    path = os.path.join(HERE, "index.html")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(render())
    print("{} ({:,} bytes)".format(path, os.path.getsize(path)))


if __name__ == "__main__":
    main()
