import unittest

from mini_redis.pubsub import PubSub, Subscriber


class TestPubSub(unittest.TestCase):
    def test_publish_without_subscribers_returns_zero(self):
        hub = PubSub()
        self.assertEqual(hub.publish("news", "hi"), 0)

    def test_subscribe_returns_subscription_count(self):
        hub = PubSub()
        client = Subscriber("c1")
        self.assertEqual(hub.subscribe(client, "news"), 1)
        self.assertEqual(hub.subscribe(client, "sports"), 2)
        self.assertEqual(hub.subscribe(client, "news"), 2)  # 중복 구독은 무시

    def test_publish_delivers_to_every_subscriber_in_order(self):
        hub = PubSub()
        a, b = Subscriber("a"), Subscriber("b")
        hub.subscribe(a, "news")
        hub.subscribe(b, "news")
        self.assertEqual(hub.publish("news", "first"), 2)
        self.assertEqual(hub.publish("news", "second"), 2)
        self.assertEqual(a.drain(), [("news", "first"), ("news", "second")])
        self.assertEqual(b.drain(), [("news", "first"), ("news", "second")])
        self.assertEqual(a.drain(), [])  # 꺼낸 메시지는 사라진다

    def test_channels_are_isolated(self):
        hub = PubSub()
        a, b = Subscriber("a"), Subscriber("b")
        hub.subscribe(a, "news")
        hub.subscribe(b, "sports")
        self.assertEqual(hub.publish("news", "x"), 1)
        self.assertEqual(a.pending(), 1)
        self.assertEqual(b.pending(), 0)

    def test_unsubscribe(self):
        hub = PubSub()
        a = Subscriber("a")
        hub.subscribe(a, "news")
        hub.subscribe(a, "sports")
        self.assertEqual(hub.unsubscribe(a, "news"), 1)
        self.assertEqual(hub.publish("news", "x"), 0)
        self.assertEqual(hub.unsubscribe(a, "news"), 1)  # 이미 해지된 채널
        self.assertEqual(hub.unsubscribe(a, "sports"), 0)
        self.assertEqual(hub.channel_count(), 0)

    def test_subscriber_channels_list(self):
        hub = PubSub()
        a = Subscriber("a")
        hub.subscribe(a, "x")
        hub.subscribe(a, "y")
        self.assertEqual(sorted(a.channels()), ["x", "y"])


if __name__ == "__main__":
    unittest.main()
