# Mini Redis (B5-1)

해시맵, 이중 연결 리스트, 최소 힙을 직접 구현해 만든 CLI 기반 인메모리 Key-Value 저장소입니다.
String 명령 6종, LRU 자동 제거(maxmemory), TTL 만료를 지원합니다.
보너스 과제 1~5(동적 배열, 스택/큐/덱, 이진 트리 순회, BST, Pub/Sub)도 모두 구현했습니다.

- Python 3.8 이상. 외부 라이브러리는 필요 없습니다(표준 라이브러리만 사용).
- `dict`, `set`, `collections`, `heapq`를 쓰지 않았습니다. 명령 분기도 `if/elif`로 처리합니다.

## 실행

```bash
python3 main.py
```

```text
mini-redis> SET user:1 "Alice"
OK
mini-redis> GET user:1
"Alice"
mini-redis> quit
```

`exit`/`quit`, Ctrl+D, Ctrl+C로 종료합니다.

## 지원 명령

| 명령 | 출력 |
| --- | --- |
| `SET key value` | `OK` / OOM 에러 |
| `GET key` | `"value"` / `(nil)` |
| `DEL key` | `(integer) 1` / `(integer) 0` |
| `EXISTS key` | `(integer) 1` / `(integer) 0` |
| `DBSIZE` | `(integer) N` |
| `KEYS` | `1. "k1"` … / `(empty array)` |
| `EXPIRE key seconds` | `(integer) 1` / `(integer) 0` (0 이하면 즉시 삭제) |
| `TTL key` | `(integer) N` / `-1`(만료 없음) / `-2`(키 없음) |
| `CONFIG SET maxmemory bytes` | `OK` (0 = 무제한) |
| `CONFIG GET maxmemory` | 현재 설정값 (편의 기능) |
| `INFO memory` | `used_memory` / `maxmemory` / `evicted_keys` |
| `SUBSCRIBE channel [channel ...]` | 채널 구독 (보너스 5) |
| `UNSUBSCRIBE [channel ...]` | 구독 해지, 인자 없으면 전체 해지 (보너스 5) |
| `PUBLISH channel message` | 받은 구독자 수. 이 세션이 구독 중이면 메시지도 바로 출력 (보너스 5) |

명령어는 대소문자를 구분하지 않습니다. 공백이 있는 값은 큰따옴표로 감쌉니다(`SET name "Kim Coding"`). 따옴표 안에서 `\"`는 큰따옴표, `\\`는 역슬래시이고, 출력할 때도 같은 방식으로 이스케이프합니다(`GET q` → `"he said \"hi\""`). 토큰 중간의 따옴표(`a"b`)는 일반 글자로 보고, 닫는 따옴표 뒤에 글자가 붙으면(`"ab"c`) 에러를 냅니다.

## 테스트

```bash
python3 -m unittest discover -s tests -v
```

테스트는 170개이고, 단위(자료구조), 통합(엔진·명령), E2E(`main.py`를 실제 프로세스로 실행)로 나뉩니다.
TTL은 가짜 시계(`tests/fake_clock.py`)를 주입해 실제로 기다리지 않고 검증합니다.

커버리지 확인(선택, `coverage` 필요):

```bash
python3 -m coverage run --source=mini_redis -m unittest discover -s tests
python3 -m coverage report -m      # 현재 99% (보너스 포함)
```

## 시연

```bash
python3 demo/run_demo.py            # 평가 항목 1-1 ~ 1-5와 2-4(버킷 확장)를 자동 재생 (TTL 3초 실제 대기)
python3 demo/run_demo.py --step     # Enter를 누를 때마다 한 명령씩 진행
python3 main.py < demo/scenario_mission.txt   # 미션 예시를 그대로 재현 (입력 명령도 함께 출력)
python3 demo/bonus_demo.py          # 보너스 1~5 시연
```

### 재생기

