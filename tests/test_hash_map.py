import unittest

from mini_redis.hash_map import HashMap, fnv1a_hash


class TestHashFunction(unittest.TestCase):
    def test_hash_is_deterministic_32bit(self):
        self.assertEqual(fnv1a_hash("user:1"), fnv1a_hash("user:1"))
        self.assertTrue(0 <= fnv1a_hash("user:1") <= 0xFFFFFFFF)

    def test_known_fnv1a_values(self):
        self.assertEqual(fnv1a_hash(""), 2166136261)
        self.assertEqual(fnv1a_hash("a"), 0xE40C292C)
        self.assertEqual(fnv1a_hash("user:1"), 1830439627)

    def test_similar_keys_hash_differently(self):
        self.assertNotEqual(fnv1a_hash("user:1"), fnv1a_hash("user:2"))

    def test_utf8_keys_supported(self):
        self.assertNotEqual(fnv1a_hash("가"), fnv1a_hash("나"))

    def test_non_string_key_rejected(self):
        with self.assertRaises(TypeError):
            fnv1a_hash(123)


class TestHashMap(unittest.TestCase):
    def test_put_get_contains(self):
        m = HashMap()
        m.put("a", 1)
        self.assertEqual(m.get("a"), 1)
        self.assertTrue(m.contains("a"))
        self.assertFalse(m.contains("b"))
        self.assertIsNone(m.get("b"))
        self.assertEqual(m.get("b", "default"), "default")

    def test_overwrite_keeps_size(self):
        m = HashMap()
        m.put("a", 1)
        m.put("a", 2)
        self.assertEqual(m.get("a"), 2)
        self.assertEqual(m.size(), 1)
        self.assertEqual(len(m), 1)

    def test_remove_existing_and_missing(self):
        m = HashMap()
        m.put("a", 1)
        self.assertTrue(m.remove("a"))
        self.assertFalse(m.remove("a"))
        self.assertFalse(m.remove("never"))
        self.assertEqual(m.size(), 0)

    def test_keys_returns_all(self):
        m = HashMap()
        for k in ("x", "y", "z"):
            m.put(k, k)
        self.assertEqual(sorted(m.keys()), ["x", "y", "z"])

    def test_resizes_to_double_when_load_factor_exceeds_075(self):
        m = HashMap(capacity=8)
        for i in range(6):  # 6/8 = 0.75 → 확장 안 함
            m.put("k{}".format(i), i)
        self.assertEqual(m.capacity(), 8)
        m.put("k6", 6)  # 7/8 = 0.875 > 0.75 → 16
        self.assertEqual(m.capacity(), 16)
        self.assertLessEqual(m.load_factor(), 0.75)

    def test_all_keys_found_after_many_resizes(self):
        m = HashMap()
        n = 1000
        for i in range(n):
            m.put("key:{}".format(i), i)
        self.assertEqual(m.size(), n)
        for i in range(n):
            self.assertEqual(m.get("key:{}".format(i)), i)
        self.assertLessEqual(m.load_factor(), 0.75)

    def test_collisions_in_single_bucket_chain(self):
        m = HashMap(capacity=1)
        # 버킷이 확장돼도 모든 키가 같은 버킷(0번)으로 가도록 인덱스를 고정해 충돌을 강제한다
        m._index = lambda key: 0
        for k in ("a", "b", "c", "d"):
            m.put(k, k.upper())
        for k in ("a", "b", "c", "d"):
            self.assertEqual(m.get(k), k.upper())
        self.assertTrue(m.remove("b"))
        self.assertIsNone(m.get("b"))
        self.assertEqual(sorted(m.keys()), ["a", "c", "d"])

    def test_invalid_capacity_rejected(self):
        with self.assertRaises(ValueError):
            HashMap(capacity=0)


if __name__ == "__main__":
    unittest.main()
