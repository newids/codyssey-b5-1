"""Mini Redis 저장소 엔진.

세 자료구조를 조합한다.
    HashMap          key -> _Entry(value, lru_node, expire_at)   키 조회 O(1)
    DoublyLinkedList LRU 순서. 앞 = 가장 최근 사용, 뒤 = 가장 오래 안 씀  갱신/제거 O(1)
    MinHeap          (expire_at, key). 루트 = 가장 빨리 만료될 키            최솟값 확인 O(1)

메모리 모델: used_memory = Σ(len(utf8(key)) + len(utf8(value))). 자료구조 오버헤드는 제외.
삭제(DEL, TTL 만료, LRU 제거)는 모두 _delete 한 곳을 지나므로 세 구조와 used_memory가 항상 일치한다.
"""

import time

from mini_redis.hash_map import HashMap
from mini_redis.linked_list import DoublyLinkedList
from mini_redis.min_heap import MinHeap
from mini_redis.pubsub import PubSub, Subscriber

UNLIMITED = 0  # maxmemory 0 = 무제한
TTL_KEY_MISSING = -2
TTL_NO_EXPIRE = -1
# 힙 압축 기준: 힙 기록 수가 (키 개수 × 배수 + 여유분)을 넘으면 살아 있는 TTL만으로 힙을 다시 만든다.
# 재구성은 O(n)이지만 그 사이 최소 n번의 push가 있어야 하므로 push당 분할 상환 O(1)이다.
HEAP_COMPACT_FACTOR = 2
HEAP_COMPACT_SLACK = 64


class OutOfMemoryError(Exception):
    """단일 엔트리(키+값) 크기가 maxmemory보다 커서 저장할 수 없을 때."""


class _Entry:
    """HashMap에 저장되는 값. 자기 LRU 노드 위치와 만료 시각을 함께 들고 있다.

    lru_node를 들고 있기 때문에 키로 엔트리를 찾자마자 리스트 노드를 O(1)로 옮길 수 있다.
    """

    __slots__ = ("value", "lru_node", "expire_at")

    def __init__(self, value, lru_node):
        self.value = value
        self.lru_node = lru_node
        self.expire_at = None  # None = 만료 없음


def entry_size(key, value):
    """used_memory 공식에 따른 엔트리 크기: UTF-8 바이트 길이 합."""
    return len(key.encode("utf-8")) + len(value.encode("utf-8"))


