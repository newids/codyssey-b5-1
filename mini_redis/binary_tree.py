"""이진 트리와 순회 알고리즘 — 보너스 3.

- 깊이 우선(DFS) 순회 3종: 전위(루트→왼→오), 중위(왼→루트→오), 후위(왼→오→루트)
  재귀 대신 스택(deque.py)으로 구현해 깊은 트리에서도 재귀 한도에 걸리지 않는다.
- 너비 우선(BFS) 레벨 순회: 큐(deque.py)에 자식을 넣으며 위층부터 차례로 방문한다.
- from_array: 배열 인덱스 i의 자식을 2i+1, 2i+2로 연결해 완전 이진 트리를 만든다.
  힙(min_heap.py)이 "완전 이진 트리를 배열로 표현한 것"이라는 점을 눈으로 확인할 수 있다.
"""

from mini_redis.deque import Queue, Stack


class TreeNode:
    """값(value)과 왼쪽/오른쪽 자식을 가진 이진 트리 노드."""

    __slots__ = ("value", "left", "right")

    def __init__(self, value, left=None, right=None):
        self.value = value
        self.left = left
        self.right = right


class BinaryTree:
    """루트 노드 하나로 표현되는 이진 트리와 순회 메서드 모음."""

    def __init__(self, root=None):
        self.root = root

    @classmethod
    def from_array(cls, items):
        """배열을 완전 이진 트리로 바꾼다. 부모 i → 왼쪽 2i+1, 오른쪽 2i+2."""
        n = len(items)
        if n == 0:
            return cls()
        nodes = [TreeNode(item) for item in items]
        for i in range(n):
            left, right = 2 * i + 1, 2 * i + 2
            if left < n:
                nodes[i].left = nodes[left]
            if right < n:
                nodes[i].right = nodes[right]
        return cls(nodes[0])

    # ---- 깊이 우선 순회 (스택) --------------------------------------------
    def preorder(self):
        """전위: 루트 → 왼쪽 → 오른쪽. 오른쪽을 먼저 쌓아야 왼쪽이 먼저 나온다."""
        result = []
        stack = Stack()
        if self.root is not None:
            stack.push(self.root)
        while not stack.is_empty():
            node = stack.pop()
            result.append(node.value)
            if node.right is not None:
                stack.push(node.right)
            if node.left is not None:
                stack.push(node.left)
        return result

    def inorder(self):
        """중위: 왼쪽 → 루트 → 오른쪽. 왼쪽 끝까지 내려가며 쌓고, 꺼낼 때 방문 후 오른쪽으로."""
        result = []
        stack = Stack()
        node = self.root
        while node is not None or not stack.is_empty():
            while node is not None:
                stack.push(node)
                node = node.left
            node = stack.pop()
            result.append(node.value)
            node = node.right
        return result

    def postorder(self):
        """후위: 왼쪽 → 오른쪽 → 루트.

        "루트 → 오른쪽 → 왼쪽" 순서로 방문한 기록을 뒤집으면 후위 순서가 된다(스택 2개).
        """
        reversed_order = Stack()
        stack = Stack()
        if self.root is not None:
            stack.push(self.root)
        while not stack.is_empty():
            node = stack.pop()
            reversed_order.push(node.value)
            if node.left is not None:
                stack.push(node.left)
            if node.right is not None:
                stack.push(node.right)
        result = []
        while not reversed_order.is_empty():
            result.append(reversed_order.pop())
        return result

    # ---- 너비 우선 순회 (큐) ----------------------------------------------
    def level_order(self):
        """레벨 순회: 위층부터, 같은 층은 왼쪽부터. 힙 배열 순서와 같다."""
        return [value for _, value in self._levels()]

    def _levels(self):
        """(깊이, 값)을 레벨 순서로 돌려준다."""
        result = []
        queue = Queue()
        if self.root is not None:
            queue.enqueue((0, self.root))
        while not queue.is_empty():
            depth, node = queue.dequeue()
            result.append((depth, node.value))
            if node.left is not None:
                queue.enqueue((depth + 1, node.left))
            if node.right is not None:
                queue.enqueue((depth + 1, node.right))
        return result

    # ---- 기타 ------------------------------------------------------------
    def height(self):
        """층 수. 빈 트리는 0."""
        levels = self._levels()
        return levels[-1][0] + 1 if levels else 0

    def size(self):
        """노드 개수."""
        return len(self._levels())

    def render(self):
        """층별로 한 줄씩 값을 출력하는 간단한 텍스트 그림(시연용)."""
        lines = []
        current_depth = -1
        for depth, value in self._levels():
            if depth != current_depth:
                lines.append([])
                current_depth = depth
            lines[-1].append(str(value))
        width = len("   ".join(lines[-1])) if lines else 0
        return "\n".join("   ".join(row).center(width) for row in lines)
