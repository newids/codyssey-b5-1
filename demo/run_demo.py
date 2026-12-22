"""평가 시연 자동 재생기.

시나리오 파일을 한 줄씩 읽어 실제 REPL과 같은 모양(mini-redis> 명령 / 결과)으로 출력한다.
실제 시계를 쓰므로 TTL 만료도 진짜로 기다린다.

시나리오 문법
    # 제목        → 구분선과 함께 제목 출력 (Mini Redis 명령이 아님)
    @sleep N     → N초 실제 대기
    @buckets     → 해시맵 내부의 버킷 수와 키 위치 출력 (Mini Redis 명령이 아님)
    그 외        → Mini Redis 명령으로 실행

사용법
    python3 demo/run_demo.py                     # 전체 시나리오 (demo/scenario_full.txt)
    python3 demo/run_demo.py demo/xxx.txt        # 다른 시나리오
    python3 demo/run_demo.py --step              # 명령마다 Enter를 눌러 진행
    python3 demo/run_demo.py --delay 0.3         # 명령 사이 간격(초)
"""

import argparse
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from mini_redis.repl import PROMPT, handle_line  # noqa: E402
from mini_redis.store import MiniRedis  # noqa: E402

DEFAULT_SCENARIO = os.path.join(ROOT, "demo", "scenario_full.txt")
SLEEP_DIRECTIVE = "@sleep"
BUCKETS_DIRECTIVE = "@buckets"


def bucket_report(db):
    """해시맵의 버킷 수, 키 수, 로드 팩터와 키가 든 버킷 번호."""
    table = db._data
    places = ["[{}] {}".format(index, ", ".join(node.data.key for node in bucket.iter_nodes()))
              for index, bucket in enumerate(table._buckets) if bucket is not None and len(bucket) > 0]
    return "버킷 {}개, 키 {}개, 로드 팩터 {:g}\n{}".format(
        table.capacity(), table.size(), table.size() / table.capacity(), "  ".join(places))


def _wait(seconds):
    for remaining in range(seconds, 0, -1):
        sys.stdout.write("\r   ... {}초 대기 중 ".format(remaining))
        sys.stdout.flush()
        time.sleep(1)
    sys.stdout.write("\r   ... {}초 경과        \n".format(seconds))


def play(path, delay, step):
    db = MiniRedis()
    with open(path, encoding="utf-8") as fh:
        lines = [line.rstrip("\n") for line in fh]
    for line in lines:
        stripped = line.strip()
        if not stripped:
            continue
        if stripped.startswith("#"):
            print("\n" + "=" * 60 + "\n" + stripped[1:].strip() + "\n" + "=" * 60)
            continue
        if stripped.startswith(SLEEP_DIRECTIVE):
            _wait(int(stripped.split()[1]))
            continue
        if stripped == BUCKETS_DIRECTIVE:
            print("(해시맵 내부) " + bucket_report(db))
            continue
        if step:
            input("{}{}  [Enter]".format(PROMPT, stripped))
        else:
            print(PROMPT + stripped)
            time.sleep(delay)
        output = handle_line(db, stripped)
        if output:
            print(output)


def main():
    parser = argparse.ArgumentParser(description="Mini Redis 평가 시연 재생기")
    parser.add_argument("scenario", nargs="?", default=DEFAULT_SCENARIO)
    parser.add_argument("--delay", type=float, default=0.15, help="명령 사이 간격(초)")
    parser.add_argument("--step", action="store_true", help="명령마다 Enter로 진행")
    args = parser.parse_args()
    play(args.scenario, args.delay, args.step)


if __name__ == "__main__":
    main()
