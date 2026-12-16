# 명령행 실행 기록

Windows의 Python 3.12.14에서 `main.py`를 새로 실행한 기록입니다. 코드 블록은 입력과, 프로그램이 반환한 표준 출력의 응답 줄입니다.

```sh
python -X utf8 -m tests.evidence run
```

## 같은 실행에서 확인한 제거와 OOM

| `INFO memory`를 읽은 시점 | 사용량(B) | 상한(B) | 누적 제거 수 |
| --- | ---: | ---: | ---: |
| `SET fruit apple` 직후 | 18 | 20 | 0 |
| `SET city seoul` 직후 | 19 | 20 | 1 |
| `SET note ...` OOM 직후 | 19 | 20 | 1 |
| `SET fruit ...` OOM 직후 | 19 | 20 | 1 |

`color red` 8바이트와 `fruit apple` 10바이트에 `city seoul` 9바이트를 추가하면 총 27바이트가 됩니다. `city` 쌍은 상한 안에 들어가므로 가장 오래 사용하지 않은 `color`를 제거해 19바이트가 남았습니다. `GET`으로 `color`의 부재와 `fruit`, `city`의 값을 확인했습니다.

이어서 각각 37바이트인 `note` 추가와 39바이트인 `fruit` 덮어쓰기는 지정된 OOM을 반환했습니다. 두 오류 바로 뒤에도 19바이트와 제거 1건이 유지됐고, 기존 `fruit`는 `"apple"`로 조회됐습니다.

<details>
<summary>입력 원문 보기</summary>

<!-- evidence:run-input:start -->

```text
CONFIG SET maxmemory 20
SET color red
SET fruit apple
INFO memory
SET city seoul
INFO memory
GET color
GET fruit
GET city
SET note this-value-is-longer-than-the-cap
INFO memory
EXPIRE fruit 5
SET fruit this-update-is-longer-than-the-cap
INFO memory
GET fruit
TTL fruit
TTL city
TTL color
quit
```

<!-- evidence:run-input:end -->

</details>

## 표준 출력

<!-- evidence:run-output:start -->

```text
mini-redis> OK
mini-redis> OK
mini-redis> OK
mini-redis> used_memory:18
maxmemory:20
evicted_keys:0
mini-redis> OK
mini-redis> used_memory:19
maxmemory:20
evicted_keys:1
mini-redis> (nil)
mini-redis> "apple"
mini-redis> "seoul"
mini-redis> (error) OOM command not allowed when used_memory > 'maxmemory'
mini-redis> used_memory:19
maxmemory:20
evicted_keys:1
mini-redis> (integer) 1
mini-redis> (error) OOM command not allowed when used_memory > 'maxmemory'
mini-redis> used_memory:19
maxmemory:20
evicted_keys:1
mini-redis> "apple"
mini-redis> (integer) 5
mini-redis> (integer) -1
mini-redis> (integer) -2
```

<!-- evidence:run-output:end -->

`TTL`은 남은 초가 양수이면 올림합니다. 예를 들어 4.2초가 남았다면 `5`입니다. 이 실행에서는 `fruit`의 남은 초 `5`, `city`의 만료 없음 `-1`, `color`의 키 없음 `-2`가 출력됐습니다.

[여러 번 비우기 검증](verification-limit.md) · [만료가 지난 뒤의 결과](verification-expire.md) · [README](../README.md)
