# 메모리 상한 유지 확인

12바이트 상한에서 6바이트짜리 키·값 쌍을 6번 저장하고 매번 `INFO memory`로 사용량과 제거 수를 읽었습니다. 키마다 마지막에 `GET`을 실행해 실제로 사라진 키와 남은 키를 확인했습니다.

```sh
python -X utf8 -m tests.evidence limit
```

## 확인 결과

| 저장 직후 | 사용량 | 누적 제거 수 |
| --- | ---: | ---: |
| `a` | 6 | 0 |
| `b` | 12 | 0 |
| `c` | 12 | 1 |
| `d` | 12 | 2 |
| `e` | 12 | 3 |
| `f` | 12 | 4 |

모든 확인 시점에서 12바이트 이하였습니다. `a`, `b`, `c`, `d`는 `(nil)`, `e`, `f`는 `"12345"`를 반환했습니다. 실제로 제거된 키 4개와 `evicted_keys:4`가 일치합니다.

## 입력

<!-- evidence:limit-input:start -->

```text
CONFIG SET maxmemory 12
SET a 12345
INFO memory
SET b 12345
INFO memory
SET c 12345
INFO memory
SET d 12345
INFO memory
SET e 12345
INFO memory
SET f 12345
INFO memory
GET a
GET b
GET c
GET d
GET e
GET f
DBSIZE
quit
```

<!-- evidence:limit-input:end -->

## 표준 출력

<!-- evidence:limit-output:start -->

```text
mini-redis> OK
mini-redis> OK
mini-redis> used_memory:6
maxmemory:12
evicted_keys:0
mini-redis> OK
mini-redis> used_memory:12
maxmemory:12
evicted_keys:0
mini-redis> OK
mini-redis> used_memory:12
maxmemory:12
evicted_keys:1
mini-redis> OK
mini-redis> used_memory:12
maxmemory:12
evicted_keys:2
mini-redis> OK
mini-redis> used_memory:12
maxmemory:12
evicted_keys:3
mini-redis> OK
mini-redis> used_memory:12
maxmemory:12
evicted_keys:4
mini-redis> (nil)
mini-redis> (nil)
mini-redis> (nil)
mini-redis> (nil)
mini-redis> "12345"
mini-redis> "12345"
mini-redis> (integer) 2
```

<!-- evidence:limit-output:end -->

## 갱신 순서

1. 명령 시작 시 만료된 키를 삭제해 사용량을 먼저 줄입니다.
2. `SET`할 쌍의 UTF-8 바이트를 계산합니다. 쌍 자체가 상한보다 크면 저장을 거부합니다.
3. 저장할 수 있으면 이전 크기를 빼고 새 크기를 더합니다. 기존 키의 값과 TTL, 최근 사용 순서를 함께 갱신합니다.
4. 사용량이 상한을 넘는 동안 LRU 꼬리에서 후보를 골라 삭제하고 제거 수를 1씩 올립니다. `CONFIG SET maxmemory`로 상한을 줄일 때도 같은 루프를 사용합니다.

해시맵에는 문자열과 두 리스트 노드의 참조를 함께 보관합니다. 조회 후 노드를 이미 알고 있으므로 LRU의 앞 이동과 제거는 연결 몇 개만 바꾸는 O(1) 연산입니다. 전체 `GET`에는 키 해시와 해시 버킷 탐색 비용이 포함됩니다. [구조의 역할](../cache_store.py)

[만료와 삭제 경계](verification-expire.md) · [LRU와 FIFO 비교](bonuses.md)