class MiniRedis:
    """String 타입 + LRU 자동 제거 + TTL을 지원하는 인메모리 Key-Value 저장소.

    clock: 현재 시각(초)을 돌려주는 함수. 테스트에서 가짜 시계를 넣어 시간 경과를 흉내 낸다.
    """

    def __init__(self, clock=time.time):
        self._data = HashMap()  # key -> _Entry
        self._lru = DoublyLinkedList()  # node.data = key
        self._ttl_heap = MinHeap()  # (expire_at, key)
        self._clock = clock
        self.used_memory = 0
        self.maxmemory = UNLIMITED
        self.evicted_keys = 0
        self.pubsub = PubSub()  # 보너스 5: 채널 메시징 (키 공간과 독립)
        self.client = Subscriber("cli")  # 이 REPL 세션을 나타내는 구독자

    # ================================================================
    # 내부 공통 통로
    # ================================================================
    def _delete(self, key):
        """데이터·LRU·used_memory에서 key를 함께 지운다. 모든 삭제의 단일 통로.

        힙은 건드리지 않는다(lazy deletion). 힙의 낡은 기록은 purge_expired가 꺼낼 때 버리고,
        너무 많이 쌓이면 _compact_heap_if_needed가 한 번에 정리한다.
        """
        entry = self._data.get(key)
        if entry is None:
            return False
        self._data.remove(key)
        self._lru.remove_node(entry.lru_node)
        self.used_memory -= entry_size(key, entry.value)
        return True

    def _is_expired(self, entry):
        return entry.expire_at is not None and entry.expire_at <= self._clock()

    def _get_alive(self, key):
        """살아 있는 엔트리만 돌려준다. 만료됐으면 지우고 '없는 키'(None)로 취급한다."""
        entry = self._data.get(key)
        if entry is None:
            return None
        if self._is_expired(entry):
            self._delete(key)
            return None
        return entry

    def _evict_if_needed(self):
        """used_memory가 maxmemory 이하가 될 때까지 LRU 맨 뒤 키를 제거한다."""
        while self.maxmemory > UNLIMITED and self.used_memory > self.maxmemory:
            lru_key = self._lru.peek_back()
            if lru_key is None:
                break
            self._delete(lru_key)
            self.evicted_keys += 1

    # ================================================================
    # TTL 청소
    # ================================================================
    def purge_expired(self):
        """힙 루트부터 만료 시각이 지난 키를 지운다. 매 명령 실행 전에 호출된다.

        힙 기록의 expire_at이 엔트리의 현재 expire_at과 같을 때만 삭제한다.
        다르면(DEL 후 재SET, SET 덮어쓰기, EXPIRE 재설정) 낡은 기록이므로 버린다.
        """
        removed = 0
        now = self._clock()
        while self._ttl_heap.size() > 0 and self._ttl_heap.peek()[0] <= now:
            expire_at, key = self._ttl_heap.pop()
            entry = self._data.get(key)
            if entry is not None and entry.expire_at == expire_at:
                self._delete(key)
                removed += 1
        return removed

    def _compact_heap_if_needed(self):
        """낡은 기록(EXPIRE 재설정, SET 덮어쓰기, DEL)이 쌓여 힙이 커지면 살아 있는 TTL만 남긴다.

        힙이 커지는 곳은 expire의 push뿐이므로 여기서만 검사하면 힙 크기가 키 개수에 비례해 묶인다.
        """
        limit = HEAP_COMPACT_FACTOR * self._data.size() + HEAP_COMPACT_SLACK
        if self._ttl_heap.size() <= limit:
            return
        heap = MinHeap()
        for key in self._data.keys():
            expire_at = self._data.get(key).expire_at
            if expire_at is not None:
                heap.push((expire_at, key))
        self._ttl_heap = heap

    # ================================================================
    # String 명령
    # ================================================================
    def set(self, key, value):
        """key에 value 저장. 덮어쓰면 TTL 초기화. 초과 시 LRU 제거. 단일 엔트리 초과 시 OOM."""
        new_size = entry_size(key, value)
        if self.maxmemory > UNLIMITED and new_size > self.maxmemory:
            raise OutOfMemoryError()  # 상태를 바꾸기 전에 검사 → 실패 시 아무 변화 없음

        entry = self._get_alive(key)  # 만료된 기존 키는 여기서 먼저 지워진다
        if entry is None:
            node = self._lru.insert_front(key)
            self._data.put(key, _Entry(value, node))
        else:
            self.used_memory -= entry_size(key, entry.value)
            entry.value = value
            entry.expire_at = None  # 덮어쓰기 → TTL 초기화
            self._lru.move_to_front(entry.lru_node)
        self.used_memory += new_size
        self._evict_if_needed()

    def get(self, key):
        """값을 반환한다. 없거나 만료면 None. 반환에 성공한 경우에만 LRU를 갱신한다."""
        entry = self._get_alive(key)
        if entry is None:
            return None
        self._lru.move_to_front(entry.lru_node)
        return entry.value

    def delete(self, key):
        """삭제했으면 True, 없거나 이미 만료됐으면 False."""
        if self._get_alive(key) is None:
            return False
        return self._delete(key)

    def exists(self, key):
        """살아 있는 키인지. LRU는 갱신하지 않는다."""
        return self._get_alive(key) is not None

    def dbsize(self):
        """현재 키 개수."""
        return self._data.size()

    def keys(self):
        """살아 있는 모든 키 목록(순서 보장 없음)."""
        return [key for key in self._data.keys() if self._get_alive(key) is not None]

    # ================================================================
    # TTL 명령
    # ================================================================
    def expire(self, key, seconds):
        """만료 시간을 설정하면 True, 키가 없으면 False. seconds <= 0 이면 즉시 삭제."""
        entry = self._get_alive(key)
        if entry is None:
            return False
        if seconds <= 0:
            self._delete(key)
            return True
        entry.expire_at = self._clock() + seconds
        self._ttl_heap.push((entry.expire_at, key))
        self._compact_heap_if_needed()
        return True

    def ttl(self, key):
        """남은 초(버림). 키 없음 -2, 만료 없음 -1."""
        entry = self._get_alive(key)
        if entry is None:
            return TTL_KEY_MISSING
        if entry.expire_at is None:
            return TTL_NO_EXPIRE
        return int(entry.expire_at - self._clock())

    # ================================================================
    # 메모리 명령
    # ================================================================
    def set_maxmemory(self, maxmemory):
        """maxmemory 설정(0 = 무제한). 현재 사용량보다 낮추면 즉시 LRU 제거로 맞춘다."""
        if maxmemory < 0:
            raise ValueError("maxmemory must be >= 0")
        self.maxmemory = maxmemory
        self._evict_if_needed()

    def memory_info(self):
        """(used_memory, maxmemory, evicted_keys)."""
        return self.used_memory, self.maxmemory, self.evicted_keys

    def ttl_heap_size(self):
        """TTL 힙에 남은 기록 수(낡은 기록 포함). 테스트·시연용."""
        return self._ttl_heap.size()

    def lru_order(self):
        """LRU 순서(최근 → 오래됨) 키 목록. 테스트·시연용."""
        return self._lru.to_list()
