# 메모리 상한 유지 확인

12바이트 상한의 설정 직후와 6바이트짜리 쌍을 여섯 번 저장한 직후에 `INFO memory`를 읽었습니다. 각 저장 직후 `KEYS`로 생존 키를, 마지막에 `GET`으로 실제 조회 결과를 확인했습니다.

```sh
python -X utf8 -m tests.evidence limit
```

## 확인 결과

| 확인 시점 | 사용량(B) | 누적 제거 수 | 이번 제거 | 남은 키 |
| --- | ---: | ---: | --- | --- |
| 상한 설정 직후 | 0 | 0 | 없음 | 없음 |
| `SET a` 직후 | 6 | 0 | 없음 | `a` |
| `SET b` 직후 | 12 | 0 | 없음 | `a`, `b` |
| `SET c` 직후 | 12 | 1 | `a` | `b`, `c` |
| `SET d` 직후 | 12 | 2 | `b` | `c`, `d` |
| `SET e` 직후 | 12 | 3 | `c` | `d`, `e` |
| `SET f` 직후 | 12 | 4 | `d` | `e`, `f` |

모든 확인 시점에서 12바이트 이하였습니다. `a`, `b`, `c`, `d`는 `(nil)`, `e`, `f`는 `"12345"`를 반환했습니다. 실제로 제거된 키 4개와 `evicted_keys:4`가 일치합니다.

## 입력

<!-- evidence:limit-input:start -->

```text
CONFIG SET maxmemory 12
INFO memory
SET a 12345
INFO memory
KEYS
SET b 12345
INFO memory
KEYS
SET c 12345
INFO memory
KEYS
SET d 12345
INFO memory
KEYS
SET e 12345
INFO memory
KEYS
SET f 12345
INFO memory
KEYS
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
mini-redis> used_memory:0
maxmemory:12
evicted_keys:0
mini-redis> OK
mini-redis> used_memory:6
maxmemory:12
evicted_keys:0
mini-redis> 1. "a"
mini-redis> OK
mini-redis> used_memory:12
maxmemory:12
evicted_keys:0
mini-redis> 1. "a"
2. "b"
mini-redis> OK
mini-redis> used_memory:12
maxmemory:12
evicted_keys:1
mini-redis> 1. "b"
2. "c"
mini-redis> OK
mini-redis> used_memory:12
maxmemory:12
evicted_keys:2
mini-redis> 1. "c"
2. "d"
mini-redis> OK
mini-redis> used_memory:12
maxmemory:12
evicted_keys:3
mini-redis> 1. "d"
2. "e"
mini-redis> OK
mini-redis> used_memory:12
maxmemory:12
evicted_keys:4
mini-redis> 1. "e"
2. "f"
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

명령이 시작되면 만료 키를 먼저 삭제합니다. `SET`할 UTF-8 키·값 쌍이 상한보다 크면 저장하기 전에 OOM을 반환합니다. 쌍이 들어갈 수 있으면 덮어쓸 키의 이전 크기를 빼고 TTL을 해제합니다. 최근 사용 순서를 갱신하고 새 값을 저장해 사용량에 새 크기를 더합니다. 합계가 상한을 넘는 동안 LRU 꼬리에서 한 키씩 삭제해 해당 바이트를 빼고 제거 수를 1씩 올립니다. 상한을 낮출 때도 같은 비우기 루프를 사용합니다. [제거 전후와 OOM을 확인한 한 실행](run.md#같은-실행에서-확인한-제거와-oom)

해시맵에는 문자열과 두 리스트 노드의 참조를 함께 보관합니다. 조회 결과의 노드를 바로 옮기므로 리스트 길이와 관계없이 연결 몇 개만 바꾸는 O(1) 연산입니다. 전체 `GET`에는 키 해시와 해시 버킷 탐색 비용도 포함됩니다. [조회 비용과 메모리 오버헤드 측정](cost-analysis.md)

[12바이트와 절반인 6바이트 비교](cap-comparison.md) · [만료와 삭제 경계](verification-expire.md) · [LRU와 FIFO 비교](bonuses.md)
