"""명령 분기, 인자 검사, Redis 스타일 출력.

dict를 쓰지 않기 위해 명령 분기는 if/elif로 처리한다.
명령어는 대소문자를 구분하지 않고, 에러 메시지에는 사용자가 입력한 이름을 그대로 넣는다.
"""

from mini_redis.store import OutOfMemoryError

OK = "OK"
NIL = "(nil)"
EMPTY_ARRAY = "(empty array)"
NOT_INTEGER = "(error) ERR value is not an integer or out of range"
OOM_ERROR = "(error) OOM command not allowed when used_memory > 'maxmemory'"
SYNTAX_ERROR = "(error) ERR syntax error"

INT64_MAX = 2 ** 63 - 1
INT64_MIN = -(2 ** 63)


# ---------------------------------------------------------------------------
# 출력 헬퍼
# ---------------------------------------------------------------------------
def integer(n):
    """(integer) N 형식."""
    return "(integer) {}".format(n)


def bulk(value):
    """문자열 값은 큰따옴표로 감싸 출력한다. 값 안의 \\ 와 " 는 redis-cli처럼 이스케이프한다."""
    escaped = value.replace("\\", "\\\\").replace('"', '\\"')
    return '"{}"'.format(escaped)


def wrong_args(name):
    return "(error) ERR wrong number of arguments for '{}' command".format(name)


def unknown_command(name):
    return "(error) ERR unknown command '{}'".format(name)


def format_array(items):
    """KEYS 같은 배열 응답: 1. "a" / 2. "b" ..., 비어 있으면 (empty array)."""
    if not items:
        return EMPTY_ARRAY
    lines = []
    for i, item in enumerate(items, 1):
        lines.append("{}. {}".format(i, bulk(item)))
    return "\n".join(lines)


def parse_int(text):
    """부호 있는 10진 정수만 엄격히 허용한다.

    파이썬 int()는 ' 5', '1_000', '+5'까지 통과시키므로 직접 검사한다. 64비트 범위를 넘으면 실패.
    """
    digits = text[1:] if text.startswith("-") else text
    if not digits or not digits.isdigit() or not digits.isascii():
        raise ValueError(text)
    number = int(text)
    if number < INT64_MIN or number > INT64_MAX:
        raise ValueError(text)
    return number


# ---------------------------------------------------------------------------
# 명령별 처리
# ---------------------------------------------------------------------------
def _cmd_set(db, args):
    try:
        db.set(args[0], args[1])
    except OutOfMemoryError:
        return OOM_ERROR
    return OK


def _cmd_get(db, args):
    value = db.get(args[0])
    return NIL if value is None else bulk(value)


def _cmd_expire(db, args):
    try:
        seconds = parse_int(args[1])
    except ValueError:
        return NOT_INTEGER
    return integer(1 if db.expire(args[0], seconds) else 0)


def _cmd_config(db, args):
    """CONFIG SET maxmemory <bytes> / CONFIG GET maxmemory."""
    sub = args[0].upper()
    if sub == "SET" and len(args) == 3:
        if args[1].lower() != "maxmemory":
            return "(error) ERR Unsupported CONFIG parameter: {}".format(args[1])
        try:
            limit = parse_int(args[2])
        except ValueError:
            return NOT_INTEGER
        if limit < 0:
            return NOT_INTEGER
        db.set_maxmemory(limit)
        return OK
    if sub == "GET" and len(args) == 2:
        if args[1].lower() != "maxmemory":
            return EMPTY_ARRAY
        return '1) "maxmemory"\n2) "{}"'.format(db.maxmemory)
    if sub in ("SET", "GET"):
        return wrong_args("config|" + sub.lower())
    return "(error) ERR unknown subcommand '{}'. Try CONFIG SET, CONFIG GET.".format(args[0])


def _cmd_info(db, args):
    """INFO / INFO memory: used_memory, maxmemory, evicted_keys."""
    if args and args[0].lower() != "memory":
        return '""'
    used, limit, evicted = db.memory_info()
    return "used_memory:{}\nmaxmemory:{}\nevicted_keys:{}".format(used, limit, evicted)


