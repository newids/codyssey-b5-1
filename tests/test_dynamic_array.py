import unittest

from mini_redis.dynamic_array import DynamicArray


class TestDynamicArray(unittest.TestCase):
    def test_append_and_get(self):
        arr = DynamicArray()
        for n in range(5):
            arr.append(n * 10)
        self.assertEqual(len(arr), 5)
        self.assertEqual(arr.get(0), 0)
        self.assertEqual(arr.get(4), 40)

    def test_capacity_doubles_when_full(self):
        arr = DynamicArray(capacity=2)
        arr.append("a")
        arr.append("b")
        self.assertEqual(arr.capacity(), 2)
        arr.append("c")
        self.assertEqual(arr.capacity(), 4)
        arr.append("d")
        arr.append("e")
        self.assertEqual(arr.capacity(), 8)
        self.assertEqual(arr.to_list(), ["a", "b", "c", "d", "e"])

    def test_set_replaces_value(self):
        arr = DynamicArray()
        arr.append(1)
        arr.set(0, 99)
        self.assertEqual(arr.get(0), 99)

    def test_remove_shifts_left_and_returns_value(self):
        arr = DynamicArray()
        for ch in "abcd":
            arr.append(ch)
        self.assertEqual(arr.remove(1), "b")
        self.assertEqual(arr.to_list(), ["a", "c", "d"])
        self.assertEqual(len(arr), 3)

    def test_pop_removes_last(self):
        arr = DynamicArray()
        arr.append(1)
        arr.append(2)
        self.assertEqual(arr.pop(), 2)
        self.assertEqual(arr.to_list(), [1])

    def test_pop_on_empty_raises(self):
        with self.assertRaises(IndexError):
            DynamicArray().pop()

    def test_out_of_range_index_raises(self):
        arr = DynamicArray()
        arr.append(1)
        for bad in (-1, 1, 5):
            with self.assertRaises(IndexError):
                arr.get(bad)
            with self.assertRaises(IndexError):
                arr.set(bad, 0)
            with self.assertRaises(IndexError):
                arr.remove(bad)

    def test_filled_creates_fixed_length_array(self):
        arr = DynamicArray.filled(4, None)
        self.assertEqual(len(arr), 4)
        self.assertEqual(arr.to_list(), [None, None, None, None])

    def test_iteration_and_index_access(self):
        arr = DynamicArray()
        for n in (3, 1, 2):
            arr.append(n)
        self.assertEqual(list(arr), [3, 1, 2])
        self.assertEqual(arr[1], 1)
        arr[1] = 7
        self.assertEqual(arr[1], 7)

    def test_invalid_capacity_rejected(self):
        with self.assertRaises(ValueError):
            DynamicArray(capacity=0)


if __name__ == "__main__":
    unittest.main()