[웹에서 바로 보기](https://newids.github.io/codyssey-b5-1/) (`main`에 병합하면 GitHub Pages에 자동으로 배포됩니다)

`demo/player/index.html`을 브라우저로 열면 위 시연에서 저장소 상태가 바뀌는 과정을 한 단계씩 볼 수 있습니다.
메모리 사용량, 해시맵 버킷, LRU 리스트, TTL 힙이 명령마다 어떻게 바뀌는지 움직임과 설명으로 보여 줍니다.
단계마다 주목할 곳을 테두리와 이름표로 표시하고 나머지는 흐리게 합니다. 위쪽에는 명령의 처리 순서와 쉬운 설명이 나옵니다.

| 조작 | 동작 |
| --- | --- |
| Space | 재생 / 일시 정지 |
| ← → | 이전 / 다음 단계 |
| Enter | 다음 명령 (`명령마다 멈춤`을 켜면 `--step`처럼 명령이 끝날 때마다 멈춤) |

화면의 상태와 출력은 실제 엔진을 실행해 기록한 값입니다. 엔진, 시나리오, `template.html`을 고쳤다면 다시 만듭니다.
시간은 가짜 시계로 계산하므로(명령마다 0.15초, `@sleep`은 지정한 초) 빌드할 때 실제로 기다리지 않습니다.

```bash
python3 demo/player/build_motion.py
```

### 가이드 모션 그래픽

웹에서 바로 보기: [재생기](https://newids.github.io/codyssey-b5-1/video/) · [영상](https://newids.github.io/codyssey-b5-1/video/walkthrough.mp4) (`main`에 병합한 뒤 열립니다)

`demo/video/index.html`(재생기)과 [`walkthrough.mp4`](https://newids.github.io/codyssey-b5-1/video/walkthrough.mp4)(영상, 3분 19초, 한국어 나레이션)는 [`01_GUIDE.md`](docs/01_GUIDE.md)의 Step 1~8을 따라 만드는 과정과 5장 시나리오의 실행 결과를 이어서 보여 줍니다.
재생기에서는 Space로 재생하거나 멈추고, ← →로 장면을 옮깁니다.
엔진, 가이드, `guide_template.html`, `guide_shots.js`, `guide_cues.js`를 고쳤다면 다시 만듭니다. 영상 녹화에만 Playwright, numpy, ffmpeg가 필요합니다.
`walkthrough.mp4`는 용량이 커서 저장소에 넣지 않습니다. `main`에 푸시하면 GitHub Actions가 녹화해 배포하고, 내용이 그대로면 전에 녹화한 영상을 씁니다.

```bash
python3 demo/video/build_guide.py     # index.html
python3 demo/video/record_guide.py    # walkthrough.mp4 (내 컴퓨터에서 확인할 때만, --audio를 붙이면 소리만 교체)
python3 demo/video/narration.py       # voice/ (나레이션 대본을 고쳤을 때만, supertonic 필요)
```

소리는 영상에만 들어 있고 재생기는 소리를 내지 않습니다.

- **배경 음악과 효과음**: 외부 음원 없이 `sound.py`가 합성합니다. 효과음 시각은 `guide_cues.js`가 화면 연출과 같은 값에서 계산합니다.
- **나레이션**: 공개 모델 [Supertonic 3](https://huggingface.co/Supertone/supertonic-3)(OpenRAIL-M)으로 만든 **AI 음성**입니다. 대본은 `narration.py`에 있습니다.

장면 연출은 [video-shotcraft](https://github.com/Vincentwei1021/video-shotcraft)(Apache-2.0)의 레시피 문서를 참고해 `guide_shots.js`에 새로 구현했습니다.

| 장면 | 참고한 레시피 | 연출 |
| --- | --- | --- |
| 소개 | typewriter-moves | 제목을 썼다 지우고 고쳐 씁니다 |
| Step 1 | element-body-moves | 옮기는 노드가 떠오르고 그림자는 책상에 남습니다 |
| 둘러보기 | graze-face-tour | 저장소 위를 낮게 날면 키들이 제자리에 내려앉습니다 |
| Step 7 | glass-pill-dictation-typing | 명령을 치는 동안 입력창의 빛이 꺼집니다 |
| 연결 | integration-hub-map | 부품 목록이 뒤집히고 다섯 부품이 동시에 이어집니다 |
| Step 8 | list-stack-press | 테스트 묶음이 쌓이며 더미를 누르고 숫자가 올라갑니다 |
| 요약 | word-relay-filmstrip | 실행 화면이 한 칸씩 넘어가며 동사가 바뀝니다 |
| 완성 | vertical-word-roll-blur-cycle | 끝말이 세로로 굴러 답에 멈춥니다 |

## 구조

```text
main.py                     # 진입점
mini_redis/
├── linked_list.py          # Node(prev, next, data), DoublyLinkedList (센티넬, 모든 연산 O(1))
├── dynamic_array.py        # [보너스 1] 동적 배열, 가득 차면 capacity 2배 (힙 저장소·해시 버킷 테이블에 사용)
├── hash_map.py             # FNV-1a 해시, 체이닝(버킷 = 이중 연결 리스트), 로드 팩터 0.75 초과 시 2배 확장
├── min_heap.py             # 동적 배열 기반 최소 힙, _heapify_up/_heapify_down
├── deque.py                # [보너스 2] 이중 연결 리스트 위의 Deque / Stack / Queue
├── binary_tree.py          # [보너스 3] 이진 트리, 전위/중위/후위(스택)·레벨(큐) 순회, 배열→완전 이진 트리
├── bst.py                  # [보너스 4] 이진 탐색 트리 삽입/탐색/삭제, 중위 순회 정렬
├── pubsub.py               # [보너스 5] 채널별 구독자 목록 + 구독자별 메시지 큐
├── store.py                # MiniRedis 엔진: HashMap + LRU 리스트 + TTL 힙, used_memory, eviction
├── parser.py               # 입력 토큰화(큰따옴표 지원)
├── commands.py             # 명령 분기, 인자 검사, Redis 스타일 출력, 에러 표준
└── repl.py                 # mini-redis> 프롬프트 루프
tests/                      # unittest 170개
demo/                       # 시연 스크립트와 시나리오
├── player/                 # 재생기 (index.html, 생성기, 템플릿)
└── video/                  # 가이드 모션 그래픽 (index.html, 생성기, 녹화기, 소리, 템플릿)
docs/                       # 가이드, 학습 자료, 평가 대비 답변서, 실제 사용 예
STACK_QUEUE_DEQUE.md        # [보너스 2] 스택/큐/덱 조사 문서
```

## 문서

| 문서 | 내용 |
| --- | --- |
| [`01_GUIDE.md`](docs/01_GUIDE.md) | 구현 순서와 단계별 안내 |
| [`02_LEARNING.md`](docs/02_LEARNING.md) | 자료구조와 LRU, TTL 개념 설명 |
| [`03_EVALUATION.md`](docs/03_EVALUATION.md) | 평가 예상 질문과 짧은 답변 |
| [`04_EVALUATION_ANSWERS.md`](docs/04_EVALUATION_ANSWERS.md) | 공식 평가문항별 답변과 보여줄 코드 |
| [`05_REAL_WORLD.md`](docs/05_REAL_WORLD.md) | 해시맵, LRU, TTL, 힙, Pub/Sub 등이 Java, Python, MySQL, Redis 같은 실제 환경에서 쓰이는 예와 이 미션과의 차이 |

## 설계 요약

```text
HashMap          key -> _Entry(value, lru_node, expire_at)    조회 평균 O(1)
DoublyLinkedList 앞 = 최근 사용, 뒤 = 가장 오래 안 씀            갱신(move_to_front)·제거(뒤) O(1)
MinHeap          (expire_at, key), 루트 = 가장 빨리 만료될 키      최솟값 확인 O(1), 추가 O(log n)
```

- `_Entry`가 자기 LRU 노드를 가리키므로 키를 찾자마자 노드를 O(1)로 옮길 수 있습니다.
- 삭제(DEL, TTL 만료, LRU 제거)는 모두 `MiniRedis._delete` 한 곳을 지나므로 해시맵·리스트·`used_memory`가 어긋나지 않습니다.
- TTL 힙은 lazy deletion을 씁니다. DEL·덮어쓰기·EXPIRE 재설정 때는 힙을 건드리지 않고, 꺼낼 때 엔트리의 현재 `expire_at`과 다르면 버립니다. 낡은 기록이 쌓여 힙 크기가 `2 × 키 개수 + 64`를 넘으면 살아 있는 TTL만으로 힙을 다시 만듭니다(재구성 O(n), EXPIRE당 분할 상환 O(1)). 그래서 같은 키에 EXPIRE를 수없이 반복해도 힙이 끝없이 커지지 않습니다.
- 만료 처리는 두 겹입니다. 매 명령 전에 `purge_expired()`가 힙 루트부터 지난 키를 지우고, 키에 접근할 때 `_get_alive()`가 한 번 더 확인합니다.

## 명세 해석 결정

| 쟁점 | 결정 |
| --- | --- |
| `used_memory` | `Σ(len(utf8(key)) + len(utf8(value)))`. 한글 1자는 3바이트 |
| `TTL` 남은 초 | 버림(`int`). 미션 예시(`EXPIRE 3` 직후 `2`)와 일치 |
| `evicted_keys` | LRU로 제거된 키만 셉니다. DEL과 TTL 만료는 세지 않습니다 |
| `used_memory == maxmemory` | 초과가 아니므로 제거하지 않음 |
| 단일 엔트리 > maxmemory | 상태를 바꾸기 전에 OOM 에러. 기존 값도 그대로 유지 |
| maxmemory를 현재 사용량보다 낮게 설정 | 실제 Redis처럼 즉시 LRU 제거로 맞춤 |
| `INFO` (인자 없음) | `INFO memory`와 같은 출력 |
| `DEL k1 k2` | 명세대로 단일 키만 허용, 아니면 인자 수 에러 |
| 정수 파싱 | `-?[0-9]+`만 허용(`3.5`, ` 5`, `1_000`, `+5`는 에러), 64비트 범위 |
| `KEYS` 순서 | 해시 버킷 순서. 순서는 요구사항이 아님 |

## 보너스 과제

| # | 과제 | 구현 | 연결된 곳 |
| --- | --- | --- | --- |
| 1 | 동적 배열 | `dynamic_array.py`: `append`/`get`/`set`/`remove`/`pop`, 가득 차면 capacity 2배 (append 분할 상환 O(1)) | `MinHeap` 내부 저장소, `HashMap` 버킷 테이블 |
| 2 | 스택/큐/덱 | `deque.py` + [`STACK_QUEUE_DEQUE.md`](STACK_QUEUE_DEQUE.md) | 트리 순회(스택·큐), Pub/Sub 메시지 버퍼(큐) |
| 3 | 이진 트리 순회 | `binary_tree.py`: 전위/중위/후위/레벨, `from_array`로 힙 배열을 트리로 복원 | 힙 = 완전 이진 트리 배열 표현 검증 테스트 |
| 4 | BST | `bst.py`: 삽입/탐색/삭제(자식 0·1·2개), 중위 순회 = 오름차순 | 키 정렬·범위 조회 확장의 기반 |
| 5 | Pub/Sub | `pubsub.py` + `PUBLISH`/`SUBSCRIBE`/`UNSUBSCRIBE` 명령 | 채널 → 구독자 목록(`HashMap` + `DoublyLinkedList`), 구독자별 `Queue` |

Pub/Sub 설계 메모
- CLI는 클라이언트가 하나뿐이므로, 이 REPL 세션을 구독자 1명(`MiniRedis.client`)으로 둡니다.
  `PUBLISH`는 받은 구독자 수를 출력하고, 세션이 그 채널을 구독 중이면 큐에 쌓인 메시지를 바로 이어서 보여 줍니다.
- 허브(`PubSub`)는 여러 구독자를 지원하며 단위 테스트에서 다수 구독자 전달 순서를 검증합니다.
- 구독자는 자기 노드 참조를 들고 있어 `UNSUBSCRIBE`가 O(1)입니다. Pub/Sub은 키 공간과 독립이라 `DBSIZE`·`used_memory`에 영향이 없습니다.

```text
mini-redis> SUBSCRIBE news
1) "subscribe"
2) "news"
3) (integer) 1
mini-redis> PUBLISH news hello
(integer) 1
1) "message"
2) "news"
3) "hello"
```
