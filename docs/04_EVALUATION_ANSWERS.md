# B5-1 평가문항 답변서

`B5-1 평가문항.md`의 항목마다 **한 줄 핵심 → 근거 → 보여줄 코드/시연** 순서로 정리했습니다.
코드 위치는 `01_GUIDE.md`의 설계(`linked_list.py`, `hash_map.py`, `min_heap.py`, `store.py`, `commands.py`, `parser.py`, `repl.py`, `main.py`)를 기준으로 합니다. 실제 구현은 `mini_redis/` 패키지에 있고, 실행·테스트·시연 방법은 루트 `README.md`에 정리했습니다.

> 답변 요령: 핵심 문장을 먼저 말하고, 바로 코드 화면이나 실행 결과를 보여 줍니다. 길게 말하는 것보다 근거를 보여 주는 쪽이 설득력이 큽니다.

---

## 항목 1. 기능 동작 (시연형)

평가자 앞에서 아래 입력을 차례로 실행하면 항목 1의 다섯 가지를 모두 보여 줄 수 있습니다.

### 1-1. String 기본 명령 6종

**핵심**: 6개 명령 모두 Redis 스타일(`OK`, `"value"`, `(nil)`, `(integer) N`)로 출력됩니다.

```text
mini-redis> SET name "Kim Coding"
OK
mini-redis> GET name
"Kim Coding"
mini-redis> EXISTS name
(integer) 1
mini-redis> DBSIZE
(integer) 1
mini-redis> KEYS
1. "name"
mini-redis> DEL name
(integer) 1
mini-redis> DEL name
(integer) 0
mini-redis> EXISTS name
(integer) 0
mini-redis> KEYS
(empty array)
```

- 따옴표 값(공백 포함)은 `parser.py`의 `tokenize`가 처리합니다.
- 명령어는 대소문자를 구분하지 않습니다(`get name`도 동작).

### 1-2. LRU 자동 제거

**핵심**: `maxmemory`를 넘으면 가장 오래 사용되지 않은 키부터 지웁니다. GET으로 사용하면 순서가 바뀝니다.

```text
mini-redis> CONFIG SET maxmemory 30
OK
mini-redis> SET user:1 "Alice"        # 6+5 = 11  → used 11
OK
mini-redis> SET user:2 "Bob"          # 6+3 = 9   → used 20
OK
mini-redis> SET user:3 "Charlie"      # 6+7 = 13  → used 33 > 30 → user:1 제거 → 22
OK
mini-redis> GET user:1
(nil)
```

**GET이 LRU를 갱신한다는 것까지 보여 주기** (평가자가 "오래된 순서가 아니라 오래 안 쓴 순서인가?"를 물을 때):

```text
mini-redis> GET user:2                # user:2를 최근 사용으로 갱신
"Bob"
mini-redis> SET user:4 "Dan"          # 9 추가 → 31 > 30 → LRU인 user:3 제거
OK
mini-redis> KEYS                      # user:2, user:4만 남음
```

### 1-3. INFO memory

**핵심**: `used_memory`는 `Σ(UTF-8 key 바이트 + UTF-8 value 바이트)`, `maxmemory`는 설정값(0=무제한), `evicted_keys`는 **LRU로 제거된 키 수만** 누적합니다.

```text
mini-redis> INFO memory          # 1-2 앞부분(user:3까지 SET) 직후라면
used_memory:22
maxmemory:30
evicted_keys:1
mini-redis> INFO memory          # 1-2의 GET user:2 → SET user:4까지 실행한 뒤라면
used_memory:18                   # user:2(9) + user:4(9)
maxmemory:30
evicted_keys:2                   # user:1, user:3
```

| 규칙 | 확인 포인트 |
| --- | --- |
| 바이트 단위 | `SET k "가"` → 1 + 3 = 4 (글자 수 2가 아님) |
| 오버헤드 제외 | 노드·버킷·포인터는 세지 않음 |
| `evicted_keys` 범위 | DEL, TTL 만료는 세지 않음. LRU 제거만 셈 |
| 덮어쓰기 | 기존 크기를 빼고 새 크기를 더함 |

### 1-4. TTL 관리

