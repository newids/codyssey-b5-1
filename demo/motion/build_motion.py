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
sys.path.insert(0, DEMO)

from mini_redis.binary_tree import BinaryTree  # noqa: E402
from mini_redis.bst import BinarySearchTree  # noqa: E402
from mini_redis.deque import Deque, Queue, Stack  # noqa: E402
from mini_redis.dynamic_array import DynamicArray  # noqa: E402
from mini_redis.hash_map import INITIAL_CAPACITY, MAX_LOAD_FACTOR, HashMap, fnv1a_hash  # noqa: E402
from mini_redis.linked_list import DoublyLinkedList  # noqa: E402
from mini_redis.min_heap import MinHeap  # noqa: E402
from mini_redis.parser import ParseError, tokenize  # noqa: E402
from mini_redis.pubsub import PubSub, Subscriber  # noqa: E402
from mini_redis.repl import EXIT_WORDS, handle_line  # noqa: E402
from mini_redis.store import MiniRedis, OutOfMemoryError, entry_size  # noqa: E402
from run_demo import bucket_report  # noqa: E402

COMMAND_DELAY = 0.15  # run_demo.py의 기본 --delay와 같다


def josa(value, with_final, without_final):
    """숫자로 끝나는 말에 맞는 조사를 붙인다(1은 '일', 2는 '이'로 읽는다)."""
    return "{}{}".format(value, with_final if str(value)[-1] in "013678" else without_final)


def josa_ro(number):
    """숫자 뒤에 '로' 또는 '으로'를 붙인다."""
    return "{}{}".format(number, "으로" if str(number)[-1] in "036" else "로")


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

    def step(self, op, cap, src, state, key=None, ms=None, why="", at=(), **extra):
        """cap: 지금 일어나는 일, why: 쉬운 설명, at: 주목할 곳 [(영역, 이름표), ...]."""
        item = {"op": op, "cap": cap, "why": why, "src": src, "at": [list(a) for a in at], "s": state}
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
        self.old = None  # 확장하는 동안 아직 옮기지 않은 [키, 값, 만료 시각]을 기존 버킷별로 담는다

    def put(self, key, value):
        before = self.capacity()
        super().put(key, value)
        if self.capacity() == before:  # 확장했다면 _resize가 확장 전에 이미 기록했다
            self._trace_put(key)

    def _resize(self, new_capacity):
        key, size, before = self._db._last_key, self.size(), self.capacity()
        self._trace_put(key)
        load = "{} ÷ {} = {:g}".format(size, before, size / before)
        self._db.trace("load", "키 {}개를 버킷 {}개로 나누면 {:g}로 0.75를 넘습니다.".format(
            size, before, size / before), "HashMap.put", key,
                       why="이 값이 로드 팩터입니다. 클수록 한 버킷에 키가 여러 개 몰려 찾는 데 오래 걸리므로, 0.75를 넘으면 버킷을 2배로 늘립니다.",
                       at=[("hash", load)])
        self.old = self._db.bucket_state()
        super()._resize(new_capacity)
        self.old = None
        self._db.trace("resized", "새 버킷 배열을 해시맵으로 쓰고 기존 배열은 버립니다.", "HashMap._resize", key,
                       why="로드 팩터가 {:g}로 내려갔습니다. 모든 키를 옮기므로 확장 한 번은 O(n)이지만, 2배씩 늘려 드물게 일어나므로 저장 한 번의 평균은 O(1)입니다.".format(
                           size / new_capacity),
                       at=[("hash", "버킷 {}개".format(new_capacity))])

    def _insert_new(self, key, value):
        if self.old is None:
            super()._insert_new(key, value)
            return
        before, now = len(self.old), self.capacity()
        if all(bucket is None for bucket in self._buckets):
            self._db.trace("grow", "버킷이 {}개인 새 배열을 만듭니다.".format(now), "HashMap._resize",
                           why="아직 비어 있습니다. 키가 들어갈 버킷은 해시값을 버킷 수로 나눈 나머지라서, 버킷 수가 바뀌면 자리를 다시 계산해야 합니다.",
                           at=[("new", "빈 버킷 {}개".format(now)), ("old", "기존 버킷 {}개".format(before))])
        source = fnv1a_hash(key) % before
        super()._insert_new(key, value)
        index = self._index(key)
        self.old[source] = [pair for pair in self.old[source] if pair[0] != key]
        if index == source:
            cap = "{} 키는 새 배열에서도 {}번 버킷입니다.".format(key, index)
            why = "해시값을 {} 나눈 나머지도 {}입니다. 번호는 같지만 새 배열로 옮겨 담아야 합니다.".format(josa_ro(now), index)
        else:
            cap = "{} 키를 {}번 버킷에서 {}번 버킷으로 옮깁니다.".format(key, source, index)
            why = "해시값을 {} 나눈 나머지는 {}입니다. 버킷이 2배가 되면 번호는 그대로이거나 {}만큼 커집니다.".format(josa_ro(now), index, before)
        self._db.trace("rehash", cap, "HashMap._insert_new", key, ms=2600, why=why,
                       at=[("new", "{}번 버킷".format(index)), ("old", "{}번 버킷에서 꺼냄".format(source))])

    def _trace_put(self, key):
        index = self._index(key)
        self._db.trace("put", "해시맵 {}번 버킷에 키와 값을 저장합니다.".format(index), "HashMap.put", key,
                       why="엔트리에는 값과 함께 LRU 노드의 위치도 적어 둡니다. 점선이 그 연결이고, 나중에 노드를 바로 찾는 데 씁니다.",
                       at=[("hash", "{}번 버킷에 저장".format(index)), ("lru", "연결된 노드")])

    def remove(self, key):
        index = self._index(key)
        removed = super().remove(key)
        self._db.trace("remove", "해시맵 {}번 버킷에서 {} 엔트리를 지웁니다.".format(index, key), "MiniRedis._delete", key,
                       why="지우는 이유는 {}입니다. 이제 이 키를 조회하면 없는 키로 처리됩니다.".format(self._db.reason),
                       at=[("hash", "{}번 버킷에서 삭제".format(index))])
        return removed


