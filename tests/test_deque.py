import unittest

from mini_redis.deque import Deque, Queue, Stack


class TestDeque(unittest.TestCase):
    def test_push_and_pop_both_ends(self):
        dq = Deque()
        dq.push_back(2)
        dq.push_front(1)
        dq.push_back(3)
        self.assertEqual(dq.to_list(), [1, 2, 3])
        self.assertEqual(dq.pop_front(), 1)
        self.assertEqual(dq.pop_back(), 3)
        self.assertEqual(dq.size(), 1)

    def test_peek_does_not_remove(self):
        dq = Deque()
        dq.push_back("a")
        dq.push_back("b")
        self.assertEqual(dq.peek_front(), "a")
        self.assertEqual(dq.peek_back(), "b")
        self.assertEqual(len(dq), 2)

    def test_empty_deque_raises(self):
        dq = Deque()
        self.assertTrue(dq.is_empty())
        for op in (dq.pop_front, dq.pop_back, dq.peek_front, dq.peek_back):
            with self.assertRaises(IndexError):
                op()

    def test_none_values_are_allowed(self):
        dq = Deque()
        dq.push_back(None)
        self.assertIsNone(dq.pop_front())
        self.assertTrue(dq.is_empty())


class TestStack(unittest.TestCase):
    def test_last_in_first_out(self):
        stack = Stack()
        for n in (1, 2, 3):
            stack.push(n)
        self.assertEqual(stack.peek(), 3)
        self.assertEqual([stack.pop(), stack.pop(), stack.pop()], [3, 2, 1])
        self.assertTrue(stack.is_empty())

    def test_pop_empty_raises(self):
        with self.assertRaises(IndexError):
            Stack().pop()


class TestQueue(unittest.TestCase):
    def test_first_in_first_out(self):
        queue = Queue()
        for n in (1, 2, 3):
            queue.enqueue(n)
        self.assertEqual(queue.peek(), 1)
        self.assertEqual([queue.dequeue(), queue.dequeue(), queue.dequeue()], [1, 2, 3])
        self.assertEqual(queue.size(), 0)

    def test_dequeue_empty_raises(self):
        with self.assertRaises(IndexError):
            Queue().dequeue()


if __name__ == "__main__":
    unittest.main()
