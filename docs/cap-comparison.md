# 상한 12바이트와 6바이트 비교

빈 저장소 두 개에서 기본 LRU를 사용했습니다. `a`, `b`, `c`, `d`는 모두 키 1바이트와 값 2바이트로 이루어진 쌍입니다. `a`, `b`를 넣은 뒤 `GET a`를 실행해 `b`가 먼저 비워질 순서로 만들었습니다. 중간의 `EXISTS`, `KEYS`, `INFO memory`는 LRU 순서를 바꾸지 않습니다.

[12바이트 실행](#12바이트로-시작한-실행) · [6바이트 실행](#6바이트로-시작한-실행) · [상한을 바꾼 결과](#상한을-줄이고-다시-늘렸을-때)

| 확인 시점 | 상한 12B | 상한 6B |
| --- | --- | --- |
| `SET c 12` 직후 | 사용 9B · 제거 0 · `a`, `b`, `c` | 사용 6B · 제거 1 · `b` 제거 · `a`, `c` 유지 |
| `SET d 12` 직후 | 사용 12B · 제거 0 · `a`, `b`, `c`, `d` | 사용 6B · 제거 2 · `a` 제거 · `c`, `d` 유지 |

절반 상한에서 `SET c` 직후 `EXISTS b`가 0, `EXISTS a`가 1이었고, `SET d` 직후 `EXISTS a`도 0으로 바뀌었습니다. 이 두 시점으로 제거 순서 **`b → a`**를 확인했습니다.

## 상한을 줄이고 다시 늘렸을 때

12바이트 실행을 이어서 `CONFIG SET maxmemory 6`을 적용하자 사용량이 12B에서 6B로 줄고 제거 수가 0에서 2로 늘었습니다. `a`와 `b`는 사라졌고 `c`, `d`가 남았습니다. 다시 12바이트로 올리자 기존 사용량 6B와 제거 수 2는 유지됐습니다. 이어서 `e`를 넣으니 추가 제거 없이 9B가 됐습니다.

- **상한 하향** · 같은 네 쌍에서 키·값 바이트를 6B 줄일 수 있었습니다. 없어진 `a`, `b`를 다시 사용하려면 재등록하거나 원본에서 읽어 와야 합니다. 낮아진 상한보다 큰 쌍은 OOM으로 거절됩니다.
- **상한 상향** · 남은 키를 더 오래 보관하고 새 쌍을 추가할 공간이 생깁니다. 이미 비운 키는 재등록이 필요합니다. 늘어난 공간에 값이 쌓이면 키·값 바이트와 함께 노드·타이머의 메모리도 늘어날 수 있습니다. [구조 오버헤드 실측](cost-analysis.md)

## 12바이트로 시작한 실행

```sh
python -X utf8 -m tests.evidence cap-full
```

<details>
<summary>12바이트 실행 입력</summary>

<!-- evidence:cap-full-input:start -->

```text
CONFIG SET maxmemory 12
INFO memory
SET a 12
SET b 12
GET a
SET c 12
INFO memory
EXISTS a
EXISTS b
EXISTS c
SET d 12
INFO memory
EXISTS a
EXISTS b
EXISTS c
EXISTS d
KEYS
CONFIG SET maxmemory 6
INFO memory
EXISTS a
EXISTS b
KEYS
CONFIG SET maxmemory 12
INFO memory
EXISTS a
SET e 12
INFO memory
quit
```

<!-- evidence:cap-full-input:end -->

</details>

<!-- evidence:cap-full-output:start -->

```text
mini-redis> OK
mini-redis> used_memory:0
maxmemory:12
evicted_keys:0
mini-redis> OK
mini-redis> OK
mini-redis> "12"
mini-redis> OK
mini-redis> used_memory:9
maxmemory:12
evicted_keys:0
mini-redis> (integer) 1
mini-redis> (integer) 1
mini-redis> (integer) 1
mini-redis> OK
mini-redis> used_memory:12
maxmemory:12
evicted_keys:0
mini-redis> (integer) 1
mini-redis> (integer) 1
mini-redis> (integer) 1
mini-redis> (integer) 1
mini-redis> 1. "a"
2. "b"
3. "c"
4. "d"
mini-redis> OK
mini-redis> used_memory:6
maxmemory:6
evicted_keys:2
mini-redis> (integer) 0
mini-redis> (integer) 0
mini-redis> 1. "c"
2. "d"
mini-redis> OK
mini-redis> used_memory:6
maxmemory:12
evicted_keys:2
mini-redis> (integer) 0
mini-redis> OK
mini-redis> used_memory:9
maxmemory:12
evicted_keys:2
```

<!-- evidence:cap-full-output:end -->

## 6바이트로 시작한 실행

```sh
python -X utf8 -m tests.evidence cap-half
```

<details>
<summary>6바이트 실행 입력</summary>

<!-- evidence:cap-half-input:start -->

```text
CONFIG SET maxmemory 6
INFO memory
SET a 12
SET b 12
GET a
SET c 12
INFO memory
EXISTS a
EXISTS b
EXISTS c
SET d 12
INFO memory
EXISTS a
EXISTS b
EXISTS c
EXISTS d
KEYS
quit
```

<!-- evidence:cap-half-input:end -->

</details>

<!-- evidence:cap-half-output:start -->

```text
mini-redis> OK
mini-redis> used_memory:0
maxmemory:6
evicted_keys:0
mini-redis> OK
mini-redis> OK
mini-redis> "12"
mini-redis> OK
mini-redis> used_memory:6
maxmemory:6
evicted_keys:1
mini-redis> (integer) 1
mini-redis> (integer) 0
mini-redis> (integer) 1
mini-redis> OK
mini-redis> used_memory:6
maxmemory:6
evicted_keys:2
mini-redis> (integer) 0
mini-redis> (integer) 0
mini-redis> (integer) 1
mini-redis> (integer) 1
mini-redis> 1. "c"
2. "d"
```

<!-- evidence:cap-half-output:end -->

[메모리 상한 유지 확인](verification-limit.md) · [비우기와 OOM 실행 기록](run.md)
