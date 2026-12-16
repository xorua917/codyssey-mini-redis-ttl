# 명령행 실행 기록

Windows의 Python 3.12.14에서 `main.py`를 새로 실행한 기록입니다. 코드 블록은 입력과, 프로그램이 반환한 표준 출력의 응답 줄입니다.

```sh
python -X utf8 -m tests.evidence run
```

## 입력

<!-- evidence:run-input:start -->

```text
CONFIG SET maxmemory 20
SET color red
SET fruit apple
SET city seoul
GET color
GET fruit
GET city
INFO memory
SET note this-value-is-longer-than-the-cap
EXPIRE fruit 5
SET fruit this-update-is-longer-than-the-cap
GET fruit
TTL fruit
TTL city
TTL color
INFO memory
quit
```

<!-- evidence:run-input:end -->

## 표준 출력

<!-- evidence:run-output:start -->

```text
mini-redis> OK
mini-redis> OK
mini-redis> OK
mini-redis> OK
mini-redis> (nil)
mini-redis> "apple"
mini-redis> "seoul"
mini-redis> used_memory:19
maxmemory:20
evicted_keys:1
mini-redis> (error) OOM command not allowed when used_memory > 'maxmemory'
mini-redis> (integer) 1
mini-redis> (error) OOM command not allowed when used_memory > 'maxmemory'
mini-redis> "apple"
mini-redis> (integer) 5
mini-redis> (integer) -1
mini-redis> (integer) -2
mini-redis> used_memory:19
maxmemory:20
evicted_keys:1
```

<!-- evidence:run-output:end -->

`color red`는 8바이트, `fruit apple`은 10바이트, `city seoul`은 9바이트입니다. 합계가 20바이트 상한을 넘어서 `color`가 먼저 비워졌고 `fruit`와 `city`는 조회됐습니다. 사용량은 19바이트, 누적 제거 수는 1건입니다.

상한보다 긴 `note` 추가와 `fruit` 덮어쓰기는 둘 다 지정된 OOM을 반환합니다. 이후 `fruit`는 `"apple"`로 조회됐고 만료 시간도 남았습니다. 바로 이어서 `TTL`로 남은 초 `5`, 만료 없음 `-1`, 키 없음 `-2`를 확인했습니다.

[여러 번 비우기 검증](verification-limit.md) · [만료가 지난 뒤의 결과](verification-expire.md) · [README](../README.md)
