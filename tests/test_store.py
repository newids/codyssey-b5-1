import unittest

from mini_redis.store import MiniRedis, OutOfMemoryError, entry_size
from tests.fake_clock import FakeClock


class TestEntrySize(unittest.TestCase):
    def test_counts_utf8_bytes_not_characters(self):
        self.assertEqual(entry_size("user:1", "Alice"), 11)
        self.assertEqual(entry_size("k", "가"), 4)


class TestStringOps(unittest.TestCase):
    def setUp(self):
        self.db = MiniRedis(clock=FakeClock())

    def test_set_get_overwrite(self):
        self.db.set("a", "1")
        self.db.set("a", "22")
        self.assertEqual(self.db.get("a"), "22")
        self.assertEqual(self.db.dbsize(), 1)
        self.assertEqual(self.db.used_memory, 3)

    def test_get_missing_returns_none(self):
        self.assertIsNone(self.db.get("nope"))

    def test_delete_exists_dbsize_keys(self):
        self.db.set("a", "1")
        self.db.set("b", "2")
        self.assertTrue(self.db.exists("a"))
        self.assertEqual(sorted(self.db.keys()), ["a", "b"])
        self.assertTrue(self.db.delete("a"))
        self.assertFalse(self.db.delete("a"))
        self.assertFalse(self.db.exists("a"))
        self.assertEqual(self.db.dbsize(), 1)
        self.assertEqual(self.db.used_memory, 2)

    def test_delete_removes_from_lru(self):
        self.db.set("a", "1")
        self.db.set("b", "2")
        self.db.delete("a")
        self.assertEqual(self.db.lru_order(), ["b"])


class TestLRUEviction(unittest.TestCase):
    def setUp(self):
        self.db = MiniRedis(clock=FakeClock())
        self.db.set_maxmemory(30)

    def test_mission_example_evicts_user1(self):
        self.db.set("user:1", "Alice")
        self.db.set("user:2", "Bob")
        self.db.set("user:3", "Charlie")
        self.assertIsNone(self.db.get("user:1"))
        self.assertEqual(self.db.memory_info(), (22, 30, 1))
        self.assertEqual(sorted(self.db.keys()), ["user:2", "user:3"])

    def test_get_refreshes_lru_so_other_key_is_evicted(self):
        self.db.set("user:1", "Alice")  # 11
        self.db.set("user:2", "Bob")  # 20
        self.assertEqual(self.db.get("user:1"), "Alice")  # user:1 최근 사용
        self.db.set("user:3", "Charlie")  # 33 > 30 → user:2 제거
        self.assertIsNone(self.db.get("user:2"))
        self.assertEqual(self.db.get("user:1"), "Alice")
        self.assertEqual(self.db.memory_info(), (24, 30, 1))

    def test_evicts_multiple_keys_until_under_limit(self):
        self.db.set("a", "123456789")  # 10
        self.db.set("b", "123456789")  # 20
        self.db.set("c", "123456789")  # 30 (같으면 제거 안 함)
        self.assertEqual(self.db.evicted_keys, 0)
        self.db.set("d", "1234567890123456789")  # 20 추가 → 50 → a, b 제거
        self.assertEqual(sorted(self.db.keys()), ["c", "d"])
        self.assertEqual(self.db.memory_info(), (30, 30, 2))

    def test_overwrite_moves_key_to_front(self):
        self.db.set("a", "1")
        self.db.set("b", "2")
        self.db.set("a", "3")
        self.assertEqual(self.db.lru_order(), ["a", "b"])

    def test_unlimited_when_maxmemory_zero(self):
        self.db.set_maxmemory(0)
        for i in range(50):
            self.db.set("key{}".format(i), "value")
        self.assertEqual(self.db.dbsize(), 50)
        self.assertEqual(self.db.evicted_keys, 0)

    def test_lowering_maxmemory_evicts_immediately(self):
        self.db.set("user:1", "Alice")
        self.db.set("user:2", "Bob")
        self.db.set_maxmemory(10)
        self.assertEqual(self.db.keys(), ["user:2"])
        self.assertEqual(self.db.memory_info(), (9, 10, 1))

    def test_negative_maxmemory_rejected(self):
        with self.assertRaises(ValueError):
            self.db.set_maxmemory(-1)


class TestOOM(unittest.TestCase):
    def test_single_entry_larger_than_maxmemory_is_not_stored(self):
        db = MiniRedis(clock=FakeClock())
        db.set_maxmemory(30)
        db.set("small", "x")
        with self.assertRaises(OutOfMemoryError):
            db.set("big", "a" * 36)
        self.assertFalse(db.exists("big"))
        self.assertEqual(db.used_memory, 6)
        self.assertEqual(db.evicted_keys, 0)
        self.assertEqual(db.lru_order(), ["small"])

    def test_oom_overwrite_keeps_old_value(self):
        db = MiniRedis(clock=FakeClock())
        db.set_maxmemory(10)
        db.set("k", "old")
        with self.assertRaises(OutOfMemoryError):
            db.set("k", "a" * 20)
        self.assertEqual(db.get("k"), "old")


