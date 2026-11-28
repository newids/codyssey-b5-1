# Mini Redis 미션 수행 가이드

미션: **정보를 엄청 빠르게 찾아주는 작은 저장소 만들기** (B5-1)

이 문서는 "무엇을, 어떤 순서로, 어떻게" 만들면 되는지 단계별로 안내합니다. 개념 설명은 `02_LEARNING.md`, 평가 대비 답변은 `03_EVALUATION.md`를 참고하세요.

---

## 0. 한눈에 보기

만들 것은 **터미널에서 동작하는 작은 Redis** 하나입니다.

```text
mini-redis> SET user:1 "Alice"
OK
mini-redis> GET user:1
"Alice"
```

이걸 위해 직접 만들어야 하는 부품은 딱 3개 + 조립 2개입니다.

| 순서 | 부품 | 역할 | 파일 |
| --- | --- | --- | --- |
| 1 | 이중 연결 리스트 | LRU 순서 관리, 해시맵 버킷 | `linked_list.py` |
| 2 | 해시맵 (체이닝) | key → 값 O(1) 조회 | `hash_map.py` |
| 3 | 최소 힙 | 가장 빨리 만료될 키 찾기 | `min_heap.py` |
| 4 | 저장소 엔진 | 위 3개를 조합해 SET/GET/LRU/TTL 구현 | `store.py` |
| 5 | 파서 + 명령 처리 + REPL | 입력 해석, 에러 처리, 출력 | `parser.py`, `commands.py`, `main.py` |

**핵심 원칙**: 아래(자료구조)부터 위(CLI)로 쌓고, 한 층을 만들 때마다 테스트로 확인한 뒤 다음 층으로 갑니다.

---

## 1. 시작 전 꼭 알아둘 제약

| 제약 | 의미 | 실수하기 쉬운 지점 |
| --- | --- | --- |
| `dict`, `set`, `collections` 금지 | 해시맵·캐시는 직접 구현 | **명령어 디스패치 테이블**도 dict로 만들면 안 됨 → `if/elif` 또는 직접 만든 `HashMap` 사용 |
| `heapq` 사용 불가 (힙 직접 구현) | `_heapify_up/down` 직접 작성 | |
| `list`는 "배열"로만 | 버킷 배열 `[None] * n`, 힙 저장소 정도는 OK | `list`로 key 검색(`in`, `index`)해서 해시맵을 흉내내면 안 됨 |
| 자료구조별 파일 분리 | 해시맵/연결 리스트/힙은 각각 다른 파일 | |
| docstring/주석 | 핵심 클래스·함수에 작성 | |
| Python 3.8+ | `match` 문, `list[int]` 같은 제네릭 표기 쓰지 않기 | 3.8에서 문법 에러 |
| 범위 밖 | 네트워크, 파일 저장, List/Set 타입, 멀티스레드 | 만들지 않아도 됨 |

---

## 2. 프로젝트 구조

```text
codyssey-b5-1/
├── main.py                 # REPL 진입점 (python3 main.py)
├── mini_redis/
│   ├── __init__.py
│   ├── linked_list.py      # Node, DoublyLinkedList
│   ├── hash_map.py         # HashMap (체이닝, 직접 만든 해시 함수)
│   ├── min_heap.py         # MinHeap
│   ├── store.py            # MiniRedis 엔진 (LRU + TTL + 메모리)
│   ├── parser.py           # 입력 한 줄 → 토큰 리스트
│   └── commands.py         # 명령 분기, 인자 검사, Redis 스타일 출력
└── tests/
    ├── test_linked_list.py
    ├── test_hash_map.py
    ├── test_min_heap.py
    ├── test_store.py
    └── test_commands.py
```

테스트 실행: `python3 -m unittest discover -s tests -v`

---

## 3. 전체 설계 그림

