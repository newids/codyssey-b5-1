# Mini Redis 평가 대비 답변

평가에서 받을 수 있는 질문과 **간단 명료한 답변**입니다. 공식 평가문항(`B5-1 평가문항.md`) 순서대로 정리한 답변은 [`04_EVALUATION_ANSWERS.md`](04_EVALUATION_ANSWERS.md)를 보세요. 답할 때는 말로만 하지 말고 **"코드 위치"를 함께 보여주세요.**

---

## Part A. 과제 목표 4개 (필수)

### Q1. 해시맵의 해시 함수와 충돌 해결(체이닝)을 코드 기반으로 설명하세요.

**답변**
- **해시 함수**: FNV-1a를 직접 구현했습니다. 키를 UTF-8 바이트로 바꾸고, 바이트마다 `XOR` 후 소수 `16777619`를 곱해 32비트로 자릅니다. 문자 하나만 달라도 결과가 크게 달라져 버킷에 고르게 퍼집니다.
- **인덱스**: `hash(key) % capacity`
- **충돌 해결**: 버킷마다 이중 연결 리스트를 두고, 같은 버킷에 온 키들을 리스트에 이어 붙입니다. 조회할 때는 그 버킷의 리스트만 순회하며 키를 비교합니다.
- **확장**: `size / capacity > 0.75`면 버킷을 2배로 늘리고, capacity가 바뀌면 인덱스도 바뀌므로 모든 키를 다시 넣습니다(rehash).

**보여줄 코드**: `hash_map.py`의 `fnv1a_hash`, `_find_node`, `put`, `_resize`

---

### Q2. 이중 연결 리스트 + 해시맵으로 O(1) LRU가 가능한 이유는?

**답변**
LRU는 ① 키 찾기 ② 사용한 키를 맨 앞으로 옮기기 ③ 가장 오래된 키 꺼내기, 세 연산이 모두 O(1)이어야 합니다.

| 연산 | 담당 | 이유 |
| --- | --- | --- |
| ① 키 찾기 | 해시맵 | 해시로 바로 접근 |
| ② 맨 앞으로 이동 | 해시맵 + 리스트 | 해시맵 값(Entry)이 **리스트 노드 참조**를 들고 있어 노드를 바로 얻고, `prev/next`만 바꾸면 됨 |
| ③ 가장 오래된 키 | 리스트 | 맨 뒤 노드 = LRU |

**한 줄 요약**: "해시맵이 노드의 위치를 알려주고, 이중 연결 리스트는 `prev` 포인터가 있어 위치만 알면 O(1)로 떼어내고 붙일 수 있기 때문입니다."

**보여줄 코드**: `store.py`의 `_Entry.lru_node`, `get()`의 `move_to_front`, `_evict_if_needed()`의 `peek_back`

---

### Q3. 힙이 TTL 만료 관리에 적합한 이유는?

**답변**
- 만료 처리에 필요한 질문은 "**가장 빨리 만료되는 키가 이미 지났나?**" 하나뿐입니다. 즉 전체 정렬이 아니라 **최솟값**만 빨리 알면 됩니다.
- 최소 힙은 최솟값 확인 O(1), 추가·삭제 O(log n)입니다.
- 비교: 전체 스캔은 매번 O(n), 정렬 리스트는 추가가 O(n).
- 원소를 `(expire_at, key)` 튜플로 넣어 만료 시각 기준으로 정렬됩니다.
- DEL·덮어쓰기 때 힙에서 바로 지우지 않고, 꺼낼 때 Entry의 `expire_at`과 비교해 다르면 버리는 **lazy deletion**을 썼습니다(힙 중간 삭제는 O(n)이라서).

**보여줄 코드**: `min_heap.py`의 `_heapify_up/down`, `store.py`의 `purge_expired`

---

### Q4. 메모리 제한 환경에서 LRU로 제거하는 전체 흐름을 설명하세요 (`used_memory` 포함).

