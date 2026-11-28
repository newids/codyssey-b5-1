import unittest

from mini_redis.commands import execute
from mini_redis.store import MiniRedis


def run(db, line):
    return execute(db, line.split())


class TestPubSubCommands(unittest.TestCase):
    def setUp(self):
        self.db = MiniRedis()

    def test_publish_without_subscription(self):
        self.assertEqual(run(self.db, "PUBLISH news hello"), "(integer) 0")

    def test_subscribe_output_redis_style(self):
        self.assertEqual(
            run(self.db, "SUBSCRIBE news sports"),
            '1) "subscribe"\n2) "news"\n3) (integer) 1\n'
            '1) "subscribe"\n2) "sports"\n3) (integer) 2',
        )

    def test_publish_to_subscribed_channel_shows_message(self):
        run(self.db, "SUBSCRIBE news")
        self.assertEqual(
            run(self.db, "PUBLISH news hello"),
            '(integer) 1\n1) "message"\n2) "news"\n3) "hello"',
        )

    def test_publish_to_other_channel_delivers_nothing(self):
        run(self.db, "SUBSCRIBE news")
        self.assertEqual(run(self.db, "PUBLISH sports goal"), "(integer) 0")

    def test_unsubscribe(self):
        run(self.db, "SUBSCRIBE news")
        self.assertEqual(
            run(self.db, "UNSUBSCRIBE news"),
            '1) "unsubscribe"\n2) "news"\n3) (integer) 0',
        )
        self.assertEqual(run(self.db, "PUBLISH news hello"), "(integer) 0")

    def test_unsubscribe_all_without_args(self):
        run(self.db, "SUBSCRIBE a b")
        output = run(self.db, "UNSUBSCRIBE")
        self.assertIn('2) "a"', output)
        self.assertIn('2) "b"', output)
        self.assertTrue(output.endswith("3) (integer) 0"))

    def test_unsubscribe_all_with_no_subscriptions(self):
        self.assertEqual(
            run(self.db, "UNSUBSCRIBE"),
            '1) "unsubscribe"\n2) (nil)\n3) (integer) 0',
        )

    def test_arity_errors(self):
        self.assertEqual(
            run(self.db, "PUBLISH news"),
            "(error) ERR wrong number of arguments for 'PUBLISH' command",
        )
        self.assertEqual(
            run(self.db, "subscribe"),
            "(error) ERR wrong number of arguments for 'subscribe' command",
        )

    def test_pubsub_does_not_touch_key_space(self):
        run(self.db, "SUBSCRIBE news")
        run(self.db, "PUBLISH news hello")
        self.assertEqual(run(self.db, "DBSIZE"), "(integer) 0")


if __name__ == "__main__":
    unittest.main()