```text
              ┌──────────── MiniRedis (store.py) ─────────────┐
              │                                               │
  "user:1" ──▶│  HashMap  key ──▶ Entry(value, lru_node, expire_at)
              │                         │                     │
              │                         ▼                     │
              │  LRU 리스트  [최근] user:3 ⇄ user:2 ⇄ user:1 [오래됨]
              │                                    ▲ 제거 대상 │
              │                                               │
              │  TTL 힙     (expire_at, key) 최소값이 루트       │
              │                                               │
              │  used_memory / maxmemory / evicted_keys       │
              └───────────────────────────────────────────────┘
```

- **HashMap**의 값은 `Entry` 객체입니다. Entry가 **자기 LRU 노드의 위치(포인터)**를 들고 있다는 게 O(1) LRU의 핵심입니다.
- **LRU 리스트**: 앞(front) = 가장 최근 사용, 뒤(back) = 가장 오래된 것. 메모리가 넘치면 뒤에서부터 뺍니다.
- **TTL 힙**: `(만료시각, key)` 튜플을 넣습니다. 루트가 항상 "가장 빨리 만료될 키"입니다.

---

## 4. 단계별 구현

### Step 1. 이중 연결 리스트 (`linked_list.py`)

**목표**: `insert_front`, `insert_back`, `remove_front`, `remove_back`, `remove_node`, `move_to_front` 모두 O(1).

**팁: 센티넬(dummy) 노드를 쓰세요.** 맨 앞·맨 뒤에 빈 노드를 하나씩 두면 "리스트가 비었을 때", "첫 노드 삭제" 같은 예외 분기가 사라집니다.

```python
class Node:
    """리스트의 한 칸. prev/next 포인터와 data를 가진다."""
    __slots__ = ("prev", "next", "data")

    def __init__(self, data=None):
        self.prev = None
        self.next = None
        self.data = data


class DoublyLinkedList:
    """head/tail 센티넬을 사용하는 이중 연결 리스트. 모든 연산 O(1)."""

    def __init__(self):
        self._head = Node()          # 센티넬 (데이터 없음)
        self._tail = Node()          # 센티넬 (데이터 없음)
        self._head.next = self._tail
        self._tail.prev = self._head
        self._size = 0

    def _link_after(self, prev, node):
        """prev 바로 뒤에 node를 끼워 넣는다."""
        nxt = prev.next
        node.prev, node.next = prev, nxt
        prev.next = node
        nxt.prev = node
        self._size += 1
        return node

    def insert_front(self, data):
        return self._link_after(self._head, Node(data))   # 노드를 반환!

    def insert_back(self, data):
        return self._link_after(self._tail.prev, Node(data))

    def remove_node(self, node):
        """노드 참조만 있으면 앞뒤 포인터만 이어 붙여 O(1)로 뺀다."""
        node.prev.next = node.next
        node.next.prev = node.prev
        node.prev = node.next = None
        self._size -= 1
        return node.data

    def remove_front(self):
        return None if self._size == 0 else self.remove_node(self._head.next)

    def remove_back(self):
        return None if self._size == 0 else self.remove_node(self._tail.prev)

    def move_to_front(self, node):
        self.remove_node(node)
        self._link_after(self._head, node)

    def peek_back(self):
        """가장 뒤(=LRU에서 가장 오래된) 데이터. 비었으면 None."""
        return None if self._size == 0 else self._tail.prev.data

    def iter_nodes(self):
        node = self._head.next
        while node is not self._tail:
            nxt = node.next          # 순회 중 삭제돼도 안전하도록 미리 저장
            yield node
            node = nxt

    def __len__(self):
        return self._size
```

**체크포인트**
- [ ] `insert_front`가 **노드를 반환**한다 (나중에 LRU에서 이 노드를 기억해야 함)
- [ ] 빈 리스트에서 `remove_front/back` 호출 시 에러 없이 `None`
- [ ] `move_to_front` 후 순서와 `len`이 맞다

---

### Step 2. 해시맵 (`hash_map.py`)