# ---------------------------------------------------------------------------
# Pub/Sub (보너스 5)
# ---------------------------------------------------------------------------
def _pubsub_reply(kind, channel, count):
    """redis-cli 모양의 3줄 응답: 1) "subscribe" 2) "news" 3) (integer) 1."""
    channel_text = NIL if channel is None else bulk(channel)
    return '1) {}\n2) {}\n3) {}'.format(bulk(kind), channel_text, integer(count))


def _cmd_subscribe(db, args):
    replies = []
    for channel in args:
        count = db.pubsub.subscribe(db.client, channel)
        replies.append(_pubsub_reply("subscribe", channel, count))
    return "\n".join(replies)


def _cmd_unsubscribe(db, args):
    """채널을 지정하지 않으면 구독 중인 모든 채널을 해지한다."""
    channels = args if args else db.client.channels()
    if not channels:
        return _pubsub_reply("unsubscribe", None, 0)
    replies = []
    for channel in channels:
        count = db.pubsub.unsubscribe(db.client, channel)
        replies.append(_pubsub_reply("unsubscribe", channel, count))
    return "\n".join(replies)


def _cmd_publish(db, args):
    """받은 구독자 수를 출력하고, 이 세션이 구독 중이면 도착한 메시지도 바로 보여 준다."""
    receivers = db.pubsub.publish(args[0], args[1])
    lines = [integer(receivers)]
    for channel, message in db.client.drain():
        lines.append('1) "message"\n2) {}\n3) {}'.format(bulk(channel), bulk(message)))
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# 진입점
# ---------------------------------------------------------------------------
def _arity_ok(cmd, argc):
    """명령별 인자 개수 검사. CONFIG/INFO는 범위로 검사한다."""
    if cmd in ("GET", "DEL", "EXISTS", "TTL"):
        return argc == 1
    if cmd in ("SET", "EXPIRE", "PUBLISH"):
        return argc == 2
    if cmd == "SUBSCRIBE":
        return argc >= 1
    if cmd in ("DBSIZE", "KEYS"):
        return argc == 0
    if cmd == "CONFIG":
        return argc >= 1
    if cmd == "INFO":
        return argc <= 1
    return True


SUPPORTED = (
    "SET", "GET", "DEL", "EXISTS", "DBSIZE", "KEYS", "EXPIRE", "TTL", "CONFIG", "INFO",
    "PUBLISH", "SUBSCRIBE", "UNSUBSCRIBE",
)


def execute(db, tokens):
    """토큰 목록을 실행하고 출력 문자열을 돌려준다. 빈 입력이면 빈 문자열."""
    if not tokens:
        return ""
    name, args = tokens[0], tokens[1:]
    cmd = name.upper()
    if cmd not in SUPPORTED:
        return unknown_command(name)
    if not _arity_ok(cmd, len(args)):
        return wrong_args(name)

    db.purge_expired()  # 공통 규칙: 실행 전에 만료된 키 정리

    if cmd == "SET":
        return _cmd_set(db, args)
    if cmd == "GET":
        return _cmd_get(db, args)
    if cmd == "DEL":
        return integer(1 if db.delete(args[0]) else 0)
    if cmd == "EXISTS":
        return integer(1 if db.exists(args[0]) else 0)
    if cmd == "DBSIZE":
        return integer(db.dbsize())
    if cmd == "KEYS":
        return format_array(db.keys())
    if cmd == "EXPIRE":
        return _cmd_expire(db, args)
    if cmd == "TTL":
        return integer(db.ttl(args[0]))
    if cmd == "CONFIG":
        return _cmd_config(db, args)
    if cmd == "PUBLISH":
        return _cmd_publish(db, args)
    if cmd == "SUBSCRIBE":
        return _cmd_subscribe(db, args)
    if cmd == "UNSUBSCRIBE":
        return _cmd_unsubscribe(db, args)
    return _cmd_info(db, args)
