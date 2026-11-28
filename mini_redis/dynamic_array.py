"""동적 배열 (Dynamic Array) — 보너스 1.

파이썬 list를 "고정 길이 저장소"([None] * capacity)로만 쓰고, 크기 관리는 직접 한다.
- 꽉 찬 상태에서 append하면 capacity를 2배로 늘린 새 저장소를 만들고 원소를 복사한다.
- 복사는 가끔(2배씩)만 일어나므로 append는 분할 상환(amortized) O(1)이다.
    n번 append 동안 복사 횟수 합 = 1 + 2 + 4 + ... + n < 2n  →  1회당 평균 O(1)

쓰임새: MinHeap 내부 저장소, HashMap 버킷 테이블.
"""

DEFAULT_CAPACITY = 4
GROWTH_FACTOR = 2


class DynamicArray:
    """append/get/set/remove/pop을 지원하고 가득 차면 capacity를 2배로 늘리는 배열."""

    def __init__(self, capacity=DEFAULT_CAPACITY):
        if capacity < 1:
            raise ValueError("capacity must be >= 1")
        self._capacity = capacity
        self._storage = [None] * capacity  # 고정 길이 저장소
        self._length = 0

    @classmethod
    def filled(cls, length, value=None):
        """길이 length, 모든 칸이 value인 배열 (해시맵 버킷 테이블용)."""
        arr = cls(capacity=max(length, 1))
        for _ in range(length):
            arr.append(value)
        return arr

    # ---- 내부 -----------------------------------------------------------
    def _check_index(self, index):
        if not 0 <= index < self._length:
            raise IndexError("index {} out of range (length {})".format(index, self._length))

    def _grow(self):
        """capacity를 2배로 늘린 새 저장소로 원소를 옮긴다. O(n)이지만 드물게 일어난다."""
        new_capacity = self._capacity * GROWTH_FACTOR
        new_storage = [None] * new_capacity
        for i in range(self._length):
            new_storage[i] = self._storage[i]
        self._storage = new_storage
        self._capacity = new_capacity

    # ---- 공개 API -------------------------------------------------------
    def append(self, value):
        """맨 뒤에 추가. 가득 찼으면 먼저 2배 확장. 분할 상환 O(1)."""
        if self._length == self._capacity:
            self._grow()
        self._storage[self._length] = value
        self._length += 1

    def get(self, index):
        """index번 원소. O(1)."""
        self._check_index(index)
        return self._storage[index]

    def set(self, index, value):
        """index번 원소를 value로 교체. O(1)."""
        self._check_index(index)
        self._storage[index] = value

    def remove(self, index):
        """index번 원소를 지우고 반환한다. 뒤 원소들을 한 칸씩 당기므로 O(n)."""
        self._check_index(index)
        removed = self._storage[index]
        for i in range(index, self._length - 1):
            self._storage[i] = self._storage[i + 1]
        self._length -= 1
        self._storage[self._length] = None  # 참조 해제
        return removed

    def pop(self):
        """맨 뒤 원소를 지우고 반환한다. O(1). 비어 있으면 IndexError."""
        if self._length == 0:
            raise IndexError("pop from empty DynamicArray")
        self._length -= 1
        value = self._storage[self._length]
        self._storage[self._length] = None
        return value

    def capacity(self):
        """현재 저장소 크기(설명·테스트용)."""
        return self._capacity

    def to_list(self):
        """앞에서부터의 원소 목록 복사본."""
        return [self._storage[i] for i in range(self._length)]

    def __len__(self):
        return self._length

    def __getitem__(self, index):
        return self.get(index)

    def __setitem__(self, index, value):
        self.set(index, value)

    def __iter__(self):
        for i in range(self._length):
            yield self._storage[i]