**목표**: `put`, `get`, `remove`, `contains`, `keys`, `size` + 직접 설계한 해시 함수 + 체이닝 + 로드 팩터 0.75 초과 시 2배 확장.

**① 해시 함수 직접 만들기** — 파이썬 내장 `hash()` 대신 직접 짭니다. 대표적인 FNV-1a를 추천합니다.

```python
FNV_OFFSET = 2166136261
FNV_PRIME = 16777619
MASK_32 = 0xFFFFFFFF

def fnv1a_hash(key):
    """문자열을 UTF-8 바이트로 바꿔 한 바이트씩 XOR → 곱셈으로 섞는다."""
    h = FNV_OFFSET
    for byte in key.encode("utf-8"):
        h ^= byte
        h = (h * FNV_PRIME) & MASK_32     # 32비트로 자르기
    return h
```

**② 버킷 = 이중 연결 리스트** (Step 1 재사용). 버킷 배열은 고정 길이 `[None] * capacity`.

```python
INITIAL_CAPACITY = 8
MAX_LOAD_FACTOR = 0.75

class _Pair:
    __slots__ = ("key", "value")
    def __init__(self, key, value):
        self.key, self.value = key, value


class HashMap:
    """체이닝 방식 해시맵. 버킷마다 DoublyLinkedList를 둔다."""

    def __init__(self, capacity=INITIAL_CAPACITY):
        self._capacity = capacity
        self._buckets = [None] * capacity
        self._size = 0

    def _index(self, key):
        return fnv1a_hash(key) % self._capacity

    def _find_node(self, key):
        bucket = self._buckets[self._index(key)]
        if bucket is None:
            return None
        for node in bucket.iter_nodes():
            if node.data.key == key:
                return node
        return None

    def put(self, key, value):
        node = self._find_node(key)
        if node is not None:                 # 이미 있으면 값만 교체
            node.data.value = value
            return
        idx = self._index(key)
        if self._buckets[idx] is None:
            self._buckets[idx] = DoublyLinkedList()
        self._buckets[idx].insert_back(_Pair(key, value))
        self._size += 1
        if self._size / self._capacity > MAX_LOAD_FACTOR:
            self._resize(self._capacity * 2)

    def _resize(self, new_capacity):
        """버킷 수가 바뀌면 index도 바뀌므로 모든 원소를 다시 넣는다(rehash)."""
        old_buckets = self._buckets
        self._capacity = new_capacity
        self._buckets = [None] * new_capacity
        self._size = 0
        for bucket in old_buckets:
            if bucket is not None:
                for node in bucket.iter_nodes():
                    self.put(node.data.key, node.data.value)
```

`get`, `remove`, `contains`, `keys`, `size`도 같은 패턴(인덱스 계산 → 해당 버킷만 순회)으로 작성합니다.

**체크포인트**
- [ ] 같은 키를 두 번 `put`해도 `size`가 늘지 않는다
- [ ] 원소 7개 넣으면(7/8 = 0.875 > 0.75) capacity가 16이 된다
- [ ] 확장 후에도 모든 키를 `get`으로 찾을 수 있다
- [ ] **충돌 테스트**: capacity를 1로 만들어 모든 키가 한 버킷에 몰려도 정확히 동작한다

---

### Step 3. 최소 힙 (`min_heap.py`)

**목표**: `push`, `pop`, `peek`, `size`, `_heapify_up`, `_heapify_down`. 원소는 `(expire_at, key)` 튜플.

배열 인덱스 공식만 기억하면 됩니다: `부모 = (i-1)//2`, `왼쪽 = 2i+1`, `오른쪽 = 2i+2`.