class TracedLRU(DoublyLinkedList):
    def __init__(self, db):
        super().__init__()
        self._db = db
        self._moving = False

    def insert_front(self, data):
        node = super().insert_front(data)
        self._db.trace("link", "LRU 리스트 맨 앞에 {} 노드를 추가합니다.".format(data), "DoublyLinkedList.insert_front", data,
                       why="이 리스트는 키를 최근에 쓴 순서로 늘어놓습니다. 방금 저장하는 키가 가장 최근이므로 맨 앞에 둡니다.",
                       at=[("lru", "맨 앞에 추가")])
        return node

    def remove_node(self, node):
        data = super().remove_node(node)
        if not self._moving:
            self._db.trace("remove", "LRU 리스트에서도 {} 노드를 떼어 냅니다.".format(data), "DoublyLinkedList.remove_node", data,
                           why="해시맵과 리스트에 같은 키가 있어야 하므로 양쪽에서 지웁니다. 앞뒤 노드의 연결만 바꾸면 되어 O(1)입니다.",
                           at=[("lru", "노드 삭제")])
        return data

    def move_to_front(self, node):
        key, db = node.data, self._db
        already = self.peek_front() == key
        self._moving = True
        super().move_to_front(node)
        self._moving = False
        if db.ttl_cleared:
            db.trace("ttl", "값을 새로 쓰면서 {} 키의 만료 시각을 지웁니다.".format(key), "MiniRedis.set", key,
                     why="힙에서 중간 기록을 찾아 지우려면 느리므로 그대로 둡니다. 이 기록은 낡은 기록이 되고, 나중에 꺼낼 때 버립니다.",
                     at=[("hash", "만료 시각 없음"), ("heap", "낡은 기록으로 남음")])
        elif already:
            db.trace("lru", "{} 노드는 이미 맨 앞이라 순서가 그대로입니다.".format(key), "DoublyLinkedList.move_to_front", key,
                     why="사용한 키는 맨 앞으로 옮기는 것이 규칙입니다. 이번에는 이미 맨 앞에 있어 눈에 보이는 변화가 없습니다.",
                     at=[("lru", "순서 그대로")])
        else:
            db.trace("lru", "{} 노드를 LRU 맨 앞으로 옮깁니다.".format(key), "DoublyLinkedList.move_to_front", key,
                     why="GET으로 읽은 것도 사용한 것으로 봅니다. 맨 뒤로 밀려난 {} 키가 다음 제거 대상이 됩니다.".format(self.peek_back()),
                     at=[("lru", "맨 앞으로 이동")])


class TracedTTLHeap(MinHeap):
    def __init__(self, db):
        super().__init__()
        self._db = db

    def push(self, item):
        super().push(item)
        self._db.trace("ttl", "{} 키의 만료 시각을 {:.2f}초로 정하고 TTL 힙에 넣습니다.".format(item[1], item[0]),
                       "MinHeap.push", item[1],
                       why="지금 시각에 EXPIRE로 준 초를 더한 값입니다. 힙은 가장 빨리 만료될 키를 항상 맨 위에 둡니다.",
                       at=[("heap", "만료 기록 추가"), ("hash", "엔트리에도 기록")])

    def pop(self):
        live = self._db.is_live(self.peek())
        item = super().pop()
        self._db.reason = "TTL 만료"
        if live:
            self._db.trace("ttl", "만료 시각이 지난 {} 기록을 힙에서 꺼냅니다.".format(item[1]), "MiniRedis.purge_expired", item[1],
                           why="명령을 처리하기 전에 만료된 키부터 정리합니다. 이어서 해시맵과 LRU 리스트에서도 이 키를 지웁니다.",
                           at=[("heap", "만료 기록 꺼냄"), ("hash", "곧 지울 키")])
        else:
            self._db.trace("ttl", "낡은 기록을 힙에서 꺼내 버립니다.", "MiniRedis.purge_expired", item[1],
                           why="{} 엔트리의 현재 만료 시각과 다른 기록이므로 키는 지우지 않습니다.".format(item[1]),
                           at=[("heap", "낡은 기록 버림")])
        return item


class TracedHub(PubSub):
    def __init__(self, db):
        super().__init__()
        self._db = db

    def subscribe(self, subscriber, channel):
        count = super().subscribe(subscriber, channel)
        self._db.trace("sub", "{} 채널의 구독자 목록에 {}를 추가합니다.".format(channel, subscriber.name), "PubSub.subscribe", channel,
                       why="{} {} 채널에 발행한 메시지를 받습니다.".format(
                           "user_a는 지금 명령을 입력하는 사람입니다. 이제" if len(self._db.clients) == 1
                           else "같은 채널을 여러 명이 구독할 수 있습니다. 이제 {}도".format(subscriber.name)
                           if len(self._channels.get(channel)) > 1 else "이제 {}가".format(subscriber.name), channel),
                       at=[("ch", "{} 구독 추가".format(channel))])
        return count

    def unsubscribe(self, subscriber, channel):
        count = super().unsubscribe(subscriber, channel)
        left = self._channels.contains(channel)
        self._db.trace("sub", "{} 채널의 구독자 목록에서 {}를 뺍니다.".format(channel, subscriber.name), "PubSub.unsubscribe", channel,
                       why="{}는 이제 {} 메시지를 받지 않습니다. {}".format(
                           subscriber.name, channel, "남은 구독자는 그대로 받습니다." if left
                           else "구독자가 한 명도 남지 않은 채널은 목록에서 사라집니다."),
                       at=[("ch", "{} 구독 해지".format(channel))])
        return count

    def publish(self, channel, message):
        count = super().publish(channel, message)
        if count == 0:
            self._db.trace("drop", "{} 채널에 구독자가 없어 메시지를 전달하지 않습니다.".format(channel), "PubSub.publish", channel,
                           why="메시지는 따로 보관하지 않습니다. 나중에 구독해도 이 메시지는 받을 수 없습니다.",
                           at=[("pub", "전달되지 않음"), ("ch", "{} 채널 없음".format(channel))])
        return count


