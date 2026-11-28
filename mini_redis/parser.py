"""입력 한 줄을 토큰 목록으로 나누는 파서.

규칙
- 공백으로 토큰을 나눈다.
- 큰따옴표 안의 공백은 값의 일부로 유지한다:  SET name "Kim Coding" -> ['SET', 'name', 'Kim Coding']
- 큰따옴표 자체는 값에 포함하지 않는다. ""는 빈 문자열 토큰이다.
- 따옴표가 닫히지 않으면 ParseError.
"""

QUOTE = '"'


class ParseError(Exception):
    """입력 형식 오류(닫히지 않은 따옴표 등)."""


def tokenize(line):
    """입력 문자열을 토큰 리스트로 바꾼다."""
    tokens = []
    buf = []
    in_quotes = False
    has_token = False  # "" 같은 빈 문자열도 토큰으로 인정하기 위한 표시
    for ch in line.strip():
        if ch == QUOTE:
            in_quotes = not in_quotes
            has_token = True
        elif ch.isspace() and not in_quotes:
            if has_token:
                tokens.append("".join(buf))
                buf = []
                has_token = False
        else:
            buf.append(ch)
            has_token = True
    if in_quotes:
        raise ParseError("ERR unbalanced quotes in request")
    if has_token:
        tokens.append("".join(buf))
    return tokens