```python
class MinHeap:
    """배열 기반 최소 힙. 루트(0번)가 항상 최솟값."""

    def __init__(self):
        self._items = []

    def push(self, item):
        self._items.append(item)                 # 맨 끝에 넣고
        self._heapify_up(len(self._items) - 1)   # 부모보다 작으면 위로

    def pop(self):
        if not self._items:
            return None
        last = self._items.pop()
        if not self._items:
            return last
        top = self._items[0]
        self._items[0] = last                    # 맨 끝 원소를 루트로 올리고
        self._heapify_down(0)                    # 자식보다 크면 아래로
        return top

    def peek(self):
        return self._items[0] if self._items else None

    def size(self):
        return len(self._items)

    def _heapify_up(self, i):
        while i > 0:
            parent = (i - 1) // 2
            if self._items[i] < self._items[parent]:
                self._items[i], self._items[parent] = self._items[parent], self._items[i]
                i = parent
            else:
                break

    def _heapify_down(self, i):
        n = len(self._items)
        while True:
            smallest = i
            left, right = 2 * i + 1, 2 * i + 2
            if left < n and self._items[left] < self._items[smallest]:
                smallest = left
            if right < n and self._items[right] < self._items[smallest]:
                smallest = right
            if smallest == i:
                break
            self._items[i], self._items[smallest] = self._items[smallest], self._items[i]
            i = smallest
```

튜플은 첫 원소(만료시각)부터 비교되므로 `(expire_at, key)`를 그대로 넣으면 됩니다.

**체크포인트**
- [ ] 무작위 숫자 1000개를 push 후 pop하면 오름차순으로 나온다
- [ ] 빈 힙에서 `pop/peek`은 `None`

---

### Step 4. 저장소 엔진 기본 (`store.py`)

여기서 세 자료구조를 조립합니다. 먼저 **Entry**와 **메모리 계산 함수**를 정의합니다.

```python
import time

class OutOfMemoryError(Exception):
    """단일 엔트리가 maxmemory보다 클 때."""


class _Entry:
    """HashMap에 저장되는 값. LRU 노드 위치와 만료 시각을 함께 들고 있다."""
    __slots__ = ("value", "lru_node", "expire_at")

    def __init__(self, value, lru_node):
        self.value = value
        self.lru_node = lru_node
        self.expire_at = None          # None = 만료 없음


def entry_size(key, value):
    """used_memory 공식: len(utf8(key)) + len(utf8(value))"""
    return len(key.encode("utf-8")) + len(value.encode("utf-8"))


class MiniRedis:
    def __init__(self, clock=time.time):
        self._data = HashMap()             # key -> _Entry
        self._lru = DoublyLinkedList()     # node.data = key, 앞=최근
        self._ttl_heap = MinHeap()         # (expire_at, key)
        self._clock = clock                # 테스트에서 가짜 시계 주입용
        self.used_memory = 0
        self.maxmemory = 0                 # 0 = 무제한
        self.evicted_keys = 0
```

**`clock`을 주입받는 이유**: TTL 테스트에서 진짜로 3초씩 기다리지 않고, 가짜 시계 값을 바꿔서 시간 경과를 흉내 낼 수 있습니다.

**모든 삭제가 지나가는 단 하나의 통로 `_delete`** — 데이터·LRU·메모리를 한 번에 정리합니다. 여기만 정확하면 DEL / 만료 / LRU 제거가 모두 일관됩니다.

```python
    def _delete(self, key):
        entry = self._data.get(key)
        if entry is None:
            return False
        self._data.remove(key)                       # 1) 데이터
        self._lru.remove_node(entry.lru_node)        # 2) LRU (O(1))
        self.used_memory -= entry_size(key, entry.value)  # 3) 메모리
        return True                                  # 힙은 lazy deletion (Step 6)
```

**"살아있는 키만" 가져오는 `_get_alive`** — 모든 키 기반 명령은 이걸로 시작합니다(공통 규칙: 만료 여부 먼저 확인).

```python
    def _get_alive(self, key):
        entry = self._data.get(key)
        if entry is None:
            return None
        if entry.expire_at is not None and entry.expire_at <= self._clock():
            self._delete(key)          # 만료됐으면 지우고 '없는 키' 취급
            return None
        return entry
```

**GET / DEL / EXISTS / DBSIZE / KEYS**