class TestTTL(unittest.TestCase):
    def setUp(self):
        self.clock = FakeClock()
        self.db = MiniRedis(clock=self.clock)

    def test_expired_key_returns_none_and_ttl_minus_2(self):
        self.db.set("user:2", "Bob")
        self.assertTrue(self.db.expire("user:2", 3))
        self.clock.advance(0.01)
        self.assertEqual(self.db.ttl("user:2"), 2)
        self.clock.advance(3)
        self.assertIsNone(self.db.get("user:2"))
        self.assertEqual(self.db.ttl("user:2"), -2)
        self.assertEqual(self.db.used_memory, 0)

    def test_ttl_minus_1_without_expire(self):
        self.db.set("k", "v")
        self.assertEqual(self.db.ttl("k"), -1)

    def test_expire_on_missing_key_returns_false(self):
        self.assertFalse(self.db.expire("nope", 10))

    def test_expire_zero_or_negative_deletes_immediately(self):
        self.db.set("a", "1")
        self.db.set("b", "1")
        self.assertTrue(self.db.expire("a", 0))
        self.assertTrue(self.db.expire("b", -5))
        self.assertEqual(self.db.dbsize(), 0)

    def test_set_overwrite_clears_ttl(self):
        self.db.set("k", "v")
        self.db.expire("k", 5)
        self.db.set("k", "v2")
        self.assertEqual(self.db.ttl("k"), -1)
        self.clock.advance(10)
        self.db.purge_expired()
        self.assertEqual(self.db.get("k"), "v2")

    def test_get_on_expired_key_skips_lru_update(self):
        self.db.set("a", "1")
        self.db.set("b", "2")
        self.db.expire("a", 1)
        self.clock.advance(1)
        self.assertIsNone(self.db.get("a"))
        self.assertEqual(self.db.lru_order(), ["b"])

    def test_purge_expired_cleans_dbsize_and_keys(self):
        self.db.set("a", "1")
        self.db.set("b", "2")
        self.db.expire("a", 1)
        self.clock.advance(2)
        self.assertEqual(self.db.purge_expired(), 1)
        self.assertEqual(self.db.dbsize(), 1)
        self.assertEqual(self.db.keys(), ["b"])

    def test_lazy_deletion_ignores_stale_heap_record_after_del_and_reset(self):
        self.db.set("k", "v")
        self.db.expire("k", 1)
        self.db.delete("k")
        self.db.set("k", "new")
        self.clock.advance(5)
        self.assertEqual(self.db.purge_expired(), 0)
        self.assertEqual(self.db.get("k"), "new")

    def test_re_expire_uses_latest_deadline(self):
        self.db.set("k", "v")
        self.db.expire("k", 1)
        self.db.expire("k", 100)
        self.clock.advance(2)
        self.db.purge_expired()
        self.assertTrue(self.db.exists("k"))
        self.assertEqual(self.db.ttl("k"), 98)

    def test_set_on_expired_key_does_not_double_subtract_memory(self):
        self.db.set("k", "abc")
        self.db.expire("k", 1)
        self.clock.advance(1)
        self.db.set("k", "z")
        self.assertEqual(self.db.used_memory, 2)

    def test_expired_keys_not_counted_as_evicted(self):
        self.db.set_maxmemory(100)
        self.db.set("k", "v")
        self.db.expire("k", 1)
        self.clock.advance(1)
        self.db.purge_expired()
        self.assertEqual(self.db.evicted_keys, 0)


    def test_repeated_expire_does_not_grow_heap_unbounded(self):
        self.db.set("a", "1")
        for _ in range(1000):
            self.db.expire("a", 100)
        self.assertLessEqual(self.db.ttl_heap_size(), 64)
        self.assertEqual(self.db.ttl("a"), 100)

    def test_heap_compaction_drops_records_of_overwritten_and_deleted_keys(self):
        for i in range(200):
            key = "k{}".format(i)
            self.db.set(key, "v")
            self.db.expire(key, 100)
            self.db.set(key, "v2")  # TTL 초기화 → 힙 기록은 낡음
        self.assertLessEqual(self.db.ttl_heap_size(), 2 * self.db.dbsize() + 64)

    def test_expiry_still_works_after_compaction(self):
        self.db.set("short", "1")
        self.db.set("long", "1")
        self.db.expire("long", 50)
        for _ in range(500):
            self.db.expire("short", 10)
        self.clock.advance(10)
        self.assertEqual(self.db.purge_expired(), 1)
        self.assertEqual(self.db.keys(), ["long"])
        self.clock.advance(40)
        self.assertEqual(self.db.purge_expired(), 1)
        self.assertEqual(self.db.ttl_heap_size(), 0)


if __name__ == "__main__":
    unittest.main()