**핵심**: `EXPIRE`는 있으면 1, 없으면 0. `TTL`은 남은 초 / 만료 없음 `-1` / 키 없음 `-2`. 만료된 키는 접근하면 바로 지워집니다.

```text
mini-redis> EXPIRE user:2 3
(integer) 1
mini-redis> TTL user:2
(integer) 2                 # 2.99초를 정수로 버림
mini-redis> TTL user:4
(integer) -1
mini-redis> EXPIRE nokey 10
(integer) 0
(3초 대기)
mini-redis> GET user:2
(nil)
mini-redis> TTL user:2
(integer) -2
mini-redis> SET user:4 "Dan2"   # 덮어쓰기 → TTL 초기화
OK
mini-redis> TTL user:4
(integer) -1
```

- `EXPIRE k 0`(또는 음수)은 즉시 삭제 후 `(integer) 1`.
- 만료 처리는 두 겹: 매 명령 전 `purge_expired()`(힙 루트 확인) + 키 접근 시 `_get_alive()`.

### 1-5. 에러 처리

**핵심**: 네 가지 에러 모두 `(error) ...` 표준 형식입니다.

```text
mini-redis> HELLO
(error) ERR unknown command 'HELLO'
mini-redis> GET
(error) ERR wrong number of arguments for 'GET' command
mini-redis> CONFIG SET maxmemory abc
(error) ERR value is not an integer or out of range
mini-redis> EXPIRE user:4 3.5
(error) ERR value is not an integer or out of range
mini-redis> SET big "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"   # 3+36 = 39 > 30
(error) OOM command not allowed when used_memory > 'maxmemory'
```

- OOM이면 **아무것도 바꾸지 않습니다**. 기존 키를 큰 값으로 덮어쓰려 해도 옛 값이 남습니다.
- 음수 maxmemory(`-1`)도 정수 에러입니다(0 이상만 허용).

---

## 항목 2. 기본 자료구조 설명

### 2-1. 이중 연결 리스트: 노드 구조와 O(1) 구성

**한 줄**: "노드가 `prev`·`next`를 모두 갖고, 양 끝에 센티넬 노드를 둬서 어떤 연산이든 포인터 4개 정도만 바꾸면 끝나게 만들었습니다."

- **노드**: `Node(prev, next, data)`. `__slots__`로 필드를 고정했습니다.
- **센티넬**: `head`·`tail` 더미 노드 때문에 "빈 리스트", "첫/끝 노드" 같은 예외 분기가 없습니다.
- **O(1)인 이유**: 반복문이 없습니다. 모든 연산이 `_link_after(prev, node)`(끼우기)와 `remove_node(node)`(떼기)의 조합입니다.

| 메서드 | 동작 |
| --- | --- |
| `insert_front` / `insert_back` | `head` 뒤 / `tail.prev` 뒤에 끼움. **노드를 반환**(LRU가 기억) |
| `remove_front` / `remove_back` | `head.next` / `tail.prev`를 떼어냄. 비었으면 `None` |
| `remove_node(node)` | `node.prev.next = node.next`, `node.next.prev = node.prev` |
| `move_to_front(node)` | `remove_node` + `head` 뒤에 다시 끼움 |

**왜 "이중"인가**: 노드를 떼려면 앞 노드를 알아야 합니다. 단일 리스트는 앞 노드를 찾는 데 O(n)이 들고, 이중 리스트는 `node.prev`로 바로 압니다.

**보여줄 코드**: `linked_list.py`의 `_link_after`, `remove_node`, `move_to_front`

### 2-2. 직접 설계한 해시 함수

**한 줄**: "문자열 키를 받아 UTF-8 바이트로 바꾸고, 바이트마다 XOR 후 소수를 곱하는 FNV-1a로 32비트 정수를 만든 뒤, 버킷 수로 나눈 나머지를 인덱스로 씁니다."

```text
입력: key(str)
 1) key.encode("utf-8")              → 바이트 열 (한글도 처리)
 2) h = 2166136261                   (FNV offset basis)
 3) 바이트마다: h ^= byte
               h = (h * 16777619) & 0xFFFFFFFF   (FNV prime, 32비트로 자름)
 4) index = h % capacity
```

