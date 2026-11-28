import random
import unittest

from mini_redis.min_heap import MinHeap


class TestMinHeap(unittest.TestCase):
    def test_empty_heap_pop_and_peek_return_none(self):
        heap = MinHeap()
        self.assertIsNone(heap.pop())
        self.assertIsNone(heap.peek())
        self.assertEqual(heap.size(), 0)

    def test_peek_returns_min_without_removing(self):
        heap = MinHeap()
        for n in (5, 3, 8):
            heap.push(n)
        self.assertEqual(heap.peek(), 3)
        self.assertEqual(heap.size(), 3)
        self.assertEqual(len(heap), 3)

    def test_random_numbers_pop_in_ascending_order(self):
        rng = random.Random(42)
        numbers = [rng.randint(-1000, 1000) for _ in range(1000)]
        heap = MinHeap()
        for n in numbers:
            heap.push(n)
        popped = [heap.pop() for _ in range(len(numbers))]
        self.assertEqual(popped, sorted(numbers))
        self.assertIsNone(heap.pop())

    def test_expire_tuples_ordered_by_time_then_key(self):
        heap = MinHeap()
        heap.push((105.0, "b"))
        heap.push((101.0, "z"))
        heap.push((105.0, "a"))
        self.assertEqual(heap.pop(), (101.0, "z"))
        self.assertEqual(heap.pop(), (105.0, "a"))
        self.assertEqual(heap.pop(), (105.0, "b"))


if __name__ == "__main__":
    unittest.main()
