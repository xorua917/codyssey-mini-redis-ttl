# 보너스 검증 · LRU와 FIFO

동일한 12바이트 상한에 `a`, `b`를 넣습니다. `GET a`로 사용 순서를 바꾼 뒤 6바이트짜리 `c`를 추가합니다. FIFO 실험에는 시작 시 정책을 바꾸는 명령을 한 줄 더 넣습니다.

| 비우기 기준 | 제거된 키 | 조회된 키 | 누적 제거 |
| --- | --- | --- | ---: |
| LRU · 마지막 사용이 가장 오래된 순 | `b` | `a`, `c` | 1 |
| FIFO · 살아 있는 키 중 최초 삽입이 가장 빠른 순 | `a` | `b`, `c` | 1 |

두 정책은 [같은 비우기 루프](../cache_store.py)에서 꼬리를 고르는 리스트만 달리 사용합니다. FIFO의 삽입 순서는 `GET`과 기존 키 덮어쓰기를 거쳐도 유지됩니다. 삭제 또는 만료 후 다시 저장하면 새 삽입입니다.

최근에 본 대화처럼 재사용 확률이 높은 값을 남기는 데 LRU가 어울립니다. 도착 순서대로 오래된 데이터를 밀어내야 하는 임시 기록에는 FIFO의 결과를 예측하기 쉽습니다. FIFO는 오래전에 넣은 값이라면 지금 자주 읽혀도 먼저 제거할 수 있습니다.

## 기본 LRU

```sh
python -X utf8 -m tests.evidence lru
```

<!-- evidence:lru-input:start -->

```text
CONFIG SET maxmemory 12
SET a 12345
SET b 12345
GET a
SET c 12345
GET a
GET b
GET c
INFO memory
quit
```

<!-- evidence:lru-input:end -->

<!-- evidence:lru-output:start -->

```text
mini-redis> OK
mini-redis> OK
mini-redis> OK
mini-redis> "12345"
mini-redis> OK
mini-redis> "12345"
mini-redis> (nil)
mini-redis> "12345"
mini-redis> used_memory:12
maxmemory:12
evicted_keys:1
```

<!-- evidence:lru-output:end -->

## 선택 FIFO

```sh
python -X utf8 -m tests.evidence fifo
```

<!-- evidence:fifo-input:start -->

```text
CONFIG SET eviction-policy fifo
CONFIG SET maxmemory 12
SET a 12345
SET b 12345
GET a
SET c 12345
GET a
GET b
GET c
INFO memory
quit
```

<!-- evidence:fifo-input:end -->

<!-- evidence:fifo-output:start -->

```text
mini-redis> OK
mini-redis> OK
mini-redis> OK
mini-redis> OK
mini-redis> "12345"
mini-redis> OK
mini-redis> (nil)
mini-redis> "12345"
mini-redis> "12345"
mini-redis> used_memory:12
maxmemory:12
evicted_keys:1
```

<!-- evidence:fifo-output:end -->

[보너스 목록](../README.md#보너스-과제)
