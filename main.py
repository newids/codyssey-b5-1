"""Mini Redis 실행 진입점: python3 main.py"""

import sys

from mini_redis.repl import run

if __name__ == "__main__":
    try:
        sys.exit(run())
    except KeyboardInterrupt:
        print()