```python
    def get(self, key):
        entry = self._get_alive(key)
        if entry is None:
            return None                              # LRU 갱신 안 함
        self._lru.move_to_front(entry.lru_node)      # 성공했을 때만 갱신
        return entry.value

    def delete(self, key):
        return self._get_alive(key) is not None and self._delete(key)

    def exists(self, key):
        return self._get_alive(key) is not None

    def dbsize(self):
        return self._data.size()

    def keys(self):
        return self._data.keys()
```

---

### Step 5. 메모리 관리 + LRU 자동 제거

**SET의 흐름** (이 순서가 중요합니다)

```text
1. 새 엔트리 크기 계산
2. maxmemory > 0 이고 엔트리 크기 > maxmemory → OOM 에러 (아무것도 바꾸지 않음)
3. 기존 키가 살아있으면 → 기존 크기 빼기, 값 교체, TTL 초기화, LRU 맨 앞으로
   없으면            → LRU 맨 앞에 노드 추가, HashMap에 Entry 저장
4. used_memory += 새 엔트리 크기
5. used_memory > maxmemory 인 동안 LRU 맨 뒤 키를 제거, evicted_keys += 1
```

```python
    def set(self, key, value):
        new_size = entry_size(key, value)
        if self.maxmemory > 0 and new_size > self.maxmemory:
            raise OutOfMemoryError()
        entry = self._get_alive(key)
        if entry is None:
            node = self._lru.insert_front(key)
            self._data.put(key, _Entry(value, node))
        else:
            self.used_memory -= entry_size(key, entry.value)
            entry.value = value
            entry.expire_at = None                   # 덮어쓰면 TTL 초기화
            self._lru.move_to_front(entry.lru_node)
        self.used_memory += new_size
        self._evict_if_needed()

    def _evict_if_needed(self):
        while self.maxmemory > 0 and self.used_memory > self.maxmemory:
            lru_key = self._lru.peek_back()
            if lru_key is None:
                break
            self._delete(lru_key)
            self.evicted_keys += 1
```

방금 SET한 키는 LRU 맨 앞에 있고 크기도 `maxmemory` 이하이므로, 제거 루프가 그 키까지 지우는 일은 없습니다.

**예시로 손계산 해보기** (`maxmemory = 30`)

| 명령 | 엔트리 크기 | used_memory | 동작 |
| --- | --- | --- | --- |
| `SET user:1 "Alice"` | 6 + 5 = 11 | 11 | |
| `SET user:2 "Bob"` | 6 + 3 = 9 | 20 | |
| `SET user:3 "Charlie"` | 6 + 7 = 13 | 33 → **22** | 30 초과 → LRU인 `user:1`(11) 제거 |

미션 예시의 `used_memory:22`, `evicted_keys:1`과 일치합니다.

---

### Step 6. TTL (힙 + lazy deletion)

**EXPIRE / TTL**

```python
    def expire(self, key, seconds):
        entry = self._get_alive(key)
        if entry is None:
            return False                             # (integer) 0
        if seconds <= 0:
            self._delete(key)                        # 즉시 만료
            return True
        entry.expire_at = self._clock() + seconds
        self._ttl_heap.push((entry.expire_at, key))
        return True

    def ttl(self, key):
        entry = self._get_alive(key)
        if entry is None:
            return -2
        if entry.expire_at is None:
            return -1
        return int(entry.expire_at - self._clock())  # 2.99초 → 2
```

**힙에서 만료된 키 청소 (매 명령 실행 전에 호출)**

```python
    def purge_expired(self):
        now = self._clock()
        while self._ttl_heap.size() > 0 and self._ttl_heap.peek()[0] <= now:
            expire_at, key = self._ttl_heap.pop()
            entry = self._data.get(key)
            # 힙 정보가 '최신'일 때만 삭제 (lazy deletion 검증)
            if entry is not None and entry.expire_at == expire_at:
                self._delete(key)
```

