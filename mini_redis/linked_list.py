"""이중 연결 리스트 (Doubly Linked List).

head/tail 센티넬(더미) 노드를 두어 "빈 리스트", "첫/끝 노드" 같은 예외 분기를 없앴다.
모든 삽입/삭제/이동은 포인터 몇 개만 바꾸므로 O(1)이다.

쓰임새
- LRU 순서 관리: 앞(front) = 가장 최근 사용, 뒤(back) = 가장 오래 사용되지 않음
- 해시맵 체이닝 버킷
"""


class Node:
    """리스트의 한 칸. 앞 노드(prev), 뒤 노드(next), 저장 값(data)을 가진다."""

    __slots__ = ("prev", "next", "data")

    def __init__(self, data=None):
        self.prev = None
        self.next = None
        self.data = data


class DoublyLinkedList:
    """head/tail 센티넬을 사용하는 이중 연결 리스트. 모든 삽입/삭제/이동 연산이 O(1)."""

    def __init__(self):
        self._head = Node()  # 센티넬: 데이터 없음, 항상 맨 앞
        self._tail = Node()  # 센티넬: 데이터 없음, 항상 맨 뒤
        self._head.next = self._tail
        self._tail.prev = self._head
        self._size = 0

    # ---- 내부 공통 연산 -------------------------------------------------
    def _link_after(self, prev, node):
        """prev 바로 뒤에 node를 끼워 넣는다. O(1)."""
        nxt = prev.next
        node.prev = prev
        node.next = nxt
        prev.next = node
        nxt.prev = node
        self._size += 1
        return node

    # ---- 삽입 -----------------------------------------------------------
    def insert_front(self, data):
        """맨 앞에 data를 넣고 새 노드를 반환한다(호출자가 노드 위치를 기억할 수 있도록)."""
        return self._link_after(self._head, Node(data))

    def insert_back(self, data):
        """맨 뒤에 data를 넣고 새 노드를 반환한다."""
        return self._link_after(self._tail.prev, Node(data))

    # ---- 삭제 -----------------------------------------------------------
    def remove_node(self, node):
        """노드 참조만 있으면 앞뒤 포인터를 이어 붙여 O(1)로 떼어 내고 data를 반환한다."""
        node.prev.next = node.next
        node.next.prev = node.prev
        node.prev = None
        node.next = None
        self._size -= 1
        return node.data

    def remove_front(self):
        """맨 앞 노드를 떼어 data를 반환한다. 비어 있으면 None."""
        if self._size == 0:
            return None
        return self.remove_node(self._head.next)

    def remove_back(self):
        """맨 뒤 노드를 떼어 data를 반환한다. 비어 있으면 None."""
        if self._size == 0:
            return None
        return self.remove_node(self._tail.prev)

    # ---- 이동/조회 ------------------------------------------------------
    def move_to_front(self, node):
        """리스트 안의 node를 맨 앞으로 옮긴다(LRU 갱신). O(1)."""
        self.remove_node(node)
        self._link_after(self._head, node)

    def peek_front(self):
        """맨 앞 data(가장 최근). 비어 있으면 None."""
        return None if self._size == 0 else self._head.next.data

    def peek_back(self):
        """맨 뒤 data(LRU에서 가장 오래된 것). 비어 있으면 None."""
        return None if self._size == 0 else self._tail.prev.data

    def iter_nodes(self):
        """앞에서 뒤로 노드를 하나씩 돌려준다. 순회 중 현재 노드를 지워도 안전하다."""
        node = self._head.next
        while node is not self._tail:
            nxt = node.next
            yield node
            node = nxt

    def to_list(self):
        """앞에서 뒤 순서의 data 목록(디버깅/테스트용)."""
        return [node.data for node in self.iter_nodes()]

    def size(self):
        """노드 개수."""
        return self._size

    def __len__(self):
        return self._size
