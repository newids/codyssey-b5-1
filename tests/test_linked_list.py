import unittest

from mini_redis.linked_list import DoublyLinkedList, Node


class TestNode(unittest.TestCase):
    def test_node_has_prev_next_data_fields(self):
        node = Node("x")
        self.assertIsNone(node.prev)
        self.assertIsNone(node.next)
        self.assertEqual(node.data, "x")


class TestDoublyLinkedList(unittest.TestCase):
    def setUp(self):
        self.lst = DoublyLinkedList()

    def test_insert_front_and_back_keep_order(self):
        self.lst.insert_back("b")
        self.lst.insert_front("a")
        self.lst.insert_back("c")
        self.assertEqual(self.lst.to_list(), ["a", "b", "c"])
        self.assertEqual(len(self.lst), 3)
        self.assertEqual(self.lst.size(), 3)

    def test_insert_returns_node_reference(self):
        node = self.lst.insert_front("a")
        self.assertIsInstance(node, Node)
        self.assertEqual(node.data, "a")

    def test_remove_front_and_back(self):
        for item in ("a", "b", "c"):
            self.lst.insert_back(item)
        self.assertEqual(self.lst.remove_front(), "a")
        self.assertEqual(self.lst.remove_back(), "c")
        self.assertEqual(self.lst.to_list(), ["b"])

    def test_remove_on_empty_list_returns_none(self):
        self.assertIsNone(self.lst.remove_front())
        self.assertIsNone(self.lst.remove_back())
        self.assertIsNone(self.lst.peek_front())
        self.assertIsNone(self.lst.peek_back())
        self.assertEqual(len(self.lst), 0)

    def test_remove_single_node_leaves_empty_list(self):
        node = self.lst.insert_front("only")
        self.assertEqual(self.lst.remove_node(node), "only")
        self.assertEqual(self.lst.to_list(), [])
        self.assertIsNone(node.prev)
        self.assertIsNone(node.next)

    def test_remove_middle_node_relinks_neighbors(self):
        self.lst.insert_back("a")
        middle = self.lst.insert_back("b")
        self.lst.insert_back("c")
        self.lst.remove_node(middle)
        self.assertEqual(self.lst.to_list(), ["a", "c"])

    def test_move_to_front_changes_order_but_not_size(self):
        self.lst.insert_back("a")
        self.lst.insert_back("b")
        last = self.lst.insert_back("c")
        self.lst.move_to_front(last)
        self.assertEqual(self.lst.to_list(), ["c", "a", "b"])
        self.assertEqual(self.lst.peek_front(), "c")
        self.assertEqual(self.lst.peek_back(), "b")
        self.assertEqual(len(self.lst), 3)

    def test_iter_nodes_is_safe_when_removing_current(self):
        for item in ("a", "b", "c"):
            self.lst.insert_back(item)
        for node in self.lst.iter_nodes():
            self.lst.remove_node(node)
        self.assertEqual(len(self.lst), 0)


if __name__ == "__main__":
    unittest.main()
