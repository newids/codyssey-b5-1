"""배열 기반 최소 힙 (Min Heap).

완전 이진 트리를 배열로 표현한다.
    부모 = (i - 1) // 2,  왼쪽 자식 = 2i + 1,  오른쪽 자식 = 2i + 2
루트(0번)가 항상 최솟값이므로 "가장 빨리 만료될 키"를 O(1)로 확인할 수 있다.
TTL 관리에서는 (expire_at, key) 튜플을 넣는다. 튜플은 첫 원소(만료 시각)부터 비교된다.
내부 저장소는 직접 구현한 동적 배열(dynamic_array.py, 가득 차면 2배 확장)이다.
"""

from mini_redis.dynamic_array import DynamicArray


class MinHeap:
    """push/pop O(log n), peek/size O(1)인 최소 힙."""

    def __init__(self):
        self._items = DynamicArray()  # 힙 저장소(동적 배열)

    def push(self, item):
        """맨 끝에 넣고 부모보다 작으면 위로 올린다."""
        self._items.append(item)
        self._heapify_up(len(self._items) - 1)

    def pop(self):
        """최솟값(루트)을 꺼내 반환한다. 비어 있으면 None.

        마지막 원소를 루트로 올린 뒤 자식보다 크면 아래로 내린다.
        """
        if len(self._items) == 0:
            return None
        last = self._items.pop()
        if len(self._items) == 0:
            return last
        top = self._items[0]
        self._items[0] = last
        self._heapify_down(0)
        return top

    def peek(self):
        """최솟값을 꺼내지 않고 본다. 비어 있으면 None."""
        return self._items[0] if len(self._items) else None

    def size(self):
        """원소 개수."""
        return len(self._items)

    def __len__(self):
        return len(self._items)

    def to_list(self):
        """내부 배열 순서 그대로의 복사본(완전 이진 트리 시각화·테스트용)."""
        return self._items.to_list()

    def _swap(self, i, j):
        self._items[i], self._items[j] = self._items[j], self._items[i]

    def _heapify_up(self, i):
        """i번 원소가 부모보다 작으면 자리를 바꾸며 루트 방향으로 올린다."""
        while i > 0:
            parent = (i - 1) // 2
            if self._items[i] < self._items[parent]:
                self._swap(i, parent)
                i = parent
            else:
                break

    def _heapify_down(self, i):
        """i번 원소가 더 작은 자식보다 크면 자리를 바꾸며 잎 방향으로 내린다."""
        n = len(self._items)
        while True:
            smallest = i
            left = 2 * i + 1
            right = 2 * i + 2
            if left < n and self._items[left] < self._items[smallest]:
                smallest = left
            if right < n and self._items[right] < self._items[smallest]:
                smallest = right
            if smallest == i:
                break
            self._swap(i, smallest)
            i = smallest