| 예시 키 | 해시값 | capacity 8 | capacity 16 |
| --- | --- | --- | --- |
| `user:1` | 1830439627 | 3 | 11 |
| `user:2` | 1847217246 | 6 | 14 |
| `user:3` | 1863994865 | 1 | 1 |

- **이 방식을 고른 이유**: 마지막 글자 하나만 달라도 결과가 크게 달라져(눈사태 효과) `user:1`, `user:2` 같은 비슷한 키가 고르게 퍼집니다. 같은 입력은 항상 같은 값이 나옵니다(결정적).
- **파이썬 `hash()`를 안 쓴 이유**: 직접 설계가 요구사항이고, 문자열 `hash()`는 실행마다 값이 바뀝니다(해시 랜덤화).

**보여줄 코드**: `hash_map.py`의 `fnv1a_hash`, `_index`

### 2-3. 체이닝 충돌 해결

**한 줄**: "버킷마다 이중 연결 리스트를 두고, 같은 인덱스로 온 키는 그 리스트 뒤에 붙입니다. 조회는 해당 버킷의 리스트만 훑으며 키를 비교합니다."

- **버킷 배열**: 고정 길이 `[None] * capacity`. 처음 쓰일 때만 `DoublyLinkedList()`를 만듭니다(빈 버킷은 메모리를 거의 안 씀).
- **노드 데이터**: `_Pair(key, value)`. 해시가 같아도 키가 다를 수 있으므로 **키 자체를 비교**합니다.
- **연산**: `put`은 같은 키가 있으면 값만 바꾸고(size 유지) 없으면 `insert_back`. `remove`는 찾은 노드를 `remove_node`로 O(1)에 뗍니다.
- **버킷으로 이중 연결 리스트를 고른 이유**: 2-1의 자료구조를 재사용하고, 찾은 노드를 O(1)로 삭제할 수 있기 때문입니다. 로드 팩터를 0.75 이하로 유지하므로 체인이 짧아 순회 비용은 평균 O(1)입니다.
- **검증**: capacity를 1로 만들어 모든 키를 한 버킷에 몰아도 put/get/remove가 정확하게 동작하는 테스트를 둡니다.

**보여줄 코드**: `hash_map.py`의 `_find_node`, `put`, `remove`

### 2-4. 로드 팩터 0.75 초과 시 2배 확장

**한 줄**: "put으로 size가 늘 때마다 `size / capacity`를 검사하고, 0.75를 넘으면 2배 크기의 새 버킷 배열을 만들어 모든 키를 새 capacity 기준으로 다시 넣습니다."

1. `put`에서 새 키 추가 후 `size / capacity > 0.75` 검사 (8칸이면 7번째 키에서 7/8 = 0.875)
2. 기존 버킷 배열을 `old_buckets`로 보관
3. `capacity *= 2`, `buckets = [None] * capacity`, `size = 0`
4. `old_buckets`의 모든 노드를 돌며 다시 `put` → **인덱스를 새로 계산**(rehash)
5. 위 표처럼 `user:1`은 3번에서 11번 버킷으로 옮겨집니다. 옮기지 않으면 확장 후 키를 못 찾습니다.

- 확장 한 번은 O(n)이지만, 2배씩 늘리므로 n번 삽입 동안 총 복사량이 2n 미만이라 **분할 상환 O(1)**입니다.
- 확장 직후 로드 팩터는 0.375 근처라 재귀적으로 다시 확장되지 않습니다.

**보여줄 코드**: `hash_map.py`의 `put` 끝부분, `_resize`

**보여줄 시연**: `python3 demo/run_demo.py`의 마지막 2-4 부분. 7번째 키를 넣기 전후의 버킷 수와 키 위치를 출력합니다. 재생기(`demo/player/index.html`)의 2-4에서는 키를 옮기는 과정을 한 단계씩 볼 수 있습니다.

---

## 항목 3. 조합 설계 설명

### 3-1. 해시맵 + 이중 연결 리스트의 역할

**한 줄**: "해시맵은 '어디 있는지'를, 리스트는 '얼마나 최근에 썼는지'를 담당합니다. 하나만으로는 둘 다 O(1)로 할 수 없습니다."