class TracedSubscriber(Subscriber):
    def __init__(self, db, name):
        super().__init__(name)
        self._db = db

    def deliver(self, channel, message):
        super().deliver(channel, message)
        self._db.trace("sub", "{} 채널을 구독 중인 {}의 큐에 메시지를 넣습니다.".format(channel, self.name), "Subscriber.deliver", channel,
                       why="채널의 구독자 목록을 보고 각 구독자의 큐 맨 뒤에 넣습니다. 구독자는 도착한 순서대로 꺼내 읽습니다.",
                       at=[("q{}".format(self._db.clients.index(self)), "{}에게 도착".format(self.name)), ("ch", "구독자 확인")])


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
        self.brief = False  # True면 중간 단계를 기록하지 않는다
        self._ledger = []  # used_memory에 반영된 [키, 바이트]
        self._ttl_total = {}
        self._peeked = None
        super().__init__(clock=lambda: self.now)
        self._data = TracedMap(self)
        self._lru = TracedLRU(self)
        self._ttl_heap = TracedTTLHeap(self)
        self.pubsub = TracedHub(self)
        self.client = TracedSubscriber(self, "user_a")  # 화면에서는 cli 대신 사람 이름처럼 보이게 한다
        self.clients = [self.client]
        self._last_key = None
        self._quiet = False

    # ---- 상태 기록 ----
    def is_live(self, item):
        entry = HashMap.get(self._data, item[1])
        return entry is not None and entry.expire_at == item[0]

    def bucket_state(self):
        return [[] if bucket is None else [
            [n.data.key, n.data.value.value, n.data.value.expire_at] for n in bucket.iter_nodes()]
            for bucket in self._data._buckets]

    def snapshot(self):
        heap = [[e, k, self.is_live((e, k)), self._ttl_total.get(k, 1)] for e, k in self._ttl_heap.to_list()]
        state = {"b": self.bucket_state(), "lru": self.lru_order(), "heap": heap, "mem": [list(x) for x in self._ledger],
                "used": self._used, "max": self.maxmemory, "ev": self._evicted, "t": round(self.now, 2)}
        if self._data.old is not None:
            state["old"] = [list(bucket) for bucket in self._data.old]
        return state

    def pubsub_snapshot(self):
        channels = [[c, [n.data.name for n in self.pubsub._channels.get(c).iter_nodes()]]
                    for c in self.pubsub._channels.keys()]
        return {"ch": channels, "q": [[c.name, [list(x) for x in c._buffer._deque.to_list()]] for c in self.clients], "db": self._data.size()}

    def trace(self, op, cap, src, key=None, **extra):
        self._last_key = key if key is not None else self._last_key
        if self._quiet or self.brief:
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
        overwriting = diff < 0 and HashMap.get(self._data, key) is not None
        if diff > 0:
            why = "{} 크기는 키와 값의 바이트 수를 더한 {}바이트입니다.".format(key, diff)
            if self.maxmemory == 0:
                why += " maxmemory가 0이라 한도가 없습니다."
            elif value <= self.maxmemory:
                why += " 한도 {} 이하이므로 다른 키를 지울 필요가 없습니다.".format(self.maxmemory)
            else:
                why += " 한도 {}바이트를 넘었으므로 키를 지워 줄여야 합니다.".format(self.maxmemory)
        elif overwriting:
            why = "새 값으로 바꾸기 전에 이전 값의 크기를 먼저 뺍니다. 새 값의 크기는 잠시 뒤에 더합니다."
        else:
            why = "지운 키가 차지하던 {}바이트를 돌려받았습니다.".format(-diff)
        self.trace("mem", "메모리 사용량이 {}에서 {} 바뀝니다.".format(old, josa_ro(value)), "entry_size", key, why=why, diff=diff,
                   at=[("mem", "사용량 증가" if diff > 0 else "사용량 감소")])

    @property
    def evicted_keys(self):
        return self._evicted

    @evicted_keys.setter
    def evicted_keys(self, value):
        self._evicted = value
        if not self._quiet:
            self.trace("evict", "사용량이 한도 안으로 돌아와 제거를 마칩니다.", "MiniRedis._evict_if_needed",
                       why="used_memory {}, maxmemory {}입니다. evicted_keys는 한도 때문에 지운 키를 세며 DEL과 TTL 만료는 세지 않습니다.".format(
                           self._used, self.maxmemory), at=[("mem", "evicted_keys {}".format(value))])

    # ---- 흐름 기록 ----
    def _get_alive(self, key):
        entry = super()._get_alive(key)
        if not self._quiet:
            hashed = fnv1a_hash(key)
            index = hashed % self._data.capacity()
            self.trace("find", "{} 키가 있는지 {}번 버킷을 확인합니다. {}.".format(
                key, index, "찾았습니다" if entry is not None else "없습니다"), "HashMap._find_node", key, bucket=index,
                why="키 이름을 해시 함수로 숫자 {} 바꾸고 버킷 수 {} 나눈 나머지가 {}입니다. 그래서 한 버킷만 보면 됩니다.".format(
                    josa_ro(hashed), josa_ro(self._data.capacity()), index), at=[("hash", "{}번 버킷 확인".format(index))])
        return entry

    def _evict_if_needed(self):
        if 0 < self.maxmemory < self._used:
            victim = self._lru.peek_back()
            first = self._ledger[0][0]  # 남은 키 중 가장 먼저 저장한 키
            why = "LRU 리스트의 맨 뒤가 가장 오랫동안 쓰지 않은 키입니다. 사용량이 한도 이하가 될 때까지 맨 뒤부터 지웁니다."
            tag = "맨 뒤 {}".format(victim)
            if first != victim:  # 저장 순서와 사용 순서가 달라 LRU와 FIFO의 결과가 갈리는 경우
                why = "먼저 저장한 키는 {0}지만, 그 뒤에 GET으로 조회해서 남습니다. 저장한 뒤 한 번도 쓰지 않은 {1}이 맨 뒤에 있어 지워집니다.".format(first, victim)
                tag = "{}는 남고 {} 제거".format(first, victim)
            self.trace("over", "사용량 {} 한도 {} 넘어 {} 키를 지우기로 합니다.".format(
                josa(self._used, "이", "가"), josa(self.maxmemory, "을", "를"), victim), "MiniRedis._evict_if_needed", victim,
                why=why, at=[("lru", tag), ("mem", "{} > {}".format(self._used, self.maxmemory))])
            self.reason = "메모리 한도 초과"
        super()._evict_if_needed()

    def purge_expired(self):
        root = self._ttl_heap.peek()
        if root is not None and root[0] > self.now and root != self._peeked:
            self._peeked = root
            self.trace("ttl", "먼저 만료된 키가 있는지 힙 맨 위를 확인합니다. 아직 없습니다.", "MiniRedis.purge_expired", root[1],
                       why="맨 위 기록이 {:.2f}초 남았습니다. 가장 빨리 만료될 기록이므로 나머지는 볼 필요가 없습니다.".format(
                           root[0] - self.now), at=[("heap", "맨 위 기록 확인")])
        return super().purge_expired()

    def set(self, key, value):
        old = HashMap.get(self._data, key)
        self.ttl_cleared = old is not None and old.expire_at is not None
        try:
            super().set(key, value)
        except OutOfMemoryError:
            self.trace("error", "{} 하나가 한도보다 커서 저장할 수 없습니다.".format(key), "MiniRedis.set", key,
                       why="크기 {}바이트, 한도 {}바이트입니다. 다른 키를 모두 지워도 들어갈 수 없으므로 아무것도 바꾸지 않고 멈춥니다.".format(
                           entry_size(key, value), self.maxmemory), at=[("cmd", "너무 큰 값"), ("mem", "한도 {}".format(self.maxmemory))])
            raise
        finally:
            self.ttl_cleared = False

    def delete(self, key):
        self.reason = "DEL 명령"
        return super().delete(key)

    def expire(self, key, seconds):
        self.reason = "EXPIRE {} 명령".format(seconds)
        self._ttl_total[key] = seconds
        return super().expire(key, seconds)

    def keys(self):
        self._quiet = True
        result = super().keys()
        self._quiet = False
        return result