**답변**
1. `SET` 시 엔트리 크기 = `key 바이트 수 + value 바이트 수`(UTF-8) 계산
2. `maxmemory > 0`인데 엔트리 하나가 `maxmemory`보다 크면 → 저장하지 않고 **OOM 에러**
3. 기존 키면 `used_memory`에서 옛 크기를 빼고 값 교체, TTL 삭제. 새 키면 LRU 맨 앞에 노드를 만들고 해시맵에 저장
4. `used_memory += 새 크기`
5. `used_memory > maxmemory`인 동안 LRU 맨 뒤 키를 삭제 → `used_memory` 감소, `evicted_keys += 1`

모든 삭제(DEL / 만료 / LRU 제거)는 `_delete()` 한 곳을 지나며 **해시맵·LRU 리스트·used_memory를 함께** 정리합니다.

**예시로 증명**: maxmemory 30에서 `user:1(11) + user:2(9) + user:3(13) = 33 > 30` → LRU인 `user:1` 제거 → `used_memory:22`, `evicted_keys:1`

**보여줄 코드**: `store.py`의 `set`, `_evict_if_needed`, `_delete`, `entry_size`

---

## Part B. 예상 추가 질문

### 해시맵

| 질문 | 답변 |
| --- | --- |
| 왜 로드 팩터 0.75? | 메모리 낭비와 충돌 증가 사이의 절충값. 평균 체인 길이가 1 미만으로 유지되어 O(1)을 지킴 |
| 리사이즈가 O(n)인데 왜 O(1)이라고 하나? | 2배씩 늘리면 n개 삽입 동안 총 복사가 2n 미만 → **분할 상환 O(1)** |
| 최악의 경우는? | 모든 키가 한 버킷에 몰리면 O(n). 좋은 해시 함수와 리사이즈로 확률을 낮춤 |
| 파이썬 `hash()`를 안 쓴 이유? | 직접 설계 요구사항. 또 문자열 `hash()`는 실행마다 값이 바뀜(해시 랜덤화) |
| 체이닝 vs 오픈 어드레싱? | 체이닝은 삭제가 쉽고 구현 단순, 오픈 어드레싱은 메모리 연속이라 캐시에 유리하지만 삭제가 까다로움 |
| 버킷에 왜 연결 리스트? | Step 1에서 만든 자료구조를 재사용, 노드 삭제 O(1) |

### 연결 리스트 / LRU

| 질문 | 답변 |
| --- | --- |
| 단일 연결 리스트면 안 되나? | 노드를 지우려면 앞 노드를 알아야 하는데, 단일 리스트는 그걸 찾는 데 O(n) |
| 파이썬 list로 LRU하면? | 중간 원소 제거·맨 앞 삽입이 O(n) |
| 센티넬 노드를 쓴 이유? | 빈 리스트·첫/끝 노드 처리 같은 예외 분기를 없애 버그를 줄임 |
| 만료된 키 GET 시 LRU는? | `_get_alive`가 먼저 삭제하고 `(nil)` 반환, LRU 갱신 안 함 |
| 방금 SET한 키가 제거될 수 있나? | 아니요. 맨 앞에 있고, 크기 ≤ maxmemory가 보장되어(아니면 OOM) 다른 키를 다 지우기 전에 조건이 만족됨 |

### 힙 / TTL

| 질문 | 답변 |
| --- | --- |
| 힙을 배열로 표현하는 원리? | 완전 이진 트리라 빈칸이 없음. 부모 `(i-1)//2`, 자식 `2i+1`, `2i+2` |
| heapify_up / down 차이? | up은 push 후 새 원소를 위로, down은 pop 후 루트로 올린 원소를 아래로 |
| lazy deletion의 단점? | 낡은 기록이 힙에 남아 메모리를 더 씀. 대신 삭제 비용이 0 |
| 낡은 기록이 키를 잘못 지울 위험은? | 꺼낼 때 `entry.expire_at == expire_at`일 때만 삭제하므로 안전 |
| 만료는 언제 처리되나? | ① 키 접근 시(`_get_alive`) ② 매 명령 전 힙 루트 확인(`purge_expired`) |
| EXPIRE 3 직후 TTL이 2인 이유? | 남은 2.99초를 정수로 버림. 실제 Redis는 반올림해 3 |
| SET 덮어쓰면 TTL은? | 초기화(`expire_at = None`) → TTL `-1` |