| 자료구조 | 저장 내용 | 담당 |
| --- | --- | --- |
| 해시맵 | `key → _Entry(value, lru_node, expire_at)` | 키로 값과 **리스트 노드 위치**를 O(1)에 찾음 |
| 이중 연결 리스트 | `node.data = key`, 앞=최근 / 뒤=가장 오래됨 | 사용 순서 유지, 맨 뒤 = 제거 대상 |

- 해시맵만 있으면: 순서가 없어 LRU 키를 찾으려면 전체 스캔 O(n).
- 리스트만 있으면: 특정 키를 찾으려면 순회 O(n).
- **연결 고리**: `_Entry.lru_node`(해시맵 → 리스트)와 `node.data = key`(리스트 → 해시맵). 서로를 가리켜서 양쪽 어디서 출발해도 O(1)입니다.

### 3-2. O(1) LRU 원리: 조회 + 갱신

**한 줄**: "해시로 노드를 O(1)에 찾고, 그 노드를 `prev/next`만 바꿔 O(1)에 맨 앞으로 옮깁니다. 제거는 맨 뒤 노드라 O(1)입니다."

| 단계 | 연산 | 비용 |
| --- | --- | --- |
| 조회 | `HashMap.get(key)` → `entry.lru_node` | 평균 O(1) |
| 갱신 | `move_to_front(entry.lru_node)` | O(1) (포인터 교체) |
| 제거 대상 찾기 | `peek_back()` | O(1) |
| 제거 | `HashMap.remove(key)` + `remove_node(node)` | 평균 O(1) |

### 3-3. TTL에 힙을 쓴 이유

**한 줄**: "만료 처리에 필요한 질문은 '가장 빨리 만료되는 키가 이미 지났나?' 하나뿐이고, 최소 힙은 그 최솟값을 루트에서 O(1)로 보여 줍니다."

| 방법 | 최솟값 확인 | 추가 | 매 명령 확인 비용 |
| --- | --- | --- | --- |
| 전체 스캔 | O(n) | O(1) | O(n) |
| 정렬 리스트 | O(1) | O(n) | O(1) |
| **최소 힙** | **O(1)** | **O(log n)** | **O(1)** + 만료 1개당 O(log n) |

- 원소는 `(expire_at, key)` 튜플이라 만료 시각 순으로 정렬됩니다.
- 전체 정렬이 필요 없고 "최솟값만" 필요하므로 힙이 가장 경제적입니다.
- **lazy deletion**: 힙 중간 삭제는 O(n)이라 DEL·덮어쓰기·EXPIRE 재설정 때 힙은 건드리지 않습니다. 꺼낼 때 `entry.expire_at == expire_at`인 경우만 삭제하고 나머지 낡은 기록은 버립니다.

**보여줄 코드**: `min_heap.py`의 `_heapify_up/_heapify_down`, `store.py`의 `purge_expired`

### 3-4. 메모리 초과 시 eviction 흐름

**한 줄**: "SET 후 `used_memory`가 `maxmemory`를 넘으면, 넘지 않을 때까지 LRU 맨 뒤 키를 지우고 지울 때마다 `used_memory`를 빼고 `evicted_keys`를 1 올립니다."

```text
SET key value
 1) new_size = len(utf8(key)) + len(utf8(value))
 2) maxmemory > 0 and new_size > maxmemory → OOM 에러, 상태 변경 없음
 3) 기존 키(살아있음): used_memory -= 옛 크기, 값 교체, TTL 초기화, move_to_front
    새 키:             insert_front(key)로 노드 생성, HashMap.put(key, Entry)
 4) used_memory += new_size
 5) while maxmemory > 0 and used_memory > maxmemory:
        lru_key = peek_back()
        _delete(lru_key)          → HashMap 제거, 리스트 노드 제거, used_memory -= 크기
        evicted_keys += 1
```

**`used_memory`가 바뀌는 모든 지점** (전부 이 두 곳만 지남):

| 상황 | 변화 | 통로 |
| --- | --- | --- |
| 새 키 SET | `+ new_size` | `set` |
| 덮어쓰기 SET | `- old + new` | `set` |
| DEL / TTL 만료 / LRU 제거 | `- size` | `_delete` |

- 방금 SET한 키는 리스트 맨 앞이고 크기가 `maxmemory` 이하(아니면 2단계에서 OOM)이므로 스스로 제거되지 않습니다.
- `used_memory == maxmemory`는 초과가 아니므로 제거하지 않습니다(`>` 비교).