**왜 `entry.expire_at == expire_at`을 확인하나요?**
힙에서 임의 원소를 지우는 건 O(n)이라, DEL·SET 덮어쓰기·EXPIRE 재설정 때 힙은 건드리지 않습니다. 그 결과 힙에는 "낡은 기록"이 남을 수 있는데, 꺼낼 때 실제 Entry의 만료 시각과 비교해 다르면 그냥 버리는 방식이 **lazy deletion**입니다.

| 상황 | 힙에 남은 것 | 꺼낼 때 판단 |
| --- | --- | --- |
| `DEL user:2` 후 | `(t, "user:2")` | Entry 없음 → 무시 |
| `SET user:2 x`로 덮어씀 | `(t, "user:2")` | `expire_at`이 None → 무시 |
| `EXPIRE user:2 100` 재설정 | `(t_old, ...)`, `(t_new, ...)` | t_old ≠ 현재 값 → 무시 |

만료 처리는 두 겹으로 동작합니다.
- **적극적 청소**: 매 명령 전에 `purge_expired()` → `DBSIZE`, `KEYS`가 정확해짐
- **접근 시 확인**: `_get_alive()` → 혹시 놓친 경우에도 안전

---

### Step 7. 파서 + 명령 처리 + REPL

**① 토크나이저 (`parser.py`)** — 공백으로 나누되, 큰따옴표 안의 공백은 유지합니다.

```python
class ParseError(Exception):
    pass


def tokenize(line):
    """'SET name "Kim Coding"' → ['SET', 'name', 'Kim Coding']"""
    tokens, buf = [], []
    in_quotes = False
    has_token = False                 # "" (빈 문자열)도 토큰으로 인정하기 위함
    for ch in line.strip():
        if ch == '"':
            in_quotes = not in_quotes
            has_token = True
        elif ch.isspace() and not in_quotes:
            if has_token:
                tokens.append("".join(buf))
                buf, has_token = [], False
        else:
            buf.append(ch)
            has_token = True
    if in_quotes:
        raise ParseError("ERR unbalanced quotes in request")
    if has_token:
        tokens.append("".join(buf))
    return tokens
```

**② 명령 처리 (`commands.py`)** — dict 없이 `if/elif`로 분기합니다. 명령어는 대소문자 무시(`upper()`), 에러 메시지에는 사용자가 입력한 그대로 넣습니다.

```python
OK = "OK"
NIL = "(nil)"
OOM_ERROR = "(error) OOM command not allowed when used_memory > 'maxmemory'"
NOT_INTEGER = "(error) ERR value is not an integer or out of range"


def integer(n):
    return "(integer) {}".format(n)


def wrong_args(cmd):
    return "(error) ERR wrong number of arguments for '{}' command".format(cmd)


def parse_int(text):
    """int()는 ' 5', '1_000'도 통과시키므로 숫자만 엄격히 허용한다."""
    digits = text[1:] if text.startswith("-") else text
    if not (digits.isascii() and digits.isdigit()):
        raise ValueError(text)
    return int(text)


def execute(db, tokens):
    if not tokens:
        return ""
    name, args = tokens[0], tokens[1:]
    cmd = name.upper()
    db.purge_expired()

    if cmd == "SET":
        if len(args) != 2:
            return wrong_args(name)
        try:
            db.set(args[0], args[1])
        except OutOfMemoryError:
            return OOM_ERROR
        return OK
    if cmd == "GET":
        if len(args) != 1:
            return wrong_args(name)
        value = db.get(args[0])
        return NIL if value is None else '"{}"'.format(value)
    # DEL, EXISTS, DBSIZE, KEYS, EXPIRE, TTL, CONFIG, INFO 도 같은 패턴
    return "(error) ERR unknown command '{}'".format(name)
```

명령별 인자 개수와 출력 정리:

