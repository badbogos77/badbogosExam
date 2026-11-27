# 성능·형식 측정 도구

개선 전후를 같은 입력으로 비교한다. 앱 코드는 바꾸지 않으며, 결과는 `bench_results/`(Git 제외)에 저장한다.

## 구성

| 구성 | 내용 | 예상 GPU 시간(개선 전) |
|---|---|---|
| `minimal` (기본) | 퀴즈 4회: 감리 절차, 정규화, NoSQL, 전자서명 | 약 47분 (1회 약 12분) |
| `full` | 학습자료, 챗봇, 오답 해설, 오답 분석, 퀴즈 10회 | 2시간 이상 |

`minimal` 은 표본이 작아 성공률을 통계적으로 확인할 수 없다. 측정하지 않은 기능은
`reference_stage1.json` 의 이전 기록(각 1회)을 보고서에 ※ 로 표시한다.

## 실행 전 확인
- 노트북 전원 연결, Windows 절전·최대 절전 해제, 통풍 확보
- Windows용 Ollama 종료, 다른 AI 작업과 개발 서버 중지 (GPU 한 장)
- `systemctl is-active ollama` 가 `active`
- `backend/` 에 커밋하지 않은 변경이 없을 것

## 실행 (저장소 루트에서)

```bash
python3 tools/bench/bench_run.py baseline --limit 1
```

- 한 번에 1개를 실행하고 끝난다. **같은 명령**을 4번 실행하면 `minimal` 이 끝난다.
- GPU가 60℃ 아래일 때 시작하고 87℃에서 멈춘다.
- `Ctrl+C` 로 중단해도 같은 명령으로 이어서 실행한다. 진행 중이던 시나리오는 처음부터 다시 한다.
- `--limit` 를 빼면 남은 것을 연속 실행한다(사이마다 냉각 대기).
- 창을 닫아도 계속 실행하려면:

```bash
mkdir -p bench_results
nohup python3 tools/bench/bench_run.py baseline >> bench_results/baseline.log 2>&1 &
tail -f bench_results/baseline.log     # 진행 확인 (Ctrl+C 는 보기만 끝낸다)
pkill -f 'bench_run.py baseline'       # 측정 중단
```

WSL이 종료되면(PC 재부팅, `wsl --shutdown`) 실행도 끝난다. 다시 켠 뒤 같은 명령을 실행한다.

측정은 동시에 하나만 실행된다. HTTP 오류로 끝난 실행도 결과로 저장되며, 다시 재려면
`bench_results/<이름>/results/<ID>.json` 을 지우고 같은 명령을 실행한다.

## 보고서와 검수

```bash
python3 tools/bench/bench_report.py baseline
```

- 퀴즈 실행을 모두 마치면 `bench_results/baseline/review_20.txt`(최대 20문제)가 만들어진다.
- `판정:` 에 O / X / ? 를 적고 보고서를 다시 실행하면 집계된다. 이미 있는 검수 파일은 덮어쓰지 않는다.

## 커밋 전 검사

```bash
python3 tools/bench/bench_scan.py bench_results/baseline tools/bench docs/stage2-benchmark.md
```

원본 응답에는 기출 PDF 발췌가 포함되므로 `bench_results/` 는 커밋하지 않는다.

## 점검 (GPU 미사용)

```bash
python3 tools/bench/bench_run.py check --fake --out /tmp/bench-check
```