### 3-5. GET 전체 흐름

**한 줄**: "만료 확인 → 만료면 삭제하고 (nil) → 살아 있으면 값을 반환하고 그때만 LRU를 갱신합니다."

```text
GET key
 0) execute()가 명령 전에 purge_expired() 호출 (힙 루트부터 지난 키 청소)
 1) 인자 수 검사 (1개 아니면 wrong number of arguments)
 2) _get_alive(key)
    a) HashMap.get(key) 없음                    → (nil), LRU 갱신 없음
    b) expire_at ≠ None 이고 expire_at ≤ now    → _delete(key) 후 (nil), LRU 갱신 없음
    c) 살아 있음                                → entry 반환
 3) move_to_front(entry.lru_node)              ← 반환에 성공한 경우에만
 4) "value" 출력
```

**보여줄 코드**: `store.py`의 `_get_alive`, `get`

---

## 항목 4. 확장 질문

### 4-1. LRU 대신 LFU를 구현한다면?

**한 줄**: "'최근 사용 순서' 리스트 하나를 '사용 횟수별 리스트 묶음'으로 바꾸고, 최소 빈도를 변수로 기억하면 O(1) LFU가 됩니다."

**변경 내용 (O(1) LFU)**

| 구성 | LRU (현재) | LFU (변경) |
| --- | --- | --- |
| Entry | `value, lru_node, expire_at` | + `freq` (사용 횟수) |
| 순서 구조 | 이중 연결 리스트 1개 | `freq → 이중 연결 리스트` 해시맵 (빈도별 버킷) |
| 추가 상태 | 없음 | `min_freq` (현재 최소 빈도) |
| 제거 대상 | 리스트 맨 뒤 | `min_freq` 리스트의 맨 뒤 (빈도가 같으면 가장 오래 안 쓴 키) |

**동작**
- 새 키: `freq = 1`, 빈도 1 리스트 맨 앞에 추가, `min_freq = 1`
- 접근(GET/SET): 현재 빈도 리스트에서 `remove_node` → `freq += 1` → 새 빈도 리스트 맨 앞에 삽입. 옛 리스트가 비었고 그게 `min_freq`였다면 `min_freq += 1`
- 제거: `min_freq` 리스트의 `remove_back`

**추가로 고려할 점**
- **빈도 고착 문제**: 예전에 많이 쓰였지만 지금은 안 쓰는 키가 계속 남습니다. 시간이 지나면 빈도를 줄이는 **감쇠(decay)**가 필요합니다. 실제 Redis LFU는 로그 스케일 카운터와 감쇠 시간을 씁니다.
- 직접 만든 해시맵이 문자열 키만 받는다면 빈도 버킷은 `str(freq)`를 키로 쓰거나 정수 해시를 지원하도록 확장합니다.
- 더 간단한 대안: `(freq, last_access, key)` 최소 힙 + lazy deletion. 구현은 쉽지만 O(log n)입니다.

### 4-2. 데이터가 10만 건이면 병목은?

**한 줄**: "평균 O(1) 연산은 10만 건에서도 문제없지만, 전체를 한 번에 다루는 작업(확장 rehash, KEYS, 만료 일괄 청소)과 힙에 쌓이는 낡은 기록이 병목이 됩니다."

| 병목 | 원인 | 개선 |
| --- | --- | --- |
| 해시맵 확장 순간 멈춤 | `_resize`가 10만 개를 한 번에 rehash (O(n)) | **점진적 rehash**: 옛/새 테이블을 함께 두고 명령마다 몇 버킷씩 옮김 (실제 Redis 방식) |
| `KEYS` | 전체 순회 + 10만 줄 출력 O(n) | 커서 기반 `SCAN`처럼 나눠서 반환 |
| 만료 일괄 청소 | 같은 시각에 대량 만료되면 한 명령에서 수만 개 삭제 | 명령당 처리 개수/시간 상한을 두고 나머지는 다음 명령으로 미룸 |
| 힙의 낡은 기록 | EXPIRE 재설정·DEL이 반복되면 힙이 계속 커짐 | 낡은 기록 비율이 절반을 넘으면 살아 있는 항목만으로 힙 재구성 O(n) |
| 해시 함수 속도 | 파이썬에서 바이트 단위 반복 | 키 길이 제한, 또는 해시값을 Entry에 캐시해 rehash 때 재계산 생략 |
| 객체 메모리 | 키마다 Node·Entry·Pair 객체 생성 | `__slots__` 사용(이미 적용), 필요하면 배열 기반 구조로 전환 |