| 명령 | 인자 수 | 성공 출력 | 기타 |
| --- | --- | --- | --- |
| `SET k v` | 2 | `OK` | OOM 에러 가능 |
| `GET k` | 1 | `"v"` / `(nil)` | |
| `DEL k` | 1 | `(integer) 1` / `0` | |
| `EXISTS k` | 1 | `(integer) 1` / `0` | |
| `DBSIZE` | 0 | `(integer) N` | |
| `KEYS` | 0 | `1. "k1"` … / `(empty array)` | |
| `EXPIRE k s` | 2 | `(integer) 1` / `0` | s 정수 아니면 정수 에러 |
| `TTL k` | 1 | `(integer) N` / `-1` / `-2` | |
| `CONFIG SET maxmemory n` | 3 | `OK` | n이 음수·문자면 정수 에러 |
| `INFO memory` | 1 | `used_memory:…` 3줄 | |

**③ REPL (`main.py`)**

```python
def main():
    db = MiniRedis()
    while True:
        try:
            line = input("mini-redis> ")
        except (EOFError, KeyboardInterrupt):   # Ctrl+D / Ctrl+C
            print()
            break
        if line.strip().lower() in ("exit", "quit"):
            break
        try:
            tokens = tokenize(line)
        except ParseError as e:
            print("(error) {}".format(e))
            continue
        output = execute(db, tokens)
        if output:
            print(output)


if __name__ == "__main__":
    main()
```

---

### Step 8. 테스트

표준 라이브러리 `unittest`만으로 충분합니다. TTL은 **가짜 시계**로 테스트합니다.

```python
import unittest
from mini_redis.store import MiniRedis


class FakeClock:
    def __init__(self):
        self.now = 1000.0
    def __call__(self):
        return self.now


class TestTTL(unittest.TestCase):
    def test_expired_key_returns_nil_after_time_passes(self):
        clock = FakeClock()
        db = MiniRedis(clock=clock)
        db.set("user:2", "Bob")
        db.expire("user:2", 3)

        clock.now += 3                  # 3초 경과

        self.assertIsNone(db.get("user:2"))
        self.assertEqual(db.ttl("user:2"), -2)
```

**꼭 넣어야 할 테스트 시나리오**

| 영역 | 시나리오 |
| --- | --- |
| 연결 리스트 | 빈 리스트 삭제, 단일 노드 삭제, move_to_front 후 순서 |
| 해시맵 | 덮어쓰기 시 size 유지, 7번째 put에서 확장, 충돌 버킷(capacity=1), 없는 키 remove |
| 힙 | 무작위 1000개 정렬 결과, 빈 힙 pop |
| LRU | 미션 예시(used 22, evicted 1), GET이 순서를 바꿔 다른 키가 제거됨 |
| OOM | 엔트리 크기 > maxmemory면 저장 안 됨, 기존 값도 유지 |
| TTL | 만료 후 GET `(nil)`, TTL `-2`, 만료 없는 키 `-1`, SET 덮어쓰기 후 `-1`, EXPIRE 0 즉시 삭제 |
| lazy deletion | DEL 후 같은 키 재SET → 예전 힙 기록 때문에 지워지지 않음 |
| 명령 | 대소문자 무시, 인자 개수 에러, 정수 파싱 에러, unknown command, 따옴표 값 |

---

## 5. 직접 확인할 실행 시나리오

`python3 main.py`로 실행한 뒤 아래를 그대로 입력해보세요.

```text
mini-redis> CONFIG SET maxmemory 30
OK
mini-redis> SET user:1 "Alice"
OK
mini-redis> SET user:2 "Bob"
OK
mini-redis> SET user:3 "Charlie"
OK
mini-redis> GET user:1
(nil)
mini-redis> INFO memory
used_memory:22
maxmemory:30
evicted_keys:1
mini-redis> EXPIRE user:2 3
(integer) 1
mini-redis> TTL user:2
(integer) 2
(3초 기다린 뒤)
mini-redis> GET user:2
(nil)
mini-redis> TTL user:2
(integer) -2
mini-redis> SET big "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
(error) OOM command not allowed when used_memory > 'maxmemory'
mini-redis> HELLO
(error) ERR unknown command 'HELLO'
mini-redis> quit
```

