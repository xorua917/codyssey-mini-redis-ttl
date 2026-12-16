# Mini Redis TTL

저장한 문자열에 유효 시간을 지정하고, 바이트 상한을 넘으면 사용 순서에 따라 공간을 비우는 코디세이 CLI 미션입니다.

**Python 3.10+ · TTL · 기본 LRU · 선택 FIFO**

<!-- codyssey:toc:start -->
[실행 방법](#실행-방법) · [명령어](#명령어) · [구현과 검증](#구현과-검증) · [보너스 과제](#보너스-과제) · [테스트](#테스트)
<!-- codyssey:toc:end -->

## 실행 방법

프로젝트 폴더에서 실행합니다. Windows에서 `python3` 대신 `py -3 main.py` 또는 `python main.py`를 사용할 수 있습니다.

```sh
python3 main.py
```

`mini-redis>`가 나타나면 한 줄씩 입력합니다. `EXPIRE`는 지정한 초 뒤에 키를 만료시키고, `TTL`은 조회 시점의 남은 시간을 올림해 반환합니다.

```text
CONFIG SET maxmemory 20
SET fruit apple
EXPIRE fruit 5
TTL fruit
INFO memory
quit
```

상한 `0`은 무제한입니다. 상한은 **키와 값을 UTF-8로 인코딩한 바이트의 합**에 적용합니다. [명령 실행과 OOM 출력 원문](docs/run.md)

## 명령어

| 명령 범위 | 동작 |
| --- | --- |
| `SET key value` · `GET key` | 저장과 조회. 성공하면 LRU 순서를 갱신하고, `SET` 덮어쓰기는 기존 만료를 해제합니다. |
| `DEL key` · `EXISTS key` | 성공 또는 존재는 `(integer) 1`, 대상 없음은 `(integer) 0`입니다. |
| `DBSIZE` · `KEYS` | 남아 있는 키의 개수와 목록을 조회합니다. |
| `EXPIRE key seconds` | 키가 있으면 `(integer) 1`, 없으면 `(integer) 0`입니다. 0초 이하면 즉시 삭제합니다. |
| `TTL key` | 남은 초는 올림, 만료 설정 없음은 `-1`, 키 없음은 `-2`를 `(integer)` 형식으로 출력합니다. |
| `CONFIG SET maxmemory bytes` | 상한을 설정하고 바로 적용합니다. 음수와 정수가 아닌 입력은 오류를 반환합니다. |
| `INFO memory` | `used_memory`, `maxmemory`, `evicted_keys`를 세 줄로 표시합니다. |

명령어는 대소문자를 구분하지 않습니다. 공백이 있는 값은 큰따옴표로 감싸고 `quit` 또는 `exit`으로 종료합니다. 만료된 키는 명령 실행 전에 정리합니다. [명령별 LRU와 만료 규칙](docs/verification-expire.md#명령별-경계-규칙)

## 구현과 검증

- **사용 순서** · 해시맵이 돌려준 값에서 이중 연결 리스트 노드를 바로 참조합니다. 키가 많아져도 조회가 적중할 때마다 일정한 수의 연결만 바꿔 최신으로 표시할 수 있습니다. 상한을 넘으면 꼬리에서 제거합니다. [정책 코드](cache_store.py) · [상한과 제거 수 검증](docs/verification-limit.md)
- **만료 순서** · 기존 최소 힙의 루트에서 가장 이른 만료를 확인합니다. 예약 시마다 발급한 번호를 대조해 오래된 만료 기록이 새 값을 지우는 일을 방지합니다. [실제 만료와 덮어쓰기 기록](docs/verification-expire.md)
- **재사용** · `linked_list.py`, `hash_map.py`, `min_heap.py`의 기존 연산만으로 노드 이동과 가장 이른 만료 조회를 구현할 수 있었습니다. 자료구조 파일을 그대로 가져와 기존 회귀 테스트를 재사용했고, 정책은 `cache_store.py`에서 결합합니다. `main.py`가 실행 진입점입니다. [기존 구현 커밋](https://github.com/xorua917/codyssey-mini-redis/tree/10b8d0b354599f088a06b2527b7473ad6ef3679f)
- **비교 실험** · 12바이트와 그 절반인 6바이트에서 비움 순서를 확인했습니다. 같은 데이터로 해시맵 단독과 정책 적용의 메모리, 동시 만료 비용도 측정했습니다. [상한 절반 비교](docs/cap-comparison.md) · [메모리와 병목 측정](docs/cost-analysis.md)

## 보너스 과제

| 과제 | 실험 결과 |
| --- | --- |
| `G-001` FIFO 정책 | 동일한 12바이트 상한과 키에서 `GET a` 후 LRU는 `b`를, FIFO는 `a`를 제거했습니다. [같은 입력의 두 정책 비교](docs/bonuses.md) |

`CONFIG SET eviction-policy fifo`와 `CONFIG SET eviction-policy lru`로 정책을 전환합니다.

## 테스트

```sh
python -X utf8 -m unittest discover -s tests -v
```

상한과 UTF-8, 만료 경계, 이전 만료 기록, OOM 갱신 보호, LRU·FIFO와 `main.py` 출력 형식을 확인합니다. [자동 테스트](tests/test_cache.py) · [실행 기록 재현](tests/evidence.py)
