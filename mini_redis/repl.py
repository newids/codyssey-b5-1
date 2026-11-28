"""REPL(Read-Eval-Print Loop): 입력을 읽고, 파싱·실행하고, 결과를 출력하는 것을 반복한다."""

import sys
import traceback

from mini_redis.commands import execute
from mini_redis.parser import ParseError, tokenize
from mini_redis.store import MiniRedis

PROMPT = "mini-redis> "
EXIT_WORDS = ("exit", "quit")


def handle_line(db, line):
    """입력 한 줄을 처리해 출력 문자열을 돌려준다. 어떤 예외도 REPL을 죽이지 않는다."""
    try:
        tokens = tokenize(line)
    except ParseError as err:
        return "(error) {}".format(err)
    try:
        return execute(db, tokens)
    except Exception as err:  # 예상 못 한 오류도 에러 형식으로 보여 주고 REPL은 계속 돈다
        traceback.print_exc(file=sys.stderr)  # 원인 추적용 기록은 stderr로 (stdout 출력 형식 유지)
        return "(error) ERR internal error: {}".format(err)


def _read_line(stdin, stdout, interactive):
    """한 줄 읽기. 터미널이면 input()(방향키 편집 지원), 아니면 readline(). EOF면 EOFError."""
    if interactive and stdin is sys.stdin and stdout is sys.stdout:
        return input(PROMPT)
    stdout.write(PROMPT)
    stdout.flush()
    line = stdin.readline()
    if line == "":
        raise EOFError
    return line


def run(db=None, stdin=None, stdout=None):
    """프롬프트를 띄우고 exit/quit, EOF(Ctrl+D), Ctrl+C까지 명령을 반복 실행한다.

    파이프 입력(python3 main.py < demo.txt)일 때는 입력한 명령도 함께 출력해 기록이 읽기 쉽게 한다.
    """
    db = db if db is not None else MiniRedis()
    stdin = stdin if stdin is not None else sys.stdin
    stdout = stdout if stdout is not None else sys.stdout
    interactive = stdin.isatty()

    while True:
        try:
            line = _read_line(stdin, stdout, interactive)
        except (EOFError, KeyboardInterrupt):  # Ctrl+D / Ctrl+C
            stdout.write("\n")
            break
        if not interactive:
            stdout.write(line if line.endswith("\n") else line + "\n")
        if line.strip().lower() in EXIT_WORDS:
            break
        output = handle_line(db, line)
        if output:
            stdout.write(output + "\n")
    return 0