def explain(db, tokens, out):
    """명령이 끝난 뒤 보여 줄 (한 일, 관련 코드, 쉬운 설명, 주목할 곳)."""
    cmdbox = ("cmd", "출력")
    error = [("cmd", "에러 출력")]
    same = " 저장소는 그대로입니다."
    if tokens is None:
        return "큰따옴표가 닫히지 않아 에러를 출력합니다.", "parser.tokenize", \
            "어디까지가 값인지 알 수 없어 토큰으로 나누는 단계에서 멈춥니다." + same, error
    cmd = tokens[0].upper()
    if "unknown command" in out:
        return "{} 명령이 없어 에러를 출력합니다.".format(tokens[0]), "commands.execute", \
            "첫 토큰을 지원하는 명령 이름과 비교하는 단계에서 멈춥니다." + same, error
    if "wrong number" in out:
        need = "키와 값이" if cmd == "SET" else "키가"
        return "필요한 인자가 모자라 에러를 출력합니다.", "commands._arity_ok", \
            "{} 명령에는 {} 필요합니다. 실행 전 인자 개수 검사에서 멈춥니다.".format(cmd, need) + same, error
    if "not an integer" in out:
        rule = "maxmemory에는 0 이상의 정수를" if cmd == "CONFIG" else "초에는 정수를"
        return "{} 값은 쓸 수 없어 에러를 출력합니다.".format(tokens[-1]), "commands.parse_int", \
            "{} 넣어야 합니다. 값을 검사하는 단계에서 멈춥니다.".format(rule) + same, error
    if "OOM" in out:
        return "OOM 에러를 출력합니다.", "commands._cmd_set", \
            "OOM은 메모리가 부족하다는 뜻입니다. 저장하기 전에 검사했으므로 기존 데이터에는 영향이 없습니다.", error
    if cmd == "GET":
        if out == "(nil)":
            return "키가 없으므로 (nil)을 출력합니다.", "commands._cmd_get", \
                "(nil)은 값이 없다는 뜻입니다. 지워진 키와 처음부터 없던 키를 구분하지 않습니다.", [cmdbox]
        return "찾은 값을 출력합니다.", "commands._cmd_get", \
            "문자열 값은 큰따옴표로 감싸 보여 줍니다.", [cmdbox, ("hash", "읽은 값")]
    if cmd == "TTL":
        if out.endswith(" -2"):
            return "키가 없으므로 -2를 출력합니다.", "MiniRedis.ttl", \
                "TTL 결과가 -2이면 키가 없는 것이고, -1이면 키는 있지만 만료 시각이 없는 것입니다.", [cmdbox]
        if out.endswith(" -1"):
            return "만료 시각이 없으므로 -1을 출력합니다.", "MiniRedis.ttl", \
                "키는 있지만 EXPIRE로 시간을 정하지 않은 상태입니다. 직접 지우거나 제거될 때까지 남습니다.", [cmdbox, ("hash", "만료 시각 없음")]
        left = HashMap.get(db._data, tokens[1]).expire_at - db.now
        return "남은 시간 {}초를 출력합니다.".format(int(left)), "MiniRedis.ttl", \
            "실제로는 {:.2f}초 남았고 소수점 아래는 버립니다. 앞 명령 뒤로 시간이 조금 흘러 처음 정한 값보다 작습니다.".format(left), \
            [cmdbox, ("hash", "{:.2f}초 남음".format(left))]
    if cmd == "KEYS":
        if db._data.size() == 0:
            return "저장된 키가 없어 빈 목록을 출력합니다.", "HashMap.keys", "버킷 8개가 모두 비어 있습니다.", [cmdbox, ("hash", "모두 비어 있음")]
        return "저장된 키를 모두 출력합니다.", "HashMap.keys", \
            "0번 버킷부터 7번까지 차례로 훑습니다. 그래서 입력한 순서와 다르게 나올 수 있습니다.", [cmdbox, ("hash", "0번부터 차례로 확인")]
    if cmd == "DBSIZE":
        if db.rec.chapters[-1]["scene"] == "pubsub":
            return "저장된 키 개수 0을 출력합니다.", "HashMap.size", \
                "채널과 메시지는 키가 아닙니다. 구독과 발행을 여러 번 했어도 키 개수는 늘지 않습니다.", [cmdbox]
        return "저장된 키 개수를 출력합니다.", "HashMap.size", \
            "해시맵이 개수를 따로 세고 있어 버킷을 훑지 않고 바로 답합니다.", [cmdbox, ("hash", "키 {}개".format(db._data.size()))]
    if cmd == "INFO" and db._data.capacity() > INITIAL_CAPACITY:
        return "메모리 상태를 출력합니다.", "MiniRedis.memory_info", \
            "used_memory는 키와 값의 바이트만 더합니다. 버킷이 {}개로 늘었어도 버킷이 차지하는 공간은 세지 않아 사용량이 늘지 않습니다.".format(
                db._data.capacity()), [cmdbox, ("mem", "키와 값만 계산")]
    if cmd == "INFO":
        return "메모리 상태를 출력합니다.", "MiniRedis.memory_info", \
            "현재 사용량, 한도, 한도 때문에 지운 키 개수입니다. 위쪽 막대에 보이는 값과 같습니다.", [cmdbox, ("mem", "같은 값")]
    if cmd == "CONFIG" and db.maxmemory == 0:
        return "메모리 한도를 없앱니다.", "MiniRedis.set_maxmemory", \
            "0은 한도가 없다는 뜻입니다. 키를 7개까지 저장하는 동안 LRU 제거가 일어나지 않도록 합니다.", [("mem", "한도 없음"), cmdbox]
    if cmd == "CONFIG":
        return "메모리 한도를 {}바이트로 정합니다.".format(db.maxmemory), "MiniRedis.set_maxmemory", \
            "이제 used_memory가 {} 넘으면 가장 오래 쓰지 않은 키부터 지웁니다. 빨간 세로선이 한도입니다.".format(
                josa(db.maxmemory, "을", "를")), [("mem", "한도 {}".format(db.maxmemory)), cmdbox]
    if cmd == "EXISTS":
        found = out.endswith(" 1")
        return "키가 {} {} 출력합니다.".format(*(("있으므로", "1을") if found else ("없으므로", "0을"))), "MiniRedis.exists", \
            "있는지만 확인하고 값을 읽지 않으므로 LRU 순서는 바꾸지 않습니다.", [cmdbox]
    if cmd == "PUBLISH":
        if out == "(integer) 0":
            return "메시지를 받은 구독자 수 0을 출력합니다.", "commands._cmd_publish", \
                "구독자가 없어도 에러는 아닙니다. 받은 사람이 없다는 결과만 알려 줍니다.", [cmdbox]
        return "받은 구독자 수와 메시지를 출력합니다.", "commands._cmd_publish", \
            "첫 줄은 받은 구독자 수입니다. user_a도 구독 중이므로 큐에서 꺼낸 메시지가 이어서 나옵니다.", [cmdbox, ("q0", "꺼내서 비움")]
    if cmd in ("SUBSCRIBE", "UNSUBSCRIBE"):
        return "처리한 채널과 구독 중인 채널 수를 출력합니다.", "commands._pubsub_reply", \
            "채널마다 세 줄씩 나옵니다. 순서대로 동작 이름, 채널 이름, 현재 구독 중인 채널 수입니다.", [cmdbox, ("ch", "현재 구독 목록")]
    if cmd == "SET":
        return "저장을 마치고 OK를 출력합니다.", "commands._cmd_set", \
            "해시맵, LRU 리스트, 메모리 사용량을 모두 맞춘 뒤에 응답합니다.", [cmdbox]
    if out.endswith(" 0"):
        return "키가 없으므로 0을 출력합니다.", "commands.execute", \
            "없는 키에는 할 일이 없습니다. 에러가 아니라 처리한 키가 0개라는 뜻입니다.", [cmdbox]
    return "처리를 마치고 1을 출력합니다.", "commands.execute", "1은 대상 키가 있어서 명령을 적용했다는 뜻입니다.", [cmdbox]