### 설계 / 기타

| 질문 | 답변 |
| --- | --- |
| dict 없이 명령 분기는? | `if/elif` 체인 (또는 직접 만든 HashMap 사용) |
| 왜 store와 commands를 나눴나? | store는 데이터 의미, commands는 입출력 형식. 각각 독립 테스트 가능, 네트워크 서버로 바꿔도 store 재사용 |
| TTL 테스트는 어떻게? | 시계 함수를 주입(`clock=`)하고 가짜 시계 값을 바꿔 시간 경과를 흉내 냄 |
| used_memory를 바이트로 세는 이유? | 실제 메모리는 바이트 단위. `"가"`는 1글자지만 3바이트 |
| 실제 Redis와 차이는? | Redis는 근사 LRU(샘플링), 점진적 rehash, 만료는 별도 해시 테이블 + 무작위 샘플링 |

---

## Part C. 시연 순서 (3분)

평가자 앞에서 아래 순서로 실행하면 요구사항을 빠짐없이 보여줄 수 있습니다.

```text
# 1) 기본 명령
mini-redis> SET name "Kim Coding"
OK
mini-redis> GET name
"Kim Coding"
mini-redis> EXISTS name
(integer) 1
mini-redis> DBSIZE
(integer) 1
mini-redis> DEL name
(integer) 1
mini-redis> DEL name
(integer) 0

# 2) LRU 제거 + 메모리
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
mini-redis> KEYS
1. "user:3"
2. "user:2"

# 3) TTL
mini-redis> EXPIRE user:2 3
(integer) 1
mini-redis> TTL user:2
(integer) 2
mini-redis> TTL user:3
(integer) -1
(3초 대기)
mini-redis> GET user:2
(nil)
mini-redis> TTL user:2
(integer) -2

# 4) 에러
mini-redis> SET big "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
(error) OOM command not allowed when used_memory > 'maxmemory'
mini-redis> CONFIG SET maxmemory abc
(error) ERR value is not an integer or out of range
mini-redis> GET
(error) ERR wrong number of arguments for 'GET' command
mini-redis> HELLO
(error) ERR unknown command 'HELLO'
mini-redis> quit
```

`KEYS` 출력 순서는 해시 버킷 순서라 예시와 다를 수 있습니다(순서는 요구사항 아님).

---

## Part D. 요구사항 충족 체크표

| 요구사항 | 충족 위치 |
| --- | --- |
| 이중 연결 리스트 6개 메서드, O(1) | `linked_list.py` |
| 해시맵 6개 메서드, 직접 해시, 체이닝, 0.75 확장 | `hash_map.py` |
| 최소 힙 4개 메서드 + heapify up/down | `min_heap.py` |
| String 명령 6개 + Redis 스타일 출력 | `commands.py`, `store.py` |
| CONFIG SET maxmemory / INFO memory | `commands.py` |
| used_memory 공식, LRU 제거, OOM | `store.py` (`entry_size`, `set`, `_evict_if_needed`) |
| EXPIRE / TTL, 엣지 케이스 4종 | `store.py` (`expire`, `ttl`, `_get_alive`, `purge_expired`) |
| 에러 4종, `mini-redis>` 프롬프트, exit/quit | `commands.py`, `repl.py`, `main.py` |
| 따옴표 값 지원 | `parser.py` |
| dict/set/collections 미사용, 파일 분리, docstring | 전체 |
