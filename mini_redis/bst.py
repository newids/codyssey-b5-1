"""이진 탐색 트리 (Binary Search Tree) — 보너스 4.

규칙: 모든 노드에서 "왼쪽 서브트리 < 노드 < 오른쪽 서브트리".
그래서 중위 순회(왼→루트→오)를 하면 키가 오름차순으로 나온다.
탐색/삽입/삭제는 트리 높이 h에 비례한다: 균형이면 O(log n), 한쪽으로 치우치면 O(n).

삭제 3가지 경우
    1) 자식 없음  : 그냥 떼어 낸다.
    2) 자식 하나  : 그 자식을 부모 자리에 올린다.
    3) 자식 둘    : 오른쪽 서브트리의 최솟값(중위 후속자)을 이 자리에 복사하고, 후속자를 지운다.
중복 키는 저장하지 않는다(Redis 키처럼 유일).
"""

from mini_redis.deque import Stack


class BSTNode:
    """키(key)와 왼쪽/오른쪽 자식을 가진 BST 노드."""

    __slots__ = ("key", "left", "right")

    def __init__(self, key):
        self.key = key
        self.left = None
        self.right = None


class BinarySearchTree:
    """삽입/탐색/삭제/중위 순회를 지원하는 BST. 재귀 대신 반복문을 써서 깊은 트리에도 안전하다."""

    def __init__(self):
        self.root = None
        self._size = 0

    def insert(self, key):
        """key를 넣는다. 새로 들어가면 True, 이미 있으면 False."""
        if self.root is None:
            self.root = BSTNode(key)
            self._size += 1
            return True
        node = self.root
        while True:
            if key == node.key:
                return False
            side = "left" if key < node.key else "right"
            child = getattr(node, side)
            if child is None:
                setattr(node, side, BSTNode(key))
                self._size += 1
                return True
            node = child

    def search(self, key):
        """key가 있으면 True. 비교 결과에 따라 왼쪽/오른쪽 한쪽으로만 내려간다."""
        node = self.root
        while node is not None:
            if key == node.key:
                return True
            node = node.left if key < node.key else node.right
        return False

    def contains(self, key):
        return self.search(key)

    def delete(self, key):
        """key를 지우고 True. 없으면 False."""
        parent, node = None, self.root
        while node is not None and node.key != key:
            parent = node
            node = node.left if key < node.key else node.right
        if node is None:
            return False

        if node.left is not None and node.right is not None:
            # 경우 3: 중위 후속자(오른쪽 서브트리 최솟값)를 찾아 키를 복사, 후속자 노드를 대신 지운다
            succ_parent, succ = node, node.right
            while succ.left is not None:
                succ_parent, succ = succ, succ.left
            node.key = succ.key
            parent, node = succ_parent, succ

        # 이제 node의 자식은 최대 1개 (경우 1, 2)
        child = node.left if node.left is not None else node.right
        if parent is None:
            self.root = child
        elif parent.left is node:
            parent.left = child
        else:
            parent.right = child
        self._size -= 1
        return True

    def inorder(self):
        """중위 순회 결과 = 오름차순 정렬된 키 목록."""
        result = []
        stack = Stack()
        node = self.root
        while node is not None or not stack.is_empty():
            while node is not None:
                stack.push(node)
                node = node.left
            node = stack.pop()
            result.append(node.key)
            node = node.right
        return result

    def min(self):
        """가장 작은 키(가장 왼쪽). 비어 있으면 None."""
        node = self.root
        if node is None:
            return None
        while node.left is not None:
            node = node.left
        return node.key

    def max(self):
        """가장 큰 키(가장 오른쪽). 비어 있으면 None."""
        node = self.root
        if node is None:
            return None
        while node.right is not None:
            node = node.right
        return node.key

    def size(self):
        return self._size

    def __len__(self):
        return self._size
