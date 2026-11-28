"""덱 / 스택 / 큐 — 보너스 2.

세 구조 모두 이중 연결 리스트(linked_list.py) 위에 얹는다.
양 끝 삽입·삭제가 모두 O(1)이므로 덱 하나로 스택(한쪽 끝만)과 큐(한쪽 넣고 반대쪽 빼기)를 다 만들 수 있다.

    Deque : push_front / push_back / pop_front / pop_back   (양방향)
    Stack : push / pop / peek                              (LIFO, 뒤쪽 끝만 사용)
    Queue : enqueue / dequeue / peek                       (FIFO, 뒤로 넣고 앞에서 꺼냄)

Pub/Sub(pubsub.py)의 구독자별 메시지 버퍼가 Queue를 쓴다.
"""

from mini_redis.linked_list import DoublyLinkedList


class Deque:
    """양쪽 끝에서 O(1)로 넣고 뺄 수 있는 덱. 비어 있을 때 꺼내면 IndexError."""

    def __init__(self):
        self._list = DoublyLinkedList()

    def _require_items(self, op):
        if len(self._list) == 0:
            raise IndexError("{} from empty {}".format(op, type(self).__name__))

    def push_front(self, value):
        self._list.insert_front(value)

    def push_back(self, value):
        self._list.insert_back(value)

    def pop_front(self):
        self._require_items("pop")
        return self._list.remove_front()

    def pop_back(self):
        self._require_items("pop")
        return self._list.remove_back()

    def peek_front(self):
        self._require_items("peek")
        return self._list.peek_front()

    def peek_back(self):
        self._require_items("peek")
        return self._list.peek_back()

    def is_empty(self):
        return len(self._list) == 0

    def size(self):
        return len(self._list)

    def to_list(self):
        """앞에서 뒤 순서의 원소 목록."""
        return self._list.to_list()

    def __len__(self):
        return len(self._list)


class Stack:
    """LIFO 스택. 덱의 뒤쪽 끝만 쓴다."""

    def __init__(self):
        self._deque = Deque()

    def push(self, value):
        self._deque.push_back(value)

    def pop(self):
        return self._deque.pop_back()

    def peek(self):
        return self._deque.peek_back()

    def is_empty(self):
        return self._deque.is_empty()

    def size(self):
        return self._deque.size()

    def __len__(self):
        return self._deque.size()


class Queue:
    """FIFO 큐. 뒤로 넣고 앞에서 꺼낸다."""

    def __init__(self):
        self._deque = Deque()

    def enqueue(self, value):
        self._deque.push_back(value)

    def dequeue(self):
        return self._deque.pop_front()

    def peek(self):
        return self._deque.peek_front()

    def is_empty(self):
        return self._deque.is_empty()

    def size(self):
        return self._deque.size()

    def __len__(self):
        return self._deque.size()