- `GET/SET/DEL`, `DBSIZE`(size 변수), LRU 갱신·제거는 10만 건에서도 그대로 O(1)입니다.
- 버킷 인덱스를 `h % capacity` 대신 `h & (capacity - 1)`로 바꾸면 capacity가 2의 거듭제곱일 때 조금 더 빠릅니다.

### 4-3. used_memory에 자료구조 오버헤드를 포함하면?

**한 줄**: "실제 메모리에 더 가깝지만, 값이 구현과 실행 환경에 따라 달라지므로, 순수 데이터 크기와 오버헤드를 분리해 보고하고 오버헤드는 고정 상수 모델로 정해야 공정하게 비교할 수 있습니다."

**달라지는 점**
1. **eviction이 더 일찍, 더 많이** 일어납니다. 같은 `maxmemory`에 들어가는 키 수가 줄어듭니다.
2. **OOM 기준이 바뀝니다.** `key + value + 엔트리 오버헤드 > maxmemory`로 검사해야 합니다. 빈 해시맵 자체의 버킷 배열 크기보다 `maxmemory`가 작으면 어떤 SET도 못 합니다.
3. **계단식 증가**: 버킷 배열이 2배 확장되는 순간 `used_memory`가 크게 뛰고, 데이터가 늘지 않았는데도 eviction이 일어날 수 있습니다.
4. **lazy deletion 비용이 드러납니다.** 힙에 남은 낡은 기록도 메모리로 잡혀 청소 전략이 결과에 영향을 줍니다.
5. **값이 결정적이지 않습니다.** `sys.getsizeof` 같은 실측값은 파이썬 버전, 32/64비트 환경에 따라 달라 같은 명령에도 결과가 다릅니다.
6. 미션 예시의 `used_memory:22`, `evicted_keys:1` 같은 기대값이 깨집니다.

**공정한 비교·채점을 위한 보정**
- **분리 보고**: 실제 Redis의 `used_memory_dataset` / `used_memory_overhead`처럼 `used_memory_data`(현재 공식)와 `used_memory_overhead`를 따로 출력하고, 채점은 데이터 값으로 합니다.
- **고정 상수 모델**: 실측 대신 "엔트리당 C바이트, 버킷당 B바이트, 힙 항목당 H바이트"처럼 명세에 상수를 정해 누구나 같은 값을 계산하게 합니다.
- **기준선 보정**: 빈 저장소의 기본 오버헤드(초기 버킷 배열)는 빼고 `maxmemory`와 비교합니다.
- **확장 시점 고정**: 초기 capacity와 확장 규칙(0.75, 2배)을 명세로 고정하거나, 버킷 배열은 eviction 판단에서 제외합니다.
- **결과 기준 바꾸기**: 절대 바이트 수 대신 "어떤 키가 어떤 순서로 제거되었는가"(eviction 순서, 남은 키 집합)로 채점합니다.

---

## 미션 수행 중 고려해야 할 사항

명세에 명확히 나오지 않거나 평가에서 자주 걸리는 부분입니다. 구현 전에 정해 두고, README나 docstring에 결정을 적어 두면 질문을 받았을 때 바로 답할 수 있습니다.

### A. 명세 해석이 필요한 부분 (결정하고 문서화)

| 쟁점 | 권장 결정 | 근거 |
| --- | --- | --- |
| `TTL` 남은 초 계산 | 버림(`int`) | 미션 예시가 `EXPIRE 3` 직후 `2`. 실제 Redis는 반올림해 3이라는 차이를 알고 있으면 좋음 |
| `KEYS` 출력 형식 | `1. "k"` 번호 형식 | 실행 예시 형식. 명세 본문은 번호 없는 형식도 허용 |
| 에러 메시지의 명령 이름 | 사용자가 입력한 그대로 | 예시의 `'GET'`, `'HELLO'`와 일치 |
| `CONFIG SET maxmemory`로 현재 사용량보다 낮게 설정 | 명세대로 다음 SET 때 제거 (또는 즉시 제거하고 문서화) | 명세는 "SET 이후" 제거만 요구 |
| `INFO`(인자 없음) | `INFO memory`와 같은 출력 허용 | 평가자가 `INFO`만 칠 수 있음 |
| `DEL k1 k2` 다중 키 | 인자 1개만 허용, 아니면 인자 수 에러 | 명세는 `DEL key` 단일 |
| `evicted_keys` | LRU 제거만 카운트 | DEL·만료는 eviction이 아님 |