INPUT_WHY = (
    ("SET", "SET은 키에 값을 저장합니다. 같은 키가 이미 있으면 값을 바꿉니다."),
    ("GET", "GET은 키에 저장된 값을 읽습니다."),
    ("DEL", "DEL은 키를 지우고, 지운 키의 개수를 알려 줍니다."),
    ("EXISTS", "EXISTS는 키가 있는지만 확인합니다."),
    ("DBSIZE", "DBSIZE는 저장된 키가 몇 개인지 알려 줍니다."),
    ("KEYS", "KEYS는 저장된 키 이름을 모두 보여 줍니다."),
    ("EXPIRE", "EXPIRE는 정한 시간이 지나면 키가 없어지도록 합니다."),
    ("TTL", "TTL은 키가 없어질 때까지 남은 시간을 알려 줍니다."),
    ("CONFIG", "CONFIG SET maxmemory는 쓸 수 있는 메모리 한도를 정합니다."),
    ("INFO", "INFO memory는 메모리 사용량과 한도를 보여 줍니다."),
    ("SUBSCRIBE", "SUBSCRIBE는 채널에 올라오는 메시지를 받겠다고 등록합니다."),
    ("UNSUBSCRIBE", "UNSUBSCRIBE는 채널 구독을 그만둡니다."),
    ("PUBLISH", "PUBLISH는 채널에 메시지를 보냅니다."),
)


def run_command(rec, db, line):
    try:
        tokens = tokenize(line)
    except ParseError:
        tokens = None
    rec.command(line, tokens)
    if line.lower() in EXIT_WORDS:
        db.trace("out", "프로그램을 끝냅니다.", "repl.run", why="데이터를 메모리에만 두므로 프로그램이 끝나면 저장한 키도 모두 사라집니다.",
                 at=[("cmd", "종료")])
        return
    if tokens:
        cap = "명령을 읽어 토큰 {}개로 나눕니다.".format(len(tokens))
        why = [text for name, text in INPUT_WHY if name == tokens[0].upper()]
        why = why[0] if why else "첫 토큰은 명령 이름입니다. 먼저 이 이름을 지원하는지 확인합니다."
    else:
        cap, why = "명령을 읽어 토큰으로 나눕니다.", "큰따옴표로 시작한 값은 닫는 큰따옴표까지 한 토큰으로 묶어야 합니다."
    db.trace("input", cap, "parser.tokenize", why=why, at=[("cmd", "입력한 명령")])
    db.now += COMMAND_DELAY
    out = handle_line(db, line)
    rec.output(out)
    cap, src, why, at = explain(db, tokens, out)
    db.trace("error" if out.startswith("(error)") else "out", cap, src, why=why, at=at, show=True)


def run_brief_set(rec, db, line):
    """버킷을 채우는 SET. 처리 과정은 앞 장에서 보았으므로 결과 한 단계만 기록한다."""
    tokens = tokenize(line)
    rec.command(line, tokens)
    db.now += COMMAND_DELAY
    db.brief = True
    rec.output(handle_line(db, line))
    db.brief = False
    size, buckets = db._data.size(), db._data.capacity()
    why = "버킷 확장을 보기 위해 키를 하나씩 채웁니다. 키가 {}개이므로 로드 팩터는 {:.3g}입니다.".format(size, size / buckets)
    if size / buckets == 0.75:
        why = "로드 팩터가 0.75가 됐습니다. 0.75를 넘을 때 늘리는 규칙이므로 아직 늘리지 않습니다."
    db.trace("put", "{} {}번 버킷에 저장합니다.".format(josa(tokens[1], "을", "를"), db._data._index(tokens[1])), "HashMap.put", tokens[1],
             ms=1800, why=why, at=[("hash", "{} ÷ {} = {:.3g}".format(size, buckets, size / buckets))], show=True)


def show_buckets(rec, db):
    rec.command("@buckets", prompt=False)
    rec.output(bucket_report(db))
    grown = db._data.capacity() > INITIAL_CAPACITY
    db.trace("out", "해시맵 내부의 버킷 수와 키 위치를 출력합니다.", "run_demo.bucket_report", show=True,
             why="Mini Redis 명령이 아니라 시연용 표시입니다. " + (
                 "확장 전과 비교하면 버킷이 2배가 됐고, 키 일부는 번호가 8만큼 커졌습니다." if grown
                 else "이 상태에서 새 키가 하나 더 들어오면 버킷을 늘려야 합니다."), at=[("cmd", "출력"), ("hash", "버킷 {}개".format(db._data.capacity()))])


