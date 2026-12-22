"""보너스 과제 1~5 시연.

    python3 demo/bonus_demo.py

1) 동적 배열의 2배 확장, 2) 스택/큐/덱, 3) 이진 트리 순회 + 힙을 트리로 보기,
4) BST 삽입/탐색/삭제/정렬, 5) Pub/Sub 명령을 차례로 보여 준다.
"""

import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from mini_redis.binary_tree import BinaryTree  # noqa: E402
from mini_redis.bst import BinarySearchTree  # noqa: E402
from mini_redis.deque import Deque, Queue, Stack  # noqa: E402
from mini_redis.dynamic_array import DynamicArray  # noqa: E402
from mini_redis.min_heap import MinHeap  # noqa: E402
from mini_redis.pubsub import PubSub, Subscriber  # noqa: E402
from mini_redis.repl import PROMPT, handle_line  # noqa: E402
from mini_redis.store import MiniRedis  # noqa: E402


def title(text):
    print("\n" + "=" * 60)
    print(" " + text)
    print("=" * 60)


def demo_dynamic_array():
    title("보너스 1. 동적 배열: 가득 차면 capacity 2배")
    arr = DynamicArray(capacity=1)
    for n in range(1, 10):
        before = arr.capacity()
        arr.append(n)
        grown = "  ← 확장 {} → {}".format(before, arr.capacity()) if arr.capacity() != before else ""
        print("append({})  length={} capacity={}{}".format(n, len(arr), arr.capacity(), grown))
    arr.set(0, 100)
    print("set(0, 100) → get(0) = {}".format(arr.get(0)))
    print("remove(1) = {} → {}".format(arr.remove(1), arr.to_list()))


def demo_stack_queue_deque():
    title("보너스 2. 스택(LIFO) / 큐(FIFO) / 덱(양방향)")
    stack, queue = Stack(), Queue()
    for n in (1, 2, 3):
        stack.push(n)
        queue.enqueue(n)
    print("push/enqueue 1, 2, 3")
    print("Stack pop    → {}".format([stack.pop() for _ in range(3)]))
    print("Queue dequeue→ {}".format([queue.dequeue() for _ in range(3)]))
    dq = Deque()
    dq.push_back("b")
    dq.push_front("a")
    dq.push_back("c")
    print("Deque {}  pop_front={} pop_back={}".format(dq.to_list(), dq.pop_front(), dq.pop_back()))


def demo_binary_tree():
    title("보너스 3. 이진 트리 순회 + 힙 배열을 완전 이진 트리로 보기")
    heap = MinHeap()
    for n in (9, 4, 7, 1, 8, 2, 6):
        heap.push(n)
    items = heap.to_list()
    tree = BinaryTree.from_array(items)
    print("MinHeap 내부 배열: {}  (부모 i → 자식 2i+1, 2i+2)".format(items))
    print(tree.render())
    print("전위  : {}".format(tree.preorder()))
    print("중위  : {}".format(tree.inorder()))
    print("후위  : {}".format(tree.postorder()))
    print("레벨  : {}  ← 힙 배열 순서와 같다".format(tree.level_order()))


def demo_bst():
    title("보너스 4. 이진 탐색 트리: 중위 순회 = 정렬")
    bst = BinarySearchTree()
    for key in ("user:5", "user:2", "user:8", "user:1", "user:3", "user:9"):
        bst.insert(key)
    print("insert 후 중위 순회: {}".format(bst.inorder()))
    print("search('user:3') = {}, search('user:7') = {}".format(bst.search("user:3"), bst.search("user:7")))
    bst.delete("user:5")
    print("delete('user:5') (자식 둘, 후속자로 대체) → {}".format(bst.inorder()))
    print("min = {}, max = {}".format(bst.min(), bst.max()))


def demo_pubsub():
    title("보너스 5. Pub/Sub (Mini Redis 명령)")
    db = MiniRedis()
    for line in (
        "PUBLISH news hello",
        "SUBSCRIBE news sports",
        'PUBLISH news "breaking news"',
        "PUBLISH sports goal",
        "PUBLISH weather sunny",
        "UNSUBSCRIBE news",
        "PUBLISH news ignored",
        "DBSIZE",
    ):
        print(PROMPT + line)
        print(handle_line(db, line))


def demo_pubsub_many():
    """CLI는 한 번에 한 명만 쓰므로, 여러 구독자는 허브(PubSub)를 직접 불러 보여 준다."""
    title("보너스 5 보충. 구독자가 두 명일 때 (PubSub 직접 호출)")
    hub, user_a, user_b = PubSub(), Subscriber("user_a"), Subscriber("user_b")

    def show(call, result):
        print("{:<42} → {}".format(call, result))

    show("subscribe(user_a, 'news')", hub.subscribe(user_a, "news"))
    show("subscribe(user_b, 'news')", hub.subscribe(user_b, "news"))
    show("subscribe(user_b, 'sports')", hub.subscribe(user_b, "sports"))
    show("publish('news', 'breaking news')", hub.publish("news", "breaking news"))
    show("publish('sports', 'goal')", hub.publish("sports", "goal"))
    show("user_a.drain()", user_a.drain())
    show("user_b.drain()", user_b.drain())
    show("unsubscribe(user_a, 'news')", hub.unsubscribe(user_a, "news"))
    show("publish('news', 'update')", hub.publish("news", "update"))


def main():
    demo_dynamic_array()
    demo_stack_queue_deque()
    demo_binary_tree()
    demo_bst()
    demo_pubsub()
    demo_pubsub_many()


if __name__ == "__main__":
    main()
