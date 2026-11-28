"""체이닝 방식 해시맵 (Hash Map with Separate Chaining).

- 해시 함수: 직접 구현한 32비트 FNV-1a (파이썬 내장 hash() 미사용)
- 충돌 해결: 버킷마다 이중 연결 리스트(linked_list.py 재사용)를 두는 체이닝
- 확장: size / capacity > 0.75 가 되면 버킷 수를 2배로 늘리고 전부 다시 배치(rehash)

dict/set/collections를 쓰지 않는다. 버킷 테이블은 직접 구현한 동적 배열(dynamic_array.py)이다.
"""

from mini_redis.dynamic_array import DynamicArray
from mini_redis.linked_list import DoublyLinkedList

FNV_OFFSET_BASIS = 2166136261
FNV_PRIME = 16777619
MASK_32 = 0xFFFFFFFF

INITIAL_CAPACITY = 8
MAX_LOAD_FACTOR = 0.75
GROWTH_FACTOR = 2


def fnv1a_hash(key):
    """문자열 key를 32비트 정수로 바꾼다 (FNV-1a).

    1) key를 UTF-8 바이트 열로 바꾼다 (한글 등 다국어 키도 처리).
    2) h = offset basis 에서 시작해 바이트마다 h ^= byte, h = (h * prime) & 0xFFFFFFFF.
    XOR로 바이트를 섞고 소수 곱으로 비트를 퍼뜨려, 한 글자만 달라도 결과가 크게 달라진다.
    같은 입력은 실행할 때마다 항상 같은 값이 나온다(결정적).
    """
    if not isinstance(key, str):
        raise TypeError("HashMap key must be str, got {}".format(type(key).__name__))
    h = FNV_OFFSET_BASIS
    for byte in key.encode("utf-8"):
        h ^= byte
        h = (h * FNV_PRIME) & MASK_32
    return h


class _Pair:
    """버킷(연결 리스트) 노드에 담기는 (key, value) 한 쌍."""

    __slots__ = ("key", "value")

    def __init__(self, key, value):
        self.key = key
        self.value = value


class HashMap:
    """문자열 키를 받는 체이닝 해시맵. put/get/remove/contains 평균 O(1)."""

    def __init__(self, capacity=INITIAL_CAPACITY):
        if capacity < 1:
            raise ValueError("capacity must be >= 1")
        self._capacity = capacity
        self._buckets = DynamicArray.filled(capacity)  # 칸마다 None 또는 DoublyLinkedList
        self._size = 0

    # ---- 내부 -----------------------------------------------------------
    def _index(self, key):
        """해시값을 버킷 수로 나눈 나머지가 버킷 인덱스."""
        return fnv1a_hash(key) % self._capacity

    def _find_node(self, key):
        """key가 담긴 버킷 노드를 찾는다. 해당 버킷의 체인만 훑으며 키를 직접 비교한다."""
        bucket = self._buckets[self._index(key)]
        if bucket is None:
            return None
        for node in bucket.iter_nodes():
            if node.data.key == key:
                return node
        return None

    def _resize(self, new_capacity):
        """버킷 배열을 new_capacity로 바꾸고 모든 쌍을 새 인덱스로 다시 넣는다(rehash).

        버킷 수가 바뀌면 hash % capacity 결과도 바뀌므로 옮기지 않으면 키를 못 찾는다.
        """
        old_buckets = self._buckets
        self._capacity = new_capacity
        self._buckets = DynamicArray.filled(new_capacity)
        for bucket in old_buckets:
            if bucket is None:
                continue
            for node in bucket.iter_nodes():
                self._insert_new(node.data.key, node.data.value)

    def _insert_new(self, key, value):
        """key가 없다고 확정된 상태에서 체인 뒤에 붙인다(크기 변경·확장 검사 없음)."""
        idx = self._index(key)
        if self._buckets[idx] is None:
            self._buckets[idx] = DoublyLinkedList()
        self._buckets[idx].insert_back(_Pair(key, value))

    # ---- 공개 API -------------------------------------------------------
    def put(self, key, value):
        """key에 value를 저장한다. 이미 있으면 값만 교체(size 유지)."""
        node = self._find_node(key)
        if node is not None:
            node.data.value = value
            return
        self._insert_new(key, value)
        self._size += 1
        if self._size / self._capacity > MAX_LOAD_FACTOR:
            self._resize(self._capacity * GROWTH_FACTOR)

    def get(self, key, default=None):
        """key의 값을 반환한다. 없으면 default."""
        node = self._find_node(key)
        return default if node is None else node.data.value

    def remove(self, key):
        """key를 지우고 True. 없으면 False. 찾은 노드는 remove_node로 O(1) 삭제."""
        idx = self._index(key)
        bucket = self._buckets[idx]
        if bucket is None:
            return False
        for node in bucket.iter_nodes():
            if node.data.key == key:
                bucket.remove_node(node)
                if len(bucket) == 0:
                    self._buckets[idx] = None
                self._size -= 1
                return True
        return False

    def contains(self, key):
        """key 존재 여부."""
        return self._find_node(key) is not None

    def keys(self):
        """모든 키 목록(버킷 순서, 정렬 보장 없음)."""
        result = []
        for bucket in self._buckets:
            if bucket is None:
                continue
            for node in bucket.iter_nodes():
                result.append(node.data.key)
        return result

    def size(self):
        """저장된 키 개수."""
        return self._size

    def capacity(self):
        """현재 버킷 수(테스트·설명용)."""
        return self._capacity

    def load_factor(self):
        """현재 로드 팩터 = size / capacity."""
        return self._size / self._capacity

    def __len__(self):
        return self._size
