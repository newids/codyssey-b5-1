"""Pub/Sub(발행/구독) 채널 메시징 — 보너스 5.

    channels : HashMap  channel -> DoublyLinkedList[Subscriber]   (채널별 구독자 목록)
    Subscriber._buffer : Queue                                     (구독자별 메시지 버퍼, FIFO)
    Subscriber._channels : HashMap channel -> 구독자 목록 안의 내 노드  (해지 시 O(1) 제거)

PUBLISH는 채널의 구독자 목록을 훑으며 각자의 큐에 (channel, message)를 넣고, 받은 구독자 수를 돌려준다.
구독자는 drain()으로 쌓인 메시지를 도착 순서대로 꺼낸다.
"""

from mini_redis.deque import Queue
from mini_redis.hash_map import HashMap
from mini_redis.linked_list import DoublyLinkedList


class Subscriber:
    """한 클라이언트. 구독 중인 채널과 아직 읽지 않은 메시지 큐를 가진다."""

    def __init__(self, name):
        self.name = name
        self._buffer = Queue()
        self._channels = HashMap()  # channel -> 채널 구독자 리스트 안의 내 노드

    def deliver(self, channel, message):
        """메시지를 버퍼 뒤에 넣는다."""
        self._buffer.enqueue((channel, message))

    def drain(self):
        """쌓인 메시지를 모두 꺼내 [(channel, message), ...]로 돌려준다."""
        messages = []
        while not self._buffer.is_empty():
            messages.append(self._buffer.dequeue())
        return messages

    def pending(self):
        """읽지 않은 메시지 수."""
        return self._buffer.size()

    def channels(self):
        """구독 중인 채널 목록."""
        return self._channels.keys()

    def subscription_count(self):
        return self._channels.size()


class PubSub:
    """채널 이름으로 구독자를 묶고 메시지를 나눠 주는 허브."""

    def __init__(self):
        self._channels = HashMap()  # channel -> DoublyLinkedList[Subscriber]

    def subscribe(self, subscriber, channel):
        """channel을 구독한다(이미 구독 중이면 무시). 구독자의 총 구독 채널 수를 돌려준다."""
        if not subscriber._channels.contains(channel):
            members = self._channels.get(channel)
            if members is None:
                members = DoublyLinkedList()
                self._channels.put(channel, members)
            node = members.insert_back(subscriber)
            subscriber._channels.put(channel, node)
        return subscriber.subscription_count()

    def unsubscribe(self, subscriber, channel):
        """channel 구독을 해지한다. 남은 구독 채널 수를 돌려준다."""
        node = subscriber._channels.get(channel)
        if node is not None:
            members = self._channels.get(channel)
            members.remove_node(node)  # 노드 참조가 있으니 O(1)
            if len(members) == 0:
                self._channels.remove(channel)
            subscriber._channels.remove(channel)
        return subscriber.subscription_count()

    def publish(self, channel, message):
        """channel의 모든 구독자에게 메시지를 전달하고 받은 구독자 수를 돌려준다."""
        members = self._channels.get(channel)
        if members is None:
            return 0
        for node in members.iter_nodes():
            node.data.deliver(channel, message)
        return len(members)

    def channel_count(self):
        """구독자가 1명 이상인 채널 수."""
        return self._channels.size()
