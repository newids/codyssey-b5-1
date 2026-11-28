import unittest

from mini_redis.binary_tree import BinaryTree, TreeNode


def sample_tree():
    #        1
    #      /   \
    #     2     3
    #    / \     \
    #   4   5     6
    root = TreeNode(1, TreeNode(2, TreeNode(4), TreeNode(5)), TreeNode(3, None, TreeNode(6)))
    return BinaryTree(root)


class TestTraversals(unittest.TestCase):
    def test_preorder(self):
        self.assertEqual(sample_tree().preorder(), [1, 2, 4, 5, 3, 6])

    def test_inorder(self):
        self.assertEqual(sample_tree().inorder(), [4, 2, 5, 1, 3, 6])

    def test_postorder(self):
        self.assertEqual(sample_tree().postorder(), [4, 5, 2, 6, 3, 1])

    def test_level_order(self):
        self.assertEqual(sample_tree().level_order(), [1, 2, 3, 4, 5, 6])

    def test_empty_tree(self):
        tree = BinaryTree()
        self.assertEqual(tree.preorder(), [])
        self.assertEqual(tree.inorder(), [])
        self.assertEqual(tree.postorder(), [])
        self.assertEqual(tree.level_order(), [])
        self.assertEqual(tree.height(), 0)
        self.assertEqual(tree.size(), 0)

    def test_height_and_size(self):
        tree = sample_tree()
        self.assertEqual(tree.height(), 3)
        self.assertEqual(tree.size(), 6)


class TestFromArray(unittest.TestCase):
    def test_array_becomes_complete_binary_tree(self):
        # 힙 배열 [1, 3, 2, 7, 4] → 부모 i, 자식 2i+1 / 2i+2
        tree = BinaryTree.from_array([1, 3, 2, 7, 4])
        self.assertEqual(tree.root.value, 1)
        self.assertEqual(tree.root.left.value, 3)
        self.assertEqual(tree.root.right.value, 2)
        self.assertEqual(tree.root.left.left.value, 7)
        self.assertEqual(tree.root.left.right.value, 4)
        self.assertEqual(tree.level_order(), [1, 3, 2, 7, 4])

    def test_empty_array(self):
        self.assertIsNone(BinaryTree.from_array([]).root)

    def test_render_shows_levels(self):
        text = BinaryTree.from_array([1, 3, 2]).render()
        self.assertIn("1", text)
        self.assertEqual(text.splitlines()[0].strip(), "1")



class TestHeapAsCompleteBinaryTree(unittest.TestCase):
    def test_every_parent_is_smaller_than_children(self):
        from mini_redis.min_heap import MinHeap

        heap = MinHeap()
        for n in (9, 4, 7, 1, 8, 2, 6, 3, 5):
            heap.push(n)
        tree = BinaryTree.from_array(heap.to_list())
        self.assertEqual(tree.level_order(), heap.to_list())
        self.assertEqual(tree.root.value, 1)
        stack = [tree.root]
        while stack:
            node = stack.pop()
            for child in (node.left, node.right):
                if child is not None:
                    self.assertLessEqual(node.value, child.value)
                    stack.append(child)


if __name__ == "__main__":
    unittest.main()
