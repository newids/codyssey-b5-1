"""입력 한 줄을 토큰 목록으로 나누는 파서.

규칙 (redis-cli의 인자 분리 방식을 따른다)
- 공백으로 토큰을 나눈다.
- 토큰이 큰따옴표로 시작하면 따옴표 안의 공백은 값의 일부로 유지한다:
      SET name "Kim Coding" -> ['SET', 'name', 'Kim Coding']
- 큰따옴표 자체는 값에 포함하지 않는다. ""는 빈 문자열 토큰이다.
- 따옴표 안에서 \\" 는 큰따옴표, \\\\ 는 역슬래시 한 글자다. 그 밖의 \\x 는 글자 그대로 둔다.
- 토큰 중간에 나온 따옴표(a"b)는 일반 글자다.
- 닫는 따옴표 바로 뒤에는 공백이나 줄 끝이 와야 한다("ab"c 는 ParseError).
- 따옴표가 닫히지 않으면 ParseError.
"""

QUOTE = '"'
BACKSLASH = "\\"
ESCAPABLE = (QUOTE, BACKSLASH)
UNBALANCED = "ERR unbalanced quotes in request"


class ParseError(Exception):
    """입력 형식 오류(닫히지 않은 따옴표 등)."""


def _read_quoted(text, start):
    """text[start]의 여는 따옴표부터 닫는 따옴표까지 읽어 (값, 닫는 따옴표 다음 위치)를 돌려준다."""
    buf = []
    i = start + 1
    while i < len(text):
        ch = text[i]
        if ch == BACKSLASH and i + 1 < len(text) and text[i + 1] in ESCAPABLE:
            buf.append(text[i + 1])
            i += 2
        elif ch == QUOTE:
            return "".join(buf), i + 1
        else:
            buf.append(ch)
            i += 1
    raise ParseError(UNBALANCED)


def _read_plain(text, start):
    """공백이 나올 때까지 읽어 (값, 다음 위치)를 돌려준다. 중간 따옴표는 일반 글자다."""
    i = start
    while i < len(text) and not text[i].isspace():
        i += 1
    return text[start:i], i


def tokenize(line):
    """입력 문자열을 토큰 리스트로 바꾼다."""
    text = line.strip()
    tokens = []
    i = 0
    while i < len(text):
        if text[i].isspace():
            i += 1
            continue
        if text[i] == QUOTE:
            token, i = _read_quoted(text, i)
            if i < len(text) and not text[i].isspace():
                raise ParseError(UNBALANCED)  # "ab"c 처럼 닫는 따옴표에 글자가 붙음
        else:
            token, i = _read_plain(text, i)
        tokens.append(token)
    return tokens