def run_sleep(rec, db, seconds):
    rec.command("@sleep {}".format(seconds), prompt=False)
    for i in range(1, seconds + 1):
        db.now += 1
        expired = [k for e, k, live, _ in db.snapshot()["heap"] if live and e <= db.now]
        cap, why = "{}초가 지났습니다.".format(i), "남은 시간이 줄어들 뿐 저장소에는 아무 일도 일어나지 않습니다."
        at = [("heap", "남은 시간 감소")]
        if expired:
            cap = "{}초가 지나 {} 키의 만료 시각이 됐습니다.".format(i, expired[0])
            why = "하지만 키는 아직 해시맵에 남아 있습니다. 시계를 계속 지켜보지 않고, 다음 명령이 들어올 때 정리하기 때문입니다."
            at = [("heap", "만료 시각 지남"), ("hash", "아직 남아 있음")]
        db.trace("wait", cap, "time.time", expired[0] if expired else None, ms=6000 if i == seconds else 1300, why=why, at=at)
    rec.output("... {}초 경과".format(seconds))


def read_lines(name):
    with open(os.path.join(DEMO, name), encoding="utf-8") as fh:
        return [line.strip() for line in fh if line.strip()]


EVAL_CHAPTERS = (
    ("e1-1", "1-1", "String 기본 명령", "SET, GET, EXISTS, DBSIZE, KEYS, DEL이 해시맵과 LRU 리스트를 어떻게 바꾸는지 봅니다."),
    ("e1-2", "1-2", "LRU 자동 제거", "maxmemory를 30바이트로 두고 세 번째 키를 저장할 때 어떤 키가 제거되는지 봅니다."),
    ("e1-3", "1-3", "INFO memory", "제거가 끝난 뒤 used_memory와 evicted_keys 값을 확인합니다."),
    ("e1-2b", "1-2 보충", "GET이 바꾸는 LRU 순서", "1-2에서는 가장 먼저 저장한 키가 지워졌습니다. 이번에는 user:2를 먼저 조회해서, 나중에 저장한 user:3이 대신 지워지는 것을 봅니다."),
    ("e1-4", "1-4", "TTL 만료", "만료 시각이 힙에 들어가고, 3초 뒤 다음 명령에서 키가 지워지는 과정을 봅니다."),
    ("e1-4b", "1-4 보충", "TTL 초기화와 즉시 삭제", "SET으로 덮어쓰면 TTL이 사라지고, EXPIRE 0은 키를 바로 지웁니다."),
    ("e1-5", "1-5", "에러 처리", "잘못된 명령은 단계별 검사에서 멈추고 저장소 상태를 바꾸지 않습니다."),
    ("e2-4", "2-4", "해시맵 버킷 확장", "키가 7개가 되면 버킷을 8개에서 16개로 늘립니다. 새 배열을 만들고 키를 하나씩 옮기는 과정을 봅니다."),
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
        elif line == "@buckets":
            show_buckets(rec, db)
        elif rec.chapters[-1]["id"] == "e2-4" and line.startswith("SET") and db._data.size() < INITIAL_CAPACITY * MAX_LOAD_FACTOR:
            run_brief_set(rec, db, line)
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
        self._rec.step("over", "{}칸이 모두 차서 다음 원소를 넣을 자리가 없습니다.".format(self.capacity()),
                       "DynamicArray.append", self.state(), at=[("arr", "빈칸 없음")],
                       why="저장소 크기는 고정되어 있어 뒤에 칸을 덧붙일 수 없습니다. 더 큰 저장소를 새로 만들어야 합니다.")
        self.copied += len(self)
        super()._grow()
        self._rec.step("mem", "{}칸짜리 새 저장소를 만들고 원소 {}개를 옮깁니다.".format(self.capacity(), len(self)),
                       "DynamicArray._grow", self.state(), at=[("arr", "{}칸으로 확장".format(self.capacity()))],
                       why="크기를 2배로 늘리면 옮기는 일이 점점 드물어집니다. 그래서 append 한 번의 비용은 평균 O(1)입니다.")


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
        why = "빈칸이 있으면 다른 원소를 건드리지 않고 바로 씁니다."
        if n == 9:
            why = "지금까지 옮긴 횟수는 모두 {}번입니다. append 횟수의 2배인 18번보다 적습니다.".format(arr.copied)
        rec.step("put", cap, "DynamicArray.append", arr.state(), n, show=True, ms=None if n in (1, 9) else 1800,
                 why=why, at=[("arr", "{}번 칸".format(n - 1))])
    rec.command("set(0, 100)", prompt=False)
    arr.set(0, 100)
    rec.output("get(0) = {}".format(arr.get(0)))
    rec.step("put", "0번 칸의 값을 100으로 바꿉니다.", "DynamicArray.set", arr.state(), 100, show=True,
             why="칸 번호로 위치를 바로 계산하므로 배열이 길어도 걸리는 시간이 같습니다. O(1)입니다.", at=[("arr", "0번 칸")])
    rec.command("remove(1)", prompt=False)
    removed = arr.remove(1)
    rec.output("{} → {}".format(removed, arr.to_list()))
    rec.step("remove", "1번 칸의 {}를 지우고 뒤 원소를 한 칸씩 당깁니다.".format(removed),
             "DynamicArray.remove", arr.state(), show=True,
             why="중간에 빈칸을 남길 수 없으므로 뒤 원소를 모두 옮깁니다. 원소가 많을수록 오래 걸려 O(n)입니다.", at=[("arr", "앞으로 당김")])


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
        rec.step("put", "스택과 큐의 뒤쪽에 {} 넣습니다.".format(josa(n, "을", "를")), "Deque.push_back", state(), ms=1800,
                 why="넣는 방법은 스택과 큐가 똑같습니다. 차이는 꺼낼 때 나타납니다.", at=[("dq0", "뒤에 추가"), ("dq1", "뒤에 추가")])
    rec.command("Stack pop", prompt=False)
    for _ in range(3):
        outs.append(stack.pop())
        rec.step("remove", "스택은 뒤쪽에서 {} 꺼냅니다.".format(josa(outs[-1], "을", "를")), "Stack.pop", state(), ms=1800,
                 why="스택은 넣은 쪽과 같은 쪽에서 꺼냅니다. 쌓아 둔 접시를 위에서부터 집는 것과 같습니다.", at=[("dq0", "뒤에서 꺼냄")])
    rec.output("{}".format(outs))
    rec.step("out", "마지막에 넣은 원소가 먼저 나왔습니다(LIFO).", "Stack.pop", state(), show=True,
             why="1, 2, 3 순서로 넣었는데 3, 2, 1 순서로 나왔습니다.", at=[("dq0", "3, 2, 1"), ("cmd", "출력")])
    rec.command("Queue dequeue", prompt=False)
    for _ in range(3):
        outq.append(queue.dequeue())
        rec.step("remove", "큐는 앞쪽에서 {} 꺼냅니다.".format(josa(outq[-1], "을", "를")), "Queue.dequeue", state(), ms=1800,
                 why="큐는 넣은 쪽의 반대쪽에서 꺼냅니다. 줄을 서서 기다리는 것과 같습니다.", at=[("dq1", "앞에서 꺼냄")])
    rec.output("{}".format(outq))
    rec.step("out", "먼저 넣은 원소가 먼저 나왔습니다(FIFO).", "Queue.dequeue", state(), show=True,
             why="1, 2, 3 순서로 넣었고 그대로 1, 2, 3 순서로 나왔습니다.", at=[("dq1", "1, 2, 3"), ("cmd", "출력")])
    rec.command("Deque", prompt=False)
    for side, value in (("back", "b"), ("front", "a"), ("back", "c")):
        getattr(dq, "push_" + side)(value)
        rec.step("put", "덱 {}쪽에 {}를 넣습니다.".format("뒤" if side == "back" else "앞", value),
                 "Deque.push_" + side, state(), ms=1800,
                 why="덱은 앞과 뒤 어느 쪽에나 넣을 수 있습니다.", at=[("dq2", "{}에 추가".format("뒤" if side == "back" else "앞"))])
    text = "{}  ".format(dq.to_list())
    outd.append(dq.pop_front())
    rec.step("remove", "덱 앞쪽에서 a를 꺼냅니다.", "Deque.pop_front", state(), ms=1800,
             why="꺼낼 때도 앞과 뒤를 고를 수 있습니다.", at=[("dq2", "앞에서 꺼냄")])
    outd.append(dq.pop_back())
    rec.output(text + "pop_front={} pop_back={}".format(*outd))
    rec.step("remove", "덱 뒤쪽에서 c를 꺼냅니다.", "Deque.pop_back", state(), show=True,
             why="이중 연결 리스트로 만들어 양쪽 끝의 연결만 바꾸면 됩니다. 넣고 꺼내는 연산이 모두 O(1)입니다.", at=[("dq2", "뒤에서 꺼냄"), ("cmd", "출력")])


class TracedHeap(MinHeap):
    def __init__(self, rec):
        super().__init__()
        self._rec = rec

    def push(self, item):
        self._items.append(item)
        self._rec.step("put", "{} 배열 맨 끝({}번)에 넣습니다.".format(josa(item, "을", "를"), len(self) - 1), "MinHeap.push",
                       {"heap": self.to_list()}, item, ms=2400,
                       why="새 값은 일단 맨 끝에 붙입니다. 그다음 부모와 비교해 더 작으면 위로 올립니다.",
                       at=[("tree", "맨 끝에 추가"), ("row", "{}번 칸".format(len(self) - 1))])
        self._heapify_up(len(self) - 1)

    def _swap(self, i, j):
        small, big = self._items[i], self._items[j]
        super()._swap(i, j)
        self._rec.step("lru", "{} 부모 {}보다 작아 자리를 바꿉니다.".format(josa(small, "이", "가"), big), "MinHeap._heapify_up",
                       {"heap": self.to_list()}, small, ms=2400,
                       why="최소 힙에서는 부모가 자식보다 작아야 합니다. 이 규칙이 맞을 때까지 위로 올라갑니다.",
                       at=[("tree", "부모와 교환"), ("row", "{}번 ↔ {}번".format(i, j))])


def bonus_tree(rec):
    rec.chapter("b3", "보너스 3", "힙 배열과 이진 트리 순회", "힙 배열을 완전 이진 트리로 그리고 네 가지 순서로 방문합니다.", "tree")
    heap = TracedHeap(rec)
    for n in (9, 4, 7, 1, 8, 2, 6):
        rec.command("push({})".format(n), prompt=False)
        heap.push(n)
        rec.output("{}".format(heap.to_list()))
    items = heap.to_list()
    tree = BinaryTree.from_array(items)
    for name, method, rule, note in (
        ("전위", "preorder", "자기 자신, 왼쪽 가지, 오른쪽 가지 순서로 방문합니다.", "루트인 1이 가장 먼저 나왔습니다."),
        ("중위", "inorder", "왼쪽 가지, 자기 자신, 오른쪽 가지 순서로 방문합니다.", "루트인 1이 한가운데에 나왔습니다."),
        ("후위", "postorder", "왼쪽 가지, 오른쪽 가지, 자기 자신 순서로 방문합니다.", "루트인 1이 가장 나중에 나왔습니다."),
        ("레벨", "level_order", "위층부터 내려가며 같은 층은 왼쪽부터 방문합니다.", "힙 배열과 순서가 같습니다. 배열이 트리를 위층부터 적은 것이기 때문입니다."),
    ):
        rec.command("{} 순회".format(name), prompt=False)
        order = getattr(tree, method)()
        for i in range(len(order)):
            rec.step("find", "{} 순회 {}번째로 {} 방문합니다.".format(name, i + 1, josa(order[i], "을", "를")), "BinaryTree." + method,
                     {"heap": items, "visit": order[:i + 1]}, order[i], ms=1900 if i == 0 else 900,
                     why=rule, at=[("tree", "{}번째 방문".format(i + 1)), ("row", "순서대로 기록")])
        rec.output("{}".format(order))
        rec.step("out", "{} 순회를 마쳤습니다.".format(name), "BinaryTree." + method, {"heap": items, "visit": order}, show=True,
                 why=note, at=[("row", "방문 순서"), ("cmd", "출력")])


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
        rec.step("put", cap, "BinarySearchTree.insert", {"n": bst_nodes(bst), "path": path}, key, show=True,
                 why="작은 키는 왼쪽, 큰 키는 오른쪽으로 내려가다가 처음 만난 빈자리에 넣습니다." if len(path) > 1
                 else "첫 키는 비교할 대상이 없습니다. 이후 키는 모두 이 노드와 먼저 비교합니다.",
                 at=[("tree", "{} 추가".format(key))])
    for key in ("user:3", "user:7"):
        rec.command("search('{}')".format(key), prompt=False)
        path = bst_path(bst, key)
        for i in range(len(path)):
            cap = "{} 같아 탐색을 마칩니다.".format(josa(path[i], "과", "와")) if path[i] == key else "{}보다 {} {}쪽으로 내려갑니다.".format(
                path[i], "작아" if key < path[i] else "커서", "왼" if key < path[i] else "오른")
            rec.step("find", cap, "BinarySearchTree.search", {"n": bst_nodes(bst), "path": path[:i + 1]}, path[i], ms=2300,
                     why="한 번 비교할 때마다 한쪽 가지는 볼 필요가 없어집니다. 그래서 모든 키를 비교하지 않아도 됩니다.",
                     at=[("tree", "{} 비교 중".format(path[i]))])
        found = bst.search(key)
        rec.output("{}".format(found))
        rec.step("out", "키를 찾았습니다." if found else "내려갈 자식이 없어 키가 없다고 판단합니다.",
                 "BinarySearchTree.search", {"n": bst_nodes(bst), "path": path}, show=True,
                 why="전체 6개 중 {}개만 비교했습니다. 색칠한 노드가 지나온 경로입니다.".format(len(path)),
                 at=[("tree", "지나온 경로"), ("cmd", "출력")])
    rec.command("delete('user:5')", prompt=False)
    succ = bst.root.right
    while succ.left is not None:
        succ = succ.left
    rec.step("over", "user:5를 지우면 {}이 그 자리를 대신합니다.".format(succ.key),
             "BinarySearchTree.delete", {"n": bst_nodes(bst), "path": [succ.key], "del": "user:5"}, succ.key,
             why="자식이 둘이라 그냥 떼면 가지가 끊어집니다. 오른쪽 가지에서 가장 작은 키를 올리면 왼쪽은 작고 오른쪽은 큰 규칙이 유지됩니다.",
             at=[("tree", "대신할 키 {}".format(succ.key))])
    bst.delete("user:5")
    rec.output("{}".format(bst.inorder()))
    rec.step("remove", "{}이 루트로 올라가고 user:9는 그 오른쪽 자식이 됩니다.".format(bst.root.key),
             "BinarySearchTree.delete", {"n": bst_nodes(bst), "path": [bst.root.key]}, bst.root.key, show=True,
             why="아래의 중위 순회를 보면 user:5만 빠지고 오름차순은 그대로입니다.", at=[("tree", "새 루트"), ("row", "정렬 유지")])
    rec.command("min / max", prompt=False)
    rec.output("min = {}, max = {}".format(bst.min(), bst.max()))
    rec.step("out", "가장 작은 키와 가장 큰 키를 출력합니다.", "BinarySearchTree.min",
             {"n": bst_nodes(bst), "path": [bst.min(), bst.max()]}, show=True,
             why="왼쪽으로만 끝까지 가면 최솟값, 오른쪽으로만 끝까지 가면 최댓값입니다.", at=[("tree", "양쪽 끝"), ("cmd", "출력")])


PUBSUB_LINES = (
    "PUBLISH news hello", "SUBSCRIBE news sports", 'PUBLISH news "breaking news"', "PUBLISH sports goal",
    "PUBLISH weather sunny", "UNSUBSCRIBE news", "PUBLISH news ignored", "DBSIZE")


def bonus_pubsub(rec):
    rec.chapter("b5", "보너스 5", "Pub/Sub", "채널에 발행한 메시지가 구독자의 큐를 거쳐 출력되는 과정을 봅니다.", "pubsub")
    db = TracedRedis(rec)
    for line in PUBSUB_LINES:
        run_command(rec, db, line)


def bonus_pubsub_many(rec):
    """bonus_demo.demo_pubsub_many와 같은 순서로 허브를 직접 부른다."""
    rec.chapter("b5b", "보너스 5 보충", "구독자가 두 명일 때", "같은 채널을 구독한 user_a와 user_b에게 메시지가 각각 전달되는 과정을 봅니다.", "pubsub")
    db = TracedRedis(rec)
    user_a, user_b = db.client, TracedSubscriber(db, "user_b")
    db.clients.append(user_b)
    hub = db.pubsub

    def finish(result, cap, src, why, at):
        rec.output("{}".format(result))
        db.trace("out", cap, src, why=why, at=at, show=True)

    def subscribe(user, channel):
        rec.command("subscribe({}, '{}')".format(user.name, channel), prompt=False)
        count = hub.subscribe(user, channel)
        finish(count, "{}가 구독 중인 채널 수 {} 돌려줍니다.".format(user.name, josa(count, "을", "를")), "PubSub.subscribe",
               "구독자마다 자기가 구독한 채널을 따로 기억합니다.", [("cmd", "결과"), ("ch", "현재 구독 목록")])

    def publish(channel, message, why):
        rec.command("publish('{}', '{}')".format(channel, message), ["PUBLISH", channel, message], prompt=False)
        count = hub.publish(channel, message)
        finish(count, "메시지를 받은 구독자 수 {} 돌려줍니다.".format(josa(count, "을", "를")), "PubSub.publish", why, [("cmd", "결과")])

    def drain(user, why):
        rec.command("{}.drain()".format(user.name), prompt=False)
        messages = user.drain()
        finish(messages, "{}가 큐에 쌓인 메시지를 모두 꺼내 읽습니다.".format(user.name), "Subscriber.drain", why,
               [("q{}".format(db.clients.index(user)), "꺼내서 비움"), ("cmd", "결과")])

    subscribe(user_a, "news")
    subscribe(user_b, "news")
    subscribe(user_b, "sports")
    publish("news", "breaking news", "한 번 발행했지만 구독자가 두 명이라 각자의 큐에 하나씩 들어갔습니다.")
    publish("sports", "goal", "sports는 user_b만 구독하므로 user_a의 큐는 그대로입니다.")
    drain(user_a, "user_a가 읽어도 user_b의 큐에 있는 메시지는 줄지 않습니다. 큐가 서로 나뉘어 있기 때문입니다.")
    drain(user_b, "두 채널의 메시지가 도착한 순서대로 나옵니다. 먼저 온 news가 앞, 나중에 온 sports가 뒤입니다.")
    rec.command("unsubscribe(user_a, 'news')", prompt=False)
    finish(hub.unsubscribe(user_a, "news"), "user_a가 구독 중인 채널 수 0을 돌려줍니다.", "PubSub.unsubscribe",
           "news 채널에는 user_b가 남아 있으므로 채널은 사라지지 않습니다.", [("cmd", "결과"), ("ch", "user_b만 남음")])
    publish("news", "update", "user_a는 구독을 그만뒀으므로 user_b만 받았습니다.")


def trace_bonus():
    rec = Recorder()
    for part in (bonus_array, bonus_deque, bonus_tree, bonus_bst, bonus_pubsub, bonus_pubsub_many):
        part(rec)
    return rec.chapters


def build():
    """모션 그래픽에 넣을 전체 기록."""
    return [
        {"id": "eval", "name": "평가 시연", "chapters": trace_eval()},
        {"id": "mission", "name": "미션 예시", "chapters": trace_mission()},
        {"id": "bonus", "name": "보너스 1~5", "chapters": trace_bonus()},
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