---

## 6. 자주 하는 실수 모음

| 증상 | 원인 | 해결 |
| --- | --- | --- |
| DEL 후 LRU 제거 시 이미 없는 키를 지우려 함 | `_delete`에서 LRU 노드를 안 뺌 | 삭제는 반드시 `_delete` 하나로 |
| `used_memory`가 점점 틀어짐 | 덮어쓰기 때 기존 크기를 안 뺌 / 바이트 대신 글자 수 사용 | `encode("utf-8")` 길이, 덮어쓰기 시 차감 |
| 한글 값에서 메모리 계산 오류 | `len("가")`=1, 바이트는 3 | UTF-8 바이트 길이 사용 |
| 다시 SET한 키가 갑자기 사라짐 | 힙의 낡은 기록으로 삭제 | `entry.expire_at == expire_at` 검증 |
| `DBSIZE`가 만료된 키까지 셈 | 접근 시 확인만 함 | 매 명령 전 `purge_expired()` |
| 만료된 키를 GET했더니 LRU가 갱신됨 | 만료 확인 전에 move_to_front | `_get_alive` 먼저, 성공 시에만 갱신 |
| `EXPIRE k 1_000`이 통과함 | 파이썬 `int()` 허용 범위가 넓음 | `parse_int`로 엄격 검사 |
| 확장 후 키를 못 찾음 | 리사이즈 때 rehash 안 함 | 새 capacity로 인덱스 다시 계산 |

---

## 7. 제출 전 체크리스트

- [ ] `dict`, `set`, `collections`, `heapq`를 쓰지 않았다 (`grep -rnwE "dict|set|collections|heapq" mini_redis/` 결과를 훑어보고, `{"a": 1}` 같은 dict 리터럴도 없는지 확인. `db.set(` 같은 메서드 이름은 괜찮음)
- [ ] 해시맵 / 연결 리스트 / 힙이 각각 별도 파일이다
- [ ] 핵심 클래스·함수에 docstring이 있다
- [ ] 미션 예시 시나리오 출력이 그대로 나온다
- [ ] 에러 4종(unknown / 인자 수 / 정수 / OOM) 출력이 표준 형식이다
- [ ] `exit`, `quit`으로 종료된다
- [ ] 모든 테스트가 통과한다
- [ ] `03_EVALUATION.md`, `04_EVALUATION_ANSWERS.md`의 질문에 코드 위치를 짚으며 답할 수 있다

---

## 8. 보너스 과제 팁

| 보너스 | 접근 방법 |
| --- | --- |
| 1. 동적 배열 | `capacity` 고정 배열 + `size`, 가득 차면 2배 배열 만들어 복사. 해시맵 버킷과 힙 저장소를 이걸로 교체 |
| 2. 스택/큐/덱 문서 | `STACK_QUEUE_DEQUE.md` 작성. 이중 연결 리스트 하나로 셋 다 구현 가능함을 보여주면 좋음 |
| 3. 이진 트리 순회 | 재귀로 전위/중위/후위, 레벨 순회는 직접 만든 큐(연결 리스트) 사용 |
| 4. BST | 삭제는 자식 0/1/2개 세 경우 분기. 2개면 중위 후속자로 대체 |
| 5. Pub/Sub | 채널명 → 구독자 목록을 직접 만든 HashMap에, 구독자별 메시지 버퍼를 연결 리스트(큐)로. CLI 단일 프로세스이므로 `SUBSCRIBE`한 가상 클라이언트의 버퍼를 출력하는 방식으로 단순화 |

> 이 저장소는 위 다섯 가지를 모두 구현했습니다. 결과는 `README.md`의 "보너스 과제" 절, 시연은 `python3 demo/bonus_demo.py`를 참고하세요. 트리 순회는 재귀 대신 직접 만든 스택/큐로 구현해 재귀 한도 문제를 피했습니다.
