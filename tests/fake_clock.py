"""TTL 테스트용 가짜 시계. 실제로 기다리지 않고 now 값을 바꿔 시간 경과를 흉내 낸다."""


class FakeClock:
    def __init__(self, start=1000.0):
        self.now = start

    def __call__(self):
        return self.now

    def advance(self, seconds):
        self.now += seconds
