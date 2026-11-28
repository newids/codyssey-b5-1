import random
import unittest

from mini_redis.bst import BinarySearchTree


def build(values):
    bst = BinarySearchTree()
    for v in values:
        bst.insert(v)
    return bst


class TestBST(unittest.TestCase):
    def test_inorder_is_sorted(self):
        bst = build([50, 30, 70, 20, 40, 60, 80])
        self.assertEqual(bst.inorder(), [20, 30, 40, 50, 60, 70, 80])

    def test_search(self):
        bst = build([50, 30, 70])
        self.assertTrue(bst.search(30))
        self.assertFalse(bst.search(99))
        self.assertTrue(bst.contains(70))

    def test_duplicate_insert_ignored(self):
        bst = build([5, 5, 5])
        self.assertEqual(bst.size(), 1)
        self.assertEqual(bst.inorder(), [5])

    def test_insert_returns_whether_added(self):
        bst = BinarySearchTree()
        self.assertTrue(bst.insert(1))
        self.assertFalse(bst.insert(1))

    def test_delete_leaf(self):
        bst = build([50, 30, 70, 20])
        self.assertTrue(bst.delete(20))
        self.assertEqual(bst.inorder(), [30, 50, 70])

    def test_delete_node_with_one_child(self):
        bst = build([50, 30, 20])
        self.assertTrue(bst.delete(30))
        self.assertEqual(bst.inorder(), [20, 50])

    def test_delete_node_with_two_children_uses_successor(self):
        bst = build([50, 30, 70, 60, 80, 65])
        self.assertTrue(bst.delete(50))
        self.assertEqual(bst.inorder(), [30, 60, 65, 70, 80])
        self.assertEqual(bst.root.key, 60)

    def test_delete_missing_returns_false(self):
        bst = build([1, 2])
        self.assertFalse(bst.delete(3))
        self.assertEqual(bst.size(), 2)

    def test_delete_root_until_empty(self):
        bst = build([2, 1, 3])
        for v in (2, 1, 3):
            self.assertTrue(bst.delete(v))
        self.assertEqual(bst.inorder(), [])
        self.assertIsNone(bst.root)

    def test_min_max(self):
        bst = build([5, 1, 9])
        self.assertEqual(bst.min(), 1)
        self.assertEqual(bst.max(), 9)
        self.assertIsNone(BinarySearchTree().min())
        self.assertIsNone(BinarySearchTree().max())

    def test_string_keys_sort_like_redis_keys(self):
        bst = build(["user:3", "user:1", "user:2"])
        self.assertEqual(bst.inorder(), ["user:1", "user:2", "user:3"])

    def test_random_operations_match_sorted_reference(self):
        rng = random.Random(7)
        bst = BinarySearchTree()
        reference = []
        for _ in range(500):
            v = rng.randint(0, 60)
            if rng.random() < 0.6:
                added = bst.insert(v)
                self.assertEqual(added, v not in reference)
                if added:
                    reference.append(v)
            else:
                removed = bst.delete(v)
                self.assertEqual(removed, v in reference)
                if removed:
                    reference.remove(v)
            self.assertEqual(bst.inorder(), sorted(reference))
        self.assertEqual(bst.size(), len(reference))


if __name__ == "__main__":
    unittest.main()
