# 만료와 비우기 경계 규칙

`fruit`에 1초 만료를 걸고, `city`는 60초 만료를 건 뒤 값에 덮어썼습니다. 명령의 응답을 확인한 후 1.2초를 기다려 실제 `main.py`에 나머지 명령을 보냈습니다.

```sh
python -X utf8 -m tests.evidence expiry
```

## 대기 전 입력

<!-- evidence:expiry-before:start -->

```text
CONFIG SET maxmemory 40
SET fruit apple
SET city seoul
EXPIRE fruit 1
EXPIRE city 60
SET city busan
TTL city
```

<!-- evidence:expiry-before:end -->

## 1.2초 뒤 입력

<!-- evidence:expiry-after:start -->

```text
GET fruit
TTL fruit
GET city
INFO memory
EXPIRE city 0
EXISTS city
INFO memory
quit
```

<!-- evidence:expiry-after:end -->

## 표준 출력

<!-- evidence:expiry-output:start -->

```text
mini-redis> OK
mini-redis> OK
mini-redis> OK
mini-redis> (integer) 1
mini-redis> (integer) 1
mini-redis> OK
mini-redis> (integer) -1
mini-redis> (nil)
mini-redis> (integer) -2
mini-redis> "busan"
mini-redis> used_memory:9
maxmemory:40
evicted_keys:0
mini-redis> (integer) 1
mini-redis> (integer) 0
mini-redis> used_memory:0
maxmemory:40
evicted_keys:0
```

<!-- evidence:expiry-output:end -->

덮어쓴 `city`의 TTL은 `-1`이고 값은 `"busan"`입니다. 시간이 지난 `fruit`의 `GET`은 `(nil)`, `TTL`은 `-2`였습니다. 이때 9바이트인 `city`만 남습니다. `EXPIRE city 0` 이후에는 사용량이 0이 됐고, 두 경우 모두 `evicted_keys`는 0이었습니다.

## 정리 시점과 선택한 이유

`time.monotonic()`에서 읽은 명령 시작 시각을 정수 나노초로 계산합니다. 타이머는 만료가 빠른 순서로 최소 힙에 들어갑니다. 명령 앞에서 루트를 확인하고 만료 시각이 현재 시각 이하인 기록을 모두 꺼냅니다. 아직 유효한 루트에 닿으면 나머지 키를 찾으러 다닐 필요가 없습니다. [Python 단조 시계](https://docs.python.org/3/library/time.html#time.monotonic)

힙에 기록이 `h`개 있을 때 루트 확인은 O(1), 예약 삽입과 루트 제거는 각각 O(log h)입니다. 만료 기록 `k`개가 한꺼번에 도래하면 그 명령 앞에서 `k`번 꺼내고, 번호가 일치하는 키만 해시맵과 리스트에서 지웁니다. [동시 만료의 실측](cost-analysis.md#키가-늘었을-때의-조회와-만료)

만료 예약마다 새 번호를 발급합니다. 만료 시간 변경, 덮어쓰기, 삭제 또는 비우기 이후 예전 번호가 힙에서 나오면 현재 값의 번호와 비교해 버립니다. 같은 이름의 키를 다시 넣어도 번호가 달라서 예전 예약이 새 데이터를 지우지 않습니다.

추가 정리는 명령을 끝낼 때 수행합니다. 현재 TTL이 하나도 없으면 남은 힙을 바로 비우고, 힙 길이가 `2 × 유효한 TTL 수 + 32`를 넘으면 현재 번호와 일치하는 기록만으로 힙을 재구성합니다. 이 방식은 긴 TTL을 반복해서 바꿀 때 예전 예약이 계속 쌓이는 것을 줄입니다. 유휴 중 지난 만료는 다음 명령 앞에서 반영됩니다.

TTL은 `만료 시각 − 명령 시작 시각`을 초 단위로 올림합니다. 제어 시계 테스트에서 100초에 TTL 2초를 설정하자 101초에는 `1`, 정확히 102초에는 먼저 삭제되어 `-2`가 반환됐습니다. 한 명령의 시작 시각은 한 번만 읽습니다. [경계 테스트](../tests/test_cache.py)

## 명령별 경계 규칙

`GET`은 만료를 먼저 비우고 키를 조회한 뒤, 값이 있으면 해당 노드를 LRU 맨 앞으로 옮기고 값을 반환합니다. 키가 없으면 `(nil)`을 반환합니다.

| 명령 | 만료된 키 처리 | LRU 순서 |
| --- | --- | --- |
| `SET` | 새 키로 등록 | 성공 시 갱신 |
| `GET` | `(nil)` | 성공 시 갱신 |
| `DEL` | `(integer) 0` | 삭제한 키의 노드를 제거 |
| `EXISTS` | `(integer) 0` | 기존 순서 유지 |
| `DBSIZE`, `KEYS` | 만료 키 제외 | 기존 순서 유지 |
| `EXPIRE` | `(integer) 0` | 기존 순서 유지 |
| `TTL` | `(integer) -2` | 기존 순서 유지 |
| `CONFIG SET maxmemory` | 만료 정리 후 상한 적용 | 남은 키의 순서 유지 |
| `INFO memory` | 만료 키 제외 후 집계 | 기존 순서 유지 |

[상한 검증](verification-limit.md) · [자동 테스트](../tests/test_cache.py)