### B. 정확성에서 자주 틀리는 부분

- **모든 삭제는 `_delete` 한 곳으로**: DEL, 만료, LRU 제거가 각자 지우면 해시맵·리스트·`used_memory`가 어긋납니다.
- **덮어쓰기 SET**: 옛 크기 차감, TTL 초기화, LRU 맨 앞 이동, `size`·`evicted_keys` 변화 없음.
- **만료된 키 덮어쓰기**: `_get_alive`로 먼저 지운 뒤 새 키로 넣어야 옛 크기를 두 번 빼지 않습니다.
- **lazy deletion 검증**: `DEL k → SET k → (옛 만료 시각 경과)`에서 새 `k`가 지워지면 안 됩니다. `entry.expire_at == expire_at` 비교가 핵심입니다.
- **OOM은 상태 변경 전 검사**: 노드를 먼저 만들고 나중에 OOM을 내면 리스트에 유령 노드가 남습니다.
- **UTF-8 바이트**: `len("가") == 1`이지만 `len("가".encode()) == 3`.
- **정수 파싱**: 파이썬 `int()`는 `" 5"`, `"1_000"`을 통과시킵니다. 숫자만 허용하는 `parse_int`를 쓰고, maxmemory는 음수도 에러로 처리합니다.
- **DBSIZE·KEYS 정확도**: 매 명령 전 `purge_expired()`를 호출하지 않으면 만료된 키까지 셉니다.

### C. 제약 준수 (감점 방지)

- `dict`, `set`, `collections`, `heapq` 미사용. 명령 분기도 `if/elif`로 처리하고 `{...}` 리터럴이 없는지 확인합니다.
- `functools.lru_cache`, `OrderedDict` 같은 우회도 금지 대상입니다.
- 해시맵·이중 연결 리스트·힙은 **각각 별도 파일**, 핵심 클래스·메서드에 docstring을 둡니다.
- 네트워크, 파일 저장, 멀티스레딩은 구현하지 않습니다.

### D. CLI 사용성

- 빈 줄 입력 시 아무것도 출력하지 않고 다시 프롬프트를 띄웁니다.
- `exit`/`quit`은 대소문자 무관하게 종료, Ctrl+D·Ctrl+C도 에러 없이 종료합니다.
- 닫히지 않은 따옴표(`SET k "abc`)는 프로그램이 죽지 않고 에러를 출력합니다.
- 실행 중 예외가 나도 REPL이 종료되지 않도록 최상위에서 예외를 잡고 `(error) ...`로 출력합니다.

### E. 평가 준비

- **가짜 시계 테스트**: TTL을 `clock` 주입으로 테스트하면 3초를 기다리지 않고 만료를 검증할 수 있습니다. 시연에서는 실제로 3초를 기다립니다.
- **테스트 목록을 평가 항목에 맞춰 이름 짓기**: 예) `test_get_on_expired_key_returns_nil_and_skips_lru_update`. 평가자가 테스트 이름만 봐도 요구사항 충족을 확인할 수 있습니다.
- **시연 스크립트 준비(완료)**: `python3 demo/run_demo.py`가 항목 1의 1-1~1-5와 2-4(버킷 확장)를 순서대로 재생하고 TTL 3초도 실제로 기다립니다. `--step`을 붙이면 Enter를 누를 때마다 한 명령씩 진행합니다. 미션 예시만 빠르게 보이려면 `python3 main.py < demo/scenario_mission.txt`를 실행합니다.
- `KEYS` 출력 순서는 해시 버킷 순서라 예시와 다를 수 있습니다. 순서는 요구사항이 아니라고 미리 설명합니다.
